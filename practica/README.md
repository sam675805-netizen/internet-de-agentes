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

Video: `agente/render_mundo_vivo.py` genera los cuadros.
