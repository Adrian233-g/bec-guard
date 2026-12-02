# Despliegue gratuito de demostración

El repositorio público es [Adrian233-g/bec-guard](https://github.com/Adrian233-g/bec-guard),
en la rama `rmEntrenamiento`. Los únicos datasets versionados en `datasets/` son
[`bec_eval.jsonl`](../datasets/bec_eval.jsonl) y [`context.json`](../datasets/context.json),
ficticios. `bec_eval.jsonl` es un conjunto de evaluación histórico, **no** un
corpus nuevo de entrenamiento. No publicar datos operativos, claves ni artefactos
en `artifacts/research/`.

## Aplicación principal: Render Free + Neon Free

`render.yaml` define un solo web service Docker gratuito. El `Dockerfile` de la
raíz compila React y lo sirve desde FastAPI en el **mismo origen**, junto con
`/api` y `/health`; no requiere CORS ni un servidor Vite de producción. Usa
Python 3.14 y Node 24. La aplicación necesita PostgreSQL persistente; Neon Free
ofrece una base gratuita sin tarjeta, con límites de uso. Render Free duerme
tras inactividad. Consultar siempre los [límites de Render](https://render.com/docs/free)
y [Neon](https://neon.com/pricing) antes de activar servicios.

1. Crear una **base nueva y vacía** en [Neon](https://console.neon.tech), plan Free.
   Tomar host directo, puerto, nombre de base, usuario y contraseña de la cadena
   de conexión; no copiarlos al repositorio. La conexión fuerza SSL con
   `PGSSLMODE=require`.
2. En [Render Dashboard](https://dashboard.render.com), iniciar sesión con
   GitHub y crear un Blueprint desde el repositorio/ramal `rmEntrenamiento`.
   Elegir el `render.yaml` de la raíz y mantener `plan: free`. Indicar allí las
   cinco variables `POSTGRES_*` solicitadas por el Blueprint; Render genera
   `JWT_SECRET_KEY`. El comando de arranque aplica las migraciones **solo para
   esta base nueva vacía** antes de abrir el servidor. No conectar el servicio
   a una base operativa existente sin migración revisada.
3. El despliegue dará una URL `https://<servicio>.onrender.com`; verificar
   `/health` y `/login`. No existe cuenta por defecto: crear el primer ADMIN
   con `python -m app.scripts.create_admin` desde un terminal propio conectado
   a Neon, usando las variables `POSTGRES_*` y `PGSSLMODE=require`. La utilidad
   pide nombre, correo y contraseña sin recibirla como argumento.
4. Para habilitar el asistente, configurar en Render `ASSISTANT_ENABLED=true`,
   `ASSISTANT_PROVIDER=groq`, `ASSISTANT_MODEL=openai/gpt-oss-20b` y el secreto
   `GROQ_API_KEY` **solo en Render**. Antes de usar otro modelo, verificar que
   la clave lo liste y que el plan del proveedor no genere cargos. El análisis
   semántico de correos tiene sus propias variables `LLM_*`.

Esta topología pública demuestra login, interfaz, auditoría y comandos; el
conector n8n/IMAP no está alojado en Render Free. No esperar recepción automática
de Gmail en este despliegue; el workflow local de Docker sigue independiente.
Los datasets públicos quedan en GitHub y **no se importan por sí solos a Neon**.
Los datos reales del equipo no se migran al servicio público.

## Laboratorio experimental: Streamlit Community Cloud

1. Ir a [Streamlit Community Cloud](https://share.streamlit.io), conectar GitHub
   y seleccionar el repositorio, rama `rmEntrenamiento` y archivo de entrada
   `backend/research/streamlit_app.py`.
2. Seleccionar **Python 3.14**. Community Cloud instalará las dependencias de
   `backend/research/requirements.txt`. El laboratorio importa código del
   backend, pero no se conecta a la base operativa ni llama a proveedores LLM.
3. Abrir la URL `https://<nombre>.streamlit.app` asignada y pulsar
   **«Cargar ejemplo y entrenar»** para usar únicamente el fixture artificial.
   La app es una demostración técnica, no una medición científica independiente.
   Las sesiones y archivos temporales del hosting gratuito no son almacenamiento
   persistente para anotaciones ni para un modelo entrenado.

La revisión ciega y el entrenamiento de la cohorte v4 tienen otra interfaz,
`backend/research/single_review_app.py`, y scripts en
`backend/research/bec_training/`. Ese flujo requiere paquetes y anotaciones
privados en `artifacts/research/`; no se publica con el demo de Streamlit ni
se ejecuta al pulsar «Cargar ejemplo y entrenar».

La [configuración de dependencias](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies)
y la [publicación](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)
requieren una cuenta de Streamlit conectada a GitHub. Las URLs definitivas solo
existen cuando el propietario termina la creación en Render/Neon/Streamlit.
