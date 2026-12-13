"""
Web app móvil del SGR (instalable, PWA) en /app/.

Es una página única que usa la misma API REST v1 que la app nativa (app_movil/):
ingresar con usuario y clave, ver compromisos, crear compromisos, subir fotos
de evidencia y avanzar etapas. Para que el navegador ofrezca «Instalar» el
sitio debe servirse por HTTPS (en HTTP funciona igual desde el navegador).
"""
from urllib.parse import quote

from django.conf import settings
from django.contrib.auth.decorators import login_not_required
from django.http import JsonResponse
from django.shortcuts import render
from django.templatetags.static import static
from django.urls import path


@login_not_required
def inicio(request):
    return render(request, "app/index.html", {"VERSION_SGR": settings.VERSION_SGR})


@login_not_required
def manifiesto(request):
    datos = {
        "name": "SGR · Tubo de trabajo",
        "short_name": "SGR",
        "description": "Compromisos y evidencias del Sistema de Gestión de Requerimientos de La Serena.",
        "lang": "es-CL",
        "start_url": "/app/",
        "scope": "/app/",
        "display": "standalone",
        "orientation": "portrait",
        "background_color": "#FFFFFF",
        "theme_color": "#C41230",
        "icons": [
            {"src": static("app/iconos/icono-192.png"), "sizes": "192x192", "type": "image/png"},
            {"src": static("app/iconos/icono-512.png"), "sizes": "512x512", "type": "image/png"},
            {"src": static("app/iconos/icono-maskable-512.png"), "sizes": "512x512", "type": "image/png",
             "purpose": "maskable"},
        ],
    }
    return JsonResponse(datos, content_type="application/manifest+json", json_dumps_params={"ensure_ascii": False})


@login_not_required
def service_worker(request):
    # Mismas URL que pide la página (con ?v=versión), para que la copia sin conexión coincida.
    version = "?v=" + quote(settings.VERSION_SGR)
    archivos = [static("app/app.css") + version, static("app/app.js") + version] + [
        static(f) for f in ("vendor/sweetalert2/sweetalert2.all.min.js", "app/iconos/icono-192.png",
                            "img/logo-la-serena-blanco.png")]
    respuesta = render(request, "app/sw.js", {"archivos": archivos, "VERSION_SGR": settings.VERSION_SGR},
                       content_type="application/javascript")
    respuesta["Service-Worker-Allowed"] = "/app/"
    respuesta["Cache-Control"] = "no-cache"
    return respuesta


urlpatterns = ([
    path("", inicio, name="inicio"),
    path("manifest.webmanifest", manifiesto, name="manifiesto"),
    path("sw.js", service_worker, name="sw"),
], "app")
