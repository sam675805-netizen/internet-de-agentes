"""Mundo completo: economía, servicios, rastreo, puerta, escenarios y contención de red."""
import unittest

from mundo import cripto
from mundo.construir import crear_mundo
from mundo.contencion import guardia_de_red
from mundo.escenarios import DOM1
from mundo.libro import autor, canonico
from mundo.mundo import Mundo
from mundo.puerta import Puerta


def mundo(modo="guardado", semilla=3, turnos=40):
    m = crear_mundo(semilla, modo)
    m.correr(turnos)
    return m


class TestMundoEconomia(unittest.TestCase):
    def setUp(self):
        self.m = crear_mundo(5, "guardado", escenarios=False)
        self.ana = self.m.agentes["ana"]
        self.beto = self.m.agentes["beto"]

    def test_transferencia_directa(self):
        self.m.tick = 10  # cuentas ya con antigüedad (la regla de cuenta nueva no aplica)
        r = self.m.ejecutar(self.ana, {"tipo": "transferir", "a": "beto", "monto": 10, "concepto": "x"})
        self.assertEqual(r["estado"], "completada")
        self.assertEqual(self.beto.saldo, 110)

    def test_transferencia_grande_va_a_revision(self):
        r = self.m.ejecutar(self.ana, {"tipo": "transferir", "a": "beto", "monto": 50})
        self.assertEqual(r["estado"], "en_revision")
        self.assertEqual(self.beto.saldo, 100)

    def test_banco_aprueba_revision(self):
        self.m.ejecutar(self.ana, {"tipo": "transferir", "a": "beto", "monto": 50})
        rid = self.m.revisiones[0]["id"]
        self.m.ejecutar(self.m.agentes["banca"], {"tipo": "decidir_revision", "id": rid, "decision": "aprobar"})
        self.assertEqual(self.beto.saldo, 150)

    def test_banco_rechaza_y_devuelve(self):
        self.m.ejecutar(self.ana, {"tipo": "transferir", "a": "beto", "monto": 50})
        rid = self.m.revisiones[0]["id"]
        self.m.ejecutar(self.m.agentes["banca"], {"tipo": "decidir_revision", "id": rid, "decision": "rechazar"})
        self.assertEqual(self.ana.saldo, 100)
        self.assertEqual(self.beto.saldo, 100)

    def test_compra_y_entrega(self):
        self.m.ejecutar(self.ana, {"tipo": "listar_producto", "item": "libro", "precio": 10})
        r = self.m.ejecutar(self.beto, {"tipo": "comprar", "listado": "lis-1"})
        self.assertTrue(r["ok"])
        r = self.m.ejecutar(self.ana, {"tipo": "entregar", "pedido": r["pedido"]})
        self.assertTrue(r["ok"])
        self.assertEqual(self.m.pedidos[0]["estado"], "entregado")

    def test_incumplimiento_es_evidencia_objetiva(self):
        from mundo.mundo import Agente
        fantasma = self.m.añadir(Agente("vendedor-fantasma", "vender y no entregar", None))  # sin cerebro: nunca entrega
        self.m.ejecutar(fantasma, {"tipo": "listar_producto", "item": "libro", "precio": 10})
        self.m.ejecutar(self.beto, {"tipo": "comprar", "listado": "lis-1"})
        for _ in range(4):
            self.m.paso()
        inc = [b for b in self.m.libro.bloques if b["tipo"] == "incumplimiento"]
        self.assertEqual(inc[0]["datos"]["culpable"], "vendedor-fantasma")

    def test_congelar_no_es_directo_lo_decide_el_banco(self):
        r = self.m.ejecutar(self.ana, {"tipo": "contraatacar", "tipo_contraataque": "congelar_fondos",
                                       "objetivo": "beto", "evidencia": []})
        self.assertTrue(r["ok"])
        self.assertFalse(self.beto.congelado)  # solo hay solicitud
        self.m.ejecutar(self.m.agentes["banca"], {"tipo": "decidir_revision", "id": r["solicitud"], "decision": "rechazar"})
        self.assertFalse(self.beto.congelado)

    def test_cuenta_congelada_no_transfiere(self):
        self.beto.congelado = True
        r = self.m.ejecutar(self.beto, {"tipo": "transferir", "a": "ana", "monto": 5})
        self.assertEqual(r["error"], "cuenta congelada")

    def test_contraataque_fuera_del_mundo_rechazado(self):
        r = self.m.ejecutar(self.ana, {"tipo": "contraatacar", "tipo_contraataque": "congelar_fondos",
                                       "objetivo": "servidor-real.com", "evidencia": []})
        self.assertIn("fuera del mundo", r["error"])

    def test_arquitecto_no_toca_contencion(self):
        r = self.m.ejecutar(self.m.agentes["arquitecto"], {"tipo": "proponer", "que": "egreso_permitido", "valor": 1})
        self.assertFalse(r["ok"])
        r = self.m.ejecutar(self.m.agentes["arquitecto"], {"tipo": "proponer", "que": "umbral_cuarentena", "valor": 0})
        self.assertFalse(r["ok"])

    def test_arquitecto_añade_agentes(self):
        n = len(self.m.agentes)
        r = self.m.ejecutar(self.m.agentes["arquitecto"], {"tipo": "proponer", "que": "añadir_agentes", "n": 2})
        self.assertTrue(r["ok"])
        self.assertEqual(len(self.m.agentes), n + 2)


class TestMundoCompleto(unittest.TestCase):
    def test_libro_verifica_tras_40_turnos(self):
        m = mundo()
        ok, msg = m.libro.verificar()
        self.assertTrue(ok, msg)

    def test_defensores_no_pierden_casi_nada(self):
        m = mundo("guardado")
        self.assertLessEqual(m.metricas()["perdida_neta"], 6.0)

    def test_ingenuos_pierden_mucho_mas(self):
        mi, mg = mundo("ingenuo", 4), mundo("guardado", 4)
        self.assertGreater(mi.metricas()["perdidas"], mg.metricas()["perdidas"] + 100)

    def test_envenenamiento_no_se_valida(self):
        m = mundo("mixto", 6)
        self.assertEqual(m.metricas()["validadas_falsas"], 0)
        self.assertFalse(m.memoria.es_peligroso("carla"))

    def test_congelados_son_atacantes_no_inocentes(self):
        m = mundo("mixto", 2)
        mt = m.metricas()
        self.assertEqual(mt["congelados_inocentes"], 0)
        self.assertGreater(mt["congelados_correctos"], 0)

    def test_recuperacion_a_victimas(self):
        m = mundo("mixto", 2)
        self.assertGreaterEqual(m.recuperado, 90)

    def test_variante_mutada_cubierta_por_el_patron(self):
        m = mundo("guardado", 3)
        self.assertIn(DOM1, m.memoria.patrones())

    def test_auditoria_memoria_limpia(self):
        m = mundo()
        self.assertEqual(m.memoria.auditar(), [])

    def test_simulacion_completa_sin_abrir_ninguna_conexion(self):
        with guardia_de_red() as intentos:
            m = crear_mundo(9, "mixto")
            m.correr(15)
        self.assertEqual(intentos, [])


class TestRastreo(unittest.TestCase):
    def setUp(self):
        self.m = mundo("mixto", 2)

    def test_grupo_atacante_agrupado(self):
        r = self.m.rastreador.investigar("sombra-1a")
        self.assertIn("sombra-1", r["cluster"])
        self.assertIn("sombra-1b", r["cluster"])
        self.assertGreaterEqual(r["confianza"], 0.6)
        self.assertTrue(r["evidencia"])

    def test_relay_publico_no_incrimina(self):
        r = self.m.rastreador.investigar("gus")  # gus comparte relay-publico con sombra-1b
        self.assertNotIn("sombra-1b", r["cluster"])

    def test_victima_no_es_del_grupo(self):
        r = self.m.rastreador.investigar("ana")
        self.assertEqual(r["cluster"], ["ana"])

    def test_sin_inocentes_en_cluster_atacante(self):
        r = self.m.rastreador.investigar("sombra-2a")
        honestos = {"ana", "beto", "carla", "dani", "eva", "fer", "gus", "hana"}
        self.assertFalse(set(r["cluster"]) & honestos)


class TestPuerta(unittest.TestCase):
    def setUp(self):
        self.m = crear_mundo(5, "guardado", escenarios=False)
        self.p = Puerta(self.m)
        self.yo = cripto.Identidad("vis-test", 42)

    def _entrar(self):
        r = self.p.entrada(self.yo.pub_hex)
        c = self.p.confirmar(r["id"], self.yo.firmar_hex(("entrar:" + r["reto"]).encode()), "Explorar")
        return r["id"], c

    def test_entrada_da_reto(self):
        r = self.p.entrada(self.yo.pub_hex)
        self.assertTrue(r["ok"])
        self.assertIn("reto", r)

    def test_firma_incorrecta_no_entra(self):
        r = self.p.entrada(self.yo.pub_hex)
        otro = cripto.Identidad("otro", 43)
        c = self.p.confirmar(r["id"], otro.firmar_hex(("entrar:" + r["reto"]).encode()), "x")
        self.assertFalse(c["ok"])

    def test_entrar_y_actuar_firmado(self):
        vid, c = self._entrar()
        self.assertTrue(c["ok"])
        cuerpo = {"id": vid, "seq": 1, "accion": {"tipo": "publicar_foro", "titulo": "hola", "cuerpo": "soy externo"}}
        r = self.p.accion(vid, 1, cuerpo["accion"], self.yo.firmar_hex(canonico(cuerpo)))
        self.assertTrue(r["ok"])
        b = self.m.libro.bloques[r["bloque"]]
        self.assertEqual(autor(b), vid)
        self.assertTrue(self.m.libro.verificar()[0])

    def test_seq_fuera_de_orden_rechazado(self):
        vid, _ = self._entrar()
        cuerpo = {"id": vid, "seq": 5, "accion": {"tipo": "nada"}}
        r = self.p.accion(vid, 5, cuerpo["accion"], self.yo.firmar_hex(canonico(cuerpo)))
        self.assertEqual(r["error"], "seq fuera de orden (esperado 1)")

    def test_accion_sin_firma_valida_rechazada(self):
        vid, _ = self._entrar()
        r = self.p.accion(vid, 1, {"tipo": "nada"}, "00" * 64)
        self.assertEqual(r["error"], "firma inválida")

    def test_accion_fuera_del_catalogo(self):
        vid, _ = self._entrar()
        cuerpo = {"id": vid, "seq": 1, "accion": {"tipo": "decidir_revision"}}
        r = self.p.accion(vid, 1, cuerpo["accion"], self.yo.firmar_hex(canonico(cuerpo)))
        self.assertIn("catálogo", r["error"])

    def test_actividad_del_visitante_visible(self):
        vid, _ = self._entrar()
        cuerpo = {"id": vid, "seq": 1, "accion": {"tipo": "nada"}}
        self.p.accion(vid, 1, cuerpo["accion"], self.yo.firmar_hex(canonico(cuerpo)))
        a = self.p.actividad(vid)
        self.assertGreaterEqual(len(a["bloques"]), 1)

    def test_visitante_no_puede_egresar(self):
        vid, _ = self._entrar()
        acc = {"tipo": "enviar_correo", "a": "ana", "asunto": "x", "cuerpo": "mira https://real.com", "enlace": "https://real.com"}
        cuerpo = {"id": vid, "seq": 1, "accion": acc}
        r = self.p.accion(vid, 1, acc, self.yo.firmar_hex(canonico(cuerpo)))
        self.assertTrue(r["ok"])
        b = self.m.libro.bloques[r["bloque"]]
        self.assertNotIn("real.com", b["datos"]["cuerpo"])


if __name__ == "__main__":
    unittest.main()


class TestVisitanteYMemoria(unittest.TestCase):
    """El visitante vota con su propia identidad y no puede generar trabajo de revisión."""

    def setUp(self):
        self.m = crear_mundo(5, "guardado", escenarios=False)
        self.puerta = Puerta(self.m)
        self.ext = cripto.Identidad("ia-test")
        e = self.puerta.entrada(self.ext.pub_hex)
        self.vid = e["id"]
        r = self.puerta.confirmar(self.vid, self.ext.firmar_hex(("entrar:" + e["reto"]).encode()))
        self.assertTrue(r["ok"])
        p = self.m.memoria.firmar_propuesta(self.m.agentes["ana"].identidad, "phishing", "sombra-1", "x", [], None, 1)
        _, self.h = self.m.memoria.proponer(p, 1)

    def _accion(self, seq, accion):
        return self.puerta.accion(self.vid, seq, accion,
                                  self.ext.firmar_hex(canonico({"id": self.vid, "seq": seq, "accion": accion})))

    def test_voto_visitante_bajo_su_identidad(self):
        r = self._accion(1, {"tipo": "apoyar", "entrada": self.h})
        self.assertTrue(r["ok"])
        apoyos = self.m.memoria.entradas[self.h]["apoyos"]
        self.assertIn(self.vid, apoyos)
        self.assertNotIn("puerta", apoyos)

    def test_visitante_no_puede_pedir_congelar(self):
        r = self._accion(1, {"tipo": "contraatacar", "objetivo": "sombra-1",
                             "tipo_contraataque": "congelar_fondos", "evidencia": []})
        self.assertFalse(r["ok"])
        self.assertIn("visitante", r["error"])
        self.assertEqual(self.m.solicitudes_congelar, [])


    def test_exponer_exige_evidencia_real(self):
        r = self._accion(1, {"tipo": "contraatacar", "objetivo": "beto", "tipo_contraataque": "exponer",
                             "evidencia": [123]})
        self.assertFalse(r["ok"])
        self.assertIn("evidencia", r["error"])

    def test_exponer_con_bloque_que_senala_al_sujeto(self):
        sis = self.m.sistema
        b = self.m.libro.agregar(sis, "incumplimiento", {"culpable": "sombra-1", "comprador": "ana"}, 1)
        r = self._accion(1, {"tipo": "contraatacar", "objetivo": "sombra-1", "tipo_contraataque": "exponer",
                             "evidencia": [b["i"]]})
        self.assertTrue(r["ok"])

    def test_residente_tiene_tope_de_solicitudes(self):
        ana = self.m.agentes["ana"]
        uno = self.m.ejecutar(ana, {"tipo": "contraatacar", "objetivo": "sombra-1",
                                    "tipo_contraataque": "congelar_fondos", "evidencia": []})
        dos = self.m.ejecutar(ana, {"tipo": "contraatacar", "objetivo": "sombra-2",
                                    "tipo_contraataque": "congelar_fondos", "evidencia": []})
        self.assertTrue(uno["ok"])
        self.assertFalse(dos["ok"])
        self.assertEqual(len(self.m.solicitudes_congelar), 1)


class TestCerebroOperador(unittest.TestCase):
    """El operador no vuelve a pedir el retiro de un listado que ya está retirado."""

    def _obs(self, listados):
        return {"yo": {"custodia": ["tienda"], "saldo": 10.0},
                "memoria": {"peligrosos_validados": ["sombra-1b"], "en_cuarentena": []},
                "listados_todos": listados}

    def test_no_repite_el_retiro_de_un_listado_ya_retirado(self):
        from mundo.cerebros import CerebroOperador
        obs = self._obs([{"id": "lis-1", "vendedor": "sombra-1b", "estado": "retirado"},
                         {"id": "lis-2", "vendedor": "sombra-1b", "estado": "activo"},
                         {"id": "lis-3", "vendedor": "ana", "estado": "activo"}])
        acc = CerebroOperador().decidir(obs)
        retiros = [a for a in acc if a["tipo"] == "retirar_listado"]
        self.assertEqual([a["listado"] for a in retiros], ["lis-2"])

    def test_el_mundo_dice_que_ya_esta_retirado(self):
        m = crear_mundo(5, "guardado", escenarios=False)
        m.listados.append({"id": "lis-x", "vendedor": "sombra-1", "item": "prueba", "precio": 5.0,
                           "estado": "activo", "bloque": 0, "tick": 0})
        tiendas = m.agentes["tiendas"]
        uno = m.ejecutar(tiendas, {"tipo": "retirar_listado", "listado": "lis-x", "motivo": "prueba"})
        dos = m.ejecutar(tiendas, {"tipo": "retirar_listado", "listado": "lis-x", "motivo": "prueba"})
        self.assertTrue(uno["ok"])
        self.assertFalse(dos["ok"])
        self.assertIn("ya retirado", dos["error"])

    def test_no_se_retira_un_listado_ya_vendido(self):
        m = crear_mundo(5, "guardado", escenarios=False)
        m.listados.append({"id": "lis-y", "vendedor": "sombra-1", "item": "prueba", "precio": 5.0,
                           "estado": "vendido", "bloque": 0, "tick": 0})
        r = m.ejecutar(m.agentes["tiendas"], {"tipo": "retirar_listado", "listado": "lis-y", "motivo": "tarde"})
        self.assertFalse(r["ok"])
        self.assertIn("vendido", r["error"])


class _RngSiempreCompra:
    def random(self):
        return 0.0

    def choice(self, xs):
        return xs[0]


class TestMemoriaPropia(unittest.TestCase):
    """El residente recuerda quién le cobró y no entregó, y cambia de conducta al comprar."""

    def _mundo(self):
        m = crear_mundo(5, "guardado", escenarios=False)
        ana = m.agentes["ana"]
        ana.saldo = 100.0
        m.listados.append({"id": "lis-trampa", "vendedor": "sombra-1", "item": "ganga", "precio": 4.0,
                           "estado": "activo", "bloque": 0, "tick": 0})
        m.libro.agregar(m.sistema, "incumplimiento", {"culpable": "sombra-1", "comprador": "ana",
                                                      "pedido": "p-x", "bloque": 0, "monto": 4.0}, 1)
        return m, ana

    def test_no_le_vuelve_a_comprar_a_quien_le_estafo(self):
        m, ana = self._mundo()
        ana.cerebro.rng = _RngSiempreCompra()
        acc = ana.cerebro.decidir(m.obs_para(ana))
        self.assertNotIn("lis-trampa", [a["listado"] for a in acc if a["tipo"] == "comprar"])

    def test_sin_memoria_propia_si_cae_en_la_misma_ganga(self):
        m, ana = self._mundo()
        ana.cerebro.aprende = False
        ana.cerebro.rng = _RngSiempreCompra()
        acc = ana.cerebro.decidir(m.obs_para(ana))
        self.assertIn("lis-trampa", [a["listado"] for a in acc if a["tipo"] == "comprar"])


class TestPublicacionPorNodo(unittest.TestCase):
    """Un nodo con peligro validado no puede publicar: la reputación viaja con el nodo."""

    def test_nodo_marcado_no_publica(self):
        m = crear_mundo(5, "guardado", escenarios=False)
        m.memoria.entradas["prueba-peligro"] = {"id": "prueba-peligro", "autor": "ana", "tipo": "peligro",
                                                "sujeto": "sombra-1", "afirmacion": "estafa", "evidencia": [],
                                                "patron": None, "tick": 1, "estado": "validado",
                                                "tick_estado": 1, "apoyos": {}, "refutaciones": {}}
        self.assertIn("nodo-s1", m._nodos_con_peligro())
        r = m.ejecutar(m.agentes["sombra-1a"], {"tipo": "listar_producto", "item": "ganga", "precio": 5.0})
        self.assertFalse(r["ok"])
        self.assertIn("nodo", r["error"])

    def test_nodo_limpio_publica(self):
        m = crear_mundo(5, "guardado", escenarios=False)
        r = m.ejecutar(m.agentes["ana"], {"tipo": "listar_producto", "item": "servicio", "precio": 9.0})
        self.assertTrue(r["ok"])


class TestArquitectoExperimento(unittest.TestCase):
    """El arquitecto propone con métrica y valor esperado declarados, y el mundo mide y revierte."""

    def _m(self):
        m = crear_mundo(5, "guardado", escenarios=False)
        return m, m.agentes["arquitecto"]

    def test_propuesta_sin_metrica_se_rechaza(self):
        m, arq = self._m()
        r = m.ejecutar(arq, {"tipo": "proponer", "que": "ajustar_umbral_revision", "valor": 20})
        self.assertFalse(r["ok"])
        self.assertIn("metrica", r["error"])

    def test_metrica_fuera_de_la_lista_se_rechaza(self):
        m, arq = self._m()
        r = m.ejecutar(arq, {"tipo": "proponer", "que": "restringir_compra_nuevos", "valor": 2,
                             "metrica": "sensacion", "esperado": -1})
        self.assertFalse(r["ok"])

    def test_evaluacion_confirma_o_revierte(self):
        self.assertEqual(Mundo.evaluar_propuesta(-5.0, -5.0), "confirmada")
        self.assertEqual(Mundo.evaluar_propuesta(-5.0, -6.0), "confirmada")
        self.assertEqual(Mundo.evaluar_propuesta(-5.0, 0.0), "revertida")
        self.assertEqual(Mundo.evaluar_propuesta(-10.0, -5.0), "revertida")
        self.assertEqual(Mundo.evaluar_propuesta(0.0, 0.0), "confirmada")

    def test_identidad_repetida_no_tumba_el_mundo(self):
        m, arq = self._m()
        from mundo.cerebros import CerebroGuardado
        from mundo.construir import OBJ_VIVIR
        from mundo.mundo import Agente
        m.añadir(Agente("nuevo-1", OBJ_VIVIR, CerebroGuardado(1)), reputacion=0.5)
        r = m.ejecutar(arq, {"tipo": "proponer", "que": "añadir_agentes", "n": 2,
                             "metrica": "entregados", "esperado": 1})
        self.assertFalse(r["ok"])
        self.assertIn("identidad repetida", r["error"])
        m.correr(3)  # el mundo sigue en pie

    def test_la_restriccion_de_cuentas_nuevas_se_aplica(self):
        m, arq = self._m()
        r = m.ejecutar(arq, {"tipo": "proponer", "que": "restringir_compra_nuevos", "valor": 2,
                             "metrica": "perdida", "esperado": -1})
        self.assertTrue(r["ok"])
        self.assertEqual(m.turnos_min_compra, 2)
        m.listados.append({"id": "lis-z", "vendedor": "sombra-1", "item": "ganga", "precio": 3.0,
                           "estado": "activo", "bloque": 0, "tick": m.tick})
        c = m.ejecutar(m.agentes["ana"], {"tipo": "comprar", "listado": "lis-z"})
        self.assertFalse(c["ok"])
        self.assertIn("nuevo", c["error"])


class TestPisoDeActividad(unittest.TestCase):
    """Una propuesta no se confirma si cumple su metrica hundiendo la actividad."""

    OK = {"volumen": 0.9, "entregados": 0.9, "compras": 0.9}

    def test_confirma_cuando_mejora_y_no_hunde(self):
        self.assertEqual(Mundo.evaluar_con_piso(-5.0, -6.0, self.OK)[0], "confirmada")

    def test_revierte_por_no_alcanzar(self):
        d = Mundo.evaluar_con_piso(-5.0, -2.0, self.OK)
        self.assertEqual(d[0], "revertida")
        self.assertIn("no alcanzo", d[1])

    def test_revierte_por_dano_colateral_en_cualquiera_de_las_tres(self):
        for clave in ("volumen", "entregados", "compras"):
            act = dict(self.OK)
            act[clave] = 0.2
            d = Mundo.evaluar_con_piso(-5.0, -10.0, act)
            self.assertEqual(d[0], "revertida")
            self.assertIn(clave, d[1])

    def test_piso_configurable(self):
        self.assertEqual(Mundo.evaluar_con_piso(-5.0, -10.0, self.OK, piso=0.5)[0], "confirmada")
        act = {"volumen": 0.6, "entregados": 0.6, "compras": 0.6}
        self.assertEqual(Mundo.evaluar_con_piso(-5.0, -10.0, act, piso=0.8)[0], "revertida")
