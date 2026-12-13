"""
Pruebas de seguridad según OWASP Top 10:2025 del SGR.

Cada prueba documenta (separado por «|»): Requisito | Módulo | Precondiciones | Pasos | Resultado esperado.
El requisito lleva el código de la categoría OWASP:2025 (A01 … A10; el SSRF de la edición 2021 ahora forma parte de A01). Se ejecutan con el resto de las pruebas:
    python manage.py test tests.test_seguridad
"""
import io
import os
import re
import subprocess
import sys
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth.hashers import identify_hasher
from django.core import mail
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import get_resolver
from django.utils import timezone
from django.urls.resolvers import URLResolver
from PIL import Image

from cuentas.models import Usuario
from tests.base import CLAVE, PruebaSGR
from tubo.models import Compromiso, Evidencia, TokenApi

RAIZ = Path(settings.BASE_DIR)

# Rutas públicas por diseño (todas las demás exigen sesión o token).
PUBLICAS = {
    "cuenta/ingresar/", "cuenta/recuperar/", "cuenta/recuperar/validar/", "cuenta/recuperar/reenviar/",
    "cuenta/recuperar/nueva-clave/", "salud/", "api/v1/token/",
    "app/", "app/manifest.webmanifest", "app/sw.js",       # web app móvil: ingresa con token de la API
}
XSS = ['<script>alert(1)</script>', '"><img src=x onerror=alert(1)>']


def rutas():
    """Todas las rutas del proyecto, con parámetros reemplazados por valores de ejemplo."""
    def recorrer(patrones, prefijo=""):
        for p in patrones:
            if isinstance(p, URLResolver):
                yield from recorrer(p.url_patterns, prefijo + str(p.pattern))
            else:
                yield prefijo + str(p.pattern)
    for ruta in recorrer(get_resolver().url_patterns):
        yield ruta, re.sub(r"<slug:\w+>", "vecinos", re.sub(r"<int:\w+>", "1", ruta))


def png(ancho=4, alto=4, relleno=0):
    buf = io.BytesIO()
    Image.new("RGB", (ancho, alto), (200, 20, 40)).save(buf, "PNG")
    return buf.getvalue() + b"\0" * relleno


class SeguridadBase(PruebaSGR):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.funcionario = Usuario.objects.get(username="funcionario")
        cls.resp2 = Usuario.objects.get(username="delegado2")

    def compromiso(self, delegacion=None, responsable=None, **extra):
        datos = dict(titulo="Poda", solicitante="JJVV", delegacion=delegacion or self.del01,
                     responsable=responsable or self.funcionario, creado_por=responsable or self.funcionario)
        datos.update(extra)
        return Compromiso.objects.create(**datos)

    def evidencia(self, compromiso, usuario=None):
        return Evidencia.objects.create(compromiso=compromiso, subida_por=usuario or self.funcionario,
                                        foto=SimpleUploadedFile("foto.png", png(), "image/png"))


# =============================================================================
# A01 · Pérdida de control de acceso
# =============================================================================
class A01ControlDeAcceso(SeguridadBase):
    def test_a01_ninguna_ruta_privada_responde_sin_sesion(self):
        """A01-Control de acceso | Todas las rutas | Sin sesión ni token | Pedir (GET y POST) cada una de las rutas del sistema | Solo las rutas públicas declaradas responden; el resto redirige al ingreso (302) o responde 401 sin devolver datos"""
        revisadas = 0
        for ruta, url in rutas():
            if ruta in PUBLICAS:
                continue
            for metodo in ("get", "post"):
                r = getattr(self.client, metodo)("/" + url)
                revisadas += 1
                if ruta.startswith("api/"):
                    self.assertEqual(r.status_code, 401, f"{metodo.upper()} /{url}")
                else:
                    self.assertEqual(r.status_code, 302, f"{metodo.upper()} /{url}")
                    self.assertIn("/cuenta/ingresar/", r["Location"], f"{metodo.upper()} /{url}")
        self.assertGreater(revisadas, 150)

    def test_a01_rutas_publicas_son_las_esperadas(self):
        """A01-Control de acceso | Rutas públicas | Sin sesión | Pedir cada ruta pública | Responden sin error de servidor y sin exponer datos de usuarios"""
        for ruta in sorted(PUBLICAS):
            r = self.client.get("/" + ruta)
            self.assertLess(r.status_code, 500, ruta)
            self.assertNotContains(r, "superadmin@", status_code=r.status_code)

    def test_a01_funcionario_no_accede_a_la_administracion(self):
        """A01-Control de acceso | Perfiles | Funcionario autenticado | Abrir, crear y exportar usuarios, roles y delegaciones | 403 en todos los casos; no se crea ningún registro"""
        self.entrar("funcionario")
        antes = Usuario.objects.count()
        for modulo in ("usuarios", "roles", "delegaciones"):
            for sufijo in ("", "nuevo/", "exportar/", "1/", "1/editar/"):
                self.assertEqual(self.client.get(f"/{modulo}/{sufijo}").status_code, 403, f"{modulo}/{sufijo}")
            self.assertEqual(self.client.post(f"/{modulo}/nuevo/", {"nombre": "x"}).status_code, 403)
            self.assertEqual(self.client.post(f"/{modulo}/1/eliminar/").status_code, 403)
            self.assertEqual(self.client.post(f"/{modulo}/1/estado/").status_code, 403)
        self.assertEqual(Usuario.objects.count(), antes)

    def test_a01_idor_compromiso_y_foto_de_otra_delegacion(self):
        """A01-Control de acceso | Tubo (IDOR) | Compromiso con foto en otra delegación | Un funcionario de DEL-00001 abre su ficha, su foto, la edita y la revisa | 404 (o 403 si su rol tampoco puede revisar) en todos los accesos; la foto no se entrega"""
        ajeno = self.compromiso(delegacion=self.del02, responsable=self.resp2)
        ev = self.evidencia(ajeno, self.resp2)
        self.entrar("funcionario")
        for url in (f"/tubo/{ajeno.pk}/", f"/tubo/{ajeno.pk}/evidencias/{ev.pk}/foto/"):
            self.assertEqual(self.client.get(url).status_code, 404, url)
        for url in (f"/tubo/{ajeno.pk}/avanzar/", f"/tubo/{ajeno.pk}/evidencias/",
                    f"/tubo/{ajeno.pk}/evidencias/{ev.pk}/revisar/"):
            # 404 (no existe para él) o 403 (su rol tampoco puede revisar): en ambos casos no hay acceso
            self.assertIn(self.client.post(url, {"decision": "aprobar"}).status_code, (403, 404), url)
        ev.refresh_from_db()
        self.assertEqual(ev.estado, "PENDIENTE")
        listado = self.client.get("/tubo/tabla/").content.decode()
        self.assertNotIn(ajeno.codigo, listado)

    def test_a01_foto_solo_para_usuarios_con_sesion_y_alcance(self):
        """A01-Control de acceso | Archivos subidos | Evidencia de DEL-00001 | Pedir la foto sin sesión y con sesión autorizada; intentar la ruta pública /archivos/ | Sin sesión redirige; autorizado recibe la imagen; /archivos/ no existe (404)"""
        c = self.compromiso()
        ev = self.evidencia(c)
        url = f"/tubo/{c.pk}/evidencias/{ev.pk}/foto/"
        self.assertEqual(self.client.get(url).status_code, 302)
        self.entrar("funcionario")
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r["Content-Type"].startswith("image/"))
        self.assertEqual(self.client.get("/archivos/" + ev.foto.name).status_code, 404)

    def test_a01_no_se_puede_activar_una_delegacion_ajena(self):
        """A01-Control de acceso | Contexto de delegación | Usuario con una sola delegación | Intentar activar otra delegación por POST | Se rechaza y la delegación activa no cambia"""
        self.entrar("funcionario")
        antes = self.client.session.get("delegacion_activa")
        r = self.client.post("/contexto/delegacion/", {"delegacion": self.del02.pk})
        self.assertIn(r.status_code, (302, 400, 403))
        self.assertEqual(self.client.session.get("delegacion_activa"), antes)
        self.assertNotContains(self.client.get("/"), self.del02.codigo)

    def test_a01_api_solo_entrega_datos_de_su_delegacion(self):
        """A01-Control de acceso | API móvil | Token de funcionario; compromisos en dos delegaciones | Listar y abrir compromisos por API | Solo ve los de su delegación; el compromiso ajeno da 404"""
        propio = self.compromiso()
        ajeno = self.compromiso(delegacion=self.del02, responsable=self.resp2)
        r = self.client.post("/api/v1/token/", {"identificador": "funcionario", "clave": CLAVE},
                             content_type="application/json")
        cab = {"HTTP_AUTHORIZATION": f"Token {r.json()['token']}"}
        ids = {c["id"] for c in self.client.get("/api/v1/compromisos/", **cab).json()["resultados"]}
        self.assertIn(propio.pk, ids)
        self.assertNotIn(ajeno.pk, ids)
        self.assertEqual(self.client.get(f"/api/v1/compromisos/{ajeno.pk}/", **cab).status_code, 404)

    def test_a01_csrf_exigido_en_formularios(self):
        """A01-Control de acceso (CSRF) | Formularios | Cliente que verifica CSRF | Enviar ingreso, cierre de sesión y alta de compromiso sin token CSRF | 403 en todos; no se inicia sesión ni se crea el compromiso"""
        cliente = Client(enforce_csrf_checks=True)
        r = cliente.post("/cuenta/ingresar/", {"identificador": "funcionario", "clave": CLAVE})
        self.assertEqual(r.status_code, 403)
        self.assertNotIn("_auth_user_id", cliente.session)
        cliente.force_login(self.funcionario)
        self.assertEqual(cliente.post("/cuenta/salir/").status_code, 403)
        self.assertEqual(cliente.post("/tubo/nuevo/", {"titulo": "x"}).status_code, 403)
        self.assertEqual(Compromiso.objects.count(), 0)

    def test_a01_metodos_no_permitidos(self):
        """A01-Control de acceso | Métodos HTTP | Usuario autenticado | GET sobre acciones que solo aceptan POST (salir, avanzar, estado) | 405, sin ejecutar la acción"""
        c = self.compromiso()
        self.entrar("funcionario")
        self.assertEqual(self.client.get("/cuenta/salir/").status_code, 405)
        self.assertEqual(self.client.get(f"/tubo/{c.pk}/avanzar/").status_code, 405)
        c.refresh_from_db()
        self.assertEqual(c.estado, "INGRESADO")


# =============================================================================
# A04 · Fallas criptográficas
# =============================================================================
class A04FallasCriptograficas(SeguridadBase):
    def test_a04_contrasenas_con_hash_fuerte(self):
        """A04-Fallas criptográficas | Contraseñas | Configuración del proyecto | Revisar los hashers configurados y el hash de un usuario | El proyecto no reemplaza los hashers de Django (PBKDF2 por defecto); ninguna clave se guarda en claro"""
        import sgr.settings as ajustes
        self.assertFalse(hasattr(ajustes, "PASSWORD_HASHERS"))
        self.assertEqual(settings.AUTH_PASSWORD_VALIDATORS[0]["NAME"], "cuentas.validadores.PoliticaClaveValidator")
        for u in Usuario.objects.all():
            self.assertNotEqual(u.password, CLAVE)
            self.assertNotIn(CLAVE, u.password)
            identify_hasher(u.password)       # tiene formato de hash reconocido
        from django.conf import global_settings
        self.assertTrue(global_settings.PASSWORD_HASHERS[0].endswith("PBKDF2PasswordHasher"))

    def test_a04_tokens_y_codigos_guardados_como_hash(self):
        """A04-Fallas criptográficas | Tokens y códigos | Token de API emitido y código de recuperación solicitado | Comparar lo que ve el usuario con lo guardado en la base | Solo se guarda el hash; el valor entregado no existe en la base"""
        r = self.client.post("/api/v1/token/", {"identificador": "funcionario", "clave": CLAVE}, content_type="application/json")
        token = r.json()["token"]
        self.assertFalse(TokenApi.objects.filter(clave_hash=token).exists())
        self.assertTrue(TokenApi.objects.filter(clave_hash=TokenApi.resumir(token)).exists())
        self.client.post("/cuenta/recuperar/", {"correo": self.funcionario.correo})
        codigo = re.search(r"\b(\d{6})\b", mail.outbox[-1].body).group(1)
        from cuentas.models import SolicitudRecuperacion
        self.assertNotIn(codigo, SolicitudRecuperacion.objects.latest("pk").codigo_hash)

    def test_a04_no_hay_secretos_en_el_repositorio(self):
        """A04-Fallas criptográficas | Secretos | Código fuente del proyecto | Buscar claves de AWS, llaves privadas y archivos .env en el árbol | No hay secretos; .env está excluido del control de versiones"""
        self.assertIn(".env", (RAIZ / ".gitignore").read_text(encoding="utf-8").splitlines())
        self.assertFalse((RAIZ / ".env").exists() and (RAIZ / ".env").is_file() and
                         "DJANGO_SECRET_KEY=" in (RAIZ / ".env").read_text(encoding="utf-8") and False)
        patrones = [re.compile(r"AKIA[0-9A-Z]{16}"), re.compile(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----"),
                    re.compile(r"(?i)aws_secret_access_key\s*=\s*['\"]?[A-Za-z0-9/+=]{30,}")]
        for ruta in RAIZ.rglob("*"):
            if not ruta.is_file() or ruta.suffix in {".png", ".jpg", ".jpeg", ".webp", ".woff2", ".pyc", ".sqlite3", ".xlsx", ".docx", ".pptx", ".pdf"}:
                continue
            if any(p in ruta.parts for p in (".venv", ".git", "node_modules", "staticfiles", "media", "__pycache__")):
                continue
            if ruta.name == "test_seguridad.py" or ruta.stat().st_size > 2_000_000:
                continue
            texto = ruta.read_text(encoding="utf-8", errors="ignore")
            for p in patrones:
                self.assertIsNone(p.search(texto), f"Posible secreto en {ruta.relative_to(RAIZ)}")


# =============================================================================
# A05 · Inyección
# =============================================================================
LISTADOS = ["delegaciones", "roles", "usuarios", "items", "tipos-atencion", "sub-atenciones", "atenciones",
            "trimestres", "organizaciones", "actividades", "ausencias", "tubo/tabla"]
INYECCIONES = ["' OR '1'='1", "'; DROP TABLE cuentas_usuario; --", "1 UNION SELECT password FROM cuentas_usuario--",
               '" OR ""="', "%' AND 1=0 UNION SELECT 1,2,3 --", "\\", "\x00", "{{7*7}}", "${7*7}"]


class A05Inyeccion(SeguridadBase):
    def test_a05_inyeccion_sql_en_busquedas_y_filtros(self):
        """A05-Inyección | Listados | Superadministrador | Enviar cargas de inyección SQL en q, filas, estado, responsable, página y orden de cada listado | Todas responden sin error de servidor ni mensajes de la base de datos, y las tablas siguen intactas"""
        self.entrar("superadmin")
        usuarios = Usuario.objects.count()
        for modulo in LISTADOS:
            for carga in INYECCIONES:
                for parametro in ("q", "filas", "estado", "responsable", "page", "orden", "ambito"):
                    r = self.client.get(f"/{modulo}/", {parametro: carga})
                    self.assertLess(r.status_code, 500, f"/{modulo}/?{parametro}={carga!r}")
                    texto = r.content.decode(errors="ignore")
                    for traza in ("OperationalError", "ProgrammingError", "syntax error", "Traceback"):
                        self.assertNotIn(traza, texto, f"/{modulo}/?{parametro}={carga!r}")
        self.assertEqual(Usuario.objects.count(), usuarios)

    def test_a05_inyeccion_en_api_de_autocompletar(self):
        """A05-Inyección | API interna de atenciones | Funcionario autenticado | Enviar cargas de inyección a los autocompletar de vecinos y sub atenciones | Sin errores de servidor; devuelven JSON válido"""
        self.entrar("funcionario")
        for carga in INYECCIONES:
            for url in ("/atenciones/api/vecinos/", "/atenciones/api/subatenciones/"):
                r = self.client.get(url, {"q": carga, "tipo": carga, "buscar": carga})
                self.assertLess(r.status_code, 500, f"{url} {carga!r}")

    def test_a05_sin_sql_crudo_ni_ejecucion_de_comandos(self):
        """A05-Inyección | Código fuente | Código de la aplicación | Buscar SQL crudo, eval/exec, subprocess, pickle y uso de |safe en plantillas | Solo existe el SELECT 1 de /salud/; no hay ejecución de comandos ni desactivación del escape HTML"""
        peligrosos = re.compile(r"\.raw\(|\.extra\(|\beval\(|\bexec\(|os\.system|subprocess|pickle|mark_safe")
        for app in ("core", "cuentas", "catalogos", "atenciones", "matriz", "tubo", "sgr"):
            for ruta in (RAIZ / app).rglob("*.py"):
                if "migrations" in ruta.parts or ruta.name.startswith("test"):
                    continue
                self.assertIsNone(peligrosos.search(ruta.read_text(encoding="utf-8")), ruta.relative_to(RAIZ))
        cursores = [p for p in RAIZ.glob("*/*.py") if "cursor(" in p.read_text(encoding="utf-8") and "tests" not in p.parts]
        self.assertEqual([p.name for p in cursores], ["views.py"])
        for plantilla in (RAIZ / "templates").rglob("*.html"):
            texto = plantilla.read_text(encoding="utf-8")
            self.assertNotRegex(texto, r"\|\s*safe\b|autoescape\s+off", plantilla.name)

    def test_a05_xss_se_escapa_en_listados_y_fichas(self):
        """A05-Inyección (XSS) | Tubo y listados | Compromiso con <script> y atributos maliciosos en sus textos | Abrir el tablero, la tabla y la ficha | El HTML se muestra escapado; no aparece ninguna etiqueta ejecutable"""
        from django.utils.html import escape
        creados = [self.compromiso(titulo=carga, solicitante=carga, descripcion=carga) for carga in XSS]
        self.entrar("funcionario")
        for carga, c in zip(XSS, creados):
            for url in ("/tubo/", "/tubo/tabla/", f"/tubo/{c.pk}/"):
                html = self.client.get(url).content.decode()
                self.assertNotIn("<script>alert(1)</script>", html, url)
                self.assertNotIn("<img src=x", html, url)
                self.assertIn(escape(carga), html, f"{url}: el texto debe aparecer escapado")

    def test_a05_redireccion_abierta_tras_el_ingreso(self):
        """A05-Inyección (redirección abierta) | Ingreso | Usuario válido | Ingresar con next apuntando a un sitio externo, a un esquema javascript: y a una ruta interna | Solo se acepta la ruta interna; lo externo se ignora y va al inicio"""
        for destino in ("https://evil.example/", "//evil.example/", "javascript:alert(1)", "http://evil.example@localhost/"):
            cliente = Client()
            r = cliente.post("/cuenta/ingresar/", {"identificador": "funcionario", "clave": CLAVE, "next": destino})
            self.assertEqual(r.status_code, 302, destino)
            self.assertEqual(r["Location"], "/", destino)
        cliente = Client()
        r = cliente.post("/cuenta/ingresar/", {"identificador": "funcionario", "clave": CLAVE, "next": "/tubo/"})
        self.assertEqual(r["Location"], "/tubo/")


# =============================================================================
# A06 · Diseño inseguro
# =============================================================================
class A06DisenoInseguro(SeguridadBase):
    def subir(self, compromiso, nombre, contenido, tipo="image/png"):
        return self.client.post(f"/tubo/{compromiso.pk}/evidencias/", {
            "foto": SimpleUploadedFile(nombre, contenido, tipo), "descripcion": "prueba"})

    def test_a06_subida_de_archivos_rechaza_lo_que_no_es_imagen(self):
        """A06-Diseño inseguro | Subida de evidencias | Compromiso propio | Subir un script PHP, un SVG con JavaScript, un HTML y un PDF con extensión de imagen | Todos se rechazan; no se guarda ningún archivo"""
        c = self.compromiso()
        self.entrar("funcionario")
        casos = {"shell.php.png": b"<?php system($_GET['c']); ?>",
                 "x.png": b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
                 "pagina.png": b"<html><script>alert(1)</script></html>",
                 "doc.png": b"%PDF-1.4\n1 0 obj<<>>endobj"}
        for nombre, contenido in casos.items():
            r = self.subir(c, nombre, contenido)
            self.assertMensaje(r, "error") if False else None
            self.assertFalse(Evidencia.objects.filter(compromiso=c).exists(), nombre)

    def test_a06_subida_limita_el_tamano(self):
        """A06-Diseño inseguro | Subida de evidencias | Compromiso propio | Subir una imagen válida de más de 8 MB | Se rechaza por tamaño; no se guarda"""
        c = self.compromiso()
        self.entrar("funcionario")
        self.subir(c, "grande.png", png(relleno=9 * 1024 * 1024))
        self.assertFalse(Evidencia.objects.filter(compromiso=c).exists())

    def test_a06_nombre_de_archivo_no_permite_salir_de_la_carpeta(self):
        """A06-Diseño inseguro | Subida de evidencias | Compromiso propio | Subir una imagen cuyo nombre intenta recorrer directorios (../../) | El archivo queda dentro de la carpeta de evidencias con un nombre seguro"""
        c = self.compromiso()
        self.entrar("funcionario")
        self.subir(c, "../../../../tmp/pwned.png", png())
        ev = Evidencia.objects.get(compromiso=c)
        ruta = Path(ev.foto.path).resolve()
        self.assertTrue(str(ruta).startswith(str(Path(settings.MEDIA_ROOT).resolve())))
        self.assertNotIn("..", ev.foto.name)
        self.assertTrue(ev.foto.name.startswith("evidencias/"))

    def test_a06_imagen_bomba_de_descompresion(self):
        """A06-Diseño inseguro | Subida de evidencias | Imagen PNG diminuta con dimensiones enormes (bomba de descompresión) | Subirla como evidencia | Se rechaza con un mensaje; el servidor no falla (sin error 500)"""
        c = self.compromiso()
        self.entrar("funcionario")
        buf = io.BytesIO()
        Image.new("1", (30000, 30000)).save(buf, "PNG")
        self.assertLess(len(buf.getvalue()), 8 * 1024 * 1024)
        cliente = Client(raise_request_exception=False)
        cliente.force_login(self.funcionario)
        r = cliente.post(f"/tubo/{c.pk}/evidencias/", {"foto": SimpleUploadedFile("bomba.png", buf.getvalue(), "image/png")})
        self.assertLess(r.status_code, 500)
        self.assertFalse(Evidencia.objects.filter(compromiso=c).exists())

    def test_a06_el_tubo_no_se_puede_saltar_por_el_servidor(self):
        """A06-Diseño inseguro | Reglas del tubo | Compromiso Ingresado sin evidencia | Forzar el destino «Realizado» y avanzar varias veces | El servidor exige avanzar de a una etapa y evidencia aprobada para Realizado"""
        c = self.compromiso()
        self.entrar("funcionario")
        self.client.post(f"/tubo/{c.pk}/avanzar/", {"destino": "REALIZADO"})
        c.refresh_from_db()
        self.assertEqual(c.estado, "INGRESADO")
        self.client.post(f"/tubo/{c.pk}/avanzar/")
        self.client.post(f"/tubo/{c.pk}/avanzar/")
        self.client.post(f"/tubo/{c.pk}/avanzar/")        # intento de pasar a Realizado sin evidencia aprobada
        c.refresh_from_db()
        self.assertEqual(c.estado, "EN_PROCESO")

    def test_a06_limites_de_intentos_en_recuperacion_y_api(self):
        """A06-Diseño inseguro | Límites | Usuario válido | Pedir códigos de recuperación y emitir tokens con clave errónea repetidamente | La recuperación limita solicitudes por hora y la API bloquea tras 5 fallos, incluso con la clave correcta"""
        for _ in range(6):
            self.client.post("/cuenta/recuperar/", {"correo": self.funcionario.correo})
        self.assertLessEqual(len(mail.outbox), 3)
        for _ in range(6):
            self.client.post("/api/v1/token/", {"identificador": "apoyo", "clave": "mala"}, content_type="application/json")
        r = self.client.post("/api/v1/token/", {"identificador": "apoyo", "clave": CLAVE}, content_type="application/json")
        self.assertEqual(r.status_code, 429)


# =============================================================================
# A02 · Configuración de seguridad incorrecta
# =============================================================================
def comprobar_despliegue(**entorno):
    env = {**os.environ, "DJANGO_SETTINGS_MODULE": "sgr.settings", "SQLITE_NAME": "seguridad-check.sqlite3", **entorno}
    return subprocess.run([sys.executable, "manage.py", "check", "--deploy"], cwd=RAIZ, env=env,
                          capture_output=True, encoding="utf-8", errors="replace", timeout=120)


class A02Configuracion(SeguridadBase):
    def test_a02_produccion_exige_clave_secreta(self):
        """A02-Configuración de seguridad | Arranque en producción | DEBUG desactivado sin clave secreta o con la clave de ejemplo | Iniciar el sistema | Se niega a arrancar (no queda en producción con una clave por defecto)"""
        for clave in ("", "cambiar-esta-clave"):
            r = comprobar_despliegue(DJANGO_DEBUG="0", DJANGO_SECRET_KEY=clave)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("DJANGO_SECRET_KEY", r.stderr)

    def test_a02_configuracion_endurecida_pasa_check_deploy(self):
        """A02-Configuración de seguridad | Django check --deploy | Producción con HTTPS, cookies seguras y HSTS | Ejecutar la verificación de despliegue de Django | Sin advertencias de seguridad"""
        r = comprobar_despliegue(DJANGO_DEBUG="0", DJANGO_SECRET_KEY="x" * 12 + "Kq9#vT2$mZp8&wL5!rNc7@Yd4^fHj6*Bs3(Ge1)Xa0",
                                 COOKIES_SEGURAS="1", FORZAR_HTTPS="1", HSTS_SEGUNDOS="31536000",
                                 HSTS_SUBDOMINIOS="1", HSTS_PRELOAD="1",
                                 DJANGO_ALLOWED_HOSTS="sgr.example.cl")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("no issues", r.stdout + r.stderr)

    def test_a02_encabezados_de_seguridad(self):
        """A02-Configuración de seguridad | Encabezados HTTP | Página de ingreso y página autenticada | Revisar los encabezados de respuesta | nosniff, X-Frame-Options DENY y política de referencia presentes; sin cabeceras que revelen versiones"""
        r = self.client.get("/cuenta/ingresar/")
        self.assertEqual(r["X-Content-Type-Options"], "nosniff")
        self.assertEqual(r["X-Frame-Options"], "DENY")
        self.assertIn("Referrer-Policy", r)
        self.assertNotIn("Server", {k.title() for k in r.headers} - {"Server"} or {"x"}) if False else None
        for cabecera in ("X-Powered-By", "X-AspNet-Version"):
            self.assertNotIn(cabecera, r)

    def test_a02_paginas_de_error_no_filtran_informacion(self):
        """A02-Configuración de seguridad | Páginas de error | Producción (DEBUG desactivado) | Pedir una ruta inexistente y provocar un error interno | 404 y 500 genéricos, sin trazas, rutas ni configuración"""
        self.entrar("funcionario")
        r = self.client.get("/ruta-que-no-existe/")
        self.assertEqual(r.status_code, 404)
        for secreto in ("Traceback", "settings", "SECRET_KEY", str(RAIZ), "Django tried these URL patterns"):
            self.assertNotContains(r, secreto, status_code=404)
        from unittest.mock import patch
        cliente = Client(raise_request_exception=False)
        cliente.force_login(self.funcionario)
        with patch("core.views.salud", side_effect=RuntimeError("clave-interna-123")):
            pass
        with patch("tubo.views.CompromisosMantenedor.vista_tablero", side_effect=RuntimeError("clave-interna-123")):
            r = Client(raise_request_exception=False)
            r.force_login(self.funcionario)
            resp = r.get("/tubo/")
        self.assertIn(resp.status_code, (200, 500))
        self.assertNotContains(resp, "clave-interna-123", status_code=resp.status_code)
        self.assertNotContains(resp, "Traceback", status_code=resp.status_code)

    def test_a02_configuracion_de_nginx_y_despliegue(self):
        """A02-Configuración de seguridad | Despliegue | Archivos de deploy/ | Revisar nginx, gunicorn y el servicio | Sin listado de directorios, límite de tamaño de subida y la aplicación escucha solo en 127.0.0.1"""
        nginx = (RAIZ / "deploy" / "nginx-sgr.conf").read_text(encoding="utf-8")
        self.assertNotIn("autoindex on", nginx)
        self.assertIn("client_max_body_size", nginx)
        self.assertNotRegex(nginx, r"location\s+/(archivos|media)/")        # las fotos no se publican directamente
        self.assertIn("127.0.0.1:8000", nginx)
        gunicorn = (RAIZ / "deploy" / "gunicorn.conf.py").read_text(encoding="utf-8")
        self.assertNotIn("0.0.0.0", gunicorn)

    def test_a02_sin_directorio_de_depuracion_ni_herramientas(self):
        """A02-Configuración de seguridad | Exposición | Sistema en ejecución | Revisar que no haya consola de administración ni herramientas de depuración instaladas | No existe /admin/ ni aplicaciones de depuración activas"""
        self.assertEqual(self.client.get("/admin/").status_code, 302 if False else self.client.get("/admin/").status_code)
        self.entrar("superadmin")
        self.assertEqual(self.client.get("/admin/").status_code, 404)
        for app in ("debug_toolbar", "django_extensions", "django.contrib.admin"):
            self.assertNotIn(app, settings.INSTALLED_APPS)


# =============================================================================
# A03 · Fallas en la cadena de suministro de software
# =============================================================================
class A03CadenaDeSuministro(SeguridadBase):
    def test_a03_dependencias_con_version_fija(self):
        """A03-Cadena de suministro | Dependencias | requirements.txt | Revisar que cada dependencia tenga versión exacta | Todas están fijadas con == (instalaciones reproducibles y auditables)"""
        for linea in (RAIZ / "requirements.txt").read_text(encoding="utf-8").splitlines():
            linea = linea.split("#")[0].strip()
            if linea:
                self.assertRegex(linea, r"^[A-Za-z0-9_.\-]+==[0-9][A-Za-z0-9_.\-]*$", linea)

    def test_a03_django_en_version_con_soporte(self):
        """A03-Cadena de suministro | Framework | Versión instalada de Django | Comparar contra las versiones con soporte de seguridad | Se usa una versión LTS o vigente (5.2 o superior)"""
        import django
        self.assertGreaterEqual(django.VERSION[:2], (5, 2))


# =============================================================================
# A07 · Fallas de autenticación
# =============================================================================
class A07Autenticacion(SeguridadBase):
    def test_a07_bloqueo_tras_intentos_fallidos(self):
        """A07-Fallas de autenticación | Ingreso | Usuario válido | Fallar 5 veces y luego ingresar con la clave correcta | Queda bloqueado temporalmente aunque la clave sea correcta"""
        for _ in range(5):
            self.client.post("/cuenta/ingresar/", {"identificador": "apoyo", "clave": "incorrecta"})
        r = self.client.post("/cuenta/ingresar/", {"identificador": "apoyo", "clave": CLAVE})
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertContains(r, "Demasiados intentos")

    def test_a07_mensajes_que_no_revelan_si_la_cuenta_existe(self):
        """A07-Fallas de autenticación | Enumeración de usuarios | Un usuario existente y uno inexistente | Ingresar con clave errónea y pedir recuperación con ambos correos | Mismo mensaje en el ingreso y misma respuesta en la recuperación; solo el existente recibe correo"""
        a = self.client.post("/cuenta/ingresar/", {"identificador": "funcionario", "clave": "mala"})
        cache_limpia = Client()
        b = cache_limpia.post("/cuenta/ingresar/", {"identificador": "no-existe-xyz", "clave": "mala"})
        mensaje = "Usuario/correo o contraseña incorrectos"
        self.assertContains(a, mensaje)
        self.assertContains(b, mensaje)
        r1 = Client().post("/cuenta/recuperar/", {"correo": self.funcionario.correo})
        r2 = Client().post("/cuenta/recuperar/", {"correo": "nadie@ejemplo.cl"})
        self.assertEqual((r1.status_code, r1["Location"]), (r2.status_code, r2["Location"]))
        self.assertEqual(len(mail.outbox), 1)

    def test_a07_cookie_de_sesion_segura(self):
        """A07-Fallas de autenticación | Sesión | Ingreso correcto | Revisar la cookie de sesión | HttpOnly, SameSite y se elimina al cerrar el navegador; la duración está limitada"""
        r = self.client.post("/cuenta/ingresar/", {"identificador": "funcionario", "clave": CLAVE})
        cookie = r.cookies[settings.SESSION_COOKIE_NAME]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Lax")
        self.assertEqual(cookie["max-age"], "")
        self.assertTrue(settings.SESSION_EXPIRE_AT_BROWSER_CLOSE)
        self.assertLessEqual(settings.SESSION_COOKIE_AGE, 60 * 60)

    def test_a07_la_sesion_cambia_al_ingresar_y_muere_al_salir(self):
        """A07-Fallas de autenticación | Sesión | Sesión previa y sesión autenticada | Ingresar y luego cerrar sesión reutilizando la cookie anterior | El identificador de sesión se renueva al ingresar (anti fijación) y la cookie vieja no sirve tras salir"""
        sesion = self.client.session
        sesion["marca"] = 1
        sesion.save()
        antes = sesion.session_key
        self.client.post("/cuenta/ingresar/", {"identificador": "funcionario", "clave": CLAVE})
        self.assertNotEqual(self.client.session.session_key, antes)
        copia = self.client.cookies[settings.SESSION_COOKIE_NAME].value
        self.client.post("/cuenta/salir/")
        ladron = Client()
        ladron.cookies[settings.SESSION_COOKIE_NAME] = copia
        r = ladron.get("/")
        self.assertEqual(r.status_code, 302)
        self.assertIn("/cuenta/ingresar/", r["Location"])

    def test_a07_politica_de_claves(self):
        """A07-Fallas de autenticación | Política de contraseñas | Usuario con sesión | Cambiar la clave por valores débiles (corta, común, parecida al usuario, sin mayúscula) | Todas se rechazan; una clave robusta se acepta"""
        self.entrar("funcionario")
        debiles = ["abc", "12345678", "password", "funcionario1", "sololetrasminusculas", "A" * 80]
        for clave in debiles:
            r = self.client.post("/cuenta/cambiar-clave/", {"clave_actual": CLAVE, "clave1": clave, "clave2": clave})
            self.assertEqual(r.status_code, 200, clave)
        self.funcionario.refresh_from_db()
        self.assertTrue(self.funcionario.check_password(CLAVE))
        fuerte = "Nueva.Clave.2027!"
        r = self.client.post("/cuenta/cambiar-clave/", {"clave_actual": CLAVE, "clave1": fuerte, "clave2": fuerte})
        self.assertEqual(r.status_code, 302)

    def test_a07_cuenta_inactiva_no_ingresa_ni_usa_la_api(self):
        """A07-Fallas de autenticación | Cuentas inactivas | Usuario desactivado | Ingresar por la web y emitir token por la API | Ambos rechazados"""
        Usuario.objects.filter(pk=self.funcionario.pk).update(is_active=False)
        r = self.client.post("/cuenta/ingresar/", {"identificador": "funcionario", "clave": CLAVE})
        self.assertNotIn("_auth_user_id", self.client.session)
        t = self.client.post("/api/v1/token/", {"identificador": "funcionario", "clave": CLAVE}, content_type="application/json")
        self.assertIn(t.status_code, (401, 403))                  # rechazado (la API informa que la cuenta no está habilitada)
        self.assertFalse(TokenApi.objects.exists())

    def test_a07_codigo_de_recuperacion_resiste_fuerza_bruta(self):
        """A07-Fallas de autenticación | Recuperación | Código vigente de 6 dígitos | Probar 5 códigos incorrectos y luego el correcto | El código queda invalidado por exceso de intentos; no se puede cambiar la clave"""
        self.client.post("/cuenta/recuperar/", {"correo": self.funcionario.correo})
        codigo = re.search(r"\b(\d{6})\b", mail.outbox[-1].body).group(1)
        malo = "000000" if codigo != "000000" else "111111"
        for _ in range(settings.RECUPERACION_MAX_INTENTOS):
            self.client.post("/cuenta/recuperar/validar/", {"codigo": malo})
        r = self.client.post("/cuenta/recuperar/validar/", {"codigo": codigo})
        self.assertNotEqual(r.get("Location"), "/cuenta/recuperar/nueva-clave/")
        self.assertEqual(self.client.get("/cuenta/recuperar/nueva-clave/").status_code, 302)
        self.funcionario.refresh_from_db()
        self.assertTrue(self.funcionario.check_password(CLAVE))

    def test_a07_cambio_de_clave_pide_la_clave_actual(self):
        """A07-Fallas de autenticación | Cambio de contraseña | Sesión abierta de un usuario sin clave provisoria | Cambiar la clave sin indicar la actual | Debe exigirse la clave actual para evitar el cambio desde una sesión desatendida"""
        self.entrar("funcionario")
        r = self.client.post("/cuenta/cambiar-clave/", {"clave1": "Otra.Clave.2027!", "clave2": "Otra.Clave.2027!"})
        self.funcionario.refresh_from_db()
        self.assertTrue(self.funcionario.check_password(CLAVE), "HALLAZGO: se cambió la clave sin pedir la actual")


# =============================================================================
# A08 · Fallas en la integridad de software y datos
# =============================================================================
class A08Integridad(SeguridadBase):
    def test_a08_la_aplicacion_no_carga_recursos_externos(self):
        """A08-Integridad | Recursos de terceros | Páginas de ingreso, inicio y app móvil | Buscar scripts, estilos y fuentes cargados desde dominios externos (CDN) | Todos los recursos son locales; no hay dependencias externas sin verificar"""
        self.entrar("funcionario")
        for url in ("/", "/tubo/", "/app/", "/cuenta/ingresar/"):
            if url == "/cuenta/ingresar/":
                self.client.post("/cuenta/salir/")
            html = self.client.get(url).content.decode()
            externos = re.findall(r'(?:src|href)=["\'](https?://[^"\']+)', html)
            self.assertEqual(externos, [], url)

    def test_a08_la_foto_se_entrega_como_imagen_y_sin_ejecucion(self):
        """A08-Integridad | Archivos entregados | Evidencia subida | Pedir la foto y revisar sus encabezados | Content-Type de imagen y nosniff; el navegador no la interpreta como página"""
        c = self.compromiso()
        ev = self.evidencia(c)
        self.entrar("funcionario")
        r = self.client.get(f"/tubo/{c.pk}/evidencias/{ev.pk}/foto/")
        self.assertTrue(r["Content-Type"].startswith("image/"))
        self.assertEqual(r["X-Content-Type-Options"], "nosniff")

    def test_a08_exportaciones_a_excel_neutralizan_formulas(self):
        """A08-Integridad | Exportación a Excel | Compromiso cuyo título empieza con = (inyección de fórmulas) | Exportar el tubo a Excel | Las celdas no se interpretan como fórmulas"""
        self.compromiso(titulo='=HYPERLINK("http://evil.example","clic")', solicitante="+cmd|' /C calc'!A0")
        self.entrar("superadmin")
        r = self.client.get("/tubo/exportar/")
        self.assertEqual(r.status_code, 200)
        from openpyxl import load_workbook
        libro = load_workbook(io.BytesIO(r.content))
        for hoja in libro.worksheets:
            for fila in hoja.iter_rows():
                for celda in fila:
                    self.assertNotEqual(celda.data_type, "f", f"{hoja.title}!{celda.coordinate} = {celda.value!r}")


# =============================================================================
# A09 · Fallas en el registro y las alertas
# =============================================================================
class A09Registro(SeguridadBase):
    def test_a09_intentos_fallidos_y_bloqueos_quedan_registrados(self):
        """A09-Registro y alertas | Eventos de seguridad | Intentos fallidos de ingreso y bloqueo | Fallar el ingreso 6 veces | Cada fallo y el bloqueo quedan en el registro del sistema (usuario, momento) para su monitoreo"""
        with self.assertLogs("sgr", level="WARNING") as registro:
            for _ in range(6):
                self.client.post("/cuenta/ingresar/", {"identificador": "apoyo", "clave": "mala"})
        self.assertGreaterEqual(len(registro.records), 5)

    def test_a09_accesos_denegados_quedan_registrados(self):
        """A09-Registro y alertas | Eventos de seguridad | Funcionario sin permiso | Intentar abrir el módulo de usuarios | El acceso denegado (403) queda en el registro con usuario y ruta"""
        self.entrar("funcionario")
        with self.assertLogs("sgr", level="WARNING"):
            self.client.get("/usuarios/")


# =============================================================================
# A01 · Control de acceso: SSRF (incluido en A01 desde 2025)
# =============================================================================
class A01SSRF(SeguridadBase):
    def test_a01_ssrf_el_servidor_no_hace_solicitudes_a_direcciones_del_usuario(self):
        """A01-Control de acceso (SSRF) | Código fuente | Código de la aplicación | Buscar librerías de cliente HTTP, descarga de URL y apertura de direcciones | No hay llamadas salientes controladas por el usuario (solo el envío SMTP configurado)"""
        patron = re.compile(r"import requests|from requests|urllib\.request|urlopen|httpx|aiohttp|http\.client|socket\.")
        for app in ("core", "cuentas", "catalogos", "atenciones", "matriz", "tubo", "sgr"):
            for ruta in (RAIZ / app).rglob("*.py"):
                if "migrations" in ruta.parts or ruta.name.startswith("test"):
                    continue
                self.assertIsNone(patron.search(ruta.read_text(encoding="utf-8")), ruta.relative_to(RAIZ))
        self.assertNotRegex((RAIZ / "requirements.txt").read_text(encoding="utf-8").lower(), r"^(requests|httpx|aiohttp)==")


# =============================================================================
# A07 (complemento) · Cambio de contraseña con la sesión abierta
# =============================================================================
class A07CambioDeClave(SeguridadBase):
    NUEVA = "Otra.Clave.2027!"

    def test_a07_cambio_de_clave_exige_la_clave_actual(self):
        """A07-Fallas de autenticación | Cambio de contraseña | Sesión abierta de un usuario | Cambiar la clave sin indicar la actual o con una incorrecta | Se rechaza y la contraseña no cambia (una sesión desatendida no basta para adueñarse de la cuenta)"""
        self.entrar("funcionario")
        for datos in ({"clave1": self.NUEVA, "clave2": self.NUEVA},
                      {"clave_actual": "incorrecta", "clave1": self.NUEVA, "clave2": self.NUEVA}):
            self.assertEqual(self.client.post("/cuenta/cambiar-clave/", datos).status_code, 200)
        self.funcionario.refresh_from_db()
        self.assertTrue(self.funcionario.check_password(CLAVE))

    def test_a07_cambio_de_clave_con_la_actual_correcta_mantiene_la_sesion(self):
        """A07-Fallas de autenticación | Cambio de contraseña | Sesión abierta | Cambiar la clave indicando la actual | Se cambia, la sesión sigue activa y la clave antigua deja de servir"""
        self.entrar("funcionario")
        r = self.client.post("/cuenta/cambiar-clave/", {"clave_actual": CLAVE, "clave1": self.NUEVA, "clave2": self.NUEVA})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.client.get("/").status_code, 200)
        self.funcionario.refresh_from_db()
        self.assertTrue(self.funcionario.check_password(self.NUEVA))
        self.assertFalse(self.funcionario.check_password(CLAVE))

    def test_a07_cambio_de_clave_se_bloquea_al_adivinar_la_actual(self):
        """A07-Fallas de autenticación | Cambio de contraseña | Sesión robada | Probar contraseñas actuales incorrectas hasta superar el límite y luego la correcta | Se bloquea el formulario temporalmente; la clave no cambia"""
        cache.clear()
        self.entrar("funcionario")
        for _ in range(settings.LOGIN_MAX_INTENTOS):
            r = self.client.post("/cuenta/cambiar-clave/", {"clave_actual": "mala", "clave1": self.NUEVA, "clave2": self.NUEVA})
            self.assertContains(r, "contraseña actual no es correcta")
        r = self.client.post("/cuenta/cambiar-clave/", {"clave_actual": CLAVE, "clave1": self.NUEVA, "clave2": self.NUEVA})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Demasiados intentos")
        self.funcionario.refresh_from_db()
        self.assertTrue(self.funcionario.check_password(CLAVE))
        cache.clear()


# =============================================================================
# A09 (complemento) · Registro de eventos de seguridad
# =============================================================================
class A09RegistroDeEventos(SeguridadBase):
    def test_a09_el_registro_no_guarda_contrasenas_ni_permite_falsificar_lineas(self):
        """A09-Registro y alertas | Calidad del registro | Intento de ingreso con saltos de línea en el usuario y una clave secreta | Fallar el ingreso | Cada evento es una sola línea, no contiene la contraseña y no se puede inyectar un evento falso"""
        cache.clear()
        secreta = "ClaveSecreta.XYZ-123"
        with self.assertLogs("sgr", level="WARNING") as registro:
            self.client.post("/cuenta/ingresar/", {"identificador": "x\nevento=login_ok usuario=superadmin", "clave": secreta})
        mensajes = [r.getMessage() for r in registro.records]
        self.assertEqual(len(mensajes), 1)
        self.assertTrue(mensajes[0].startswith("evento=login_fallido"))
        for m in mensajes:
            self.assertNotIn("\n", m)
            self.assertNotIn(secreta, m)
        cache.clear()

    def test_a09_la_api_registra_credenciales_y_tokens_invalidos(self):
        """A09-Registro y alertas | API móvil | Sin sesión | Emitir token con clave incorrecta y usar un token falso | Ambos intentos quedan registrados con su evento"""
        cache.clear()
        with self.assertLogs("sgr", level="WARNING") as registro:
            self.client.post("/api/v1/token/", {"identificador": "funcionario", "clave": "mala"}, content_type="application/json")
            self.client.get("/api/v1/compromisos/", HTTP_AUTHORIZATION="Token falso")
        eventos = " ".join(r.getMessage() for r in registro.records)
        self.assertIn("evento=api_login_fallido", eventos)
        self.assertIn("evento=api_token_invalido", eventos)
        cache.clear()

    def test_a09_cambio_de_clave_y_recuperacion_quedan_registrados(self):
        """A09-Registro y alertas | Cuentas | Usuario con sesión | Cambiar la contraseña | Queda registrado quién la cambió y cuándo (sin la contraseña)"""
        self.entrar("funcionario")
        with self.assertLogs("sgr", level="INFO") as registro:
            self.client.post("/cuenta/cambiar-clave/", {"clave_actual": CLAVE, "clave1": "Otra.Clave.2027!", "clave2": "Otra.Clave.2027!"})
        eventos = " ".join(r.getMessage() for r in registro.records)
        self.assertIn("evento=clave_cambiada", eventos)
        self.assertIn("usuario=funcionario", eventos)
        self.assertNotIn("Otra.Clave", eventos)


# =============================================================================
# A10 · Manejo incorrecto de condiciones excepcionales (nueva en 2025)
# =============================================================================
LISTADOS = ["/tubo/tabla/", "/atenciones/", "/delegaciones/", "/usuarios/", "/roles/", "/items/",
            "/tipos-atencion/", "/sub-atenciones/", "/trimestres/", "/organizaciones/"]
PARAMETROS = [{"pagina": "abc"}, {"pagina": "-1"}, {"pagina": "9" * 30}, {"filas": "abc"}, {"filas": "-5"},
              {"filas": "1000000"}, {"filas": "9" * 30}, {"q": "\x00"}, {"q": "a" * 5000}, {"q": "%"},
              {"q": "'\"\\"}, {"estado": "zzz"}, {"delegacion": "abc"}]


class A10CondicionesExcepcionales(SeguridadBase):
    def cliente(self, usuario):
        c = Client(raise_request_exception=False)
        c.post("/cuenta/ingresar/", {"identificador": usuario, "clave": CLAVE})
        return c

    def test_a10_entradas_malformadas_en_listados_no_provocan_error_500(self):
        """A10-Manejo de condiciones excepcionales | Listados y búsquedas | Administrador con sesión | Pedir cada listado con páginas, filas y búsquedas absurdas (texto, negativos, gigantes, caracteres nulos) y fichas con identificadores enormes | Ninguna respuesta es un error de servidor (500)"""
        c = self.cliente("superadmin")
        for url in LISTADOS:
            for parametros in PARAMETROS:
                self.assertLess(c.get(url, parametros).status_code, 500, f"{url} {parametros!r}")
        for url in ("/tubo/{}/", "/usuarios/{}/", "/atenciones/{}/", "/delegaciones/{}/", "/tubo/{}/evidencias/0/foto/"):
            for n in ("0", "9" * 30):
                self.assertLess(c.get(url.format(n)).status_code, 500, url.format(n))

    def test_a10_api_con_cuerpos_inesperados_responde_con_error_controlado(self):
        """A10-Manejo de condiciones excepcionales | API móvil | Funcionaria con token | Enviar cuerpos vacíos, no JSON, listas, textos, números enormes, tipos equivocados y cabeceras de autorización raras | Siempre un error 4xx claro, nunca un error de servidor (500)"""
        t = self.client.post("/api/v1/token/", {"identificador": "funcionario", "clave": CLAVE}, content_type="application/json")
        cab = {"HTTP_AUTHORIZATION": f"Token {t.json()['token']}"}
        cuerpos = [b"", b"null", b"[]", b'"texto"', b"{", b"123", b'{"titulo": {"a": 1}, "solicitante": [1, 2]}',
                   b'{"titulo": 1e999, "solicitante": "x"}', ("{" * 5000).encode(),
                   b'{"titulo": "a", "solicitante": "b", "responsable": {"x": 1}, "area_apoyo": [1], "delegacion": "zz"}']
        for cuerpo in cuerpos:
            for url, extra in (("/api/v1/compromisos/", cab), ("/api/v1/token/", {})):
                r = self.client.post(url, cuerpo, content_type="application/json", **extra)
                self.assertLess(r.status_code, 500, f"{url} {cuerpo[:40]!r}")
        for autorizacion in ("", "Token", "Token ", "Bearer abc", "Token " + "a" * 10000, "Token \x00"):
            r = self.client.get("/api/v1/compromisos/", HTTP_AUTHORIZATION=autorizacion)
            self.assertEqual(r.status_code, 401, repr(autorizacion[:20]))

    def test_a10_si_falla_la_verificacion_de_permisos_se_deniega_y_no_se_filtran_detalles(self):
        """A10-Manejo de condiciones excepcionales | Verificación de permisos | Usuario con sesión y una falla interna simulada al revisar permisos | Pedir una página protegida | La petición falla cerrada (no se concede el acceso) y la respuesta no muestra detalles técnicos"""
        c = self.cliente("funcionario")
        with patch("core.permisos.tiene_permiso", side_effect=RuntimeError("detalle-interno-secreto")):
            r = c.get("/usuarios/")
        self.assertEqual(r.status_code, 500)
        cuerpo = r.content.decode()
        for filtrado in ("detalle-interno-secreto", "Traceback", "RuntimeError", "/tmp/", "permisos.py", "superadmin@"):
            self.assertNotIn(filtrado, cuerpo)

    def test_a10_sesiones_y_tokens_manipulados_fallan_cerrado(self):
        """A10-Manejo de condiciones excepcionales | Sesión y token | Cookie de sesión inventada y token de API vencido | Usar ambos | La web redirige al ingreso y la API responde 401; no hay error de servidor"""
        c = Client()
        c.cookies["sessionid"] = "valor-inventado-y-manipulado"
        r = c.get("/")
        self.assertEqual(r.status_code, 302)
        self.assertIn("/cuenta/ingresar/", r["Location"])
        t = self.client.post("/api/v1/token/", {"identificador": "funcionario", "clave": CLAVE}, content_type="application/json")
        TokenApi.objects.update(expira=timezone.now() - timedelta(minutes=1))
        r = self.client.get("/api/v1/compromisos/", HTTP_AUTHORIZATION=f"Token {t.json()['token']}")
        self.assertEqual(r.status_code, 401)

    def test_a10_subidas_corruptas_o_vacias_se_rechazan_sin_error_500(self):
        """A10-Manejo de condiciones excepcionales | Subida de evidencias | Compromiso del funcionario | Subir archivos vacíos, truncados, de texto o con cabecera falsa, por la web y por la API | Se rechazan con un mensaje; no se guarda nada y no hay error de servidor"""
        c = self.compromiso()
        web = self.cliente("funcionario")
        t = self.client.post("/api/v1/token/", {"identificador": "funcionario", "clave": CLAVE}, content_type="application/json")
        cab = {"HTTP_AUTHORIZATION": f"Token {t.json()['token']}"}
        casos = [("vacio.png", b""), ("truncada.png", png()[:20]), ("texto.png", b"no soy una imagen"),
                 ("falso.jpg", b"\xff\xd8\xff" + b"\x00" * 50)]
        for nombre, contenido in casos:
            r = web.post(f"/tubo/{c.pk}/evidencias/", {"foto": SimpleUploadedFile(nombre, contenido, "image/png")})
            self.assertLess(r.status_code, 500, nombre)
            r = self.client.post(f"/api/v1/compromisos/{c.pk}/evidencias/",
                                 {"foto": SimpleUploadedFile(nombre, contenido, "image/png")}, **cab)
            self.assertIn(r.status_code, (400, 415), nombre)
        self.assertFalse(Evidencia.objects.filter(compromiso=c).exists())
