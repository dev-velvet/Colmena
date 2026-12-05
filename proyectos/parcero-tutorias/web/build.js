const fs = require("fs");
const path = require("path");

const origen = __dirname;
const destino = path.join(__dirname, "dist");

fs.rmSync(destino, { recursive: true, force: true });
fs.mkdirSync(destino, { recursive: true });

for (const archivo of ["index.html", "styles.css", "app.js", "abeja.js"]) {
  fs.copyFileSync(path.join(origen, archivo), path.join(destino, archivo));
}

const apiUrl = (process.env.API_URL || "").trim().replace(/\/+$/, "");
const version = (process.env.VERCEL_GIT_COMMIT_SHA || "local").slice(0, 7);

fs.writeFileSync(
  path.join(destino, "config.js"),
  `window.CONFIG = ${JSON.stringify({ API_URL: apiUrl, VERSION: version }, null, 2)};\n`
);

if (!apiUrl) {
  console.warn("[aviso] Falta la variable API_URL en Vercel; la web usara rutas relativas.");
} else {
  console.log(`Frontend listo en dist/ · API_URL=${apiUrl} · version=${version}`);
}
