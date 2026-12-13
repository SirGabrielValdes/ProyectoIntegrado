"""
API REST v1 para la App Móvil (documentada en docs/api_movil.md).

Autenticación: POST /api/v1/token/ con usuario o correo y clave entrega un token;
las demás rutas exigen la cabecera «Authorization: Token <token>».
"""
import json
import logging
from functools import wraps

from django.contrib.auth.decorators import login_not_required
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.urls import path, reverse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from core.seguridad import evento
from cuentas.backends import buscar_por_identificador

from . import servicios
from cuentas.models import Usuario

from .models import AreaApoyo, Compromiso, TokenApi

MAX_INTENTOS = 5


def error(mensaje, estado):
    return JsonResponse({"error": mensaje}, status=estado)


def _cuerpo_json(request):
    """Cuerpo JSON como diccionario, o None si no es un objeto JSON válido (null, lista, texto…)."""
    try:
        datos = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError, RecursionError, ValueError):
        return None
    return datos if isinstance(datos, dict) else None


def con_token(permiso):
    def decorador(vista):
        @csrf_exempt
        @login_not_required
        @wraps(vista)
        def envoltura(request, *args, **kwargs):
            cabecera = request.headers.get("Authorization", "")
            tipo, _, clave = cabecera.partition(" ")
            token = TokenApi.validar(clave.strip()) if tipo == "Token" else None
            if token is None:
                evento("api_token_invalido", request=request, tipo=tipo or "-")
                return error("Token ausente, inválido o vencido.", 401)
            usuario = token.usuario
            if not usuario.is_active or not usuario.rol.activo or usuario.debe_cambiar_clave:
                return error("La cuenta no está habilitada para usar la API.", 403)
            if not usuario.tiene_permiso(permiso):
                return error("Sin permiso para esta operación.", 403)
            request.usuario_api = usuario
            return vista(request, *args, **kwargs)
        return envoltura
    return decorador


def _compromisos(usuario):
    delegaciones = [d.pk for d in usuario.delegaciones_autorizadas()]
    return Compromiso.objects.select_related("responsable", "area_apoyo", "actividad", "atencion").filter(
        delegacion_id__in=delegaciones)


def _json(c, detalle=False):
    datos = {
        "id": c.pk, "codigo": c.codigo, "referencia": c.referencia, "titulo": c.titulo,
        "solicitante": c.solicitante, "estado": c.estado, "estado_texto": c.estado_texto,
        "responsable": c.responsable.nombre, "area_apoyo": c.area_apoyo.nombre if c.area_apoyo else None,
        "delegacion": c.delegacion.codigo, "creado": c.creado.isoformat(),
    }
    siguiente = c.siguiente
    datos["siguiente"] = {"estado": siguiente[0], "texto": dict(Compromiso.ESTADOS)[siguiente[0]]} if siguiente else None
    if detalle:
        datos["descripcion"] = c.descripcion
        datos["tiene_evidencia_aprobada"] = c.tiene_evidencia_aprobada()
        datos["evidencias"] = [{
            "id": e.pk, "estado": e.estado, "descripcion": e.descripcion, "origen": e.origen,
            "subida_en": e.subida_en.isoformat(), "comentario_revision": e.comentario_revision,
        } for e in c.evidencias.all()]
    return datos


@csrf_exempt
@login_not_required
@require_http_methods(["POST"])
def emitir_token(request):
    datos = _cuerpo_json(request) if request.content_type == "application/json" else request.POST
    if datos is None:
        return error("El cuerpo debe ser un objeto JSON con identificador y clave.", 400)
    identificador, clave = datos.get("identificador"), datos.get("clave")
    identificador = identificador.strip() if isinstance(identificador, str) else ""
    clave = clave if isinstance(clave, str) else ""
    if not identificador or not clave:
        return error("Indique identificador y clave.", 400)
    intentos_clave = "api-intentos:" + identificador.lower()[:120]
    if cache.get(intentos_clave, 0) >= MAX_INTENTOS:
        evento("api_login_bloqueado", request=request, usuario=identificador)
        return error("Demasiados intentos fallidos. Espere unos minutos.", 429)
    usuario = buscar_por_identificador(identificador)
    if not usuario or not usuario.check_password(clave):
        cache.set(intentos_clave, cache.get(intentos_clave, 0) + 1, 300)
        evento("api_login_fallido", request=request, usuario=identificador)
        return error("Credenciales incorrectas.", 401)
    if not usuario.is_active or not usuario.rol.activo:
        return error("La cuenta está inactiva.", 403)
    if usuario.debe_cambiar_clave:
        return error("Debe cambiar su clave provisoria en el sitio web antes de usar la app.", 403)
    cache.delete(intentos_clave)
    token, clave_token = TokenApi.emitir(usuario)
    evento("api_token_emitido", logging.INFO, request=request, usuario=usuario.username)
    return JsonResponse({"token": clave_token, "expira": token.expira.isoformat(),
                         "usuario": {"nombre": usuario.nombre, "rol": usuario.rol.nombre}}, status=201)


def _texto(datos, campo, largo):
    valor = datos.get(campo)
    return " ".join(valor.split())[:largo] if isinstance(valor, str) else ""


def _responsables(delegacion):
    return Usuario.objects.filter(delegaciones=delegacion, is_active=True).order_by("nombre")


@con_token("tubo.ver")
@require_http_methods(["GET"])
def formulario(request):
    """Datos para el formulario «Nuevo compromiso» de la app: delegaciones, responsables y áreas."""
    u = request.usuario_api
    return JsonResponse({
        "puede_crear": u.tiene_permiso("tubo.crear"),
        "puede_editar": u.tiene_permiso("tubo.editar"),
        "usuario_id": u.pk,
        "delegaciones": [{
            "id": d.pk, "codigo": d.codigo, "nombre": d.nombre,
            "responsables": [{"id": r.pk, "nombre": r.nombre} for r in _responsables(d)],
        } for d in u.delegaciones_autorizadas()],
        "areas_apoyo": [{"id": a.pk, "nombre": a.nombre} for a in AreaApoyo.objects.filter(activo=True)],
    })


@con_token("tubo.ver")
@require_http_methods(["GET", "POST"])
def compromisos(request):
    if request.method == "POST":
        return crear_compromiso(request)
    return listar_compromisos(request)


def crear_compromiso(request):
    u = request.usuario_api
    if not u.tiene_permiso("tubo.crear"):
        return error("Sin permiso para esta operación.", 403)
    datos = _cuerpo_json(request)
    if datos is None:
        return error("El cuerpo debe ser un objeto JSON.", 400)
    errores = {}
    titulo, solicitante = _texto(datos, "titulo", 150), _texto(datos, "solicitante", 120)
    descripcion = str(datos.get("descripcion") or "").strip()[:1500]
    if not titulo:
        errores["titulo"] = "Indique el compromiso."
    if not solicitante:
        errores["solicitante"] = "Indique el solicitante."
    autorizadas = {d.pk: d for d in u.delegaciones_autorizadas()}
    delegacion = autorizadas.get(_entero(datos.get("delegacion"))) if datos.get("delegacion") else (
        next(iter(autorizadas.values())) if len(autorizadas) == 1 else None)
    if delegacion is None:
        errores["delegacion"] = "Seleccione una de sus delegaciones autorizadas."
    responsable = None
    if delegacion is not None:
        id_resp = _entero(datos.get("responsable")) or u.pk
        responsable = _responsables(delegacion).filter(pk=id_resp).first()
        if responsable is None:
            errores["responsable"] = "El responsable debe ser un usuario activo de la delegación."
    area = None
    if datos.get("area_apoyo"):
        area = AreaApoyo.objects.filter(activo=True, pk=_entero(datos.get("area_apoyo"))).first()
        if area is None:
            errores["area_apoyo"] = "Área de apoyo no válida."
    if errores:
        return JsonResponse({"error": "Revise los datos del compromiso.", "campos": errores}, status=400)
    c = Compromiso.objects.create(titulo=titulo, solicitante=solicitante, descripcion=descripcion,
                                  delegacion=delegacion, responsable=responsable, area_apoyo=area, creado_por=u)
    servicios.registrar_ingreso(c, u)
    return JsonResponse({**_json(c, detalle=True), "mensaje": f"Compromiso {c.codigo} ingresado al tubo."},
                        status=201)


def _entero(valor):
    """Identificador positivo o None (rechaza textos, infinitos y números fuera del rango de la base)."""
    if isinstance(valor, bool):
        return None
    try:
        n = int(valor)
    except (TypeError, ValueError, OverflowError):
        return None
    return n if 0 < n < 2 ** 63 else None


@con_token("tubo.editar")
@require_http_methods(["POST"])
def avanzar_compromiso(request, pk):
    """Mueve el compromiso a la etapa siguiente (mismas reglas que el tablero web)."""
    c = _compromisos(request.usuario_api).filter(pk=pk).first()
    if c is None:
        return error("Compromiso no encontrado o fuera de su alcance.", 404)
    try:
        c = servicios.avanzar(c, request.usuario_api, "Movido desde la app móvil.")
    except ValidationError as ex:
        return error(" ".join(ex.messages), 400)
    return JsonResponse({**_json(c, detalle=True), "mensaje": f"{c.codigo} pasó a «{c.estado_texto}»."})


def listar_compromisos(request):
    qs = _compromisos(request.usuario_api)
    if request.GET.get("asignados") == "1":
        qs = qs.filter(responsable=request.usuario_api)
    if request.GET.get("estado"):
        qs = qs.filter(estado=request.GET["estado"])
    return JsonResponse({"resultados": [_json(c) for c in qs[:200]]})


@con_token("tubo.ver")
@require_http_methods(["GET"])
def ver_compromiso(request, pk):
    c = _compromisos(request.usuario_api).filter(pk=pk).first()
    if c is None:
        return error("Compromiso no encontrado o fuera de su alcance.", 404)
    return JsonResponse(_json(c, detalle=True))


@con_token("tubo.editar")
@require_http_methods(["POST"])
def subir_evidencia(request, pk):
    c = _compromisos(request.usuario_api).filter(pk=pk).first()
    if c is None:
        return error("Compromiso no encontrado o fuera de su alcance.", 404)
    try:
        e = servicios.subir_evidencia(c, request.usuario_api, request.FILES.get("foto"),
                                      request.POST.get("descripcion", ""), origen="APP")
    except ValidationError as ex:
        return error(" ".join(ex.messages), 400)
    return JsonResponse({"id": e.pk, "estado": e.estado,
                         "mensaje": "Evidencia recibida; queda pendiente de revisión del delegado.",
                         "compromiso": reverse("api:compromiso", args=[c.pk])}, status=201)


urlpatterns = ([
    path("token/", emitir_token, name="token"),
    path("formulario/", formulario, name="formulario"),
    path("compromisos/", compromisos, name="compromisos"),
    path("compromisos/<int:pk>/", ver_compromiso, name="compromiso"),
    path("compromisos/<int:pk>/avanzar/", avanzar_compromiso, name="avanzar"),
    path("compromisos/<int:pk>/evidencias/", subir_evidencia, name="evidencias"),
], "api")
