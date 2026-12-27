# Azure: login y secretos

Cómo se autentica el despliegue contra Azure y cómo se gestionan los secretos de `tasks-api` en Azure Container Apps. El workflow es `.github/workflows/deploy.yml` (solo manual, `workflow_dispatch`).

## Resumen

Hay dos autenticaciones distintas, que no hay que confundir:

| Qué | Para qué | Dónde se define |
|---|---|---|
| `AZURE_CREDENTIALS` | El workflow inicia sesión en Azure para desplegar | Secreto de GitHub |
| `AUTH_USER` / `AUTH_PASSWORD` | Autenticación básica de los clientes que llaman a `/tasks` | Variable y secreto de GitHub, luego Container App |

## 1. Login del workflow en Azure

```yaml
- uses: azure/login@v2
  with:
    creds: ${{ secrets.AZURE_CREDENTIALS }}
```

`AZURE_CREDENTIALS` es **un único secreto** con el JSON de un service principal. Ese JSON ya contiene `clientId`, `clientSecret`, `subscriptionId` y `tenantId`, así que **no hacen falta secretos ni variables sueltas** para `tenant_id`, `client_id` o `subscription_id`.

En este proyecto el JSON lo **facilita el profesor**, no hay que crear el service principal. Se guarda tal cual:

```bash
gh secret set AZURE_CREDENTIALS < credenciales.json
```

No subas `credenciales.json` al repositorio y bórralo del disco cuando lo hayas cargado.

### Si hubiera que crear el service principal

Referencia, no es necesario en este curso:

```bash
az ad sp create-for-rbac \
  --name "gh-tasks-api" \
  --role contributor \
  --scopes /subscriptions/<SUBSCRIPTION_ID>/resourceGroups/<RESOURCE_GROUP> \
  --sdk-auth
```

El rol se limita al resource group, no a toda la suscripción. La salida es el JSON de `AZURE_CREDENTIALS`, y el `clientSecret` solo se muestra en ese momento. `--sdk-auth` está marcado como obsoleto en algunas versiones de `az`: si lo rechaza, consulta la documentación actual de `azure/login`.

### Alternativa: OIDC

El login con `creds` usa un `clientSecret` de larga duración. Microsoft recomienda OIDC (federated credentials), que no tiene secreto que rote o caduque:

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

Aquí sí aparecen `client-id`, `tenant-id` y `subscription-id`, pero como **variables**, porque no son secretos. Requiere configurar una federated credential en la app registration, algo que depende de quien administra Azure. Este proyecto usa `creds`.

## 2. Secretos y variables en GitHub

Se configuran en `Settings → Secrets and variables → Actions`. Si falta alguno obligatorio, GitHub lo sustituye por una cadena vacía y el paso correspondiente falla.

**Secretos** (usados por `deploy.yml`)

| Nombre | Contenido |
|---|---|
| `AZURE_CREDENTIALS` | JSON del service principal |
| `AUTH_PASSWORD` | Contraseña de la API. La eliges tú |
| `DOCKERHUB_USERNAME` | Usuario de Docker Hub donde está la imagen `tasks-api` |

`DOCKERHUB_TOKEN` también existe, pero solo lo usa `build.yml` para publicar la imagen.

**Variables**

| Nombre | Obligatoria | Contenido |
|---|---|---|
| `AZURE_CONTAINER_APP` | Sí | Nombre de la Container App (lo da el profesor) |
| `AZURE_RESOURCE_GROUP` | Sí | Resource group (lo da el profesor) |
| `AUTH_USER` | No | Usuario de la API. Por defecto `admin` |
| `CORS_ORIGINS` | No | Orígenes CORS separados por comas. Por defecto `*` |

### Generar `AUTH_PASSWORD`

```bash
openssl rand -base64 24
```

Guárdala en un gestor de contraseñas: GitHub no la vuelve a mostrar. Usa una distinta de la de desarrollo.

## 3. Cómo viaja `AUTH_PASSWORD` hasta el contenedor

1. **Configurar secreto de autenticación.** Pasa el secreto al shell por una variable de entorno (`env: AUTH_PASSWORD`) y ejecuta `az containerapp secret set --secrets "auth-password=$AUTH_PASSWORD"`. Esto crea el secreto `auth-password` en la Container App.
2. **Actualizar Container App.** Cambia la imagen a `<DOCKERHUB_USERNAME>/tasks-api:<image_tag>` y define las variables de entorno con `--set-env-vars`. `AUTH_PASSWORD=secretref:auth-password` hace que el contenedor reciba el valor del secreto, sin que aparezca en texto plano en la configuración de la app.
3. **La API** lee `AUTH_USER` y `AUTH_PASSWORD` con `os.getenv` en `app/main.py`, y compara con `secrets.compare_digest`.

Pasar el secreto por `env:` y usarlo como `$AUTH_PASSWORD` evita interpolarlo directamente en el script, y GitHub lo enmascara en los logs.

## 4. Valores por defecto y desarrollo local

Sin variables, la API usa `admin` / `12345678` (ver `app/main.py`). Es solo para local: en Azure el despliegue sobrescribe `AUTH_PASSWORD` con el secreto.

`/health` es público, `/tasks` requiere autenticación básica.

## 5. Comprobación de salud

El último paso del workflow obtiene el FQDN de la Container App y llama a `https://<fqdn>/health` hasta 6 veces, con 10 s de espera. Si no responde con éxito, el workflow falla. Requiere que la Container App tenga ingress externo.

## 6. Cosas a vigilar

- **Los ficheros `.env`** están excluidos en `.gitignore` y en `.dockerignore`, así que no llegan ni a git ni a la imagen publicada.
