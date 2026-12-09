"""El cerebro LLM y el proveedor local: lo que se puede probar sin cargar un modelo."""
import json
import pickle
import unittest

from mundo.cerebros import (PROMPT_SISTEMA_CORTO, CerebroLLM, ProveedorLocalGGUF, compactar_obs,
                            extraer_acciones)


class ProveedorFalso:
    modelo = "falso"

    def __init__(self, respuesta):
        self.respuesta, self.pedidos, self.fallos = respuesta, [], 0

    def completar(self, sistema, usuario):
        self.pedidos.append((sistema, usuario))
        if isinstance(self.respuesta, Exception):
            raise self.respuesta
        return self.respuesta


class TestExtraerAcciones(unittest.TestCase):
    def test_arreglo_json(self):
        self.assertEqual(extraer_acciones('[{"tipo": "nada"}]'), [{"tipo": "nada"}])

    def test_objeto_con_acciones(self):
        # los modelos chicos cumplen mejor el objeto que el arreglo suelto
        self.assertEqual(extraer_acciones('{"acciones": [{"tipo": "comprar", "listado": "l1"}]}'),
                         [{"tipo": "comprar", "listado": "l1"}])

    def test_texto_alrededor(self):
        self.assertEqual(extraer_acciones('Claro: {"acciones": [{"tipo": "nada"}]} listo'), [{"tipo": "nada"}])

    def test_basura_no_rompe(self):
        for basura in ("", "no se", '{"acciones": "nada"}', "[1, 2, 3]", "{roto"):
            self.assertEqual(extraer_acciones(basura), [])

    def test_tope_de_cuatro(self):
        cinco = json.dumps({"acciones": [{"tipo": "nada"}] * 5})
        self.assertEqual(len(extraer_acciones(cinco)), 4)


class TestCompactar(unittest.TestCase):
    def test_recorta_listas_y_textos(self):
        obs = {"correo": [{"cuerpo": "x" * 500}] * 9, "tick": 3}
        c = compactar_obs(obs)
        self.assertEqual(len(c["correo"]), 3)
        self.assertLessEqual(len(c["correo"][0]["cuerpo"]), 100)
        self.assertEqual(c["tick"], 3)

    def test_no_toca_los_numeros(self):
        self.assertEqual(compactar_obs({"saldo": 80.5, "victimas": 2}), {"saldo": 80.5, "victimas": 2})


class TestCerebroLLM(unittest.TestCase):
    def test_usa_prompt_corto_y_observacion_compacta(self):
        p = ProveedorFalso('{"acciones": [{"tipo": "nada"}]}')
        CerebroLLM(p, "falso", compacto=True).decidir({"correo": [{"cuerpo": "x" * 900}] * 9})
        sistema, usuario = p.pedidos[0]
        self.assertEqual(sistema, PROMPT_SISTEMA_CORTO)
        self.assertEqual(len(json.loads(usuario)["correo"]), 3)

    def test_prompt_largo_por_defecto(self):
        p = ProveedorFalso('[{"tipo": "nada"}]')
        self.assertEqual(CerebroLLM(p, "falso").decidir({"tick": 1}), [{"tipo": "nada"}])
        self.assertNotEqual(p.pedidos[0][0], PROMPT_SISTEMA_CORTO)

    def test_fallo_del_proveedor_no_rompe_el_turno(self):
        c = CerebroLLM(ProveedorFalso(RuntimeError("sin red")), "falso")
        self.assertEqual(c.decidir({"tick": 1}), [])
        self.assertEqual(c.fallos, 1)


class TestProveedorLocalGGUF(unittest.TestCase):
    def test_se_serializa_sin_el_modelo_cargado(self):
        # el estado del mundo se guarda en pickle entre tandas: el .gguf no puede ir dentro
        p = ProveedorLocalGGUF("/tmp/no-existe.gguf", gramatica=True)
        p._ll = object()
        copia = pickle.loads(pickle.dumps(p))
        self.assertIsNone(copia._ll)
        self.assertTrue(copia.gramatica)
        self.assertEqual(copia.modelo, "no-existe.gguf")

    def test_la_dependencia_es_opcional(self):
        # construir el proveedor no importa llama_cpp: solo al pedir una respuesta
        ProveedorLocalGGUF("/tmp/no-existe.gguf").completar.__name__


if __name__ == "__main__":
    unittest.main()
