"""
Pruebas de interfaz en navegador (Playwright + Chromium) con capturas de evidencia.

Requisitos: servidor del SGR en ejecución con datos de prueba y correo por
consola redirigido a un archivo de log (para leer el código de recuperación).

    python manage.py cargar_datos_demo
    python manage.py runserver 127.0.0.1:8000 > servidor.log 2>&1 &
    python pruebas/e2e/pruebas_interfaz.py --url http://127.0.0.1:8000 --log servidor.log

Salidas: docs/evidencias/*.png y docs/pruebas/resultados_interfaz.md
Nota: el flujo de recuperación cambia la clave de «funcionario»; vuelva a
ejecutar `cargar_datos_demo` para restaurarla.
"""
import argparse
import os
import re
import time
from datetime import date, datetime, timedelta
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = Path(__file__).resolve().parents[2]
EVID = BASE / "docs" / "evidencias"
CLAVE = os.environ.get("SGR_CLAVE_DEMO", "Serena.2026")
NUEVA = "Nueva#Clave2026"
resultados = []


def caso(id_, descripcion):
    def deco(fn):
        def run(ctx):
            inicio = time.time()
            try:
                evidencia = fn(ctx) or ""
                resultados.append((id_, descripcion, "Aprobada", evidencia, f"{time.time() - inicio:.1f}s"))
            except Exception as e:  # noqa: BLE001
                nombre = f"{id_}_fallo.png"
                try:
                    ctx["pg"].screenshot(path=str(EVID / nombre))
                except Exception:  # noqa: BLE001
                    pass
                resultados.append((id_, descripcion, f"Fallida: {e}".split("\n")[0][:180], nombre, ""))
        run.id = id_
        return run
    return deco


def captura(pg, nombre, completa=False):
    pg.screenshot(path=str(EVID / nombre), full_page=completa)
    return nombre


def swal(pg):
    pg.wait_for_selector(".swal2-popup", state="visible", timeout=5000)
    return pg.inner_text(".swal2-title") + " — " + pg.inner_text(".swal2-html-container")


def cerrar_swal(pg):
    pg.click(".swal2-confirm")
    pg.wait_for_selector(".swal2-popup", state="hidden", timeout=5000)


def mensajes(pg, espera=4000):
    """Lee y cierra todos los SweetAlert2 encadenados que muestre la página."""
    textos = []
    while True:
        try:
            pg.wait_for_selector(".swal2-popup", state="visible", timeout=espera)
        except Exception:  # noqa: BLE001 - no hay más mensajes
            return " | ".join(textos)
        textos.append(pg.inner_text(".swal2-title") + " — " + pg.inner_text(".swal2-html-container"))
        if pg.is_visible(".swal2-confirm"):
            pg.click(".swal2-confirm")
        pg.wait_for_selector(".swal2-popup", state="hidden", timeout=6000)
        espera = 1500


def entrar(pg, url, usuario, clave=CLAVE):
    pg.context.clear_cookies()
    pg.goto(url + "/cuenta/ingresar/")
    pg.fill("#id_identificador", usuario)
    pg.fill("#id_clave", clave)
    pg.click("form button[type=submit]")
    pg.wait_for_url(url + "/")
    texto = swal(pg)
    cerrar_swal(pg)
    return texto


def salir(pg):
    pg.click(".cabecera__usuario button[type=submit]")
    swal(pg)
    pg.click(".swal2-confirm")
    pg.wait_for_url(re.compile(".*/cuenta/ingresar/.*"))
    swal(pg)
    cerrar_swal(pg)


@caso("UI-01", "Login incorrecto muestra SweetAlert2 de error y mensaje genérico")
def ui_login_incorrecto(c):
    pg, url = c["pg"], c["url"]
    pg.goto(url + "/cuenta/ingresar/")
    captura(pg, "01_login.png")
    pg.fill("#id_identificador", "funcionario")
    pg.fill("#id_clave", "Incorrecta.1")
    pg.click("form button[type=submit]")
    texto = swal(pg)
    assert "Datos inválidos" in texto and "incorrectos" in texto, texto
    captura(pg, "02_login_incorrecto_swal.png")
    cerrar_swal(pg)
    return "02_login_incorrecto_swal.png"


@caso("UI-02", "Login con campos vacíos se valida en la interfaz con SweetAlert2")
def ui_login_vacio(c):
    pg, url = c["pg"], c["url"]
    pg.goto(url + "/cuenta/ingresar/")
    pg.click("form button[type=submit]")
    texto = swal(pg)
    assert "Complete los datos requeridos" in texto, texto
    captura(pg, "03_login_vacio_swal.png")
    cerrar_swal(pg)
    return "03_login_vacio_swal.png"


@caso("UI-03", "Cada rol ve solo sus menús (Superadministrador, Coordinador, Delegado municipal, Funcionario)")
def ui_menus_por_rol(c):
    pg, url = c["pg"], c["url"]
    esperado = {"superadmin": ("Auditoría", None), "coordinador": ("Usuarios", "Auditoría"),
                "delegado": ("Reportes", "Roles"), "funcionario": ("Atenciones", "Usuarios")}
    for usuario, (debe, no_debe) in esperado.items():
        entrar(pg, url, usuario)
        menu = pg.inner_text("#menu")
        assert debe in menu, f"{usuario} no ve {debe}"
        if no_debe:
            assert no_debe not in menu, f"{usuario} ve {no_debe}"
        captura(pg, f"04_inicio_{usuario}.png", completa=True)
        salir(pg)
    return "04_inicio_*.png"


@caso("UI-04", "Recuperación: solicitar, pegar código de 6 dígitos, requisitos de clave y confirmación SweetAlert2")
def ui_recuperacion(c):
    pg, url, log = c["pg"], c["url"], c["log"]
    pg.goto(url + "/cuenta/recuperar/")
    captura(pg, "05_recuperar.png")
    pg.fill("#id_correo", "funcionario@sgr.test")
    pg.click("form button[type=submit]")
    pg.wait_for_url(re.compile(".*/recuperar/validar/"))
    texto = swal(pg)
    assert "Si el correo corresponde" in texto, texto
    cerrar_swal(pg)
    time.sleep(0.5)
    codigos = re.findall(r"Su c=C3=B3digo de verificaci=C3=B3n es: (\d{6})|Su código de verificación es: (\d{6})",
                         Path(log).read_text(encoding="utf-8", errors="ignore"))
    codigo = [a or b for a, b in codigos][-1]
    assert pg.is_disabled("#btn-reenviar"), "El reenvío debería estar deshabilitado durante la espera"
    captura(pg, "06_validar_codigo.png")
    pg.focus("[data-otp] >> nth=0")
    pg.evaluate("""(codigo) => {
        const dt = new DataTransfer(); dt.setData('text', codigo);
        document.querySelector('[data-otp]').dispatchEvent(new ClipboardEvent('paste', {clipboardData: dt, bubbles: true}));
    }""", codigo)
    valores = pg.eval_on_selector_all("[data-otp]", "els => els.map(e => e.value).join('')")
    assert valores == codigo, f"Pegado: {valores} != {codigo}"
    pg.click("#form-codigo button[type=submit]")
    pg.wait_for_url(re.compile(".*/nueva-clave/"))
    cerrar_swal(pg)
    pg.fill("#id_clave1", "debil")
    assert pg.get_attribute("[data-requisito=mayuscula]", "class") == "no"
    pg.fill("#id_clave1", NUEVA)
    pg.fill("#id_clave2", NUEVA)
    assert pg.eval_on_selector_all("#requisitos li.ok", "e => e.length") == 6
    pg.click("[data-ver-clave=id_clave1]")
    assert pg.get_attribute("#id_clave1", "type") == "text"
    assert pg.get_attribute("[data-ver-clave=id_clave1]", "aria-pressed") == "true"
    captura(pg, "07_nueva_clave.png")
    pg.click("#form-clave button[type=submit]")
    pg.wait_for_url(re.compile(".*/cuenta/ingresar/"))
    texto = swal(pg)
    assert "Contraseña actualizada" in texto, texto
    captura(pg, "08_clave_actualizada_swal.png")
    cerrar_swal(pg)
    entrar(pg, url, "funcionario", NUEVA)
    salir(pg)
    return "05..08_*.png"


@caso("UI-05", "Listado: búsqueda en vivo (sin botón Buscar), selector de filas, filtros conservados al paginar y Excel")
def ui_listado(c):
    pg, url = c["pg"], c["url"]
    entrar(pg, url, "coordinador")
    pg.goto(url + "/actividades/")
    assert not pg.is_visible("button:has-text('Buscar')"), "El botón Buscar no debería mostrarse"
    pg.fill("#q", "visitas")
    pg.wait_for_url(re.compile(".*q=visitas.*"))
    pg.select_option("#f-filas", "20")
    pg.wait_for_url(re.compile(".*filas=20.*"))
    filas = pg.eval_on_selector_all(".tabla tbody tr", "e => e.length")
    assert 0 < filas <= 20, filas
    captura(pg, "09_busqueda_en_vivo_filas.png", completa=True)
    if pg.is_visible(".paginador a:has-text('2')"):
        pg.click(".paginador a:has-text('2')")
        pg.wait_for_url(re.compile(".*pagina=2.*"))
        assert "q=visitas" in pg.url and "filas=20" in pg.url, pg.url
    with pg.expect_download() as descarga:
        pg.click("a[data-exportar]")
    archivo = descarga.value
    assert archivo.suggested_filename.startswith("actividades_") and archivo.suggested_filename.endswith(".xlsx")
    pg.goto(url + "/items/")
    pg.fill("#q", "zzzz")
    pg.wait_for_selector(".vacio:has-text('Sin coincidencias')")
    captura(pg, "10_sin_coincidencias.png")
    return "09_busqueda_en_vivo_filas.png, 10_sin_coincidencias.png"


@caso("UI-06", "Eliminar: confirmación SweetAlert2, cancelación sin cambios y rechazo por relaciones")
def ui_eliminar(c):
    pg, url = c["pg"], c["url"]
    pg.goto(url + "/tipos-atencion/")
    pg.click("tbody tr:first-child form[action$='/eliminar/'] button")
    texto = swal(pg)
    assert "no se puede deshacer" in texto, texto
    captura(pg, "11_confirmar_eliminar.png")
    pg.click(".swal2-cancel")
    texto = swal(pg)
    assert "Operación cancelada" in texto, texto
    cerrar_swal(pg)
    pg.click("tbody tr:first-child form[action$='/eliminar/'] button")
    swal(pg)
    pg.click(".swal2-confirm")
    pg.wait_for_load_state()
    texto = swal(pg)
    assert "No se puede eliminar" in texto and "Operación exitosa" not in texto, texto
    captura(pg, "12_eliminar_rechazado_relaciones.png")
    cerrar_swal(pg)
    return "11_confirmar_eliminar.png, 12_eliminar_rechazado_relaciones.png"


@caso("UI-07", "Formulario CRUD sin campo Código: validación de requeridos en la interfaz y duplicado del servidor")
def ui_formulario(c):
    pg, url = c["pg"], c["url"]
    pg.goto(url + "/sub-atenciones/nuevo/")
    pg.click("form[data-validar] button[type=submit]")
    texto = swal(pg)
    assert "Complete los datos requeridos" in texto, texto
    captura(pg, "13_validacion_requeridos.png")
    cerrar_swal(pg)
    assert pg.query_selector("#id_codigo") is None, "El código no debe ingresarse manualmente"
    pg.fill("#id_nombre", "AYUDA SOCIAL")
    pg.select_option("#id_tipo", label="TAT-00001 · Social")
    pg.click("form[data-validar] button[type=submit]")
    pg.wait_for_load_state()
    texto = swal(pg)
    assert "Datos inválidos" in texto, texto
    cerrar_swal(pg)
    assert "Ya existe una sub atención con este nombre" in pg.inner_text("main form[data-validar]")
    captura(pg, "14_error_duplicado.png", completa=True)
    return "13_validacion_requeridos.png, 14_error_duplicado.png"


@caso("UI-08", "Cambio de delegación advierte cambios sin guardar y actualiza el contexto")
def ui_cambio_delegacion(c):
    pg, url = c["pg"], c["url"]
    pg.goto(url + "/items/nuevo/")
    pg.fill("#id_nombre", "Cambio sin guardar")
    pg.select_option("#selector-delegacion", label="DEL-00002 | Delegación Las Compañías")
    texto = swal(pg)
    assert "Cambios sin guardar" in texto, texto
    captura(pg, "15_advertencia_cambio_delegacion.png")
    pg.click(".swal2-cancel")
    assert pg.input_value("#selector-delegacion") != "", "selector"
    assert "DEL-00001" in pg.inner_text("#selector-delegacion option:checked")
    pg.select_option("#selector-delegacion", label="DEL-00002 | Delegación Las Compañías")
    swal(pg)
    pg.click(".swal2-confirm")
    pg.wait_for_url(url + "/items/")
    texto = swal(pg)
    assert "DEL-00002" in texto, texto
    cerrar_swal(pg)
    assert "DEL-00002" in pg.inner_text(".encabezado")
    captura(pg, "16_contexto_del02.png")
    pg.select_option("#selector-delegacion", label="DEL-00001 | Delegación Centro")
    pg.wait_for_url(url + "/items/")
    cerrar_swal(pg)
    salir(pg)
    return "15_advertencia_cambio_delegacion.png, 16_contexto_del02.png"


@caso("UI-09", "Ingreso de atención: vecino, dependencia Tipo→Sub Atención, doble envío y folio con SweetAlert2")
def ui_atencion(c):
    pg, url = c["pg"], c["url"]
    entrar(pg, url, "delegado")
    pg.goto(url + "/atenciones/nueva/")
    assert pg.is_disabled("#id_subatencion")
    pg.fill("#buscar-vecino", "a")
    pg.type("#buscar-vecino", "n")
    pg.wait_for_selector("#resultados-vecino li button")
    pg.click("#resultados-vecino li button >> nth=0")
    pg.select_option("#id_tipo", label="TAT-00001 · Social")
    pg.wait_for_function("document.querySelector('#id_subatencion').options.length > 1")
    opciones = pg.eval_on_selector_all("#id_subatencion option", "o => o.map(x => x.textContent)")
    assert "Ayuda social" in opciones and "Luminaria pública" not in opciones, opciones
    pg.select_option("#id_subatencion", label="Ayuda social")
    pg.select_option("#id_tipo", label="TAT-00002 · Infraestructura")
    pg.wait_for_function("[...document.querySelector('#id_subatencion').options].some(o => o.textContent === 'Luminaria pública')")
    assert pg.input_value("#id_subatencion") == "", "La sub atención no se limpió al cambiar el tipo"
    pg.select_option("#id_subatencion", label="Luminaria pública")
    pg.fill("#id_descripcion", "Luminaria apagada frente al número 123. Prueba de interfaz.")
    assert "DEL-00001" in pg.input_value("#delegacion-atencion")
    captura(pg, "17_ingreso_atencion.png", completa=True)
    pg.dblclick("#form-atencion button[type=submit]")
    pg.wait_for_url(re.compile(".*/atenciones/\\d+/"))
    texto = swal(pg)
    assert "Folio: AT-" in texto, texto
    captura(pg, "18_atencion_registrada_folio.png")
    cerrar_swal(pg)
    return "17_ingreso_atencion.png, 18_atencion_registrada_folio.png"


@caso("UI-10", "Módulo pendiente: plantilla navegable que informa función pendiente sin simular éxito")
def ui_pendiente(c):
    pg, url = c["pg"], c["url"]
    pg.goto(url + "/modulo/reportes/")
    pg.click("[data-pendiente] >> nth=0")
    texto = swal(pg)
    assert "Función pendiente" in texto and "No se registró" in texto, texto
    captura(pg, "19_modulo_pendiente.png")
    cerrar_swal(pg)
    return "19_modulo_pendiente.png"


@caso("UI-11", "Acceso por URL a módulo no autorizado muestra 403 con SweetAlert2")
def ui_403(c):
    pg, url = c["pg"], c["url"]
    pg.goto(url + "/roles/")
    texto = swal(pg)
    assert "Acceso no autorizado" in texto, texto
    captura(pg, "20_acceso_denegado_403.png")
    salir_directo(pg, url)
    return "20_acceso_denegado_403.png"


def salir_directo(pg, url):
    pg.goto(url + "/")
    cerrar_swal_si(pg)
    salir(pg)


def cerrar_swal_si(pg):
    if pg.is_visible(".swal2-popup"):
        cerrar_swal(pg)


@caso("UI-12", "Diseño adaptable en pantalla móvil (390 px) con menú desplegable")
def ui_movil(c):
    pg, url = c["pg"], c["url"]
    pg.set_viewport_size({"width": 390, "height": 844})
    entrar(pg, url, "funcionario", NUEVA)
    captura(pg, "21_movil_inicio.png")
    pg.click("[data-alternar-menu]")
    assert pg.get_attribute("[data-alternar-menu]", "aria-expanded") == "true"
    captura(pg, "22_movil_menu.png")
    pg.set_viewport_size({"width": 1366, "height": 850})
    salir(pg)
    return "21_movil_inicio.png, 22_movil_menu.png"


def dia_habil_reciente(maximo=None):
    """Día hábil más reciente según la fecha local del servidor (atributo max del campo)."""
    d = date.fromisoformat(maximo) if maximo else date.today()
    while d.weekday() > 4:
        d -= timedelta(days=1)
    return d


@caso("UI-13", "Usuario nuevo: clave provisoria por correo y cambio obligatorio en el primer ingreso")
def ui_clave_provisoria(c):
    pg, url, log = c["pg"], c["url"], c["log"]
    entrar(pg, url, "superadmin")
    pg.goto(url + "/usuarios/nuevo/")
    assert pg.query_selector("#id_clave1") is None, "El formulario no debe pedir contraseña"
    usuario = f"nuevo{int(time.time()) % 100000}"
    pg.fill("#id_nombre", "Usuario Provisorio")
    pg.fill("#id_username", usuario)
    pg.fill("#id_correo", f"{usuario}@sgr.test")
    pg.select_option("#id_rol", label="Funcionario")
    pg.select_option("#id_cargo", label="Gestor Social")
    pg.check("input[name=delegaciones] >> nth=0")
    captura(pg, "23_usuario_nuevo_sin_clave.png", completa=True)
    pg.click("main form[data-validar] button[type=submit]")
    pg.wait_for_url(re.compile(".*/usuarios/\\d+/"))
    texto = mensajes(pg)
    assert "clave provisoria" in texto, texto
    time.sleep(0.5)
    clave = re.findall(r"Clave provisoria: (\S+)", Path(log).read_text(encoding="utf-8", errors="ignore"))[-1]
    salir(pg)
    pg.goto(url + "/cuenta/ingresar/")
    pg.fill("#id_identificador", usuario)
    pg.fill("#id_clave", clave)
    pg.click("form button[type=submit]")
    pg.wait_for_url(re.compile(".*/cuenta/cambiar-clave/"))
    mensajes(pg, 1500)
    pg.goto(url + "/atenciones/")
    assert "/cuenta/cambiar-clave/" in pg.url, "Debe forzar el cambio de clave"
    captura(pg, "24_cambio_clave_obligatorio.png")
    pg.fill("#id_clave_actual", clave)
    pg.fill("#id_clave1", "MiClave#2026")
    pg.fill("#id_clave2", "MiClave#2026")
    pg.click("#form-clave button[type=submit]")
    pg.wait_for_url(url + "/")
    assert "Contraseña actualizada" in mensajes(pg)
    return "23_usuario_nuevo_sin_clave.png, 24_cambio_clave_obligatorio.png"


@caso("UI-14", "Matriz: registrar actividad con puntaje automático; felicitaciones ocultas para el funcionario")
def ui_actividad(c):
    pg, url = c["pg"], c["url"]
    entrar(pg, url, "apoyo")
    pg.goto(url + "/actividades/nuevo/")
    assert "Felicitaciones formales" not in pg.inner_text("#id_item")
    pg.select_option("#id_item", index=1)
    pg.fill("#id_fecha", dia_habil_reciente(pg.get_attribute("#id_fecha", "max")).isoformat())
    pg.fill("#id_nombre_contacto", "Marta Henríquez")
    pg.fill("#id_telefono_contacto", "+56 9 1111 2222")
    pg.fill("#id_descripcion", "Visita domiciliaria registrada en la prueba de interfaz.")
    captura(pg, "25_registrar_actividad.png", completa=True)
    pg.click("main form[data-validar] button[type=submit]")
    pg.wait_for_url(re.compile(".*/actividades/\\d+/"))
    pg.wait_for_selector(".swal2-popup", state="visible", timeout=5000)
    captura(pg, "26_actividad_puntaje.png")
    textos = mensajes(pg)
    assert "suma 1 punto" in textos, textos
    pg.goto(url + "/dashboard/funcionario/")
    assert "Cumplimiento por ítem" in pg.inner_text("main")
    captura(pg, "27_dashboard_funcionario.png", completa=True)
    return "25..27_*.png"


@caso("UI-15", "Tubo de trabajo: mover tarjeta, aprobar evidencia y realizar; dashboards con semáforo")
def ui_tubo(c):
    pg, url = c["pg"], c["url"]
    entrar(pg, url, "delegado")
    pg.goto(url + "/tubo/")
    captura(pg, "28_tubo_kanban.png", completa=True)
    pg.click(".col-ingresado .btn-estado >> nth=0")
    swal(pg)
    pg.click(".swal2-confirm")
    pg.wait_for_url(url + "/tubo/")
    assert "movido a «Pendiente»" in mensajes(pg)
    pg.click(".col-en_proceso a:has-text('Ver') >> nth=0")
    pg.wait_for_url(re.compile(".*/tubo/\\d+/"))
    if pg.is_visible("button[value=aprobar]"):
        pg.click("button[value=aprobar] >> nth=0")
        pg.wait_for_load_state()
        assert "Evidencia aprobada" in mensajes(pg)
    captura(pg, "29_tubo_evidencia_aprobada.png", completa=True)
    pg.click(".acciones-encabezado button[type=submit]")
    swal(pg)
    pg.click(".swal2-confirm")
    pg.wait_for_load_state()
    assert "Realizado" in mensajes(pg)
    pg.goto(url + "/dashboard/delegacion/")
    captura(pg, "30_dashboard_delegacion.png", completa=True)
    entrar(pg, url, "superadmin")
    pg.goto(url + "/dashboard/coordinador/")
    assert "Ranking de delegaciones" in pg.inner_text("main")
    captura(pg, "31_dashboard_general.png", completa=True)
    return "28..31_*.png"


def arrastrar(pg, origen, destino, dy=60, pasos=15):
    """Arrastra con el mouse (SortableJS en modo puntero, igual que en pantallas táctiles).
    dy: altura dentro del destino donde se suelta; pasos: menos pasos = arrastre más rápido."""
    a = pg.locator(origen).first.bounding_box()
    b = pg.locator(destino).first.bounding_box()
    pg.mouse.move(a["x"] + a["width"] / 2, a["y"] + 20)
    pg.mouse.down()
    for i in range(1, pasos + 1):
        pg.mouse.move(a["x"] + a["width"] / 2 + (b["x"] + b["width"] / 2 - a["x"] - a["width"] / 2) * i / pasos,
                      a["y"] + 20 + (b["y"] + dy - a["y"] - 20) * i / pasos)
        pg.wait_for_timeout(30)
    pg.mouse.up()
    pg.wait_for_timeout(300)


@caso("UI-16", "Tubo de trabajo: arrastrar tarjetas solo a la etapa siguiente, con confirmación y regla de evidencia")
def ui_arrastre_tubo(c):
    pg, url = c["pg"], c["url"]
    entrar(pg, url, "delegado")
    pg.goto(url + "/tubo/")
    if not pg.locator(".col-ingresado .tarjeta-tubo").count():
        # UI-15 ya movió la única tarjeta de prueba: se ingresa una nueva desde el formulario.
        pg.goto(url + "/tubo/nuevo/")
        pg.fill("#id_titulo", "Despeje de sumidero (prueba de arrastre)")
        pg.fill("#id_solicitante", "JJVV Centro")
        pg.select_option("#id_responsable", index=1)
        pg.click("main form[data-validar] button[type=submit]")
        pg.wait_for_load_state()
        mensajes(pg)
        pg.goto(url + "/tubo/")
    codigo = pg.inner_text(".col-ingresado .tarjeta-tubo >> nth=0 >> .tarjeta-tubo__codigo")
    # 1) Saltar una etapa (Ingresados -> En proceso): la columna no acepta la tarjeta.
    arrastrar(pg, ".col-ingresado .tarjeta-tubo", ".col-en_proceso .kanban__lista")
    texto = swal(pg)
    assert "Movimiento no permitido" in texto and "Pendientes" in texto, texto
    captura(pg, "35_tubo_arrastre_no_permitido.png")
    cerrar_swal(pg)
    assert codigo in pg.inner_text(".col-ingresado"), "La tarjeta debe volver a Ingresados"
    # 2) Etapa siguiente con cancelación: vuelve a su lugar.
    arrastrar(pg, ".col-ingresado .tarjeta-tubo", ".col-pendiente .kanban__lista")
    texto = swal(pg)
    assert codigo in texto and "Pendientes" in texto, texto
    captura(pg, "32_tubo_arrastre_confirmar.png")
    pg.click(".swal2-cancel")
    mensajes(pg)
    assert codigo in pg.inner_text(".col-ingresado"), f"{codigo} debía volver a Ingresados"
    # 2b) Arrastre rápido (un solo movimiento) a la columna siguiente: también se acepta.
    arrastrar(pg, ".col-ingresado .tarjeta-tubo", ".col-pendiente", dy=200, pasos=1)
    texto = swal(pg)
    assert "Mover compromiso" in texto and codigo in texto, texto
    pg.click(".swal2-cancel")  # el primer clic debe funcionar (SortableJS no debe tragárselo)
    texto = mensajes(pg)
    assert "Operación cancelada" in texto, texto
    assert codigo in pg.inner_text(".col-ingresado"), f"{codigo} debía volver a Ingresados tras el arrastre rápido"
    # 3) Etapa siguiente confirmada, soltando sobre la cabecera de la columna: se guarda.
    arrastrar(pg, ".col-ingresado .tarjeta-tubo", ".col-pendiente .kanban__cabecera", dy=12)
    swal(pg)
    pg.click(".swal2-confirm")
    pg.wait_for_url(url + "/tubo/")
    texto = mensajes(pg)
    assert "movido a «Pendiente»" in texto, texto
    assert codigo in pg.inner_text(".col-pendiente"), f"{codigo} no quedó en Pendientes"
    captura(pg, "33_tubo_arrastre_guardado.png", completa=True)
    # 4) A Realizados sin evidencia aprobada: se rechaza y vuelve.
    pg.click(".col-pendiente .tarjeta-tubo >> nth=0 >> button.btn-estado")
    swal(pg)
    pg.click(".swal2-confirm")
    pg.wait_for_url(url + "/tubo/")
    mensajes(pg)
    sin_evidencia = pg.locator(".col-en_proceso .tarjeta-tubo[data-evidencia-aprobada='0']").first
    if sin_evidencia.count():
        cod2 = sin_evidencia.get_attribute("data-codigo")
        arrastrar(pg, f".tarjeta-tubo[data-codigo='{cod2}']", ".col-realizado .kanban__lista")
        texto = swal(pg)
        assert "Falta evidencia aprobada" in texto, texto
        captura(pg, "34_tubo_arrastre_sin_evidencia.png")
        cerrar_swal(pg)
        assert cod2 in pg.inner_text(".col-en_proceso")
    return "32..35_*.png"


@caso("UI-17", "Metas por funcionario: el delegado ajusta la meta de una persona y el funcionario la ve como «Personalizada»")
def ui_metas_funcionario(c):
    pg, url = c["pg"], c["url"]
    entrar(pg, url, "delegado")
    pg.goto(url + "/metas-funcionario/nuevo/")
    pg.click("form[data-validar] button[type=submit]")
    assert "Complete los datos requeridos" in swal(pg)
    cerrar_swal(pg)
    pg.select_option("#id_funcionario", label="Fernanda Funcionaria")
    pg.select_option("#id_item", index=1)
    item = pg.eval_on_selector("#id_item", "s => s.options[s.selectedIndex].text")
    pg.fill("#id_cantidad", "3")
    pg.fill("#id_motivo", "Licencia parcial: meta ajustada (prueba de interfaz)")
    captura(pg, "36_meta_funcionario_form.png", completa=True)
    pg.click("form[data-validar] button[type=submit]")
    pg.wait_for_load_state()
    assert "Operación exitosa" in mensajes(pg)
    pg.goto(url + "/metas-funcionario/")
    assert "Fernanda Funcionaria" in pg.inner_text("main")
    captura(pg, "37_metas_funcionario_lista.png", completa=True)
    entrar(pg, url, "funcionario", NUEVA)
    pg.goto(url + "/dashboard/funcionario/")
    texto = pg.inner_text("main")
    assert "Personalizada" in texto, texto[:500]
    captura(pg, "38_dashboard_meta_personalizada.png", completa=True)
    # Limpieza: el delegado elimina la meta para que la prueba se pueda repetir.
    entrar(pg, url, "delegado")
    pg.goto(url + "/metas-funcionario/?q=Licencia")
    pg.click("tbody tr:has-text('Fernanda Funcionaria') form[action$='/eliminar/'] button")
    swal(pg)
    pg.click(".swal2-confirm")
    pg.wait_for_load_state()
    assert "Operación exitosa" in mensajes(pg)
    return f"36..38_*.png (ítem: {item})"


@caso("UI-18", "Dashboard coordinador: ranking de delegaciones y alertas; el delegado no tiene acceso")
def ui_dashboard_coordinador(c):
    pg, url = c["pg"], c["url"]
    entrar(pg, url, "coordinador")
    pg.goto(url + "/dashboard/coordinador/")
    texto = pg.inner_text("main")
    assert "Ranking de delegaciones" in texto and "Alertas" in texto, texto[:400]
    assert pg.locator("table >> nth=0").locator("tbody tr").count() >= 2
    captura(pg, "39_dashboard_coordinador.png", completa=True)
    entrar(pg, url, "delegado")
    pg.goto(url + "/dashboard/coordinador/")
    assert "403" in pg.inner_text("body") or "No tiene permiso" in pg.inner_text("body")
    cerrar_swal_si(pg)
    return "39_dashboard_coordinador.png"


@caso("UI-19", "Web app móvil /app/: ingresar con token, crear compromiso, avanzar y subir foto de evidencia")
def ui_app_movil(c):
    pg, url = c["pg"], c["url"]
    pg.context.clear_cookies()
    pg.set_viewport_size({"width": 390, "height": 844})
    pg.goto(url + "/app/")
    pg.evaluate("localStorage.clear()")
    pg.reload()
    pg.wait_for_selector("#form-ingreso")
    # DEF-10: sin sesión no deben verse «Volver», «Salir» ni las pestañas.
    for sel in ("#btn-volver", "#btn-salir", "#pestanas"):
        assert not pg.is_visible(sel), f"{sel} visible en la pantalla de ingreso"
    captura(pg, "43_app_ingreso.png")
    pg.fill("#ident", "funcionario")
    pg.fill("#clave", NUEVA)
    pg.press("#clave", "Enter")
    pg.wait_for_selector("#lista .tarjeta", timeout=8000)
    captura(pg, "40_app_lista.png")
    pg.click("#tab-nuevo")
    pg.wait_for_selector("#form-nuevo")
    pg.fill("#titulo", "Retiro de escombros (prueba app)")
    pg.fill("#solicitante", "JJVV Las Compañías")
    captura(pg, "41_app_nuevo.png")
    pg.click("#form-nuevo button[type=submit]")
    assert "Compromiso ingresado" in mensajes(pg)
    pg.wait_for_selector("#btn-avanzar")
    for _ in range(2):
        pg.click("#btn-avanzar")
        swal(pg)
        pg.click(".swal2-confirm")
        mensajes(pg)
        pg.wait_for_selector("#btn-avanzar")
    assert pg.is_disabled("#btn-avanzar"), "El cierre debe exigir evidencia aprobada"
    foto = EVID / "40_app_lista.png"
    pg.set_input_files("#foto", str(foto))
    pg.fill("#desc-foto", "Trabajo terminado")
    pg.click("#form-foto button[type=submit]")
    assert "Evidencia" in mensajes(pg)
    pg.wait_for_selector(".evidencia")
    captura(pg, "42_app_detalle_evidencia.png", completa=True)
    pg.evaluate("localStorage.clear()")
    pg.set_viewport_size({"width": 1366, "height": 850})
    return "40..43_*.png"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--log", required=True)
    parser.add_argument("--chromium", default=os.environ.get("CHROMIUM_PATH"))
    parser.add_argument("--entorno", default="", help="Descripción del entorno probado")
    args = parser.parse_args()
    EVID.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        navegador = p.chromium.launch(executable_path=args.chromium) if args.chromium else p.chromium.launch()
        pg = navegador.new_page(viewport={"width": 1366, "height": 850}, locale="es-CL", accept_downloads=True)
        ctx = {"pg": pg, "url": args.url.rstrip("/"), "log": args.log}
        for prueba in [ui_login_incorrecto, ui_login_vacio, ui_menus_por_rol, ui_recuperacion, ui_listado,
                       ui_eliminar, ui_formulario, ui_cambio_delegacion, ui_atencion, ui_pendiente, ui_403,
                       ui_movil, ui_clave_provisoria, ui_actividad, ui_tubo, ui_arrastre_tubo,
                       ui_metas_funcionario, ui_dashboard_coordinador, ui_app_movil]:
            prueba(ctx)
        navegador.close()
    fecha = datetime.now().strftime("%d-%m-%Y %H:%M")
    ok = sum(1 for r in resultados if r[2] == "Aprobada")
    lineas = ["# Resultados de pruebas de interfaz (navegador)", "",
              f"Ejecución: **{fecha}** · URL: `{args.url}` {args.entorno} · Navegador: Chromium (Playwright) · "
              f"Aprobadas: **{ok}/{len(resultados)}**", "",
              "Generado con `python pruebas/e2e/pruebas_interfaz.py`. Capturas en `docs/evidencias/`.", "",
              "| ID | Caso | Estado | Evidencia | Duración |", "|---|---|---|---|---|"]
    lineas += [f"| {a} | {b} | {c} | {d} | {e} |" for a, b, c, d, e in resultados]
    (BASE / "docs" / "pruebas" / "resultados_interfaz.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    for r in resultados:
        print(" | ".join(r))
    print(f"{ok}/{len(resultados)} aprobadas")


if __name__ == "__main__":
    main()
