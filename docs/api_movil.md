# API REST para la App Móvil (v1)

Base: `http://<servidor>/api/v1/` (o `https://` cuando exista dominio) · Formato: JSON · Código: `tubo/api.py`

La usan dos clientes con las mismas funciones:

- **Web app móvil (PWA)** en `http://<servidor>/app/` (código: `tubo/movil.py`, `templates/app/`, `static/app/`).
- **App nativa** Expo / React Native en la carpeta `app_movil/` (ver `app_movil/README.md`).

## Autenticación

1. La app pide un token con el usuario o correo y la clave del funcionario.
2. Las demás llamadas envían la cabecera `Authorization: Token <token>`.

- El token vence a los **30 días** y en la base solo se guarda su hash SHA-256.
- Tras 5 intentos fallidos se bloquea 5 minutos (respuesta 429).
- Las cuentas con **clave provisoria** deben cambiarla primero en el sitio web (respuesta 403).
- Cada llamada valida en el servidor el permiso del rol y las delegaciones autorizadas.

```http
POST /api/v1/token/
Content-Type: application/json

{"identificador": "funcionario", "clave": "********"}
```

```json
201 Created
{"token": "q1w2e3…", "expira": "2026-12-20T10:00:00-03:00",
 "usuario": {"nombre": "Fernanda Funcionaria", "rol": "Funcionario"}}
```

## Endpoints

| Método y ruta | Permiso | Descripción |
|---|---|---|
| `POST /api/v1/token/` | — | Emite un token (201). Errores: 400 (faltan datos), 401 (credenciales), 403 (cuenta inactiva o con clave provisoria), 429 (bloqueo) |
| `GET /api/v1/formulario/` | `tubo.ver` | Datos para la app: `puede_crear`, `puede_editar`, `usuario_id`, delegaciones autorizadas con sus responsables y áreas de apoyo activas |
| `GET /api/v1/compromisos/` | `tubo.ver` | Compromisos de sus delegaciones. Filtros: `?asignados=1` (solo los suyos) y `?estado=EN_PROCESO` |
| `POST /api/v1/compromisos/` | `tubo.crear` | **Crea un compromiso** (queda «Ingresado», con código TUB automático e historial). Ver ejemplo abajo |
| `GET /api/v1/compromisos/<id>/` | `tubo.ver` | Detalle con sus evidencias y el estado de revisión |
| `POST /api/v1/compromisos/<id>/evidencias/` | `tubo.editar` | Sube una foto (multipart: `foto` y `descripcion`). Queda **pendiente de revisión** del delegado, con origen «App móvil» |
| `POST /api/v1/compromisos/<id>/avanzar/` | `tubo.editar` | **Avanza una etapa** (Ingresado → Pendiente → En proceso → Realizado). Pasar a «Realizado» (**cierre**) exige al menos una evidencia aprobada; si no, 400 |

Cada compromiso incluye `siguiente` (`{"estado": "PENDIENTE", "texto": "Pendiente"}` o `null` si ya está realizado). El detalle agrega `descripcion`, `evidencias` y `tiene_evidencia_aprobada`.

### Crear compromiso

```http
POST /api/v1/compromisos/
Authorization: Token q1w2e3…
Content-Type: application/json

{"titulo": "Retiro de microbasural", "solicitante": "JJVV Las Compañías",
 "descripcion": "Esquina de calle Los Pinos", "delegacion": 1, "responsable": 7, "area_apoyo": 2}
```

- Obligatorios: `titulo` y `solicitante`.
- `delegacion` debe ser una de las autorizadas del usuario. Si tiene una sola, se usa esa.
- `responsable` debe ser un usuario activo de esa delegación. Si se omite, queda el propio usuario.
- `area_apoyo` y `descripcion` son opcionales.

Respuesta `201` con el compromiso. Si hay errores, `400` con el detalle por campo:

```json
{"error": "Revise los datos del compromiso.", "campos": {"titulo": "Indique el compromiso."}}
```

### Avanzar y cerrar

```bash
curl -X POST http://<servidor>/api/v1/compromisos/5/avanzar/ -H "Authorization: Token q1w2e3…"
```

Responde `200` con el compromiso actualizado y `mensaje` (por ejemplo «TUB-00005 pasó a «En proceso».»). El movimiento queda en el historial con el comentario «Movido desde la app móvil.».

### Subir evidencia

Ejemplo de carga de evidencia:

```bash
curl -X POST https://<servidor>/api/v1/compromisos/5/evidencias/ \
     -H "Authorization: Token q1w2e3…" \
     -F "foto=@poda.jpg" -F "descripcion=Poda terminada"
```

```json
201 Created
{"id": 12, "estado": "PENDIENTE", "mensaje": "Evidencia recibida; queda pendiente de revisión del delegado.",
 "compromiso": "/api/v1/compromisos/5/"}
```

Reglas de la foto: JPG, PNG o WEBP, máximo 8 MB y 40 megapíxeles, y una imagen real (se verifica con Pillow). Un compromiso ya realizado no admite nuevas evidencias.

## Códigos de respuesta

`200` OK · `201` creado · `400` datos inválidos · `401` sin token, token inválido o vencido · `403` sin permiso o cuenta no habilitada · `404` compromiso inexistente o de otra delegación · `429` demasiados intentos.

## Pruebas

- `tests/test_etapa3.py` → `ApiMovilTests` (token, listado por delegación, carga desde la app y casos de seguridad).
- `tests/test_entrega_final.py` → `ApiEntregaFinalTests` (formulario, crear compromiso, validaciones, avance y cierre desde la app) y `AppMovilWebTests` (PWA).
- `pruebas/e2e/pruebas_interfaz.py` → UI-19 (web app móvil en pantalla de 390 px).

## Web app móvil (PWA) y HTTPS

- Funciona en cualquier navegador del teléfono entrando a `http://<servidor>/app/`.
- Para **instalarla** como app («Agregar a pantalla de inicio» con ícono propio y modo sin barra del navegador), los navegadores exigen **HTTPS**.
- Mientras el municipio no tenga dominio ni certificado, se usa desde el navegador. En Android también se puede crear un acceso directo.
- Las fotos se comprimen en el teléfono (1600 px, JPEG 85 %) antes de subirlas.
- El service worker solo guarda la interfaz. La API nunca se guarda en caché, así que no hay datos viejos ni datos sensibles en el teléfono.
