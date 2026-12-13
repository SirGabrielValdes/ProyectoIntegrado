# SGR · Sistema de Gestión de Requerimientos

**Proyecto Integrado · Ilustre Municipalidad de La Serena · Etapa 3 y entrega final**

Aplicación web para el registro de la atención ciudadana en las delegaciones municipales de La Serena. Incluye:

- acceso por usuario o correo, con recuperación de contraseña mediante un código de 6 dígitos;
- seis mantenedores (CRUD);
- ingreso de atenciones con catálogos dependientes y contexto de delegación;
- permisos por rol, validados en el servidor;
- **Etapa 3:** trimestres de evaluación con metas por cargo, matriz de actividades con las reglas de puntaje de la Coordinación de Delegaciones, ausencias que ajustan las metas, tubo de trabajo con evidencias fotográficas, tres dashboards con semáforo y una API REST para la app móvil;
- **Entrega final:** metas por funcionario (ajuste personal sobre la meta del cargo), dashboard coordinador con ranking y alertas, cierre de compromisos con evidencia desde el celular, y app móvil en dos versiones: web app (`/app/`) y app nativa Expo (`app_movil/`) para adjuntar evidencias y crear compromisos.

Todas las pantallas usan un mismo template con la identidad visual institucional (Rojo Heráldico `#C41230`).

| | |
|---|---|
| **Versión de la entrega** | `v4.0.0-entrega-final`. La misma versión aparece en el pie de cada pantalla y se fija con la etiqueta Git de la entrega |
| **URL AWS** | `http://<IP-ELÁSTICA-O-DOMINIO>` ← *completar al desplegar (ver `docs/despliegue_aws.md`)* |
| **Acceso de evaluación** | Usuarios de prueba en `docs/roles_y_permisos.md`. La contraseña se entrega al docente por un canal privado |

## Integrantes

| Nombre | Rol en el equipo | Correo |
|---|---|---|
| [Nombre integrante 1] | [Rol] | [correo] |
| [Nombre integrante 2] | [Rol] | [correo] |
| [Nombre integrante 3] | [Rol] | [correo] |
| [Nombre integrante 4] | [Rol] | [correo] |

**Asignatura:** [Nombre de la asignatura] · **Docente:** [Nombre del docente] · **Sección:** [Sección]

---

## Requisitos

- Python 3.11 o superior (probado con 3.13)
- MySQL 8 o MariaDB 10.6 o superior en producción (probado con MariaDB 10.11). En desarrollo se usa SQLite sin configuración
- Navegador moderno (Chrome, Edge, Firefox o Safari)
- Para pruebas de interfaz y de estrés: `requirements-dev.txt` (Playwright, Locust)

## Tecnologías

| Capa | Tecnología |
|---|---|
| Backend | Django 5.2 (Python), plantillas del servidor |
| Base de datos | MySQL / MariaDB (PyMySQL); SQLite en desarrollo |
| Interfaz | HTML + CSS propio (template institucional), JavaScript sin framework, **SweetAlert2 11** (incluido localmente) |
| Exportación | openpyxl (Excel .xlsx) |
| Despliegue | AWS EC2 + nginx + gunicorn + systemd, RDS MySQL (o MariaDB en la EC2) |
| Pruebas | Django TestCase (funcionales), Playwright (interfaz), Locust (estrés) |

## Instalación local (recién clonado, sin configurar nada)

Requisito: **Python 3.11 o superior** ([python.org](https://www.python.org/downloads/)). En Windows, marque «Add Python to PATH» al instalarlo.

```bash
git clone https://github.com/SirGabrielValdes/ProyectoIntegrado.git
cd ProyectoIntegrado
```

Luego, **un solo paso**:

- **Windows:** doble clic en `iniciar.bat` (o ejecútelo en una terminal).
- **Linux / macOS:** `./iniciar.sh`

El script crea el entorno virtual, instala las dependencias, prepara la base de datos SQLite con datos de prueba y abre el servidor. Después ingrese en <http://127.0.0.1:8000>:

| Usuario | Contraseña | Rol |
|---|---|---|
| `superadmin` | `Serena.2026` | Superadministrador |
| `coordinador` | `Serena.2026` | Coordinador |
| `delegado` | `Serena.2026` | Delegado municipal |
| `funcionario` | `Serena.2026` | Funcionario (cargo Gestor Social) |
| `apoyo`, `servicios`, `funcionario2`, `planificacion` | `Serena.2026` | Funcionarios con otros cargos (ver `docs/roles_y_permisos.md`) |

Estas credenciales son de prueba. En AWS cámbielas con `SGR_CLAVE_DEMO`.

<details><summary>Pasos manuales (equivalentes al script)</summary>

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py cargar_datos_demo
python manage.py runserver
```
</details>

No se necesita archivo `.env` para trabajar localmente: sin él, el proyecto usa modo desarrollo y SQLite. Sin `EMAIL_HOST`, el código de recuperación de contraseña se muestra en la terminal donde corre el servidor. Para recibirlo por correo, copie `.env.example` a `.env` y complete la sección de correo.

## Etapa 3: documentación específica

| Tema | Documento |
|---|---|
| Tablero Kanban (GitHub Projects) y tarjetas de la entrega | [`docs/kanban.md`](docs/kanban.md) |
| Reglas de negocio de la matriz y su prueba | [`docs/reglas_matriz.md`](docs/reglas_matriz.md) |
| API REST para la app móvil y web app `/app/` | [`docs/api_movil.md`](docs/api_movil.md) |
| App móvil nativa (Expo): Expo Go y generación del .apk | [`app_movil/README.md`](app_movil/README.md) |
| Roles, permisos y cargos | [`docs/roles_y_permisos.md`](docs/roles_y_permisos.md) |

## Configuración

Toda la configuración se lee desde variables de entorno o desde el archivo `.env`. Plantillas sin secretos: `.env.example` (desarrollo local, opcional) y `deploy/env.produccion.example` (AWS).

| Variable | Descripción |
|---|---|
| `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS` | Seguridad y dominios de Django |
| `DB_ENGINE` (`mysql` o `sqlite`), `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | Base de datos |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `EMAIL_FROM` | SMTP para el código de recuperación (Amazon SES o Gmail) |
| `RECUPERACION_VIGENCIA_MINUTOS` (10), `RECUPERACION_ESPERA_REENVIO_SEG` (45), `RECUPERACION_MAX_INTENTOS` (5), `RECUPERACION_MAX_REENVIOS` (3), `RECUPERACION_MAX_SOLICITUDES_HORA` (3) | Límites de la recuperación. 10 min y 45 s son los valores referenciales del diseño |
| `LOGIN_MAX_INTENTOS` (5), `LOGIN_BLOQUEO_MINUTOS` (5), `SESSION_MINUTOS` (60) | Límites del acceso y duración de la sesión |
| `COOKIES_SEGURAS`, `FORZAR_HTTPS`, `HSTS_SEGUNDOS` | Endurecimiento cuando se sirve por HTTPS |
| `SGR_CLAVE_DEMO`, `SGR_VERSION` | Clave de los usuarios de prueba y versión mostrada |

## Despliegue en AWS

En una instancia EC2 Ubuntu 24.04 (con el puerto HTTP 80 abierto):

```bash
git clone https://github.com/SirGabrielValdes/ProyectoIntegrado.git
cd ProyectoIntegrado
sudo bash deploy/instalar_ec2.sh
```

El script pide su **correo personal** (donde llegará el código de recuperación de `superadmin`) y una cuenta **Gmail con contraseña de aplicación** para enviarlo. Lo demás lo hace solo: MariaDB, claves aleatorias, IP pública, datos de prueba, gunicorn y nginx. Al final muestra la URL, el usuario y la contraseña. Guía paso a paso y solución de problemas en **[`docs/despliegue_aws.md`](docs/despliegue_aws.md)**.

Para actualizar después: `sudo bash /opt/sgr/app/deploy/actualizar.sh`. `GET /salud/` verifica la aplicación y la base de datos.

## Base de datos

- **Migraciones:** `*/migrations/` (`python manage.py migrate`). Las de la Etapa 3 renumeran los códigos antiguos (`DEL01` → `DEL-00001`) y agregan los permisos nuevos a los roles existentes, por lo que una instalación en uso se actualiza sin perder datos.
- **Script SQL de referencia (MySQL):** [`docs/bd/esquema_mysql.sql`](docs/bd/esquema_mysql.sql).
- **Datos de prueba ficticios:** `python manage.py cargar_datos_demo [--atenciones N --vecinos N --actividades N]`. Carga 7 delegaciones, 4 roles, 10 usuarios con cargo, 12 ítems de la matriz (basados en el descriptor de funciones), tipos y sub atenciones, 12 organizaciones, el trimestre en curso (abierto) y el anterior con metas, 150 actividades, ausencias, 8 compromisos del tubo con fotos de evidencia, vecinos y atenciones.
- **Códigos automáticos:** los asigna el sistema con prefijo y correlativo de 5 dígitos (`DEL-`, `ROL-`, `ITM-`, `TAT-`, `SAT-`, `ORG-`, `ARE-`, `TRI-`, `GES-`/`SOC-` para las actividades y `TUB-` para los compromisos).

Modelo principal: `Delegacion`, `Rol` (permisos + alcance), `Usuario` (rol + delegaciones autorizadas), `Item`, `TipoAtencion`, `SubAtencion` (→ Tipo), `Vecino` (solicitante identificado por RUT), `Atencion` (vecino, tipo, sub atención, descripción, delegación, responsable, fecha) y `SolicitudRecuperacion` (código cifrado, vigencia, intentos y reenvíos). Etapa 3: `Trimestre`, `MetaTrimestre` (ítem × cargo), `Organizacion`, `Actividad` (puntaje y motivo), `Ausencia`, `AreaApoyo`, `Compromiso`, `HistorialCompromiso`, `Evidencia` y `TokenApi`.

## Roles y permisos

Cuatro roles definidos por el equipo: **Superadministrador**, **Coordinador**, **Delegado municipal** y **Funcionario**. Cada usuario ve solo los menús, módulos y acciones de su rol, y el servidor rechaza con 403 el acceso por URL a lo no autorizado. Matriz completa en **[`docs/roles_y_permisos.md`](docs/roles_y_permisos.md)**.

La cabecera muestra siempre el distintivo de la **delegación activa** (icono + código + nombre), el nombre del usuario y su rol. Con una delegación el contexto es fijo; con varias, el selector lista solo las autorizadas y advierte si hay cambios sin guardar.

## Estado de cada módulo

Leyenda: **Operativo** = funciona con persistencia real y está probado · **Simulado** = se comporta como el real pero sin efecto definitivo · **Pendiente** = plantilla navegable sin lógica de negocio. Una función simulada no acredita persistencia real.

| Módulo / función | Estado | Detalle |
|---|---|---|
| Login (usuario o correo), cierre de sesión, rutas protegidas | **Operativo** | Bloqueo temporal por intentos, cuenta y rol inactivos |
| Recuperar contraseña: solicitar código | **Operativo** | Respuesta genérica que no revela si el correo existe; límite por hora |
| Envío del correo con el código | **Operativo** con SMTP configurado / **Simulado** sin `EMAIL_HOST` | Sin SMTP el correo se escribe en el log del servidor |
| Validar código | **Operativo** | 6 dígitos; se puede pegar y navegar con el teclado; vigencia, intentos, reenvío con espera y código de un solo uso |
| Crear nueva contraseña | **Operativo** | Solo tras una verificación válida; política visible; invalida el código usado |
| CRUD Delegaciones, Roles, Usuarios, Ítems y metas, Tipo de Atención, Sub Atención | **Operativo** | Crear, consultar, listar, editar, eliminar y activar/desactivar, con reglas de integridad. Código automático, no editable |
| Usuarios nuevos | **Operativo** | Clave provisoria enviada por correo y cambio obligatorio en el primer ingreso (se ingresa la provisoria como «Contraseña actual»; todo cambio de clave pide la actual); botón «Reenviar clave provisoria» |
| Búsqueda, filtros, paginador y Exportar a Excel | **Operativo** | Filtrado mientras se escribe (sin botón Buscar), selector de 10/20/50/100 filas y exportación del filtro completo sin datos sensibles |
| Trimestres y metas | **Operativo** | Abrir, configurar y cerrar trimestres (solo uno abierto); grilla de metas por ítem y cargo |
| JJVV y organizaciones | **Operativo** | Juntas de vecinos y organizaciones funcionales por delegación |
| Matriz de actividades | **Operativo** | Reglas del correo de la Coordinación: nombre y teléfono, delegado como usuario, coordinaciones, 7 por día, cierre semanal y felicitaciones (ver `docs/reglas_matriz.md`) |
| Ausencias (pestaña del semáforo) | **Operativo** | Las ingresa el delegado y ajustan la meta automáticamente |
| Metas por funcionario | **Operativo** | El delegado (su delegación) o el coordinador (sus delegaciones) fija la meta de una persona por ítem y trimestre, con motivo. Reemplaza la del cargo solo para ella y se marca «Personalizada» en su dashboard |
| Dashboards coordinador, por delegación y por funcionario | **Operativo** | Cumplimiento automático con tope de 120 % por ítem y semáforo verde/amarillo/rojo. El del coordinador agrega ranking de delegaciones y alertas de funcionarios en rojo |
| Tubo de trabajo | **Operativo** | Tablero Ingresados → Pendientes → En proceso → Realizados (tarjetas arrastrables solo a la etapa siguiente, con confirmación; «Realizados» exige foto aprobada), historial, áreas de apoyo e indicadores. Se deriva desde actividades y atenciones |
| Evidencias fotográficas | **Operativo** | Carga desde la web o la app; el delegado aprueba o rechaza; «Realizado» exige una evidencia aprobada |
| API REST para la app móvil | **Operativo** | Token, listado, detalle, crear compromiso, avanzar etapa, cierre y carga de fotos (`docs/api_movil.md`) |
| Web app móvil `/app/` | **Operativo** | Funciona en el navegador del teléfono. Instalarla en la pantalla de inicio requiere HTTPS (dominio pendiente) |
| App móvil nativa (Expo) | **Operativo** en Expo Go | Mismas funciones que la web app, con cámara y galería. El `.apk` se genera con `eas build` (cuenta gratuita de Expo) |
| Ingreso de atención | **Operativo** | Vecino existente o nuevo (RUT validado), Tipo → Sub Atención dependiente, delegación, responsable y fecha automáticos, folio, sin doble envío |
| Listado y consulta de atenciones | **Operativo** | Alcance por delegación activa |
| Roles, permisos y contexto de delegación | **Operativo** | Validados en el servidor |
| Vecinos (mantenedor completo) | **Pendiente** (plantilla) | El solicitante sí se registra desde el ingreso de atención |
| Tipo de Gestión, Reportes, Auditoría | **Pendiente** (plantilla) | Navegación y visualización por rol. Sus botones informan «función pendiente» y no simulan éxito |

## Pruebas

| Tipo | Comando | Resultado | Evidencia |
|---|---|---|---|
| Funcionales (116 casos: acceso, recuperación, 6 CRUD, listados, perfiles, delegación, atención, 36 de la Etapa 3 y 9 de la entrega final: metas por funcionario, dashboard coordinador, API de la app y web app) | `python manage.py test tests` | 116/116 | — |
| Seguridad OWASP Top 10:2025 (56 casos: control de acceso e IDOR, CSRF, SSRF, configuración, cadena de suministro, criptografía, inyección SQL/XSS/fórmulas, subida de archivos, autenticación y cambio de clave, integridad, registro de eventos y condiciones excepcionales) | `python manage.py test tests.test_seguridad` | 56/56 | Incluidas en la matriz (172 casos en total) |
| Matriz de pruebas funcionales | `python pruebas/generar_matriz.py --responsable "Nombre"` | Genera la matriz | [`docs/pruebas/matriz_pruebas_funcionales.xlsx`](docs/pruebas/matriz_pruebas_funcionales.xlsx) / [`.md`](docs/pruebas/matriz_pruebas_funcionales.md) |
| Interfaz en navegador (19 casos: SweetAlert2, búsqueda en vivo, clave provisoria, matriz, tubo, arrastre de tarjetas, dashboards, metas por funcionario y web app móvil). Ejecutar sobre una base recién cargada con `cargar_datos_demo` | `python pruebas/e2e/pruebas_interfaz.py --url <url> --log <log-servidor>` | 19/19 | [`docs/pruebas/resultados_interfaz.md`](docs/pruebas/resultados_interfaz.md), capturas en [`docs/evidencias/`](docs/evidencias/) |
| Estrés (Locust, carga progresiva) | ver [`docs/pruebas/plan_pruebas_estres.md`](docs/pruebas/plan_pruebas_estres.md) | Ensayo local ejecutado; **AWS pendiente** | [`docs/pruebas/estres/`](docs/pruebas/estres/) |

Cada caso funcional registra requisito, módulo, precondiciones, pasos, resultado esperado y obtenido, estado, evidencia, responsable y fecha. Los defectos encontrados y su re-prueba están en el registro de defectos de `plan_pruebas_estres.md`. Las pruebas que dependen de AWS quedan como **pendientes justificadas**, no como aprobadas.

Lista de verificación de la entrega: **[`docs/lista_verificacion.md`](docs/lista_verificacion.md)** · Normas gráficas: **[`docs/normas_graficas.md`](docs/normas_graficas.md)**.

## Estructura

```
sgr/            configuración Django (settings por variables de entorno, urls)
core/           template, permisos, contexto de delegación, base CRUD, exportación, inicio, módulos pendientes
cuentas/        usuarios, roles, login y recuperación de contraseña
catalogos/      delegaciones, ítems y metas, tipos y sub atenciones
atenciones/     vecinos e ingreso/consulta de atenciones
matriz/         trimestres, metas, organizaciones, actividades, reglas de puntaje, ausencias, semáforo y dashboards
tubo/           tubo de trabajo, evidencias fotográficas, áreas de apoyo, API REST y web app móvil (/app/)
app_movil/      app móvil nativa (Expo / React Native)
templates/      pantallas (base institucional, acceso, CRUD, atención, errores)
static/         CSS institucional, JS (SweetAlert2, código, atención), logo y fuentes
tests/          pruebas funcionales automatizadas
pruebas/        matriz de pruebas, pruebas de interfaz (e2e) y de estrés
deploy/         scripts y configuración para AWS EC2 (nginx, gunicorn, systemd)
docs/           despliegue, roles, normas gráficas, BD, resultados y evidencias
```

## Entrega

Para fijar la versión entregada:

```bash
git tag -a entrega-final -m "Entrega final SGR" && git push origin entrega-final
```

y despliegue esa etiqueta en AWS con `actualizar.sh entrega-final`.
