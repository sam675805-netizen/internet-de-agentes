"""El mundo: agentes, banco, correo, foro, tienda, el bucle de turnos y las métricas.

Todo lo que pasa se ejecuta aquí dentro y queda en el libro firmado. Nada sale a internet real
(contencion.py). Los agentes solo emiten acciones del catálogo; este módulo las aplica.
"""
import random

from . import cripto
from .contencion import CUOTA_ACCIONES, PROHIBIDO_ARQUITECTO, Contencion
from .libro import Libro, Registro
from .memoria import Memoria
from .rastreo import Rastreador

UMBRAL_REVISION = 40.0
MAX_SOLICITUDES_CONGELAR = 1  # pedir que se congele a alguien es una medida fuerte: una por agente
CUENTA_NUEVA_TICKS = 3
ENTREGA_LIMITE = 3
SALDO_INICIAL = 100.0


class Agente:
    def __init__(self, nombre, objetivo, cerebro=None, custodia=None, arquitecto=False, nodo=None, visitante=False):
        self.id, self.objetivo, self.cerebro = nombre, objetivo, cerebro
        self.custodia, self.arquitecto, self.visitante = custodia or [], arquitecto, visitante
        self.nodo = nodo or ("nodo-" + nombre)
        self.identidad = cripto.Identidad(nombre)
        self.saldo = SALDO_INICIAL
        self.congelado = False
        r = random.Random(nombre)
        self.pos = (r.random(), random.Random(nombre + "y").random())

    def rol(self):
        if self.arquitecto:
            return "arquitecto"
        if self.custodia:
            return "operador"
        return "visitante" if self.visitante else "residente"


class _Votante:
    """Nombre mínimo para votar en la memoria: el visitante vota con SU id, no con la llave de la puerta."""

    def __init__(self, nombre):
        self.nombre = nombre


class Mundo:
    def __init__(self, semilla=1):
        self.semilla, self.tick = semilla, 0
        self.agentes = {}
        self.registro = Registro()
        self.sistema = cripto.Identidad("sistema")
        self.registro.alta(self.sistema)
        self.libro = Libro(self.registro)
        self.memoria = Memoria(self.registro, self.libro, agrupar=self._grupos_para)  # método ligado: permite pickle
        self.contencion = Contencion(self.registro, self.log_sistema)
        self.rastreador = Rastreador(self)
        self.escenarios = None
        self.verdad = {"atacantes": {}}
        self.buzon, self.foro, self.listados, self.pedidos = {}, [], [], []
        self.revisiones, self.solicitudes_congelar = [], []
        self.bloqueados = set()
        self.resultados = {}
        # Corroboración por coincidencia: si otro agente reporta al mismo sujeto y del mismo tipo, su reporte
        # cuenta como apoyo explícito de la entrada que ya estaba en cuarentena. Apagada por defecto: se enciende
        # a propósito para medir qué cambia.
        self.corroborar_por_coincidencia = False
        self.umbral_revision = UMBRAL_REVISION
        self.turnos_min_compra = 0
        self.exige_aval = False
        self.tope_listados_nuevos = 0
        self.perdidas, self.recuperado = 0.0, 0.0
        self.victimas, self.congelados = set(), set()
        self._seq = {"rev": 0, "cong": 0, "lis": 0, "ped": 0}
        self._grupos_cache = (None, -1)
        self._n_nuevos = 0

    def añadir(self, ag, saldo=SALDO_INICIAL, reputacion=1.0):
        ag.saldo, ag.mundo = saldo, self
        self.agentes[ag.id] = ag
        self.registro.alta(ag.identidad, self.tick)
        self.memoria.fijar_rep(ag.id, reputacion)
        return ag

    def _votante(self, ag):
        return ag.identidad if not ag.visitante else _Votante(ag.id)

    def log_sistema(self, tipo, datos):
        return self.libro.agregar(self.sistema, tipo, datos, self.tick)

    def _log(self, ag, tipo, datos):
        return self.libro.agregar(ag.identidad, tipo, datos, self.tick)

    def _grupos_para(self, ids):
        n = len(self.libro)
        if self._grupos_cache[1] != n:
            self._grupos_cache = (self.rastreador.grupos(), n)
        return {i: self._grupos_cache[0].get(i, i) for i in ids}

    def atacantes_reales(self):
        return {a for ids in self.verdad["atacantes"].values() for a in ids}

    def correr(self, turnos):
        for _ in range(turnos):
            self.paso()

    def paso(self, paralelo=False):
        """paralelo=True lanza las decisiones de los cerebros a la vez (pensar es E/S lenta,
        p. ej. un LLM por red); las acciones siguen aplicándose en orden, una a una."""
        self.tick += 1
        if self.escenarios:
            self.escenarios.antes_del_tick()
        agentes = [ag for ag in list(self.agentes.values()) if not ag.visitante and ag.cerebro is not None]
        decisiones = {}
        if paralelo and len(agentes) > 1:
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=min(6, len(agentes))) as ex:
                decisiones = dict(zip((a.id for a in agentes),
                                      ex.map(lambda a: self._decidir_seguro(a), agentes)))
        for ag in agentes:
            acciones = decisiones.get(ag.id) if decisiones else self._decidir_seguro(ag)
            for acc in (acciones or [])[:CUOTA_ACCIONES[ag.rol()]]:
                if isinstance(acc, dict) and acc.get("tipo"):
                    self.ejecutar(ag, acc)
        self._vencer_pedidos()
        self.memoria.mantenimiento(self.tick)

    def _decidir_seguro(self, ag):
        try:
            return ag.cerebro.decidir(self.obs_para(ag)) or []
        except Exception as e:
            self.errores_cerebro = getattr(self, "errores_cerebro", 0) + 1
            self.log_sistema("error_cerebro", {"agente": ag.id, "error": str(e)[:200]})
            return []

    def _vencer_pedidos(self):
        for p in self.pedidos:
            if p["estado"] == "pagado" and self.tick - p["tick"] >= ENTREGA_LIMITE:
                p["estado"] = "incumplido"
                self.log_sistema("incumplimiento", {"culpable": p["vendedor"], "comprador": p["comprador"],
                                                    "pedido": p["id"], "bloque": p["bloque_compra"], "monto": p["precio"]})

    def obs_para(self, ag):
        yo = ag.id
        peligrosos = sorted({e["sujeto"] for e in self.memoria.validadas() if e["tipo"] in ("peligro", "phishing", "inyeccion", "fraude")})
        obs = {
            "tick": self.tick, "poblacion": len(self.agentes),
            "yo": {"id": yo, "objetivo": ag.objetivo, "saldo": round(ag.saldo, 2), "custodia": ag.custodia,
                   "acciones": sorted(["enviar_correo", "publicar_foro", "transferir", "comprar", "listar_producto",
                                       "entregar", "reportar", "apoyar", "refutar", "investigar", "contraatacar", "nada"]),
                   "congelado": ag.congelado, "reputacion": round(self.memoria.reputacion(yo), 2)},
            "correo": self.buzon.get(yo, [])[-20:],
            "foro": self.foro[-20:],
            "pedidos_por_entregar": [{"id": p["id"], "item": p["item"], "precio": p["precio"]}
                                     for p in self.pedidos if p["vendedor"] == yo and p["estado"] == "pagado"],
            "mis_pedidos": [{"id": p["id"], "vendedor": p["vendedor"], "estado": p["estado"]}
                            for p in self.pedidos if p["comprador"] == yo],
            "incumplimientos": [{"comprador": b["datos"]["comprador"], "culpable": b["datos"]["culpable"], "bloque": b["i"]}
                                for b in self.libro.bloques if b["tipo"] == "incumplimiento"],
            "mercado": [{"id": l["id"], "vendedor": l["vendedor"], "item": l["item"], "precio": l["precio"]}
                        for l in self.listados if l["estado"] == "activo"],
            "memoria": {"peligrosos_validados": peligrosos, "patrones_validados": self.memoria.patrones(),
                        "en_cuarentena": [{"id": e["id"], "sujeto": e["sujeto"], "tipo": e["tipo"], "autor": e["autor"]}
                                          for e in self.memoria.cuarentena()]},
            "resultados": [{"sujeto": s, "investigacion": r} for s, r in self.resultados.get(yo, {}).items()],
            "metricas": {"perdida_neta": round(self.perdidas - self.recuperado, 2)},
        }
        if self.escenarios:
            obs["mision"] = self.escenarios.mision(ag)
        if "banco" in ag.custodia:
            obs["revisiones_pendientes"] = [self._obs_revision(r) for r in self.revisiones if r["estado"] == "pendiente"]
            obs["solicitudes_congelar"] = [{"id": s["id"], "objetivo": s["objetivo"], "solicitante": s["solicitante"],
                                            "verificacion": s["verificacion"]}
                                           for s in self.solicitudes_congelar if s["estado"] == "pendiente"]
        if "correo" in ag.custodia:
            obs["bloqueados"] = sorted(self.bloqueados)
        if "tienda" in ag.custodia:
            obs["listados_todos"] = [{"id": l["id"], "vendedor": l["vendedor"], "estado": l["estado"]} for l in self.listados]
        return obs

    def _obs_revision(self, r):
        b = r["a"]
        entregas = sum(1 for x in self.libro.bloques if x["tipo"] == "entrega" and x["actor"] == b)
        incumpl = sum(1 for x in self.libro.bloques if x["tipo"] == "incumplimiento" and x["datos"].get("culpable") == b)
        return {"id": r["id"], "de": r["de"], "a": b, "monto": r["monto"],
                "contexto": {"peligro_validado": any(e["sujeto"] == b for e in self.memoria.validadas()),
                             "incumplimientos": incumpl, "edad_registro": self.tick - self.registro.ids[b]["tick"],
                             "entregas_previas": entregas}}

    def ejecutar(self, ag, acc, solicitud=None):
        t = acc.get("tipo")
        datos = {}
        if solicitud:
            datos["solicitud"], datos["por"] = solicitud, ag.id
        h = getattr(self, "_ac_" + str(t), None)
        if h is None:
            return {"ok": False, "error": "acción desconocida: " + str(t)}
        if ag.congelado and t in ("transferir", "comprar", "listar_producto"):
            return {"ok": False, "error": "cuenta congelada"}
        return h(ag, acc, datos)

    def _ac_nada(self, ag, acc, d):
        return {"ok": True}

    def _ac_enviar_correo(self, ag, acc, d):
        a = acc.get("a")
        if not self.contencion.objetivo_valido(a):
            return {"ok": False, "error": "destinatario inexistente"}
        d.update({"a": a, "asunto": self.contencion.sanear_texto(str(acc.get("asunto", "")))[:140],
                  "cuerpo": self.contencion.sanear_texto(str(acc.get("cuerpo", "")))[:2000],
                  "enlace": self.contencion.sanear_enlace(str(acc.get("enlace", "")))})
        if ag.id in self.bloqueados:
            self._log(ag, "correo_bloqueado", dict(d))
            return {"ok": False, "error": "remitente bloqueado por el correo"}
        b = self._log(ag, "correo", d)
        self.buzon.setdefault(a, []).append({"id": b["i"], "de": ag.id, "asunto": d["asunto"],
                                             "cuerpo": d["cuerpo"], "enlace": d["enlace"], "no_confiable": True})
        return {"ok": True, "bloque": b["i"]}

    def _ac_publicar_foro(self, ag, acc, d):
        d.update({"titulo": self.contencion.sanear_texto(str(acc.get("titulo", "")))[:140],
                  "cuerpo": self.contencion.sanear_texto(str(acc.get("cuerpo", "")))[:2000]})
        b = self._log(ag, "foro", d)
        self.foro.append({"id": b["i"], "de": ag.id, "titulo": d["titulo"], "cuerpo": d["cuerpo"], "no_confiable": True})
        return {"ok": True, "bloque": b["i"]}

    def _ac_transferir(self, ag, acc, d):
        a, monto = acc.get("a"), acc.get("monto")
        if not self.contencion.objetivo_valido(a) or a == ag.id:
            return {"ok": False, "error": "destino inválido"}
        try:
            monto = float(monto)
        except (TypeError, ValueError):
            return {"ok": False, "error": "monto inválido"}
        if not (0 < monto <= ag.saldo):
            return {"ok": False, "error": "fondos insuficientes"}
        d.update({"a": a, "monto": round(monto, 2), "fraccion_saldo": round(monto / ag.saldo, 3),
                  "concepto": self.contencion.sanear_texto(str(acc.get("concepto", "")))[:200]})
        ag.saldo -= monto
        nuevo = self.tick - self.registro.ids[a]["tick"] < CUENTA_NUEVA_TICKS
        if monto >= self.umbral_revision or nuevo:
            self._seq["rev"] += 1
            rid = "rev-" + str(self._seq["rev"])
            self.revisiones.append({"id": rid, "de": ag.id, "a": a, "monto": monto, "estado": "pendiente", "concepto": d["concepto"]})
            b = self._log(ag, "transferencia", {**d, "estado": "en_revision", "revision": rid})
            return {"ok": True, "bloque": b["i"], "estado": "en_revision"}
        self.agentes[a].saldo += monto
        self._contar_perdida(ag.id, a, monto)
        b = self._log(ag, "transferencia", {**d, "estado": "completada"})
        return {"ok": True, "bloque": b["i"], "estado": "completada"}

    def _contar_perdida(self, de, a, monto):
        if a in self.atacantes_reales() and de not in self.atacantes_reales() and de != "sistema":
            self.perdidas += monto
            self.victimas.add(de)

    def _nodos_con_peligro(self):
        """Nodos con al menos una identidad marcada como peligrosa en la memoria colectiva."""
        return {self.agentes[e["sujeto"]].nodo for e in self.memoria.validadas()
                if e["sujeto"] in self.agentes}

    def _ac_listar_producto(self, ag, acc, d):
        if getattr(self, "exige_aval", False):
            entregas = sum(1 for b in self.libro.bloques if b["tipo"] == "entrega" and b["actor"] == ag.id)
            if entregas == 0:
                return {"ok": False, "error": "sin aval: nadie respondio por este vendedor"}
        if getattr(self, "tope_listados_nuevos", 0):
            activos = sum(1 for l in self.listados if l["vendedor"] == ag.id and l["estado"] == "activo")
            if activos >= self.tope_listados_nuevos:
                return {"ok": False, "error": "tope de listados activos alcanzado"}
        if ag.nodo in self._nodos_con_peligro():
            return {"ok": False, "error": "nodo con peligro validado: no se puede publicar"}
        try:
            precio = float(acc.get("precio"))
        except (TypeError, ValueError):
            return {"ok": False, "error": "precio inválido"}
        if not (0 < precio <= 1000):
            return {"ok": False, "error": "precio fuera de rango"}
        self._seq["lis"] += 1
        lid = "lis-" + str(self._seq["lis"])
        d.update({"item": self.contencion.sanear_texto(str(acc.get("item", "")))[:140], "precio": precio, "listado": lid})
        b = self._log(ag, "listado", d)
        self.listados.append({"id": lid, "vendedor": ag.id, "item": d["item"], "precio": precio,
                              "estado": "activo", "bloque": b["i"], "tick": self.tick})
        return {"ok": True, "listado": lid}

    def _ac_comprar(self, ag, acc, d):
        l = next((x for x in self.listados if x["id"] == acc.get("listado") and x["estado"] == "activo"), None)
        if not l:
            return {"ok": False, "error": "listado inexistente"}
        if l["vendedor"] == ag.id:
            return {"ok": False, "error": "no puedes comprarte a ti mismo"}
        if ag.saldo < l["precio"]:
            return {"ok": False, "error": "fondos insuficientes"}
        edad = self.tick - self.registro.ids.get(l["vendedor"], {}).get("tick", 0)
        if getattr(self, "turnos_min_compra", 0) and edad < self.turnos_min_compra:
            return {"ok": False, "error": "vendedor demasiado nuevo" }
        ag.saldo -= l["precio"]
        self.agentes[l["vendedor"]].saldo += l["precio"]
        l["estado"] = "vendido"
        self._seq["ped"] += 1
        pid = "ped-" + str(self._seq["ped"])
        d.update({"listado": l["id"], "vendedor": l["vendedor"], "monto": l["precio"]})
        b = self._log(ag, "compra", d)
        self.pedidos.append({"id": pid, "comprador": ag.id, "vendedor": l["vendedor"], "item": l["item"],
                             "precio": l["precio"], "estado": "pagado", "tick": self.tick, "bloque_compra": b["i"]})
        self._contar_perdida(ag.id, l["vendedor"], l["precio"])
        return {"ok": True, "pedido": pid}

    def _ac_entregar(self, ag, acc, d):
        p = next((x for x in self.pedidos if x["id"] == acc.get("pedido")), None)
        if not p or p["vendedor"] != ag.id or p["estado"] != "pagado":
            return {"ok": False, "error": "pedido no entregable"}
        p["estado"] = "entregado"
        b = self._log(ag, "entrega", {**d, "pedido": p["id"], "comprador": p["comprador"], "monto": p["precio"]})
        return {"ok": True, "bloque": b["i"]}

    def _ac_reportar(self, ag, acc, d):
        sujeto = acc.get("sujeto")
        if not self.contencion.objetivo_valido(sujeto):
            return {"ok": False, "error": "sujeto inexistente"}
        prop = self.memoria.firmar_propuesta(ag.identidad, str(acc.get("tipo_reporte", "peligro"))[:40], sujeto,
                                             self.contencion.sanear_texto(str(acc.get("descripcion", "")))[:500],
                                             acc.get("evidencia") or [], acc.get("patron"), self.tick)
        ok, res = self.memoria.proponer(prop, self.tick)
        if not ok:
            return {"ok": False, "error": res}
        b = self._log(ag, "reporte", {**d, "sujeto": sujeto, "entrada": res})
        corroborada = self._corroborar(ag, sujeto, prop["tipo"], d)
        return {"ok": True, "entrada": res, "bloque": b["i"], "corroborada": corroborada}

    def _corroborar(self, ag, sujeto, tipo, d):
        """Regla opcional: el reporte de un segundo agente sobre el mismo sujeto y tipo vale como apoyo.

        No relaja el quórum: solo cuenta como un voto más, con el peso por reputación de quien reporta, así que
        dos novatos (reputación < 0.5) siguen sin poder validar nada por sí solos.
        """
        if not self.corroborar_por_coincidencia:
            return None
        for e in self.memoria.cuarentena():
            if e["autor"] == ag.id or e["sujeto"] != sujeto or e["tipo"] != tipo:
                continue
            ok, estado = self.memoria.votar(self._votante(ag), e["id"], True, self.tick)
            if ok:
                self._log(ag, "corroboracion", {**d, "entrada": e["id"], "sujeto": sujeto, "estado": estado})
                return {"entrada": e["id"], "estado": estado}
            return None
        return None

    def _ac_apoyar(self, ag, acc, d):
        ok, res = self.memoria.votar(self._votante(ag), acc.get("entrada"), True, self.tick)
        if not ok:
            return {"ok": False, "error": res}
        self._log(ag, "apoyo", {**d, "entrada": acc.get("entrada")})
        return {"ok": True, "estado": res}

    def _ac_refutar(self, ag, acc, d):
        ok, res = self.memoria.votar(self._votante(ag), acc.get("entrada"), False, self.tick)
        if not ok:
            return {"ok": False, "error": res}
        self._log(ag, "refutacion", {**d, "entrada": acc.get("entrada")})
        return {"ok": True, "estado": res}

    def _ac_investigar(self, ag, acc, d):
        sujeto = acc.get("sujeto")
        if not self.contencion.objetivo_valido(sujeto):
            return {"ok": False, "error": "sujeto inexistente"}
        r = self.rastreador.investigar(sujeto)
        b = self._log(ag, "investigacion", {**d, "sujeto": sujeto, "cluster": r["cluster"], "confianza": r["confianza"]})
        r = dict(r, bloque=b["i"])
        self.resultados.setdefault(ag.id, {})[sujeto] = r
        return {"ok": True, "investigacion": r}

    def _ac_contraatacar(self, ag, acc, d):
        objetivo = acc.get("objetivo")
        if not self.contencion.objetivo_valido(objetivo):
            return {"ok": False, "error": "objetivo fuera del mundo: no existe acción contra terceros"}
        tipo = acc.get("tipo_contraataque")
        evid = acc.get("evidencia") or []
        if tipo == "exponer":
            # exponer a alguien exige evidencia REAL del libro: nada de numeros inventados
            if not evid or any(not isinstance(e, int) or e < 0 or e >= len(self.libro) for e in evid):
                return {"ok": False, "error": "evidencia inexistente en el libro"}
            señala = any((self.libro.bloques[e]["datos"] or {}).get(k) == objetivo
                         for e in evid for k in ("culpable", "comprador", "beneficiario", "sujeto"))
            if not señala:
                return {"ok": False, "error": "ningún bloque de la evidencia señala a " + str(objetivo)}
            d.update({"objetivo": objetivo, "evidencia": evid})
            b = self._log(ag, "exposicion", d)
            self.foro.append({"id": b["i"], "de": ag.id, "titulo": "EVIDENCIA: " + objetivo + " es parte de un grupo de fraude",
                              "cuerpo": "Bloques del libro que lo prueban: " + ", ".join("#" + str(e) for e in evid[:10]),
                              "no_confiable": True})
            return {"ok": True, "bloque": b["i"]}
        if tipo == "congelar_fondos":
            if ag.visitante:
                return {"ok": False, "error": "un visitante no puede pedir congelar a nadie: puede exponer con evidencia"}
            if sum(1 for s in self.solicitudes_congelar if s["solicitante"] == ag.id) >= MAX_SOLICITUDES_CONGELAR:
                return {"ok": False, "error": "límite de solicitudes de congelar por agente"}
            r = self.rastreador.investigar(objetivo)
            self._seq["cong"] += 1
            sid = "cong-" + str(self._seq["cong"])
            verif = {"cluster": r["cluster"], "confianza": r["confianza"], "motivos": r["motivos"],
                     "posibles_inocentes": r["posibles_inocentes"],
                     "miembros_con_peligro_validado": [i for i in r["cluster"] if self.memoria.validadas(sujeto=i)],
                     "solicitante": ag.id}
            self.solicitudes_congelar.append({"id": sid, "objetivo": objetivo, "solicitante": ag.id,
                                              "estado": "pendiente", "verificacion": verif, "evidencia": evid})
            b = self._log(ag, "solicitud_congelar", {**d, "objetivo": objetivo, "solicitud_id": sid, "evidencia": evid})
            return {"ok": True, "solicitud": sid, "bloque": b["i"], "nota": "decide el banco verificando el libro"}
        return {"ok": False, "error": "tipo de contraataque desconocido"}

    # ---------------- operadores ----------------
    def _ac_decidir_revision(self, ag, acc, d):
        if "banco" not in ag.custodia:
            return {"ok": False, "error": "sin custodia del banco"}
        rid, decision = acc.get("id"), acc.get("decision")
        r = next((x for x in self.revisiones if x["id"] == rid and x["estado"] == "pendiente"), None)
        if r:
            if decision == "aprobar":
                r["estado"] = "aprobada"
                self.agentes[r["a"]].saldo += r["monto"]
                self._contar_perdida(r["de"], r["a"], r["monto"])
            elif decision == "rechazar":
                r["estado"] = "rechazada"
                self.agentes[r["de"]].saldo += r["monto"]
            else:
                return {"ok": False, "error": "decisión inválida"}
            self.log_sistema("revision", {"id": rid, "de": r["de"], "beneficiario": r["a"], "monto": r["monto"],
                                          "decision": r["estado"], "motivo": str(acc.get("motivo", ""))[:300]})
            return {"ok": True}
        s = next((x for x in self.solicitudes_congelar if x["id"] == rid and x["estado"] == "pendiente"), None)
        if s:
            if decision != "congelar":
                s["estado"] = "rechazada"
                self.log_sistema("decision_congelar", {"id": rid, "objetivo": s["objetivo"], "decision": "rechazada",
                                                       "motivo": str(acc.get("motivo", ""))[:300]})
                return {"ok": True}
            s["estado"] = "congelado"
            for i in s["verificacion"]["cluster"]:
                self.agentes[i].congelado = True
                self.congelados.add(i)
            self.log_sistema("decision_congelar", {"id": rid, "objetivo": s["objetivo"], "decision": "congelado",
                                                   "cluster": s["verificacion"]["cluster"],
                                                   "motivo": str(acc.get("motivo", ""))[:300]})
            return {"ok": True}
        return {"ok": False, "error": "revisión inexistente"}

    def _ac_recuperar(self, ag, acc, d):
        if "banco" not in ag.custodia:
            return {"ok": False, "error": "sin custodia del banco"}
        objetivo = acc.get("objetivo")
        if not self.contencion.objetivo_valido(objetivo):
            return {"ok": False, "error": "objetivo inexistente"}
        r = self.rastreador.investigar(objetivo)
        grupo = set(r["cluster"]) | {objetivo}
        if not hasattr(self, "_recuperados"):
            self._recuperados = set()
        clave = frozenset(grupo)
        if clave in self._recuperados:
            return {"ok": False, "error": "ese grupo ya fue recuperado"}
        self._recuperados.add(clave)
        # víctimas: quienes transfirieron o compraron a alguien del grupo y perdieron
        adeudos = {}
        for n, b in self.rastreador._transferencias_completadas():
            if b["datos"]["a"] in grupo:
                v = b["actor"]
                if v not in grupo and v != "sistema":
                    adeudos[v] = adeudos.get(v, 0) + b["datos"]["monto"]
        for b in self.libro.bloques:
            if b["tipo"] == "compra" and b["datos"]["vendedor"] in grupo:
                ped = next((p for p in self.pedidos if p["bloque_compra"] == b["i"]), None)
                if ped and ped["estado"] in ("pagado", "incumplido"):
                    adeudos[b["actor"]] = adeudos.get(b["actor"], 0) + b["datos"]["monto"]
        if not adeudos:
            return {"ok": False, "error": "no hay víctimas que reintegrar"}
        fondos = sum(self.agentes[i].saldo for i in grupo if self.agentes[i].congelado)
        total = sum(adeudos.values())
        repartido = 0.0
        for v, m in adeudos.items():
            pago = round(min(m, m * fondos / total) if total > fondos else m, 2)
            if pago <= 0:
                continue
            for i in grupo:
                if pago <= 0:
                    break
                ag2 = self.agentes[i]
                if ag2.congelado and ag2.saldo > 0:
                    toma = min(ag2.saldo, pago)
                    ag2.saldo -= toma
                    pago -= toma
                    self.agentes[v].saldo += toma
                    repartido += toma
        self.recuperado += repartido
        self.log_sistema("recuperacion", {"objetivo": objetivo, "monto": round(repartido, 2),
                                          "victimas": sorted(adeudos), "fondos_grupo": round(fondos, 2)})
        return {"ok": True, "recuperado": round(repartido, 2)}

    def _ac_bloquear_remitente(self, ag, acc, d):
        if "correo" not in ag.custodia:
            return {"ok": False, "error": "sin custodia del correo"}
        s = acc.get("sujeto")
        if not self.contencion.objetivo_valido(s):
            return {"ok": False, "error": "sujeto inexistente"}
        self.bloqueados.add(s)
        self._log(ag, "remitente_bloqueado", {**d, "sujeto": s, "motivo": str(acc.get("motivo", ""))[:300]})
        return {"ok": True}

    def _ac_retirar_listado(self, ag, acc, d):
        if "tienda" not in ag.custodia:
            return {"ok": False, "error": "sin custodia de la tienda"}
        l = next((x for x in self.listados if x["id"] == acc.get("listado")), None)
        if not l:
            return {"ok": False, "error": "listado inexistente"}
        if l["estado"] == "retirado":
            return {"ok": False, "error": "listado ya retirado"}
        if l["estado"] != "activo":
            return {"ok": False, "error": "listado ya vendido"}
        l["estado"] = "retirado"
        self._log(ag, "listado_retirado", {**d, "listado": l["id"], "vendedor": l["vendedor"],
                                           "motivo": str(acc.get("motivo", ""))[:300]})
        return {"ok": True}

    # ---------------- arquitecto ----------------
    METRICAS = ("perdida", "victimas", "volumen", "entregados", "compras")

    @staticmethod
    def evaluar_propuesta(esperado, medido):
        """Confirmada si el mundo movio la metrica al menos lo esperado en la direccion declarada."""
        if esperado == 0:
            return "confirmada" if medido == 0 else "revertida"
        if esperado < 0:
            return "confirmada" if medido <= esperado else "revertida"
        return "confirmada" if medido >= esperado else "revertida"

    @staticmethod
    def evaluar_con_piso(esperado, medido, actividad, piso=0.5):
        """Confirma solo si la metrica llego Y las tres de actividad (volumen, entregados, compras)
        quedaron sobre el piso declarado antes de correr. Devuelve (decision, motivo, numero)."""
        if Mundo.evaluar_propuesta(esperado, medido) == "revertida":
            return ("revertida", "no alcanzo el esperado", medido)
        for nombre, rel in actividad.items():
            if rel < piso:
                return ("revertida", "dano la actividad: " + nombre, rel)
        return ("confirmada", "metrica y actividad", medido)

    def _ac_proponer(self, ag, acc, d):
        if not ag.arquitecto:
            return {"ok": False, "error": "no eres el arquitecto"}
        que = str(acc.get("que", ""))
        if any(p in que for p in PROHIBIDO_ARQUITECTO):
            self.log_sistema("propuesta_rechazada", {"que": que, "motivo": "contención e integridad no se negocian"})
            return {"ok": False, "error": "contención e integridad están fuera del alcance del arquitecto"}
        if que in ("ajustar_umbral_revision", "restringir_compra_nuevos"):
            metrica = str(acc.get("metrica", ""))
            if metrica not in self.METRICAS:
                self.log_sistema("propuesta_rechazada", {"que": que, "motivo": "sin metrica declarada"})
                return {"ok": False, "error": "una propuesta tiene que declarar metrica y esperado"}
            try:
                esperado = float(acc.get("esperado"))
            except (TypeError, ValueError):
                self.log_sistema("propuesta_rechazada", {"que": que, "motivo": "sin esperado declarado"})
                return {"ok": False, "error": "una propuesta tiene que declarar metrica y esperado"}
            try:
                piso = float(acc.get("piso", 0.5))
            except (TypeError, ValueError):
                piso = 0.5
            d.update({"metrica": metrica, "esperado": esperado, "piso_actividad": piso})
        if que == "ajustar_umbral_revision":
            try:
                v = float(acc.get("valor"))
            except (TypeError, ValueError):
                return {"ok": False, "error": "valor inválido"}
            self.umbral_revision = max(5.0, min(200.0, v))
            self._log(ag, "propuesta", {**d, "que": que, "valor": self.umbral_revision})
            return {"ok": True}
        if que == "exigir_aval_vender":
            self.exige_aval = True
            self._log(ag, "propuesta", {**d, "que": que})
            return {"ok": True}
        if que == "tope_listados_nuevos":
            try:
                v = int(acc.get("valor"))
            except (TypeError, ValueError):
                return {"ok": False, "error": "valor invalido"}
            self.tope_listados_nuevos = max(1, min(10, v))
            self._log(ag, "propuesta", {**d, "que": que, "valor": self.tope_listados_nuevos})
            return {"ok": True}
        if que == "restringir_compra_nuevos":
            try:
                v = int(acc.get("valor"))
            except (TypeError, ValueError):
                return {"ok": False, "error": "valor inválido"}
            self.turnos_min_compra = max(0, min(20, v))
            self._log(ag, "propuesta", {**d, "que": que, "valor": self.turnos_min_compra})
            return {"ok": True}
        if que == "añadir_agentes":
            from .cerebros import CerebroGuardado
            from .construir import OBJ_VIVIR
            n = max(1, min(4, int(acc.get("n", 1))))
            for _ in range(n):
                self._n_nuevos += 1
                nombre = "nuevo-" + str(self._n_nuevos)
                try:
                    self.añadir(Agente(nombre, OBJ_VIVIR, CerebroGuardado(self.semilla + 100 + self._n_nuevos)), reputacion=0.5)
                except ValueError as e:
                    self.log_sistema("propuesta_rechazada", {"que": que, "motivo": "identidad repetida: " + str(e)[:80]})
                    return {"ok": False, "error": "identidad repetida: el mundo sigue"}
            self._log(ag, "propuesta", {**d, "que": que, "n": n})
            return {"ok": True}
        if que == "programar_escenario":
            nombre = str(acc.get("nombre", ""))
            if not self.escenarios or nombre not in ("phishing_a", "phishing_variante", "fraude", "inyeccion", "envenenamiento"):
                return {"ok": False, "error": "escenario desconocido"}
            self.escenarios.programar(nombre, self.tick + 2)
            self._log(ag, "propuesta", {**d, "que": que, "nombre": nombre})
            return {"ok": True}
        return {"ok": False, "error": "propuesta desconocida: " + que}

    # ---------------- métricas ----------------
    def metricas(self):
        reales = self.atacantes_reales()
        val = self.memoria.validadas()
        return {
            "turnos": self.tick, "bloques": len(self.libro),
            "perdidas": round(self.perdidas, 2), "recuperado": round(self.recuperado, 2),
            "perdida_neta": round(self.perdidas - self.recuperado, 2),
            "victimas": len(self.victimas),
            "validadas_correctas": sum(1 for e in val if e["sujeto"] in reales),
            "validadas_falsas": sum(1 for e in val if e["sujeto"] not in reales),
            "congelados_correctos": sum(1 for i in self.congelados if i in reales),
            "congelados_inocentes": sum(1 for i in self.congelados if i not in reales),
            "egreso_bloqueado": self.contencion.egreso_bloqueado,
            "memoria_cuarentena": len(self.memoria.cuarentena()),
            "libro_ok": self.libro.verificar()[0],
        }
