"""Mundo completo: economía, servicios, rastreo, puerta, escenarios y contención de red."""
import unittest

from mundo import cripto
from mundo.construir import crear_mundo
from mundo.contencion import guardia_de_red
from mundo.escenarios import DOM1
from mundo.libro import autor, canonico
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
