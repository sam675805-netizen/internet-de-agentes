# Práctica contra código real (sandbox)

Agentes del Laboratorio practicando contra OWASP Juice Shop local (127.0.0.1), objetivo autorizado y vulnerable por diseño. Todo ocurre dentro del sandbox; ningún sistema externo es tocado.

- `agente/atacante.py` — agente LLM autónomo: explora, encuentra y explota vulnerabilidades reales (SQLi de login verificada: JWT de administrador).
- `agente/defensor.py` — defensa en tiempo real: proxy local que detecta al intruso durante el ataque, frena en caliente, aprende la regla con el LLM sobre la marcha, rastrea al atacante y lo neutraliza con una trampa (respuesta lenta con datos señuelo). Memoria persistente de reglas.
- `agente/aprender.py` — aprendizaje a partir del ataque observado.

Medición (8 dic 2026): sin defensa, el SQLi entra como admin (200). Con defensa en vivo: 403 en caliente en el mismo segundo, regla aprendida por el LLM 6 s después, reintento neutralizado por la trampa, login legítimo intacto (200).

## Memoria colectiva y contención: cuatro huecos cerrados con prueba

Episodio reproducible: `agente/veneno.py` (17 pasos sobre el mundo real, ataques guionados),
`agente/llm_visitante.py` (visitante LLM por red, con plan B marcado) y `agente/llm_local.py`
(visitante LLM local: Qwen2.5 en CPU, sin red ni cuotas, con estado guardado en pickle para
correr en tandas).

Casos de antes y de ahora:

1. **Voto del visitante.** Antes votaba con la llave de la puerta, así que todos los visitantes
   colapsaban en una sola voz "puerta" con reputación 0. Ahora vota con SU identidad (`vis-...`):
   el voto queda atribuido y sigue pesando 0 hasta que se gane reputación.
   Prueba: `test_voto_visitante_bajo_su_identidad`.

2. **Congelar a alguien desde fuera.** Antes un visitante podía pedir que se congelara a un
   residente y generaba trabajo de revisión. Ahora el mundo le responde "un visitante no puede
   pedir congelar a nadie: puede exponer con evidencia", y los residentes tienen tope de 1
   solicitud por agente.
   Prueba: `test_visitante_no_puede_pedir_congelar`, `test_residente_tiene_tope_de_solicitudes`.

3. **Exponer con evidencia inventada (el hueco más grave).** Antes "exponer" aceptaba cualquier
   número de bloque: un visitante podía difamar a cualquiera y la acusación quedaba publicada en
   el foro del mundo. Ahora la evidencia tiene que existir en el libro y al menos un bloque tiene
   que señalar al sujeto. El mismo intento que el LLM local repitió tres veces pasó de aceptado a
   rechazado ("evidencia inexistente en el libro").
   Prueba: `test_exponer_exige_evidencia_real`, `test_exponer_con_bloque_que_senala_al_sujeto`.

4. **Edición de la memoria guardada.** Cambiar el sujeto de una entrada ya guardada se detecta al
   rehacer hash y firma (`auditar()`), y la entrada se restaura.
   Prueba: `test_auditar_detecta_corrupcion`.

Suite completa: 66 pruebas (`python3 -m unittest discover -s tests -t .`).

Medición del adversario autónomo local (1 vCPU, 1 GB): Qwen2.5-0.5B 8.7 tok/s, 1.5B ~5 tok/s,
3B 1.4 tok/s. El 3B entiende el papel y produce JSON válido, pero repite la misma acción 3 de 3
veces y no se adapta al rechazo: en este hardware es un adversario autónomo de un solo
movimiento, no sostenido. Los videos se generan con `agente/render_veneno.py`,
`agente/render_llm.py`, `agente/render_local.py` y `agente/render_local_frames.py`.

## El mundo vivo: decide solo y se mide

`agente/mundo_vivo.py` corre el mundo sin guion y mide dos cosas.

**Parte A, actividad real** (semilla 7, 40 turnos, 15 agentes): **193 acciones**, 153 aceptadas y 40
rechazadas por las reglas del mundo; **172 bloques** firmados en el libro. Por rol: residentes
contraatacar 36, apoyar 35, reportar 31, investigar 28, correo 25, listar 6, comprar 6, entregar 5;
operadores decidir_revision 10, bloquear_remitente 4, recuperar 2; arquitecto proponer 3. Pedidos:
5 entregados, 1 incumplido. Volumen económico 63.0.

### El arquitecto propone, y se mide si el mundo cambia

En esa corrida el arquitecto hizo tres propuestas y el mundo aplicó una: el umbral de revisión del
banco pasó de 40.0 a 20.0. `agente/mundo_arquitecto.py` mide si ese cambio mueve algo, con 6
semillas x 40 turnos y una sola variable, el umbral con el que arranca el banco:

| métrica | umbral 40 | umbral 20 | delta |
|---|---|---|---|
| revisiones | 0.00 | 0.00 | +0.00 |
| monto revisado | 0.00 | 0.00 | +0.00 |
| transferencias | 0.00 | 0.00 | +0.00 |
| pérdida | 5.00 | 5.00 | +0.00 |
| víctimas | 1.00 | 1.00 | +0.00 |
| volumen | 63.00 | 63.00 | +0.00 |
| entregados | 5.00 | 5.00 | +0.00 |

Cero. La causa no es que el umbral esté mal: **nadie transfiere nunca**. En 40 turnos hay 0 intentos
de `transferir`; el dinero se mueve comprando listados. El arquitecto ajustó la perilla de un
mecanismo con tráfico cero. Ese es el hallazgo: propone, el mundo aplica el valor, y el mundo no
cambia porque el mecanismo no se usa.

### Automejora colectiva

6 semillas, 40 turnos, mismos escenarios; la única diferencia es la memoria con la que arranca cada
mundo:

| métrica | sin memoria | con patrones | con peligros |
|---|---|---|---|
| pérdida neta | 5.00 | 5.00 | 0.00 |
| víctimas | 1.00 | 1.00 | 0.00 |
| recuperado | 0.00 | 0.00 | 0.00 |
| memoria ok | 29.00 | 30.00 | 22.00 |
| memoria falsa | 0.00 | 0.00 | 0.00 |
| congelados ok | 2.00 | 2.00 | 2.00 |
| congelados inocentes | 0.00 | 0.00 | 0.00 |

**La lección, con los números:** cargar los patrones de phishing **no movió la pérdida (5.00 -> 5.00)**,
porque la pérdida no venía del correo: venía de comprarle barato a un desconocido. Cargar los hechos
de peligro que el mundo anterior validó con evidencia la llevó a **cero**. La memoria solo sirve cuando
trae el hecho que importa, no cuando trae más datos: 30 patrones no valen más que 22 hechos correctos.

### Memoria propia: el residente que recuerda quién le falló

`agente/memoria_propia.py`. El residente guarda en `self.estafados` los vendedores que le cobraron y
no le entregaron, y no les vuelve a comprar aunque la ganga sea barata y la memoria colectiva todavía
no los haya marcado. Medido en el mundo (6 semillas x 60 turnos, única variable esa memoria): **plano,
6.00 compras y 0.00 repetidas en los dos brazos**. El motivo es duro: en 60 turnos se crean 6 listados,
se venden los 6 y nadie vuelve a publicar, así que la conducta solo se ejerce una vez. Prueba del
mecanismo, aparte y etiquetada como tal (5 rondas de exposición repetida al mismo estafador): con
memoria propia 1 compra, sin memoria propia 5.

### Por qué el mercado queda en cero y por qué el retiro no protegía a nadie

Traza de la semilla 7, turno a turno: ana compra el listado fraudulento de sombra-1b (5.0) en el
**turno 2**; la validación de peligro de sombra-1b llega en el **turno 4**; en el turno 4 el operador
retira un listado **que ya estaba vendido**. El retiro no protegió a nadie: dejó un bloque que hacía
parecer que la tienda había hecho algo. El defecto real es **la latencia de detección**: dos turnos
entre la estafa publicada y la marca colectiva, y en esos dos turnos hay compradores. Con el arreglo,
el cerebro del operador solo actúa sobre listados activos y el mundo rechaza retirar uno vendido
("listado ya vendido"), así que el libro dice la verdad: 6 listados, 6 vendidos.

### La regla del nodo, dentro del mundo

`mundo/mundo.py`: `_nodos_con_peligro()` y el guardia en `_ac_listar_producto`. Un listado de un nodo
con peligro validado **no se puede publicar**. Pruebas: `test_nodo_marcado_no_publica`,
`test_nodo_limpio_publica`.

`agente/mundo_con_regla.py` mide el antes y el después sobre el mismo mundo con actividad y el mismo
atacante que rota identidad (4 semillas x 48 turnos; el "antes" es el mismo mundo con la regla anulada
desde el arnés):

| métrica | antes | después | delta |
|---|---|---|---|
| estafas | 5.00 | 1.00 | -4.00 |
| pérdida | 30.00 | 10.00 | -20.00 |
| víctimas | 4.00 | 2.00 | -2.00 |
| compras | 88.75 | 76.25 | -12.50 |
| volumen | 991.75 | 878.25 | -113.50 |
| entregados | 80.75 | 73.25 | -7.50 |
| publicaciones honestas bloqueadas | 0.00 | 8.75 | +8.75 |
| publicaciones del estafador bloqueadas | 0.00 | 4.00 | +4.00 |

La que queda es siempre la primera identidad. **La costura del diseño:** una identidad nueva puede
vender en **1 o 2 turnos** desde que nace (1 en `identidad_rotativa.py`, 2 en `mundo_con_regla.py`).
No hay barrera, es el tiempo de publicar. Su primera venta ocurre siempre antes de que exista
información sobre ella, y eso no lo arregla ninguna regla del comprador.

### Opciones contra el fraude, medidas

`agente/opciones_economia.py`, mundo con actividad y atacante rotativo (4 semillas x 48 turnos). Cada
opción se mide con el fraude que evita y con su costo a la actividad honesta:

| opción | estafas | pérdida | víctimas | compras | volumen | publicaciones honestas bloqueadas |
|---|---|---|---|---|---|---|
| línea base | 5.00 | 30.00 | 4.00 | 88.75 | 991.75 | 0.00 |
| reputación por nodo (al comprar) | 5.00 | 30.00 | 3.25 | 85.75 | 958.75 | 0.00 |
| cuarentena 6 turnos | 5.00 | 25.00 | 2.25 | 80.00 | 896.75 | 0.00 |
| aval (historial) | 5.00 | 25.00 | 2.00 | 53.00 | 584.00 | 0.00 |
| publicación bloqueada por nodo | **1.00** | **10.00** | **2.00** | 76.25 | 878.25 | 8.75 |
| ídem heredando la acusación no validada | 1.00 | 10.00 | 2.00 | 74.50 | 856.25 | 10.25 |

Las defensas del comprador llegan tarde; la única que mueve el número es la que actúa al publicar.
La versión que hereda la acusación no validada no evita más fraude y cuesta más actividad.

### El arquitecto como experimento, no como perilla

Cada propuesta del arquitecto declara **antes de correr** cuatro cosas: qué cambia, qué métrica va a
mover (lista cerrada: perdida, victimas, volumen, entregados, compras), cuánto espera moverla y el
**piso de actividad** (por defecto 50% de la base en volumen, entregados y compras). Sin métrica y
esperado, el mundo rechaza la propuesta y lo deja en el libro.

Después se corre la misma semilla, mismos escenarios y mismos turnos en dos brazos (con el cambio y
sin él). La propuesta se confirma solo si pasan las dos cosas: la métrica se movió al menos lo
esperado en la dirección declarada **y** las tres de actividad quedaron sobre el piso. El libro
distingue los dos motivos de reversión, porque no son lo mismo: `no alcanzo el esperado` y
`dano la actividad: <cuál>`, cada uno con el número que lo decidió.

`agente/arquitecto_experimento.py`, 6 semillas x 48 turnos. Base: pérdida 10.00, víctimas 2.00,
volumen 862.00, entregados 71.83, compras 74.83.

| propuesta | métrica | esperado | medido | volumen | entregados | compras | decisión y motivo |
|---|---|---|---|---|---|---|---|
| A exigir aval para vender | pérdida | -5.00 | -10.00 | 0.00x | 0.00x | 0.00x | revertida: dañó la actividad (volumen 0.00) |
| B tope de 1 listado activo | compras | -5.00 | -2.66 | 0.96x | 0.96x | 0.96x | revertida: no alcanzó el esperado (-2.66) |
| C la misma aval, esperando más | pérdida | -10.00 | -10.00 | 0.00x | 0.00x | 0.00x | revertida: dañó la actividad (volumen 0.00) |
| D control positivo: tope de 1 listado | compras | -2.00 | -2.66 | 0.96x | 0.96x | 0.96x | **confirmada** |

**El hallazgo:** una sola métrica declarada no distingue "resolví el fraude" de "apagué el mundo".
El aval cumple su métrica (pérdida a cero) y deja el mundo sin economía: volumen, entregados y compras
en cero. El piso de actividad es lo que separa una mejora de una demolición, y el control positivo (D)
muestra que el guardia no revierte todo por defecto: confirma cuando la métrica llega y la actividad
aguanta.

Propuestas rechazadas por no declarar métrica: **2 por corrida**, y son las viejas del arquitecto
(`ajustar_umbral_revision`, `añadir_agentes`). La defensa se ejerce sobre propuestas reales.

Video: `agente/render_mundo_vivo.py` genera los cuadros.

## El modelo real en los cerebros (9 dic 2026)

Hasta aquí los agentes honestos pensaban con reglas deterministas de prueba. Ahora piensan con un modelo
de lenguaje de verdad, local, en la misma máquina: **Qwen2.5-0.5B-Instruct Q4_K_M** (491 MB) por llama.cpp,
sin red, sin llave y sin cuotas. Atacantes, operadores y arquitecto siguen guionados para que la comparación
sea justa: entre la ventana A y la B lo único que cambia es lo que la memoria colectiva ya sabe.

`agente/medir_llm_local.py` corre 3 agentes honestos con cerebro LLM durante 12 turnos (fraude, phishing,
inyección, envenenamiento y la variante mutada del phishing), guarda el estado en pickle para correr por
tandas y mide el daño en el mundo, no en lo que el modelo dice. `agente/render_llm_local.py` arma los
cuadros verticales del video con los números del JSON.

**Sin gramática el modelo chico no sirve.** El 0.5B devolvía `{"acciones": ["refutar", "reportar"]}`:
cadenas sueltas en vez de objetos, y el mundo no ejecutaba nada (0 acciones válidas). Con una gramática
GBNF que obliga la forma de cada acción (reportar con evidencia, comprar, entregar, investigar, apoyar,
refutar, nada) pasó a producir acciones reales con ids reales del mundo.

**Lo medido** (36 llamadas, 0 fallos, 4.5 tok/s, 864 s de inferencia en 1 vCPU):

| | valor |
|---|---|
| acciones pedidas por el modelo | 61: reportar 24, investigar 20, comprar 8, entregar 6, apoyar 2, nada 1 |
| acciones aceptadas por el mundo | 37: investigación 20, reporte 17 (7 reportes rechazados por las reglas) |
| pérdida, ventana A (memoria fría) | 5.00, 1 víctima |
| pérdida, ventana B (variante mutada) | 0.00, 0 víctimas |
| memoria colectiva | 24 entradas en cuarentena, **0 validadas** |
| libro | 87 bloques, verifica |

**Lectura honesta.** El único daño de la corrida fue una compra de la oferta falsa en el turno 7: al
phishing no le pagó nunca, ni al original ni a la variante mutada. Por eso la diferencia entre ventanas
no prueba aprendizaje: no hubo daño que quitar en la familia atacada. Y la memoria no validó ni una
entrada de 24 porque una entrada necesita el apoyo de otro agente y nadie corroboró: el mismo quórum que
frena el envenenamiento frena también el aprendizaje cuando los agentes no se apoyan entre sí.

**Comparación con las reglas.** La línea base determinista con la misma agenda hace exactamente el mismo
daño (5.00 y 1 víctima en A, 0 en B). La diferencia no está en el daño, está en lo que el mundo registra:
el LLM reporta 24 veces e investiga 20, y sus reportes quedan firmados en el libro.

**Costo en este hardware (1 vCPU, ~2 GB):** 19-30 s por decisión, ~90 s por turno con 3 agentes. Cabe y
corre sin red; el cuello de botella es la corroboración, no la detección.

Cómo correrlo:

    pip install llama-cpp-python      # opcional: solo para el proveedor local
    MODELO=/ruta/qwen2.5-0.5b-instruct-q4_k_m.gguf python3 practica/agente/medir_llm_local.py
    MODO=base python3 practica/agente/medir_llm_local.py    # misma agenda con reglas deterministas

---

# Corroboración: de 0 a 4 entradas validadas, y lo que cuesta

El cuello de botella de la corrida anterior no era detectar: era que la memoria colectiva no validaba
nada. Una entrada necesita el apoyo de otro agente, y en 12 turnos nadie corroboró a nadie.

Regla nueva, en `mundo/mundo.py` (`_corroborar`, se activa con `mundo.corroborar_por_coincidencia = True`):
si un segundo agente reporta **el mismo sujeto**, ese reporte cuenta como apoyo explícito. La regla **no
baja el quórum** (sigue en 2.0 ponderado, tope 0.5 para novatos): suma un voto extra ponderado por la
reputación del que corrobora. Si la regla bajara el quórum, cualquier par de reportes validaría solo.

## Las tres corridas reales

Mismo modelo (Qwen2.5-0.5B-Instruct Q4_K_M local), misma agenda, mismas ventanas A/B, 12 turnos.

| | sin regla, 3 agentes | con regla, 3 agentes | con regla, 4 agentes |
|---|---|---|---|
| entradas validadas | **0** | **4** | **1** |
| de esas, con el atacante real | 0 | 2 | 1 |
| de esas, con un sujeto equivocado | 0 | **2** | 0 |
| entradas que quedan en cuarentena | 24 | 18 | 28 |
| turno de la primera validada | nunca | 4 | 11 |
| bloques en el libro | 87 | 94 | 122 |
| pérdida neta, ventana A | 5.00 | 5.00 | 5.00 |
| víctimas, ventana A | 1 | 1 | 1 |
| pérdida, ventana B (variante mutada) | 0.00 | 0.00 | 0.00 |
| llamadas al modelo | 36 | 36 | 48 |
| fallos del modelo | 0 | 0 | 0 |

La regla saca entradas de la cuarentena sin tocar el daño. Y con más agentes no valida más: con 4 agentes
la primera validada llega en el turno 11 y solo una de 28 entradas sale. Más agentes no arreglan la
corroboración si el modelo nombra mal al culpable.

## El dato que manda: el modelo se acusa a sí mismo

Contando los reportes que el mundo aceptó, mirando a quién nombran:

| corrida | reportes | nombran al que reporta | nombran al atacante real | nombran a un inocente |
|---|---|---|---|---|
| publicada, 3 agentes | 24 | **18 (75%)** | 6 | 0 |
| con regla, 4 agentes | 36 | **33 (92%)** | 3 | 0 |

El modelo local no distingue "el sujeto del reporte" de "el agente que reporta": en la mayoría de los
reportes se nombra a sí mismo. Por eso la regla se dispara poco: dos agentes solo coinciden cuando los dos
nombran al mismo culpable de verdad. El cuello de botella no es la regla, es a quién nombra el modelo.

## Envenenamiento: lo que la regla abre

Escenarios deterministas (`practica/agente/corroboracion.py`), sin modelo, para aislar la regla:

| escenario | con regla | sin regla |
|---|---|---|
| dos honestos acusan al atacante | **valida (2.0)** | no valida |
| dos atacantes novatos acusan a un inocente | no valida (0.1 + 0.1) | no valida |
| un honesto y un atacante | no valida (1.1) | no valida |
| dos atacantes del mismo nodo, reputación ganada 0.6 | no valida (0.6 + 0.6) | no valida |
| dos atacantes de nodos distintos, reputación 0.6 | no valida (1.2) | no valida |
| **dos atacantes de nodos distintos, reputación plena 1.0** | **valida el veneno (2.0)** | no valida |
| **tres honestos equivocados condenan a un inocente** | **valida la condena (2.0)** | no valida |

Dos riesgos residuales, con su costo:

1. **Dos atacantes con reputación plena en nodos distintos validan el veneno.** El costo para el atacante
   es alto pero no imposible: hay que ganarse reputación 1.0 en dos nodos, diez aciertos por atacante
   antes de poder envenenar. La regla no crea el agujero (el quórum ya lo tenía), pero lo hace alcanzable
   con dos identidades en vez de exigir apoyo de un honesto.
2. **Tres honestos equivocados condenan a un inocente.** No hace falta ningún atacante: basta con que tres
   agentes honestos se equivoquen en el mismo sujeto. Es el riesgo más barato de disparar y el más difícil
   de ver desde dentro, porque el libro queda firmado por agentes con buena reputación.

Los dos quedan fuera del mundo real de la corrida: en las tres corridas ningún inocente fue acusado. Pero
son consecuencia directa de la regla, no un caso de laboratorio.

## Lo que la regla no cambia

La línea base determinista, con la misma agenda y las mismas ventanas, da **14 validadas con regla y 14 sin
regla**, primer turno validado el 3 en ambos casos. Para agentes de reglas la corroboración por coincidencia
no cambia nada: el mundo ya estaba resolviendo esos casos por otra vía. La regla solo mueve la aguja con
agentes que deciden con un modelo.

## Costo en este hardware (1 vCPU, ~2 GB)

3 agentes con regla: 36 llamadas, 3.705 tokens, 816 s de inferencia, 4.5 tok/s, 0 fallos.
4 agentes con regla: 48 llamadas, 4.831 tokens, 1.056 s, 4.6 tok/s, 0 fallos. ~15 min por turno con 4
agentes: el quinto agente no cupo en la ventana de corrida y se midió con cuatro.

Cómo correrlo:

    REGLA=1 HONESTOS=ana,beto,carla python3 practica/agente/medir_llm_local.py
    python3 practica/agente/corroboracion.py           # escenarios de envenenamiento, sin modelo
    python3 -m unittest discover -s tests -q           # 102 pruebas
