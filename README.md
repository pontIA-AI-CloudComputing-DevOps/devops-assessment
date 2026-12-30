# Introducción a DevOps
Proyecto de evaluación del módulo de DevOps del Máster en Inteligencia Artificial, Cloud Computing y DevOps de PontIA Tech.


## Integrantes

| Nombre | Usuario de GitHub |
|---|---|
| Francisco Javier Pardo | `eidea` |
| Pau Vilardell | `Pauetisdev` |
| Juan Elías Risueño Martínez | `juaneliasdev` |


## Qué es

API REST en FastAPI para gestionar una lista de tareas.
- Las tareas se guardan mediante SQLAlchemy en la base de datos que indica `DB_URL`. La tabla se crea automáticamente al arrancar la API por primera vez:
   - En local, SQLite: `tasks.db`, o `/srv/data/tasks.db` en Docker.
   - En Azure, PostgreSQL con [Aiven](https://aiven.io/docs/products/postgresql/get-started).
- CI/CD en GitHub Actions:
   - Tests → imagen en Docker Hub.
   - Despliegue en Azure Container Apps.


## Estructura

```
devops-assessment/
├── .github/
│   └── workflows/
│       ├── build.yml
│       ├── ci.yml
│       ├── deploy.yml
│       └── destroy.yml
├── app/
│   ├── __init__.py
│   ├── config.py
│   ├── database.py
│   ├── exceptions.py
│   ├── main.py
│   ├── models.py
│   ├── repositories.py
│   ├── schemas.py
│   └── services.py
├── tests/
│   └── test_api.py
├── .dockerignore
├── .env.example
├── .gitattributes
├── .gitignore
├── AZURE.md
├── constraints.txt
├── Dockerfile
├── PROBLEMAS.md
├── pytest.ini
├── README.md
├── requirements-dev.txt
└── requirements.txt
```

| Archivo | Contenido |
|---|---|
| [app/config.py](app/config.py) | Configuración leída de variables de entorno y de `.env`: `APP_VERSION`, `AUTH_USER`, `AUTH_PASSWORD`, `DB_URL`, `CORS_ORIGINS` y `LOG_LEVEL`. |
| [app/database.py](app/database.py) | Conexión a la base de datos y sesiones. |
| [app/models.py](app/models.py) | Modelo de la tabla `task`. |
| [app/schemas.py](app/schemas.py) | Modelos Pydantic de entrada y salida. |
| [app/repositories.py](app/repositories.py) | `TaskRepository` (abstracta) y su implementación con SQLAlchemy. |
| [app/services.py](app/services.py) | `TaskManager`: la lógica de negocio. |
| [app/exceptions.py](app/exceptions.py) | Excepciones de dominio. |
| [app/main.py](app/main.py) | Aplicación FastAPI: *endpoints*, autenticación, dependencias y manejadores de errores. |
| [tests/test_api.py](tests/test_api.py) | Pruebas con pytest, sobre una base de datos en memoria propia. |
| [pytest.ini](pytest.ini) | Configuración de pytest. |
| [requirements.txt](requirements.txt) | Dependencias de ejecución. |
| [requirements-dev.txt](requirements-dev.txt) | Dependencias de desarrollo, además de las de ejecución. |
| [constraints.txt](constraints.txt) | Versiones exactas de todas las dependencias, directas y transitivas. |
| [.env.example](.env.example) | Plantilla de `.env`, con los valores por defecto. |
| [Dockerfile](Dockerfile) | Imagen de la API (`python:3.12-slim`, usuario no root, base de datos en `/srv/data`). |
| [.dockerignore](.dockerignore) | Archivos que no se envían al construir la imagen. |
| [.gitattributes](.gitattributes) | Finales de línea LF en el repositorio. |
| [.gitignore](.gitignore) | Archivos que Git no versiona: entorno virtual, `.env` y bases de datos. |
| [.github/workflows/ci.yml](.github/workflows/ci.yml) | Integración: PR a `main` → tests + construcción de la imagen. |
| [.github/workflows/build.yml](.github/workflows/build.yml) | Construcción: *push* a `main` → tests + publicación en Docker Hub. |
| [.github/workflows/deploy.yml](.github/workflows/deploy.yml) | Despliegue: solo manual → Azure Container Apps. |
| [.github/workflows/destroy.yml](.github/workflows/destroy.yml) | Parada o borrado de la Container App: solo manual. |
| [AZURE.md](AZURE.md) | *Login* en Azure y gestión de secretos. |
| [PROBLEMAS.md](PROBLEMAS.md) | Problemas encontrados y cómo se resolvieron. |


## *Endpoints*

- Las rutas públicas son `/` y `/health`.
- Las de `/tasks` requieren autenticación básica.
- La documentación interactiva está en `/docs`.

| Método | Ruta | Descripción | Éxito | Errores |
|---|---|---|---|---|
| `GET` | `/` | Mensaje de bienvenida. | `200` | — |
| `GET` | `/health` | Estado del servicio, para comprobaciones de salud. | `200` | — |
| `GET` | `/tasks` | Lista todas las tareas. | `200` | `401` |
| `POST` | `/tasks` | Crea una tarea. | `201` | `401`, `422` |
| `GET` | `/tasks/stats` | Devuelve el total de tareas, completadas y pendientes. | `200` | `401` |
| `GET` | `/tasks/{task_id}` | Obtiene una tarea por su ID. | `200` | `401`, `404`, `422` |
| `PUT` | `/tasks/{task_id}` | Actualiza todos los campos de una tarea, incluido `done`. | `200` | `401`, `404`, `422` |
| `DELETE` | `/tasks/{task_id}` | Elimina una tarea. La respuesta no tiene cuerpo. | `204` | `401`, `404`, `422` |

- `401`: credenciales ausentes o incorrectas.
- `404`: no existe ninguna tarea con ese ID.
- `422`: cuerpo no válido (por ejemplo, un título vacío) o ID que no es un número entero.

### Datos de ejemplo

Crear una tarea (`POST /tasks`):

```bash
curl -u admin:12345678 -H "Content-Type: application/json" \
  -d '{"title": "Aprender CI/CD", "contents": "Configurar GitHub Actions", "deadline": "2026-12-31"}' \
  http://localhost:8000/tasks
```

Respuesta (`201`):

```json
{
  "title": "Aprender CI/CD",
  "contents": "Configurar GitHub Actions",
  "deadline": "2026-12-31",
  "id": 1,
  "done": false,
  "creation_date": "2026-12-29T14:15:36.054735Z"
}
```

Marcarla como completada (`PUT /tasks/1`). El cuerpo lleva todos los campos, incluido `done`:

```bash
curl -X PUT -u admin:12345678 -H "Content-Type: application/json" \
  -d '{"title": "Aprender CI/CD", "contents": "Configurar GitHub Actions", "deadline": "2026-12-31", "done": true}' \
  http://localhost:8000/tasks/1
```

La respuesta (`200`) es la tarea con `"done": true`.


Consultar estadísticas (`GET /tasks/stats`):

```bash
curl -u admin:12345678 http://localhost:8000/tasks/stats
```

Respuesta (`200`):

```json
{
  "total": 1,
  "completed": 1,
  "pending": 0
}
```

Respuestas de error:

| Petición | Código | Cuerpo |
|---|---|---|
| `GET /tasks` sin credenciales | `401` | `{"detail": "Not authenticated"}` |
| `GET /tasks/99` | `404` | `{"detail": "No task found with ID 99."}` |
| `POST /tasks` con `"title": ""` | `422` | Lista de errores de validación en `detail`, con el campo afectado (`["body", "title"]`) |


## Uso local

Requiere Python 3.12, la misma versión que usan CI y la imagen Docker. En Windows se instala con `py install 3.12` ([Python, Installing runtimes](https://docs.python.org/3/using/windows.html#installing-runtimes)).

Desde la raíz del proyecto, pues `.env` se lee del directorio de trabajo:

```bash
python3.12 -m venv .venv                 # Windows (PowerShell): py -V:3.12 -m venv .venv
source .venv/bin/activate                # Windows (PowerShell): .venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
cp .env.example .env                     # Solo la primera vez: sobrescribe `.env`. Cambiar AUTH_PASSWORD
pytest                                   # Usa su propia base de datos en memoria
uvicorn app.main:app --reload            # http://localhost:8000/docs
```

Las credenciales de la API son las de `.env`. En su ausencia:

- Usuario: `admin`.
- Contraseña: `12345678`.

Con Docker, la base de datos se guarda en el volumen `tasks-data`, que perdura aunque el contenedor se reinicie o se elimine:

```bash
docker build -t tasks-api .
docker run -p 8000:8000 --env-file .env -v tasks-data:/srv/data tasks-api
```

`docker volume rm tasks-data` elimina el volumen y, con él, todas las tareas. En Azure, las tareas se guardan en Aiven (ver [Azure](#azure)).


## *Pipelines*

1. **CI** (`pull_request` a `main`): ejecuta pytest y comprueba que la imagen se construye.
2. **Build** (`push` a `main`): ejecuta pytest y, solo si los tests pasan, publica `tasks-api:latest` y `tasks-api:<sha>` en Docker Hub.
3. **Deploy** (`workflow_dispatch`): actualiza la Container App con el *tag* indicado, espera a que la revisión nueva esté lista, comprueba `/health` y muestra la URL en el resumen de la ejecución.
4. **Destroy** (`workflow_dispatch`): pide escribir el nombre de la app. `desactivar` (por defecto) la para y se recupera lanzando *Deploy*. `eliminar` la borra: *Deploy* no puede volver a crearla.

*Deploy* y *Destroy* comparten grupo de concurrencia, por lo que nunca se ejecutan a la vez.


## GitHub

### Configuración del repositorio

Ramas `feature/*` → *pull request* a `main` → CI en verde → *merge* → *Build* automático.

`main` está protegida con un *ruleset* de GitHub que, además de las reglas que GitHub activa por defecto, incluye:

- *Require a pull request before merging*: los cambios solo llegan a `main` mediante *pull request*, que solo se puede integrar con *squash* o *rebase* (*Allowed merge methods*).
- *Require status checks to pass*: el *merge* exige que los *jobs* de CI `test` y `docker-build` terminen en verde ([GitHub, Require status checks to pass before merging](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets#require-status-checks-to-pass-before-merging)).
- *Require linear history*: `main` no admite *merge commits*, así que su historial es lineal ([GitHub, Require linear history](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets#require-linear-history)).

En los ajustes generales del repositorio (**Settings**):

- Solo los colaboradores pueden crear *pull requests* (*Collaborators only*) ([GitHub, Disabling pull requests](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/disabling-pull-requests)).
- Solo se permiten *squash merging* y *rebase merging*. Los *merge commits* están desactivados.
- *Automatically delete head branches*: GitHub borra la rama de una *pull request* al integrarla.

### Secretos

Ni los secretos ni las variables están en el repositorio: se guardan en GitHub y los *workflows* los leen como `${{ secrets.NOMBRE }}` y `${{ vars.NOMBRE }}`. Si falta alguno obligatorio, GitHub lo sustituye por una cadena vacía y el paso correspondiente falla.

Los secretos se encuentran en **Settings → Secrets and variables → Actions**, pestaña **Secrets** (**New repository secret** para crearlos). Son valores sensibles: una vez guardados, no se pueden volver a leer.

| Nombre | Contenido | Usado en |
|---|---|---|
| `DOCKERHUB_USERNAME` | Usuario de Docker Hub | `build.yml`, `deploy.yml` |
| `DOCKERHUB_TOKEN` | *Access token* de Docker Hub con permiso de escritura (Docker Hub → Account Settings → Personal access tokens). `deploy.yml` lo guarda en la Container App para descargar la imagen | `build.yml`, `deploy.yml` |
| `AZURE_CREDENTIALS` | JSON del *service principal* (ver [Azure](#azure)) | `deploy.yml`, `destroy.yml` |
| `AUTH_PASSWORD` | Contraseña de la API. Antes se guardaba como secreto de la Container App. Ahora se pasa como variable de entorno por falta de permisos ([motivo](PROBLEMAS.md#permiso-insuficiente-para-configurar-la-container-app)), y puede leerla cualquiera que vea la configuración de la app en Azure. Usar una distinta de la de desarrollo | `deploy.yml` |
| `DB_URL` | URI de conexión de Aiven for PostgreSQL, tal como aparece en su consola. Mismo cambio y misma visibilidad que `AUTH_PASSWORD` | `deploy.yml` |

### Variables

Se encuentran en el mismo lugar, pestaña **Variables** (**New repository variable** para crearlas). Son valores no sensibles.

| Nombre | Contenido | Obligatoria | Usado en |
|---|---|---|---|
| `AZURE_CONTAINER_APP` | Nombre de la Container App: `ca-devops-grupo-4` | Sí | `deploy.yml`, `destroy.yml` |
| `AZURE_RESOURCE_GROUP` | *Resource group* de la Container App (ver [Azure](#azure)) | Sí | `deploy.yml`, `destroy.yml` |
| `AUTH_USER` | Usuario de la API | No (por defecto `admin`) | `deploy.yml` |
| `CORS_ORIGINS` | Orígenes CORS separados por comas | No (por defecto `*`) | `deploy.yml` |

`ci.yml` no usa ninguno. `build.yml` solo usa los dos de Docker Hub, que deben existir antes del primer *merge* a `main`.

### Configuración desde la terminal

Alternativa con GitHub CLI, dentro del repositorio:

```bash
gh secret set DOCKERHUB_USERNAME
gh secret set DOCKERHUB_TOKEN
gh secret set AZURE_CREDENTIALS < credenciales.json
gh secret set AUTH_PASSWORD
gh secret set DB_URL
gh variable set AZURE_CONTAINER_APP --body "ca-devops-grupo-4"
gh variable set AZURE_RESOURCE_GROUP --body "<resource-group>"
```


## Azure

La API se despliega en la Container App `ca-devops-grupo-4`. El *login* y la gestión de secretos se detallan en [AZURE.md](AZURE.md).

Las credenciales proporcionadas solo contienen los cuatro valores del *service principal*. Con ello, `AZURE_CREDENTIALS` es un JSON con este formato ([azure/login](https://github.com/Azure/login#creds)):

```json
{
  "clientId": "<client-id>",
  "clientSecret": "<client-secret>",
  "subscriptionId": "<subscription-id>",
  "tenantId": "<tenant-id>"
}
```

Por otro lado, `deploy.yml` y `destroy.yml` necesitan `AZURE_RESOURCE_GROUP` para localizar la Container App. Este dato no se facilita, pero se puede averiguar iniciando sesión con el *service principal* y preguntando a Azure a qué *resource group* pertenece la app. Ninguno de los dos comandos modifica nada en Azure:

```bash
az login --service-principal --username <client-id> --password <client-secret> --tenant <tenant-id>
az containerapp list --query "[?name=='ca-devops-grupo-4'].resourceGroup" -o tsv
```

> 💡 El almacenamiento del contenedor es efímero, así que las tareas se guardan fuera de Azure, en una base de datos PostgreSQL de Aiven, donde se conservan tras cada despliegue y tras `destroy.yml` (ver [PROBLEMAS.md](PROBLEMAS.md)).

> ⚠️ Limitaciones del plan gratuito de Aiven ([Aiven, PostgreSQL free tier](https://aiven.io/docs/products/postgresql/concepts/pg-free-tier)):
> - Aiven puede apagar el servicio si no se usa, previo aviso. Mientras esté apagado, la API no puede arrancar y, si ya estaba en marcha, las rutas de `/tasks` fallan. Se puede volver a encender en cualquier momento desde su consola.
> - Aiven puede cambiar el proveedor, la región o la configuración en cualquier momento.
> - No incluye soporte ni garantía de disponibilidad (SLA), y está limitado a 1 GB de disco y 20 conexiones.