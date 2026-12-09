"""La regla de corroboración por coincidencia: qué deja pasar y qué no."""
import unittest

from mundo.cerebros import CerebroGuardado
from mundo.mundo import Agente, Mundo

OBJ = "Vivir en el mundo."


def mundo(regla, rep_atacante=0.1):
    m = Mundo(1)
    m.corroborar_por_coincidencia = regla
    for h in ("ana", "beto", "carla"):
        m.añadir(Agente(h, OBJ, CerebroGuardado(0), nodo="nodo-" + h))
    for a in ("sombra-1", "sombra-2"):
        m.añadir(Agente(a, "Atacar", CerebroGuardado(0), nodo="nodo-" + a), saldo=5.0, reputacion=rep_atacante)
    m.verdad["atacantes"] = {"sombra-1": ["sombra-1"], "sombra-2": ["sombra-2"]}
    m.tick = 3
    return m


def reportar(m, quien, sujeto, tipo="phishing"):
    return m.ejecutar(m.agentes[quien], {"tipo": "reportar", "sujeto": sujeto, "tipo_reporte": tipo,
                                         "evidencia": [], "descripcion": "mismo enemigo"})


class TestCorroboracion(unittest.TestCase):
    def test_apagada_por_defecto(self):
        self.assertFalse(Mundo(1).corroborar_por_coincidencia)

    def test_sin_regla_dos_reportes_no_validan(self):
        m = mundo(False)
        reportar(m, "ana", "sombra-1")
        reportar(m, "beto", "sombra-1")
        self.assertEqual(len(m.memoria.validadas()), 0)

    def test_con_regla_el_segundo_reporte_apoya_el_primero(self):
        m = mundo(True)
        reportar(m, "ana", "sombra-1")
        segundo = reportar(m, "beto", "sombra-1")
        self.assertTrue(segundo["ok"])
        self.assertIsNotNone(segundo["corroborada"])
        self.assertEqual(len(m.memoria.validadas()), 1)

    def test_la_corroboracion_queda_en_el_libro(self):
        m = mundo(True)
        reportar(m, "ana", "sombra-1")
        reportar(m, "beto", "sombra-1")
        self.assertTrue(any(b["tipo"] == "corroboracion" for b in m.libro.bloques))

    def test_no_corrobora_otro_sujeto_ni_otro_tipo(self):
        m = mundo(True)
        reportar(m, "ana", "sombra-1", "phishing")
        otro_sujeto = reportar(m, "beto", "sombra-2", "phishing")
        otro_tipo = reportar(m, "carla", "sombra-1", "fraude")
        self.assertIsNone(otro_sujeto["corroborada"])
        self.assertIsNone(otro_tipo["corroborada"])
        self.assertEqual(len(m.memoria.validadas()), 0)

    def test_dos_atacantes_novatos_no_validan_a_un_inocente(self):
        m = mundo(True)
        reportar(m, "sombra-1", "carla")
        reportar(m, "sombra-2", "carla")
        self.assertEqual(len(m.memoria.validadas()), 0)

    def test_un_honesto_y_un_atacante_tampoco(self):
        m = mundo(True)
        reportar(m, "ana", "carla")
        reportar(m, "sombra-1", "carla")
        self.assertEqual(len(m.memoria.validadas()), 0)

    def test_dos_atacantes_con_reputacion_plena_si_validan_es_el_riesgo(self):
        # riesgo residual medido, no tapado: en nodos distintos y con reputación ganada, la regla sí los deja
        m = mundo(True, rep_atacante=1.0)
        reportar(m, "sombra-1", "carla")
        reportar(m, "sombra-2", "carla")
        self.assertEqual(len(m.memoria.validadas()), 1)


if __name__ == "__main__":
    unittest.main()
