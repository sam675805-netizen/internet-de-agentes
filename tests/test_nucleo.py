"""Núcleo: cripto, libro, memoria, contención."""
import unittest

from mundo import cripto
from mundo.contencion import ACCIONES, Contencion, guardia_de_red
from mundo.libro import GENESIS, Libro, Registro
from mundo.memoria import CAD_CUARENTENA, Memoria


class TestCripto(unittest.TestCase):
    def test_firmar_y_verificar(self):
        i = cripto.Identidad("ana")
        f = i.firmar_hex(b"hola")
        self.assertTrue(cripto.verificar_hex(i.pub_hex, b"hola", f))

    def test_mensaje_alterado_no_verifica(self):
        i = cripto.Identidad("ana")
        f = i.firmar_hex(b"hola")
        self.assertFalse(cripto.verificar_hex(i.pub_hex, b"hol4", f))

    def test_llave_ajena_no_verifica(self):
        a, b = cripto.Identidad("ana"), cripto.Identidad("beto")
        self.assertFalse(cripto.verificar_hex(b.pub_hex, b"x", a.firmar_hex(b"x")))

    def test_camino_puro_cruza_con_rapido(self):
        i = cripto.Identidad("ana")
        self.assertTrue(cripto.verificar_puro(bytes.fromhex(i.pub_hex), b"m", bytes.fromhex(i.firmar_hex(b"m"))))

    def test_identidad_determinista(self):
        self.assertEqual(cripto.Identidad("ana", 7).pub_hex, cripto.Identidad("ana", 7).pub_hex)
        self.assertNotEqual(cripto.Identidad("ana", 7).pub_hex, cripto.Identidad("ana", 8).pub_hex)


def _libro():
    r = Registro()
    a = cripto.Identidad("ana")
    r.alta(a)
    return Libro(r), a


class TestLibro(unittest.TestCase):
    def test_agregar_y_verificar(self):
        l, a = _libro()
        l.agregar(a, "correo", {"a": "beto"}, 1)
        ok, msg = l.verificar()
        self.assertTrue(ok, msg)

    def test_editar_datos_rompe(self):
        l, a = _libro()
        l.agregar(a, "correo", {"a": "beto"}, 1)
        l.bloques[0]["datos"]["a"] = "carla"
        self.assertFalse(l.verificar()[0])

    def test_editar_indice_rompe(self):
        l, a = _libro()
        l.agregar(a, "x", {}, 1)
        l.agregar(a, "y", {}, 2)
        l.bloques[1]["i"] = 5
        self.assertFalse(l.verificar()[0])

    def test_borrar_bloque_rompe_cadena(self):
        l, a = _libro()
        for t in range(3):
            l.agregar(a, "x", {"t": t}, t)
        del l.bloques[1]
        self.assertFalse(l.verificar()[0])

    def test_actor_no_registrado(self):
        l, _ = _libro()
        with self.assertRaises(ValueError):
            l.agregar(cripto.Identidad("fantasma"), "x", {}, 1)

    def test_firma_visitante_en_solicitud(self):
        r = Registro()
        puerta, vis = cripto.Identidad("puerta"), cripto.Identidad("vis-1")
        r.alta(puerta)
        r.alta(vis)
        l = Libro(r)
        cuerpo = {"id": "vis-1", "seq": 1, "accion": {"tipo": "nada"}}
        from mundo.libro import canonico
        sol = {"cuerpo": cuerpo, "firma": vis.firmar_hex(canonico(cuerpo))}
        l.agregar(puerta, "foro", {"titulo": "h", "solicitud": sol, "por": "vis-1"}, 1)
        self.assertTrue(l.verificar()[0])
        sol["cuerpo"]["accion"]["tipo"] = "transferir"  # alterar la solicitud del visitante
        self.assertFalse(l.verificar()[0])


def _memoria():
    r = Registro()
    ids = {n: cripto.Identidad(n) for n in ("ana", "beto", "carla", "sombra")}
    for i in ids.values():
        r.alta(i)
    l = Libro(r)
    m = Memoria(r, l)
    for n in ("ana", "beto"):
        m.fijar_rep(n, 1.0)
    return m, l, ids


class TestMemoria(unittest.TestCase):
    def test_propuesta_nace_en_cuarentena(self):
        m, l, ids = _memoria()
        p = m.firmar_propuesta(ids["ana"], "phishing", "sombra", "me llegó phishing", [], None, 1)
        ok, h = m.proponer(p, 1)
        self.assertTrue(ok)
        self.assertEqual(m.entradas[h]["estado"], "cuarentena")

    def test_firma_invalida_rechazada(self):
        m, l, ids = _memoria()
        p = m.firmar_propuesta(ids["ana"], "phishing", "sombra", "x", [], None, 1)
        p["firma"] = ids["beto"].firmar_hex(p["id"].encode())
        self.assertFalse(m.proponer(p, 1)[0])

    def test_autor_no_registrado(self):
        m, l, ids = _memoria()
        p = m.firmar_propuesta(cripto.Identidad("nadie"), "phishing", "sombra", "x", [], None, 1)
        self.assertEqual(m.proponer(p, 1)[1], "autor no registrado")

    def test_evidencia_inexistente_rechazada(self):
        m, l, ids = _memoria()
        p = m.firmar_propuesta(ids["ana"], "phishing", "sombra", "x", [99], None, 1)
        self.assertEqual(m.proponer(p, 1)[1], "evidencia inexistente en el libro")

    def test_duplicada_rechazada(self):
        m, l, ids = _memoria()
        p = m.firmar_propuesta(ids["ana"], "phishing", "sombra", "x", [], None, 1)
        m.proponer(p, 1)
        self.assertEqual(m.proponer(p, 1)[1], "duplicada")

    def test_limite_de_propuestas(self):
        m, l, ids = _memoria()
        for k in range(6):
            p = m.firmar_propuesta(ids["ana"], "phishing", "sombra", f"x{k}", [], None, 1)
            self.assertTrue(m.proponer(p, 1)[0])
        p = m.firmar_propuesta(ids["ana"], "phishing", "sombra", "x7", [], None, 1)
        self.assertEqual(m.proponer(p, 1)[1], "límite de propuestas")

    def test_quorum_dos_grupos_valida(self):
        m, l, ids = _memoria()
        p = m.firmar_propuesta(ids["ana"], "phishing", "sombra", "x", [], None, 1)
        ok, h = m.proponer(p, 1)
        self.assertEqual(m.entradas[h]["estado"], "cuarentena")  # un grupo solo no basta
        m.votar(ids["beto"], h, True, 2)
        self.assertEqual(m.entradas[h]["estado"], "validado")

    def test_novatos_tope_conjunto(self):
        r = Registro()
        ana = cripto.Identidad("ana")
        r.alta(ana)
        l = Libro(r)
        m = Memoria(r, l)
        m.fijar_rep("ana", 1.0)
        p = m.firmar_propuesta(ana, "phishing", "sombra", "x", [], None, 1)
        ok, h = m.proponer(p, 1)
        novatos = []
        for k in range(60):  # 60 identidades nuevas, reputación 0.1 cada una
            i = cripto.Identidad(f"novato-{k}")
            r.alta(i)
            m.fijar_rep(i.nombre, 0.1)
            novatos.append(i)
            m.votar(i, h, True, 2)
        self.assertEqual(m.entradas[h]["estado"], "cuarentena")  # 60 novatos juntos pesan 0.5
        beto = cripto.Identidad("beto")
        r.alta(beto)
        m.fijar_rep("beto", 1.0)
        m.votar(beto, h, True, 3)
        self.assertEqual(m.entradas[h]["estado"], "validado")

    def test_evidencia_objetiva_baja_quorum(self):
        m, l, ids = _memoria()
        sis = cripto.Identidad("sistema")
        m.registro.alta(sis)
        b = l.agregar(sis, "incumplimiento", {"culpable": "sombra"}, 1)
        p = m.firmar_propuesta(ids["ana"], "fraude", "sombra", "no entregó", [b["i"]], None, 2)
        ok, h = m.proponer(p, 2)
        self.assertEqual(m.entradas[h]["estado"], "validado")  # quórum 1.0 con evidencia objetiva
        self.assertTrue(m.entradas[h]["objetivo"])

    def test_refutacion_rechaza_y_castiga_rep(self):
        m, l, ids = _memoria()
        m.fijar_rep("carla", 1.0)
        p = m.firmar_propuesta(ids["ana"], "phishing", "carla", "falso", [], None, 1)
        ok, h = m.proponer(p, 1)
        m.votar(ids["beto"], h, False, 2)
        m.votar(ids["carla"], h, False, 2)
        self.assertEqual(m.entradas[h]["estado"], "rechazado")
        self.assertLess(m.reputacion("ana"), 1.0)

    def test_cuarentena_caduca(self):
        m, l, ids = _memoria()
        p = m.firmar_propuesta(ids["ana"], "phishing", "sombra", "x", [], None, 1)
        ok, h = m.proponer(p, 1)
        m.mantenimiento(1 + CAD_CUARENTENA + 1)
        self.assertEqual(m.entradas[h]["estado"], "caducado")

    def test_auditar_detecta_corrupcion(self):
        m, l, ids = _memoria()
        p = m.firmar_propuesta(ids["ana"], "phishing", "sombra", "x", [], None, 1)
        ok, h = m.proponer(p, 1)
        self.assertEqual(m.auditar(), [])
        m.entradas[h]["afirmacion"] = "alterada"
        self.assertEqual(m.auditar(), [h])

    def test_patrones_solo_de_validadas(self):
        m, l, ids = _memoria()
        p = m.firmar_propuesta(ids["ana"], "phishing", "sombra", "x", [], "falso.mundo", 1)
        m.proponer(p, 1)
        self.assertEqual(m.patrones(), [])
        m2, l2, ids2 = _memoria()
        p = m2.firmar_propuesta(ids2["ana"], "phishing", "sombra", "x", [], "falso.mundo", 1)
        ok, h = m2.proponer(p, 1)
        m2.votar(ids2["beto"], h, True, 2)
        self.assertEqual(m2.patrones(), ["falso.mundo"])


class TestContencion(unittest.TestCase):
    def setUp(self):
        self.logs = []
        self.c = Contencion(Registro(), lambda t, d: self.logs.append((t, d)))

    def test_url_real_neutralizada(self):
        t = self.c.sanear_texto("entra a https://evil.com/ahora")
        self.assertNotIn("evil.com", t)
        self.assertIn("bloqueado", t)

    def test_dominio_mundo_permitido(self):
        t = self.c.sanear_texto("https://banco.mundo/entrar")
        self.assertIn("banco.mundo", t)

    def test_egreso_queda_en_el_libro(self):
        self.c.sanear_texto("https://evil.com")
        self.assertEqual(self.logs[0][0], "egreso_bloqueado")
        self.assertEqual(self.c.egreso_bloqueado, 1)

    def test_guardia_de_red_bloquea_sockets(self):
        import socket
        with guardia_de_red():
            with self.assertRaises(RuntimeError):
                socket.socket().connect(("8.8.8.8", 53))

    def test_visitante_mismas_acciones_que_residente(self):
        self.assertEqual(ACCIONES["visitante"], ACCIONES["residente"])


if __name__ == "__main__":
    unittest.main()
