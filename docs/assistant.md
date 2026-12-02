# Asistente de BEC Guard

El botón flotante abre el asistente dentro de la aplicación autenticada, para ADMIN,
ANALYST y EMPLOYEE. Acepta texto en español o inglés y, si el navegador lo permite,
dictado por micrófono y lectura de la respuesta. El selector de idioma está disponible
tanto en el login como en la barra superior. La elección se guarda en
`localStorage['bec-guard-locale']`; la sesión sigue almacenando solo el token en
`sessionStorage`.

## Configuración

En el backend configura `ASSISTANT_ENABLED=true`, `ASSISTANT_PROVIDER` y
`ASSISTANT_MODEL`. Para Google usa `ASSISTANT_PROVIDER=google`, un modelo Gemini
compatible con JSON Schema y `GOOGLE_API_KEY`. Para Groq usa
`ASSISTANT_PROVIDER=groq`, un modelo disponible en tu cuenta (por ejemplo,
`openai/gpt-oss-20b`) y `GROQ_API_KEY`. Groq usa function
calling para obtener la decisión, que se valida después contra el esquema y
la lista de acciones/rutas del backend. Su disponibilidad y límites dependen
de la cuenta de Groq; configurar un ID no garantiza acceso gratuito.
Estas variables son independientes de `LLM_PROVIDER`/`LLM_MODEL` del análisis
de correos y no se envían al frontend. `ASSISTANT_ENABLED=false`, la falta de configuración o un fallo de
configuración devuelven 503. `ASSISTANT_TIMEOUT_SECONDS`,
`ASSISTANT_MAX_INPUT_CHARS` y `ASSISTANT_RATE_LIMIT_PER_MINUTE` ajustan los límites.
Si la cuota o el límite por usuario se agota, la API responde 429. El frontend
muestra el error y permite reintentar manualmente; no hace reintentos automáticos.

## Contrato

`POST /api/assistant/command` requiere Bearer JWT y recibe JSON:

```json
{"message":"abre alertas","locale":"es","screen":"/","source":"text"}
```

`message` debe contener 1–500 caracteres (o el límite de backend configurado),
`locale` es `es` o `en`, `screen` es opcional y `source` es `text` o `voice`.
La respuesta contiene `intent`, `args`, `reply` y `requires_confirmation`:

```json
{"intent":"NAVIGATE","args":{"theme":null,"language":null,"route":"/alerts","alert_id":null},"reply":"Abriendo Alertas.","requires_confirmation":false}
```

Los intents disponibles son `SET_THEME`, `SET_LANGUAGE`, `NAVIGATE`, `OPEN_ALERT`,
`HELP`, `SUMMARIZE_DASHBOARD` y `UNKNOWN`. El backend valida rutas y UUID de alertas,
clasifica el comando con salida estructurada y registra el resultado en auditoría;
no ejecuta acciones de escritura ni envía al modelo contenidos de correo.
En la interfaz, abrir una alerta solo navega a su detalle: la autorización de lectura
sigue siendo del backend. Una respuesta con `requires_confirmation=true` espera
confirmación explícita antes de ejecutar su efecto local.

## Uso y verificación

Prueba «modo oscuro», «cambia a inglés», «abre alertas» o «ayuda». El micrófono es
opcional: si el navegador no soporta SpeechRecognition, muestra un aviso y sigue
funcionando el texto; la lectura de voz depende de speechSynthesis. Cerrar el panel
detiene la captura y el audio. Para verificar sin proveedor real:

```bash
cd frontend
npx vitest run src/test/assistant.test.tsx
npm run build
cd ../backend
uv run pytest tests/test_assistant.py
```

Las pruebas usan respuestas simuladas para comprobar comandos, confirmación,
errores HTTP y voz. Una prueba manual con micrófono y modelo real requiere un
navegador compatible, una sesión válida y un proveedor configurado.
