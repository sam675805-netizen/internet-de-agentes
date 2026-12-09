# Práctica contra código real (sandbox)

Agentes del Laboratorio practicando contra OWASP Juice Shop local (127.0.0.1), objetivo autorizado y vulnerable por diseño. Todo ocurre dentro del sandbox; ningún sistema externo es tocado.

- `agente/atacante.py` — agente LLM autónomo: explora, encuentra y explota vulnerabilidades reales (SQLi de login verificada: JWT de administrador).
- `agente/defensor.py` — defensa en tiempo real: proxy local que detecta al intruso durante el ataque, frena en caliente, aprende la regla con el LLM sobre la marcha, rastrea al atacante y lo neutraliza con una trampa (respuesta lenta con datos señuelo). Memoria persistente de reglas.
- `agente/aprender.py` — aprendizaje a partir del ataque observado.

Medición (8 dic 2026): sin defensa, el SQLi entra como admin (200). Con defensa en vivo: 403 en caliente en el mismo segundo, regla aprendida por el LLM 6 s después, reintento neutralizado por la trampa, login legítimo intacto (200).
