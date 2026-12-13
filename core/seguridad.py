"""
Registro de eventos de seguridad (OWASP A09).

Cada evento es UNA línea en el logger «sgr» con el formato
    evento=<nombre> clave=valor clave=valor ...
Los valores que vienen del usuario se escapan (comillas y \\n literales), así que nadie
puede partir la línea ni inyectar un evento falso. Nunca se registran contraseñas,
códigos ni tokens: solo quién, qué, desde dónde y cuándo (la hora la pone el log).
"""
import json
import logging
import re

log = logging.getLogger("sgr")

_SIMPLE = re.compile(r"^[\w.@:/\-]{1,120}$")


def _valor(v):
    texto = str(v)[:120]
    if _SIMPLE.match(texto):
        return texto
    return json.dumps(texto, ensure_ascii=False)  # escapa \n, \r, comillas y caracteres de control


def evento(nombre, nivel=logging.WARNING, request=None, **datos):
    partes = [f"evento={nombre}"]
    if request is not None:
        usuario = getattr(request, "user", None)
        if usuario is not None and getattr(usuario, "is_authenticated", False) and "usuario" not in datos:
            datos["usuario"] = usuario.username
        datos.setdefault("ip", request.META.get("REMOTE_ADDR", "-"))
        datos.setdefault("ruta", request.path)
    partes += [f"{k}={_valor(v)}" for k, v in datos.items() if v is not None]
    log.log(nivel, " ".join(partes))
