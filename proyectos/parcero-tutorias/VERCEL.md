# Despliegue del frontend en Vercel

La web de Parcero (`proyectos/parcero-tutorias/web/`) se publica en Vercel y le habla a la API de Render. La configuración ya está en el repositorio:

- [`web/vercel.json`](web/vercel.json): build `node build.js`, salida `dist`.
- [`web/build.js`](web/build.js): copia `index.html`, `styles.css`, `app.js` y `abeja.js` a `dist/` y escribe `dist/config.js` con la variable `API_URL`.

## Antes de empezar

La API de Render ya debe responder en `https://TU-API.onrender.com/salud`. Cómo levantarla: «API en Render» en el [README](README.md).

## Pasos

1. En Vercel: **Add New → Project** e importa el repositorio `dev-velvet/Colmena`.
2. En **Configure Project**:
   - **Root Directory:** `proyectos/parcero-tutorias/web` (botón **Edit**).
   - **Framework Preset:** `Other`.
   - **Build Command** y **Output Directory:** déjalos como vienen. Vercel los toma de `web/vercel.json`.
3. En **Environment Variables** agrega, para Production y Preview:
   - `API_URL` = `https://TU-API.onrender.com` (sin `/` al final).
4. Pulsa **Deploy**. Vercel publica `main` como producción y cada rama o PR como preview.
5. En Render, cambia `CORS_ORIGIN` por la URL de Vercel (por ejemplo `https://colmena-tutorias.vercel.app`). Acepta varias separadas por coma. Las previews tienen otra URL: si las van a usar, agrégalas o deja `*`.

## Cómo saber que quedó bien

- `https://TU-WEB.vercel.app/config.js` muestra tu `API_URL`.
- En la cabecera, **API** y **Base de datos** salen en verde y el tablero carga datos.

`build.js` escribe `API_URL` al construir. Si cambias la variable, haz **Redeploy**.

## Probarlo en local antes de subir

```bash
cd proyectos/parcero-tutorias/web
API_URL=http://localhost:8080 node build.js
python -m http.server 5174 --directory dist
```

Con la API encendida en `http://localhost:8080`, abre `http://localhost:5174`.

## Si algo falla

| Síntoma | Causa | Arreglo |
|---|---|---|
| API y Base de datos en rojo; la consola dice CORS | `CORS_ORIGIN` no incluye la URL de Vercel | Agrégala en Render (se reinicia solo) |
| `config.js` trae `API_URL: ""` | Falta la variable o no se hizo Redeploy | Agrégala y haz Redeploy |
| La primera carga tarda cerca de un minuto | El plan gratis de Render se duerme sin tráfico | Espera y recarga |
| Un `.js` o `.css` da 404 | No está en la lista de `web/build.js` | Agrégalo (el CI lo detecta, ver [CI.md](CI.md)) |
