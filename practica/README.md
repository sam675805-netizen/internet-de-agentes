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

**Parte A, actividad real** (semilla 7, 40 turnos, 15 agentes): 230 acciones ejecutadas, 154 aceptadas
y 76 rechazadas por las reglas del mundo; 173 bloques firmados en el libro. Por rol: residentes
contraatacar 36, apoyar 35, reportar 31, investigar 28, correo 25, listar 6, comprar 6, entregar 5;
operadores retirar_listado 37, decidir_revision 10, bloquear_remitente 4, recuperar 2; arquitecto
proponer 3. Pedidos: 5 entregados, 1 incumplido. Volumen económico 63.

**El arquitecto cambia el mundo de verdad**: sus tres propuestas quedaron en el libro y el umbral de
revisión del banco pasó de 40.0 a 20.0. El valor del mundo cambió, no solo la propuesta.

**Parte B, automejora colectiva** (6 semillas, 40 turnos, mismos escenarios; la única diferencia es
la memoria con la que arranca cada mundo):

| métrica | sin memoria | con patrones | con peligros |
|---|---|---|---|
| pérdida neta | 5.00 | 5.00 | 0.00 |
| víctimas | 1.00 | 1.00 | 0.00 |
| memoria falsa | 0.00 | 0.00 | 0.00 |

Resultado honesto: cargar los patrones de phishing no movió nada, porque la pérdida no venía del
correo sino de comprarle barato a un desconocido. Cargar los hechos de peligro que el mundo anterior
validó con evidencia llevó la pérdida a cero. La memoria solo sirve cuando trae el hecho que importa.

Hallazgos que quedan abiertos: el banco no hizo ninguna revisión en esa corrida (umbral 40, ningún
pedido lo pasó; el arquitecto lo bajó al final, así que el efecto se vería en la siguiente) y los
operadores retiraron 37 listados hasta dejar el mercado en 0 activos.

Video: `agente/render_mundo_vivo.py` genera los cuadros.
