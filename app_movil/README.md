# SGR · App móvil nativa (Expo / React Native)

App para Android e iOS que usa la **API v1** del SGR (`/api/v1/`, autenticación con token).
Tiene las mismas funciones que la web app móvil (`/app/` del sitio):

| Pantalla | Qué hace |
|---|---|
| Ingresar | Dirección del servidor, usuario o correo y contraseña. El servidor queda guardado. |
| Compromisos | Filtros: asignados a mí, todos, en proceso, realizados. Deslizar hacia abajo para actualizar. |
| Detalle | Etapas del tubo, evidencias con su estado, **tomar foto o elegirla de la galería** y subirla, avanzar etapa y **cerrar el compromiso** (solo con evidencia aprobada por el delegado). |
| Nuevo | Crear compromiso: título, solicitante, detalle, delegación, responsable y área de apoyo. |

Las fotos se reducen a 1600 px por lado y se guardan como JPEG al 85 % antes de subirlas, para ahorrar datos móviles.

## Requisitos

- Node.js 20 o superior.
- En el teléfono: **Expo Go** (Play Store o App Store), versión compatible con **Expo SDK 58**.
- El teléfono debe poder llegar al servidor del SGR (la IP pública de EC2 o la IP del PC en la misma red Wi‑Fi).

## Probar en el teléfono con Expo Go

```bash
cd app_movil
npm install
npx expo start
```

1. Se muestra un **código QR** en la terminal.
2. En Android, abra Expo Go y escanee el QR. En iPhone, escanéelo con la cámara.
3. En la pantalla «Ingresar», escriba la dirección del servidor, por ejemplo `18.230.10.20` o `http://192.168.1.50:8000`.
   Si no escribe `http://`, se agrega solo.
4. Ingrese con un usuario del SGR, por ejemplo `funcionario` / `Serena.2026` de los datos de prueba.

Si el teléfono y el PC no están en la misma red, use `npx expo start --tunnel`.

## Generar el instalador .apk (Android)

Se necesita una cuenta gratuita en expo.dev.

```bash
npm install -g eas-cli
eas login
cd app_movil
eas build -p android --profile preview     # o: npm run apk
```

Al terminar, EAS entrega un enlace para descargar el `.apk` e instalarlo en el teléfono.
Puede que Android pida permitir «instalar apps de origen desconocido».

## Servidor sin HTTPS

El municipio aún no tiene dominio ni certificado, así que el servidor responde por `http://`.
La app lo permite de forma explícita:

- Android: `usesCleartextTraffic` en `app.json` (plugin `expo-build-properties`).
- iOS: `NSAllowsArbitraryLoads` en `app.json`.

Cuando exista un dominio con HTTPS, conviene quitar ambos ajustes y escribir `https://…` en «Servidor».

## Estructura

```
app_movil/
├── App.js              navegación, cabecera, pestañas y botón «atrás» de Android
├── app.json            nombre, íconos, permisos de cámara y galería, HTTP sin cifrar
├── eas.json            perfiles de compilación (preview = .apk)
├── assets/             íconos y logo de La Serena
└── src/
    ├── api.js          cliente de la API (token guardado en AsyncStorage)
    ├── tema.js         colores institucionales y formato de fecha
    ├── ui.js           botones, campos, selector, chips de estado
    └── pantallas/      Ingreso, Lista, Detalle, Nuevo
```
