# Azure: *login* y secretos

Cómo se autentica el despliegue contra Azure y cómo se gestionan los secretos de `tasks-api` en Azure Container Apps.  
*Workflows*:
- `.github/workflows/deploy.yml`.
- `.github/workflows/destroy.yml` (solo manuales, `workflow_dispatch`).

## Resumen

Existen dos autenticaciones con distinta finalidad:

| Credenciales | Propósito | Dónde se define |
|---|---|---|
| `AZURE_CREDENTIALS` | El *workflow* inicia sesión en Azure para el despliegue | Secreto de GitHub |
| `AUTH_USER` / `AUTH_PASSWORD` | Autenticación básica de los clientes que llaman a `/tasks` | Variable y secreto de GitHub → Azure Container App |

## 1. *Login* del *workflow* en Azure

```yaml
- uses: azure/login@v2
  with:
    creds: ${{ secrets.AZURE_CREDENTIALS }}
```

`AZURE_CREDENTIALS` es un secreto único: un JSON con las credenciales de un *service principal*, la identidad con la que el *workflow* inicia sesión en Azure. Ese JSON ya contiene `clientId`, `clientSecret`, `subscriptionId` y `tenantId`, así que no hacen falta secretos ni variables aparte para esos valores.

En este proyecto no hay que crear el *service principal*: las credenciales proporcionadas contienen sus cuatro valores, con los que se construye el JSON ([formato](README.md#azure)). Una vez guardado en `credenciales.json`, se carga así:

```bash
gh secret set AZURE_CREDENTIALS < credenciales.json
```

> ⚠️ No hay que subir `credenciales.json` al repositorio. Además, conviene borrarlo del disco una vez cargado.

### 1.1. Si fuese necesario crear el *service principal*

Este fragmento es solo de referencia. La tarea no lo requiere:

```bash
az ad sp create-for-rbac \
  --name "gh-tasks-api" \
  --role contributor \
  --scopes /subscriptions/<SUBSCRIPTION_ID>/resourceGroups/<RESOURCE_GROUP> \
  --sdk-auth
```

El rol (`--role contributor`) se limita al *resource group*, no a toda la suscripción. La salida es el JSON de `AZURE_CREDENTIALS`, y el `clientSecret` solo se muestra en ese momento.

> ⚠️ `--sdk-auth` está marcado como obsoleto en algunas versiones de `az`: si la plataforma lo rechaza, consultar la documentación actual de `azure/login`.

### 1.2. Alternativa: OIDC

[El *login* con `creds`](#1-login-del-workflow-en-azure) usa un `clientSecret` de larga duración. Microsoft recomienda OIDC (*federated credentials*), que no tiene secreto que rote o caduque:

```yaml
permissions:
  id-token: write
  contents: read
steps:
  - uses: azure/login@v2
    with:
      client-id: ${{ vars.AZURE_CLIENT_ID }}
      tenant-id: ${{ vars.AZURE_TENANT_ID }}
      subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}
```

Aquí sí aparecen `client-id`, `tenant-id` y `subscription-id`, pero como **variables**. No son secretos. Esta alternativa requiere configurar una *federated credential* en la *app registration*, algo que depende de quien administra Azure. Este proyecto usa `creds`.

## 2. Secretos y variables en GitHub

Se configuran en **Settings → Secrets and variables → Actions**. Si falta alguno obligatorio, GitHub lo sustituye por una cadena vacía y el paso correspondiente falla.

### Secretos
Usados por `deploy.yml` y, en el caso de `AZURE_CREDENTIALS`, también por `destroy.yml`.

| Nombre | Contenido |
|---|---|
| `AZURE_CREDENTIALS` | JSON del *service principal* |
| `AUTH_PASSWORD` | Contraseña de la API. De libre elección |
| `DB_URL` | URI de conexión de Aiven for PostgreSQL |
| `DOCKERHUB_USERNAME` | Usuario de Docker Hub donde está la imagen `tasks-api` |
| `DOCKERHUB_TOKEN` | *Access token* de Docker Hub. El repositorio es privado, así que Azure lo necesita para descargar la imagen (`build.yml` lo usa además para publicarla) |

El paso `Configurar acceso a Docker Hub` ejecuta `az containerapp registry set`, que guarda el *token* como secreto de la Container App. Si se revoca o caduca, Azure deja de poder descargar la imagen: hay que actualizar el secreto en GitHub y volver a lanzar *Deploy*.

### Variables
Usadas por `deploy.yml` y, en el caso de las dos de Azure, también por `destroy.yml`.

| Nombre | Obligatoria | Contenido |
|---|---|---|
| `AZURE_CONTAINER_APP` | Sí | Nombre de la Container App: `ca-devops-grupo-4` |
| `AZURE_RESOURCE_GROUP` | Sí | *Resource group* de la Container App. No se facilita: cómo averiguarlo, en el [README](README.md#azure) |
| `AUTH_USER` | No | Usuario de la API. Por defecto `admin` |
| `CORS_ORIGINS` | No | Orígenes CORS separados por comas. Por defecto `*` |

### Generar `AUTH_PASSWORD`

```bash
openssl rand -base64 24
```

> 💡 Guardar en un gestor de contraseñas: GitHub no la vuelve a mostrar. Usar una distinta de la de desarrollo.

## 3. Cómo viaja `AUTH_PASSWORD` hasta el contenedor

Al principio, un paso previo (`Configurar secretos`) guardaba `AUTH_PASSWORD` y `DB_URL` como secretos de la Container App con `az containerapp secret set`, y el contenedor los recibía mediante `secretref`, sin que aparecieran en texto plano en la configuración de la app. Ese paso se eliminó porque el *service principal* no tenía el permiso que requiere (ver [PROBLEMAS.md](PROBLEMAS.md#permiso-insuficiente-para-configurar-la-container-app)). Ahora el recorrido es este:

1. **Actualizar Container App.** Recibe ambos secretos de GitHub por `env:`, cambia la imagen a `<DOCKERHUB_USERNAME>/tasks-api:<image_tag>` y define las variables de entorno del contenedor con `--set-env-vars`. Los dos valores quedan en texto plano en la configuración de la app, así que puede leerlos cualquiera que la vea en Azure. `--output none` evita que la respuesta del comando los muestre en el *log*. El sufijo de `--revision-suffix` fuerza una revisión nueva en cada ejecución, también tras desactivar las anteriores con `destroy.yml`.
2. **La API** lee `AUTH_USER` y `AUTH_PASSWORD` a través de `Settings` (`app/config.py`) y los compara con `secrets.compare_digest`.

Pasar el secreto por `env:` y usarlo como `$AUTH_PASSWORD` evita interpolarlo directamente en el *script*, y GitHub lo enmascara en los *logs*.

## 4. Valores por defecto y desarrollo local

En local, la API lee las credenciales de `.env` (plantilla: `.env.example`). Sin `.env` ni variables de entorno, usa `admin` / `12345678` (ver `app/config.py`). En Azure, el despliegue define `AUTH_USER` y `AUTH_PASSWORD` como variables de entorno, que tienen prioridad sobre ambos.

## 5. Comprobación de salud

Primero, `Esperar a la revisión nueva` comprueba que la última revisión lista es la recién creada: hasta entonces la anterior sigue respondiendo, y `/health` no probaría nada. Después, el paso `Obtener URL` consigue el FQDN de la Container App y falla si esta no tiene *ingress* externo. Después, `Comprobar salud` llama a `https://<fqdn>/health` hasta 6 veces, con 10 s de espera, y el *workflow* falla si la API no responde con éxito. Por último, la URL se muestra en el resumen de la ejecución.

`/` y `/health` no requieren autenticación, por eso el *workflow* puede llamar a `/health` sin credenciales.

## 6. Aspectos que vigilar

- ✅ `.env` contiene una contraseña (`AUTH_PASSWORD`). Está excluido en `.gitignore` y en `.dockerignore` (`**/.env`), así que no llega ni al repositorio ni a la imagen publicada en Docker Hub.
