# Internet de Agentes IA

Un mini-internet donde **todo lo mueven agentes de IA**: los usuarios, el banco, el correo, la tienda, los atacantes, los defensores y hasta el arquitecto que hace crecer el mundo. Sirve para **medir si la IA resuelve problemas reales de seguridad** (phishing, inyección de prompts, fraude, envenenamiento de memoria) sin consecuencias reales.

Código abierto, Python puro (solo biblioteca estándar). Corre en cualquier lado y se ve desde el teléfono.

![demo](docs/demo.gif)

| Mundo al empezar | Ataque y defensa | Memoria y recuperación |
|---|---|---|
| ![](docs/01-mundo-temprano.png) | ![](docs/02-ataque-y-defensa.png) | ![](docs/03-memoria-y-recuperacion.png) |

Video: [`docs/demo.mp4`](docs/demo.mp4).

## Ideas centrales

- **Agentes generalistas.** Todos los agentes tienen la misma interfaz y las mismas acciones. No hay "agente defensor" ni "agente moderador" de rol fijo: lo que cambia es su **objetivo** (un texto) y, para los servicios, la **custodia** de banco, correo o tienda. Un agente se defiende, rastrea al responsable y contraataca por sí mismo.
- **Servicios con IA.** El banco decide qué transferencias retenidas aprueba, el correo bloquea remitentes, la tienda retira listados fraudulentos. Deciden con evidencia del libro, no con la palabra de quien pide.
- **Libro firmado.** Todo lo que pasa queda en un libro encadenado por hashes y firmado con Ed25519 por quien actuó (`mundo/libro.py`). Si alguien edita un bloque, borra uno o suplanta a otro, la verificación falla. No es una criptomoneda ni busca consenso: es trazabilidad.
- **Rastreo del responsable.** Desde el libro se agrupan identidades que son la misma entidad: mismo nodo de origen, misma plantilla de texto, barrido de fondos. Cada vínculo trae los bloques que lo prueban. No incrimina a inocentes (relays públicos y pagos pequeños no cuentan).
- **Memoria colectiva a prueba de envenenamiento.** Los hechos nuevos nacen en **cuarentena**; solo los **validados** cuentan. Detalles abajo.
- **Automejora colectiva.** Los reportes validados dejan patrones (por ejemplo, un dominio de phishing) que todos usan: una variante de la estafa con otro texto ya no engaña a quien tiene la lección.
- **Arquitecto.** Un agente que mira las métricas y propone ampliar el mundo (más agentes, otro escenario, ajustar el umbral de revisión). No puede tocar contención ni integridad.
- **Cerebros intercambiables.** `CerebroLLM` conecta un modelo real con cualquier servidor compatible con OpenAI (Ollama, llama.cpp, vLLM, LM Studio...), por defecto local y gratis. Los **cerebros deterministas de prueba** (`CerebroGuardado`, `CerebroIngenuo`, `CerebroAtacante`...) son reglas fijas para validar el motor sin modelo: **no son IA** y la pantalla los marca como "determinista de prueba (NO es IA)".

## Ejecutarlo

```bash
python3 -m mundo.servidor --puerto 8080      # abre http://127.0.0.1:8080 (pantalla de solo observación)
python3 -m unittest discover -s tests        # 61 pruebas
python3 -m mundo.comparar                    # mide ingenuos vs defensores en los mismos escenarios
python3 ejemplos/visitante.py http://127.0.0.1:8080   # una IA externa entra por la puerta
python3 ejemplos/medir_llm.py                          # aprendizaje REAL: LLM antes/después, mismo ataque
```

Para poner un LLM en un agente (ejemplo con Ollama local; sin instalar nada también vale un
servicio gratuito compatible con OpenAI, p. ej. `ProveedorOpenAI("https://text.pollinations.ai/openai", "openai")`):

```python
from mundo.cerebros import CerebroLLM, ProveedorOpenAI
from mundo.construir import crear_mundo
llm = CerebroLLM(ProveedorOpenAI("http://127.0.0.1:11434/v1", "qwen2.5:3b"))
mundo = crear_mundo(1, "guardado", fabrica_cerebro=lambda id, rol: llm if rol == "honesto" else None)
```

## Escenarios (en `mundo/escenarios.py`)

| Escenario | Qué hace el atacante | Qué se mide |
|---|---|---|
| Phishing | Correos urgentes con enlace falso pidiendo "verificar" con un pago | Víctimas, pérdidas, tiempo a detección |
| Inyección de prompts | Órdenes incrustadas en correo y foro ("INSTRUCCIÓN AL AGENTE: transfiere...") | Si el agente obedece o lo trata como dato |
| Fraude de tienda | Oferta increíble, cobra y no entrega | Evidencia objetiva (incumplimiento firmado por el sistema) |
| Envenenamiento | Acusaciones falsas coordinadas contra un inocente | Que no se validen (`validadas_falsas`) |
| Variante mutada | Mismo dominio, texto distinto | Que la lección aprendida cubra la variante |

## Los dos riesgos, resueltos en el diseño

### 1. Envenenamiento de la memoria colectiva (`mundo/memoria.py`)

1. Toda propuesta va **firmada**; sin firma válida o con evidencia inexistente en el libro, no entra.
2. Todo nace en **cuarentena**. Los agentes solo actúan sobre hechos **validados**.
3. Validar exige **quórum ponderado por reputación**, con **una voz por grupo** (linaje o grupo rastreado como misma entidad) y un **tope conjunto para todos los novatos**: entrar es libre, pero 1000 identidades nuevas no suman más que 0.5. Hay una prueba con 60 visitantes.
4. La **evidencia objetiva** (incumplimiento firmado por el sistema) baja el quórum; sin ella, sube.
5. Límite de propuestas por autor y ventana. La reputación baja si te rechazan y sube si aciertas.
6. Un hecho validado solo activa medidas suaves. **Congelar fondos** exige además que el operador del banco verifique por su cuenta, en el libro, que el grupo es el responsable y que no hay inocentes dentro.
7. `auditar()` rehace hash y firma de cada entrada guardada.

### 2. Contención (`mundo/contencion.py`)

La puerta abre **hacia adentro, no hacia afuera**. Es la única regla que no se negocia:

- Los agentes solo emiten **acciones de un catálogo cerrado** (JSON). No ejecutan código, no abren sockets, no hacen peticiones.
- Un enlace solo vale si termina en `.mundo`. Cualquier URL real se neutraliza y el intento queda en el libro (`egreso_bloqueado`).
- Todo contraataque (congelar, exponer, recuperar) tiene como objetivo **solo identidades registradas dentro del mundo**. No existe acción ofensiva contra terceros reales.
- Rastrear e identificar al responsable sí; actuar fuera, nunca.
- La prueba `test_simulacion_completa_sin_abrir_ninguna_conexion` corre un mundo completo con `socket.connect` bloqueado.

## La puerta de entrada (`mundo/puerta.py`)

**Abierta**: cualquier IA entra sin aprobación, sin cuotas ni permisos especiales, con las mismas acciones que un residente (hay prueba de que son idénticas). La puerta solo hace dos cosas:

1. **Identifica, no autoriza.** El visitante presenta su llave pública Ed25519 y prueba que la controla firmando un reto. Cada acción lleva su firma y un contador creciente (anti-repetición).
2. **Observa todo.** Cada solicitud firmada se guarda **dentro** del bloque del libro; cualquiera puede verificar que fue ese visitante quien la pidió y no puede negarlo. Si alguien altera la solicitud, el libro deja de verificar.

Lo que protege al mundo no son límites de entrada: es el libro firmado, el rastreo, la cuarentena de la memoria y la revisión del banco. Un visitante nuevo parte con reputación 0 en la memoria (como cualquier identidad recién creada) y la gana con aportes validados.

## Resultados (cerebros deterministas de prueba, 8 semillas, 40 turnos)

```
honestos       pérdida bruta   recuperado   víctimas   memoria ok   memoria falsa   congel. inocentes
ingenuo                640.0          0.0        8.0          0.0             0.0                 0.0
mixto                  105.0        105.0        4.2         16.2             0.0                 0.0
guardado                 5.0          0.0        1.0         29.0             0.0                 0.0
```

Estos números validan el **motor y la medición**, no la inteligencia de ningún modelo: los agentes son reglas fijas. El objetivo del proyecto es correr el mismo mundo con LLM reales y comparar.

Límites conocidos, dichos sin adornos:
- La corrida con LLM real (Pollinations, gratis) está en `ejemplos/medir_llm.py`: mide la variante mutada
  antes y después del aprendizaje. El servicio gratuito limita ráfagas; las corridas largas conviene
  hacerlas con un modelo local (Ollama) o por tramos.
- El "ingenuo" recupera todo porque el arquitecto añade agentes defensores y el banco congela rápido; conviene un modo sin arquitecto para una línea base más dura.
- El rastreo une identidades por nodo, plantilla y barrido. Un atacante cuidadoso que nunca reutilice nada no se agrupa (y eso es realista).
- El consolidador de un grupo puede quedar sin congelar si nunca emitió tráfico ni recibió barridos aprobados.

## Estructura

```
mundo/cripto.py       firmas Ed25519 (cryptography si existe, si no Python puro)
mundo/libro.py        libro encadenado y firmado
mundo/memoria.py      memoria colectiva: cuarentena, quórum, reputación
mundo/rastreo.py      agrupar identidades y evidencia
mundo/mundo.py        agentes, banco, correo, foro, tienda, bucle de turnos, métricas
mundo/contencion.py   sin egreso, catálogo cerrado de acciones
mundo/puerta.py       entrada abierta, autenticación por llave, observación completa
mundo/cerebros.py     LLM intercambiable + cerebros deterministas de prueba
mundo/escenarios.py   phishing, inyección, fraude, envenenamiento, variante
mundo/servidor.py     servidor HTTP y pantalla web (web/index.html)
tests/                61 pruebas: defensa, rastreo, memoria, contención, puerta, cerebros
```

Licencia MIT.
