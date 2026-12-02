# BEC Guard

Proyecto académico de Ingeniería de Software para la detección y gestión de
Business Email Compromise (BEC) / fraude ejecutivo. El producto combina
reglas deterministas, contexto de ejecutivos y proveedores, análisis semántico,
evaluación de riesgo, revisión humana y auditoría.

**Estado actual: Fases 0–8.** Hay persistencia de User, AuditLog,
ExecutiveContact, Vendor, Email, EmailAnalysis y BECAlert; autenticación Argon2id/JWT,
contexto organizacional, ingestión y análisis BEC híbrido con RBAC y auditoría
atómica, parser MIME y dataset sintético.
La aplicación React permite login, dashboard, cola, evidencia, revisión humana,
correos, contexto y auditoría por rol, con interfaz en español e inglés y un
asistente de comandos para usuarios autenticados.
Se ingieren, consultan y analizan correos; HIGH/CRITICAL crean alertas OPEN.
n8n dispone de un workflow común con entrada por webhook e IMAP para Gmail; IMAP requiere una credencial en n8n.
La evaluación académica del holdout quedó separada y congelada antes de una única
ejecución determinista. Los reportes PDF/Excel consultan datos operativos de
PostgreSQL y se descargan desde la aplicación con autorización por rol.

**Transición de roles:** consulta [roles vigentes y límites temporales](docs/roles.md).
EMPLOYEE no accede todavía a correos hasta implementar buzones propios; ADMIN y
ANALYST mantienen la vista compartida actual.

La minifase de consolidación separa conceptualmente el estado operativo de la
alerta (`status`) de su veredicto humano (`verdict`, inicialmente `null`) y confirma
exactamente un rol por usuario en el MVP. Fase 7 implementa frontend e HITL con cierre auditable.

## Arquitectura y stack

React + TypeScript + Vite consume FastAPI mediante REST. FastAPI concentra la lógica
del negocio y accede a PostgreSQL mediante SQLAlchemy y psycopg. Pydantic valida
la configuración y respuestas. Alembic versiona el esquema del dominio. n8n es
un orquestador de flujos, sin trasladar allí las reglas del dominio.

Versiones base: Python 3.14, Node.js 24 LTS, React 19, Vite 8, TypeScript 6,
PostgreSQL 18 y n8n 2.44.4. Las dependencias de aplicación quedan fijadas en
`backend/uv.lock` y `frontend/package-lock.json`. Se mantiene TypeScript 6 por
compatibilidad con el parser de ESLint. Los tags de Python, Node y PostgreSQL
reciben parches dentro de su versión mayor; n8n está fijado a una versión concreta.

LangChain combina un chat model OpenAI, Gemini o Groq con un prompt y salida
estructurada validada, junto con reglas deterministas y contexto activo.
La configuración LLM se exige solo al analizar. Sin agentes, modelos locales,
Redis ni workers adicionales. Se usa CSS sencillo sin bibliotecas de componentes.

Documentación:

- [Arquitectura y flujo operativo](docs/architecture.md)
- [Dominio, entidades, roles y enums](docs/domain.md)
- [Contratos de APIs y revisión humana](docs/api-contracts.md)
- [Persistencia, migraciones y base de pruebas](docs/persistence.md)
- [Autenticación, bootstrap ADMIN, JWT, RBAC y auditoría](docs/authentication.md)
- [Gestión de usuarios y contraseñas](docs/user-management.md)
- [Contexto organizacional, endpoints, permisos y lookups](docs/organizational-context.md)
- [Ingestión de emails, parser MIME y privacidad](docs/email-ingestion.md)
- [Dataset sintético, splits y validación](docs/dataset.md)
- [Motor BEC, reglas, LangChain, scoring y ERROR/retry](docs/bec-analysis.md)
- [Alertas, API de automatización y orquestación](docs/alerts-and-orchestration.md)
- [Frontend, sesión y revisión humana](docs/frontend.md)
- [Despliegue de demostración gratuito: aplicación y laboratorio](docs/deployment-free.md)
- [Asistente: contrato, configuración y uso](docs/assistant.md)
- [Seed opcional para probar análisis con correos ficticios](docs/demo.md)
- [Evaluación formal y resultado congelado](docs/evaluation.md)
- [Decisión científica, búsqueda de datos BEC públicos y vacíos del artículo](docs/research/DECISION_ENFOQUE_CIENTIFICO.md)
- [Plan de trabajo: estudio BEC con etiquetas humanas y robustez adversarial](docs/research/PLAN_TRABAJO_ESTUDIO_BEC.md)
- [Laboratorio experimental de entrenamiento con Streamlit](docs/research/GUIA_LABORATORIO.md)
- [Generación del corpus sintético candidato V1](docs/research/CORPUS_SINTETICO_V1.md)
- [Conexión optativa del clasificador entrenado al análisis principal](docs/research/INTEGRACION_MODELO.md)
- [Software para entrenamiento público diagnóstico y puerta segura de promoción](docs/research/SOFTWARE_PUBLICO_V2.md)
- [Estudio confirmatorio sintético BEC con un evaluador: paquete ciego y test sellado](docs/research/GUIA_ETIQUETADO_UN_REVISOR.md)
- [Paquete reproducible y borrador de artículo técnico](docs/research/PAQUETE_ARTICULO.md)
- [Reportes operativos PDF/Excel](docs/reporting.md)
- [Workflow n8n: importar, publicar y probar](n8n/README.md)
- [Validaciones ejecutadas y particularidades del entorno](docs/validation.md)

## Requisitos

- Linux y Docker Engine con daemon activo y acceso autorizado.
- Plugin Docker Compose v2 o superior: `docker compose version`.
- Conexión a Internet para descargar imágenes y dependencias la primera vez.
- Puertos 5173, 8000, 5432 y 5678 disponibles (se pueden cambiar en `.env`).

Si ya tienes PostgreSQL en el equipo usando 5432, configura `POSTGRES_PORT=5433`
en `.env`. El puerto interno de Compose permanece en 5432.

Para ejecutar todo con Docker no necesitas Python, Node, uv ni PostgreSQL instalados
en el host. Para desarrollo sin contenedores de aplicación: Python 3.14, uv 0.13.4
y Node.js 24 LTS con npm; PostgreSQL y n8n pueden permanecer en Compose.

## Configuración inicial

Desde la raíz del repositorio:

```bash
cp .env.example .env
chmod 600 .env
```

Edita `.env` y asigna una contraseña local aleatoria y no vacía a
`POSTGRES_PASSWORD` y una clave JWT independiente a `JWT_SECRET_KEY` (mínimo 32
caracteres aleatorios). Puedes generar cada valor con `openssl rand -hex 32`.
No existen credenciales predeterminadas. Las claves de IA pueden quedar vacías
hasta que se solicite un análisis semántico.

| Variable | Uso |
| --- | --- |
| POSTGRES_DB / POSTGRES_USER | Nombre de la base de datos y usuario local. |
| POSTGRES_PASSWORD | Secreto obligatorio; solo en `.env`. |
| POSTGRES_HOST | `localhost` para backend en el host; Compose usa `postgres`. |
| POSTGRES_PORT | Puerto PostgreSQL publicado en el host; internamente usa 5432. |
| BACKEND_PORT / FRONTEND_PORT / N8N_PORT | Puertos publicados, por defecto 8000 / 5173 / 5678. |
| GENERIC_TIMEZONE | Zona horaria de n8n; por defecto America/Lima. |
| JWT_SECRET_KEY | Obligatoria para la API, sin valor predeterminado; solo en `.env`/entorno. |
| JWT_ACCESS_TOKEN_MINUTES / JWT_ALGORITHM | Expiración de acceso (30 minutos por defecto) y HS256. |
| N8N_API_KEY | Clave de la API de n8n para que el backend gestione receptores por empleado; nunca al frontend. |
| AUTOMATION_MAILBOX_ID | UUID del único buzón activo vinculado al conector n8n actual; ver [migración y seguridad](docs/mailbox-security.md). |
| AUTOMATION_API_KEY | Key aleatoria >=32 caracteres, solo para automatización backend y webhook n8n. Opcional al arrancar; nunca al frontend. |
| BEC_GUARD_BACKEND_URL | URL interna usada al importar el workflow, default http://backend:8000. |
| LLM_PROVIDER / LLM_MODEL | openai, google (alias gemini) o groq; modelo con JSON Schema nativo. |
| LLM_TIMEOUT_SECONDS | Timeout del proveedor, default 30 segundos (1–120). |
| OPENAI_API_KEY / GOOGLE_API_KEY / GROQ_API_KEY | Solo se usa la del proveedor seleccionado; nunca se envían al frontend. |
| ASSISTANT_ENABLED / ASSISTANT_PROVIDER / ASSISTANT_MODEL | Habilita el asistente y define su proveedor (`google` o `groq`) y modelo, independientemente de `LLM_PROVIDER`/`LLM_MODEL`. Requiere GOOGLE_API_KEY o GROQ_API_KEY según el proveedor. |
| ASSISTANT_TIMEOUT_SECONDS / ASSISTANT_MAX_INPUT_CHARS / ASSISTANT_RATE_LIMIT_PER_MINUTE | Límites del asistente, configurables en el backend. |

No ejecutes `source .env`: Compose y Pydantic leen el archivo directamente.
Para contraseñas con caracteres especiales, utiliza comillas simples en `.env`.
La URL de SQLAlchemy se construye con `URL.create`, sin concatenar credenciales.
No compartas la salida completa de `docker compose config`, ya que expande secretos;
para validar usa `--quiet`.

## Iniciar todo

```bash
docker compose config --quiet
docker compose up --build -d --wait --wait-timeout 180
docker compose exec backend alembic upgrade head  # Solo para una base nueva sin correos
docker compose ps
```

Si ya existen correos de una instalación anterior, **no ejecutes la migración genérica**: sigue [propiedad y migración de buzones](docs/mailbox-security.md), que exige confirmar su propietario.

La primera ejecución descarga imágenes, instala dependencias y deja que n8n cree
sus tablas internas. En ejecuciones posteriores basta `docker compose up -d`.
Las migraciones de BEC Guard son explícitas: ejecuta `alembic upgrade head` después
de actualizar el código. FastAPI no las aplica al arrancar y `/health` solo verifica
conectividad, no que el esquema esté actualizado.

| Servicio | URL o conexión local |
| --- | --- |
| React | http://localhost:5173 |
| FastAPI | http://localhost:8000 |
| Salud API y PostgreSQL | http://localhost:8000/health |
| OpenAPI / Swagger | http://localhost:8000/docs |
| n8n | http://localhost:5678 |
| PostgreSQL | localhost:5432; base y usuario definidos en `.env` |

Si cambias un puerto en `.env`, ajusta su URL. La raíz `/` de FastAPI no tiene
endpoint; utiliza `/health` o `/docs`. En n8n el primer acceso pide configurar su
cuenta propietaria. No es un login de BEC Guard.

Todos los puertos se publican solo en la interfaz de loopback. n8n permite cookies
en HTTP para esta ejecución local. Esta configuración no es un despliegue público.

## Comprobar comunicación

```bash
curl --fail http://localhost:8000/health
curl --fail http://localhost:5173/health
curl --fail http://localhost:5678/healthz/readiness
docker compose exec postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT 1;"'
```

Las dos primeras peticiones deben responder:

```json
{"status":"ok","service":"bec-guard-api"}
```

Abre React: debe aparecer el login o el dashboard si la sesión sigue vigente.
El selector de idioma está en login y en la barra superior; el botón flotante del
asistente aparece tras iniciar sesión. Puedes probar «modo oscuro», «cambia a inglés»
o «abre alertas»; la voz requiere soporte de reconocimiento del navegador y permiso
de micrófono. [Detalles y solución de problemas](docs/assistant.md).
El chequeo `/health` comprueba también PostgreSQL. Vite reenvía `/health` y `/api`
al backend (`http://backend:8000` dentro de Compose); no necesita CORS.

El frontend usa el servidor de desarrollo Vite dentro de Docker, sin bind mounts.
Después de editar código, reconstruye con `docker compose up --build -d` o usa
el modo de desarrollo en el host indicado más abajo.

## Pruebas y calidad

Backend, desde `backend/`:

```bash
uv sync --frozen
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

La suite verifica salud, passwords, JWT, bootstrap, login/me, RBAC, persistencia,
migraciones, contexto, emails, parser MIME, dataset, reglas, semántica con fakes,
scoring, análisis/retry/concurrencia, auditoría append-only, métricas con fixtures
y generación/privacidad PDF/XLSX. Las pruebas de
integración usan PostgreSQL real y requieren `TEST_DATABASE_URL`, una variable independiente de
`.env`, apuntando a una base de pruebas vacía. Sin ella se omiten las de integración.
Consulta [cómo levantar esa base y ejecutar la suite completa](docs/persistence.md#pruebas-de-integración).

Frontend, desde `frontend/`:

```bash
npm ci
npm test -- --run
npm run lint
npm run format:check
npm run build
```

El build verifica TypeScript y genera `dist/`. Usa `npm run format` y
`uv run ruff format .` para aplicar el formato de cada aplicación.

### Integración continua

El workflow [CI](.github/workflows/ci.yml) se ejecuta en pushes a `main` y pull
requests hacia `main`. Usa dos jobs independientes en Ubuntu: backend con Python
3.14 y uv 0.13.4, y frontend con Node.js 24. Instala desde los lockfiles y ejecuta
las mismas pruebas, linting, comprobaciones de formato y build descritos arriba.
Reutiliza las cachés de uv y npm. El job backend incluye un PostgreSQL 18 efímero
de pruebas y configura `TEST_DATABASE_URL`; pytest aplica las migraciones y prueba
upgrade/downgrade/upgrade. No requiere secretos, `.env`, n8n ni Docker Compose.
El job frontend no usa PostgreSQL. No realiza despliegues.

## Primer ADMIN y autenticación

Después de aplicar las migraciones, abre una terminal interactiva:

```bash
docker compose exec backend python -m app.scripts.create_admin
```

Solicita nombre, email y contraseña oculta con confirmación; no acepta passwords
como argumentos ni crea usuarios automáticamente. En el host, desde `backend/`:
`uv run python -m app.scripts.create_admin`. El bootstrap rechaza emails ocupados
y otro ADMIN existente.

La API ofrece `POST /api/auth/login` (JSON email/password) y `GET /api/auth/me`
(Bearer). El token de acceso dura 30 minutos por defecto; rol y estado activo se
consultan en PostgreSQL en cada petición. No hay refresh tokens ni registro público. ADMIN gestiona cuentas en `/users`; cada usuario puede cambiar su contraseña en `/account`.
Consulta los [contratos y ejemplos curl](docs/authentication.md#contratos-http).

## Migraciones

Para bases nuevas sin correos, desde `backend/` y usando la configuración de `.env` de la raíz:

```bash
uv run alembic upgrade head
uv run alembic current
uv run alembic check
```

Si ya existen correos, consulta primero [propiedad y migración de buzones](docs/mailbox-security.md).

Para crear una revisión: `uv run alembic revision --autogenerate -m "describe change"`.
Revisa el archivo generado antes de aplicarlo. Para revertir la última revisión:
`uv run alembic downgrade -1`. Revertir 0014 restaura los códigos de error anteriores; 0013 elimina los avisos in-app; 0008 relaja constraints HITL; 0007 elimina alertas; 0006 elimina análisis; 0005 elimina emails;
revertir 0004 elimina ejecutivos/proveedores;
revertir 0003 elimina la auditoría; llegar a base elimina también users. El ciclo
destructivo se valida solo en la base de test.
No se modifica el esquema `n8n`. Más detalles en [persistencia](docs/persistence.md).

## Ingestión y dataset

`POST /api/emails` recibe JSON normalizado; ADMIN/ANALYST pueden ingestar.
ADMIN y ANALYST leen `GET /api/emails` (resúmenes sin cuerpo) y
`GET /api/emails/{id}` (detalle). Message-ID es obligatorio y único: repetirlo
responde 409. No hay PATCH/DELETE ni endpoint de upload MIME. El parser interno
convierte bytes RFC 5322/MIME al mismo contrato sin guardar raw MIME o attachments.

El corpus sintético tiene 140 casos: 100 legítimos y 40 BEC, separados en development
(98) y holdout (42), con 30 legítimos difíciles. El holdout se evaluó una sola vez
con el detector congelado; sus resultados no se usaron para ajustes. Metadata de
evaluación nunca entra a emails. Valídalo desde backend/, sin PostgreSQL:

```bash
uv run python -m app.scripts.validate_dataset
```

[Contrato, límites y parser](docs/email-ingestion.md) ·
[Dataset y prevención de leakage](docs/dataset.md).

## Analizar un Email existente

Configura LLM_PROVIDER, LLM_MODEL y la key del proveedor elegido en `.env` o entorno
del backend. Después de reconstruir backend, aplica las migraciones según la
[guía de buzones](docs/mailbox-security.md). Cada dueño puede ejecutar:

```bash
curl -X POST 'http://localhost:8000/api/emails/<EMAIL_UUID>/analyze' \
  -H 'Authorization: Bearer <ACCESS_TOKEN>'
curl 'http://localhost:8000/api/emails/<EMAIL_UUID>/analysis' \
  -H 'Authorization: Bearer <ACCESS_TOKEN>'
```

El dueño y, si hay una alerta, ADMIN o ANALYST pueden leer el resultado. COMPLETED se reutiliza sin otra
llamada; ERROR se reintenta con el mismo POST y UUID del análisis. Los fallos LLM
se persisten como ERROR con riesgo null y HTTP 502 (503 sin configuración, 429 si
el proveedor agota cuota o limita peticiones), nunca
LOW. Un COMPLETED o FALLBACK >=50 crea una BECAlert OPEN con verdict null, sin ejecutar la
recomendación. GET /api/alerts y GET /api/alerts/{id} permiten lectura a todos los
roles autenticados. Claim/release/resolve implementan HITL, sin PATCH/DELETE.
La campana de avisos in-app notifica al dueño y al equipo activo; no envía correos.

## Orquestar con n8n

Configura una AUTOMATION_API_KEY aleatoria >=32 caracteres en `.env`, sin imprimirla
ni versionarla. El workflow manual anterior usa esa key y un buzón configurado
con `AUTOMATION_MAILBOX_ID`. Para receptores individuales, configura además
`N8N_API_KEY`; el backend crea una credencial acotada por buzón. Sigue la
[guía n8n](n8n/README.md) para la configuración y migración. El webhook manual
`/webhook/bec-guard/analyze` devuelve ALERT, NO_ALERT o ERROR.

n8n usa exclusivamente POST /api/automation/emails (Message-ID idempotente) y
POST /api/automation/emails/{id}/analyze (analysis + alert_id). Esa key no accede
a los endpoints humanos. El POST humano conserva 409 en duplicados. n8n conserva el historial de ejecuciones sin borrado automático para facilitar la
demostración y el diagnóstico; ver detalles y límites en la guía. El trigger IMAP
anterior se administra manualmente; los receptores individuales se crean desde la
aplicación. Los avisos al empleado y al equipo son solo in-app.

Regresión de desarrollo desde backend/, sin proveedor ni BD:

```bash
uv run python -m app.scripts.check_development
# Opcional, permite llamadas externas con coste: añadir --llm.
```

Solo procesa development. La evaluación determinista del holdout está documentada
en [evaluación](docs/evaluation.md); no ajustar reglas, pesos, thresholds,
similitud, prompts ni dataset con esos resultados. Ver [análisis BEC](docs/bec-analysis.md).

## Desarrollo de aplicaciones en el host

Primero configura `.env` y levanta la infraestructura:

```bash
docker compose up -d postgres n8n
```

Si backend o frontend están levantados en Compose, detenlos para liberar sus
puertos: `docker compose stop backend frontend`.

En una terminal, desde `backend/`:

```bash
uv sync --frozen
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

En otra terminal, desde `frontend/`:

```bash
npm ci
npm run dev -- --host 127.0.0.1
```

El backend carga `.env` de la raíz y el frontend utiliza `BACKEND_PORT` para su
proxy. Si cambias puertos, ajusta también los argumentos `--port` de estos comandos.
Las variables del sistema prevalecen sobre `.env`.

## Persistencia, detención y diagnóstico

```bash
docker compose stop
docker compose start
docker compose down
```

`down` elimina contenedores y red, pero conserva los volúmenes `postgres_data` y
`n8n_data`. No añadas `-v` si necesitas conservar los datos. Cambiar credenciales
en `.env` no cambia usuarios ya existentes dentro de un volumen PostgreSQL.

`docker/postgres/init.sql` solo se ejecuta al inicializar un volumen vacío y crea
el esquema `n8n`. BEC Guard usa users, audit_log y alembic_version en public después
de aplicar las migraciones.
Ambos servicios comparten usuario únicamente para este entorno local. n8n gestiona
sus propias tablas, migraciones y claves de cifrado; conserva ambos volúmenes.

Para revisar un fallo de arranque:

```bash
docker compose ps
docker compose logs --tail=80 backend
docker compose logs --tail=80 postgres
docker compose logs --tail=80 n8n
docker compose logs --tail=80 frontend
```

## Estructura

```text
backend/
  app/
    api/           # Salud, auth, contexto, emails y análisis BEC
    core/          # Settings y SQLAlchemy
    models/        # Base y entidades persistentes, incluido Email
    schemas/       # Contratos HTTP separados
    services/      # Dominio, motor BEC y reportes operativos
    evaluation/    # Evaluador académico local; no forma parte de la API productiva
    scripts/       # CLI create_admin, validadores, regresión y evaluación explícita
    main.py
  tests/
  migrations/      # Alembic: env.py, plantilla y versions/
  alembic.ini
  Dockerfile
  pyproject.toml
  uv.lock
frontend/
  src/             # Aplicación autenticada, alertas, operaciones y reportes
  Dockerfile
  package.json
  package-lock.json
datasets/          # Corpus JSONL y contexto ficticio, sin importación automática
n8n/               # Workflow canónico, importador y guía operativa
docker/postgres/   # Inicialización del esquema de n8n
docs/              # Arquitectura, dominio y contratos
docker-compose.yml
.env.example
.gitignore
README.md
```

## Reportes operativos

ADMIN y ANALYST pueden descargar un reporte operativo PDF o Excel desde
`/reports`, con fechas UTC opcionales. Los archivos se generan en memoria desde
PostgreSQL; incluyen agregados y una lista de alertas sin cuerpo del email ni
referencias bancarias. ANALYST no tiene acceso. Ver [alcance y privacidad](docs/reporting.md).

## Pendiente tras Fase 8

Fase 6 añade BECAlert automática, lectura de alertas, API key acotada y workflow
Webhook n8n. Fase 7 añade frontend funcional, HITL y avisos in-app. Quedan
pendientes recuperación de contraseñas y refresh tokens.
Gmail puede conectarse por IMAP con contraseña de aplicación; los correos
recibidos mientras el workflow está apagado se omiten al iniciarlo; Microsoft Graph
no está integrado.

Las APIs de contexto ofrecen GET/POST/PATCH; ADMIN escribe. Emails ofrecen
POST/GET; cada usuario accede solo a los correos de sus buzones; no hay DELETE.
EmailAnalysis, BECAlert, workflow n8n y frontend están implementados. La revisión
humana permite claim, release y cierre con veredicto y resolución auditables.

## Usar la aplicación

Con Compose healthy y migraciones en head, abre http://localhost:5173. Inicia sesión
con un User creado mediante el CLI de bootstrap existente. Dashboard y cola leen
datos reales; abre una alerta, toma la revisión y registra una resolución para
confirmar BEC o falso positivo. El cierre conserva evidencia y AuditLog. No hay
registro público ni usuarios demo. Consulta [frontend](docs/frontend.md) y
[contratos HITL](docs/api-contracts.md) para permisos y comportamiento de sesión.
