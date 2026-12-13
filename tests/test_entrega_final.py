"""Pruebas de la entrega final: metas por funcionario, dashboard coordinador y API de la app móvil."""
import importlib
import json
from datetime import date

from django.apps import apps as registro

from cuentas.models import Rol, Usuario
from matriz import semaforo
from matriz.models import Actividad, MetaFuncionario, MetaTrimestre
from tubo.models import AreaApoyo, Compromiso, Evidencia, HistorialCompromiso

from .base import CLAVE, PruebaSGR
from .test_etapa3 import MatrizBase, png


class MetasFuncionarioTests(MatrizBase):
    def crear_actividades(self, n, funcionario=None):
        f = funcionario or self.funcionaria
        for i in range(n):
            Actividad.objects.create(trimestre=self.trimestre, funcionario=f, registrado_por=f, delegacion=self.del01,
                                     item=self.item, fecha=date(2026, 11, 2 + i % 5), descripcion="x", puntaje=1)

    def datos(self, **extra):
        d = {"trimestre": self.trimestre.pk, "funcionario": self.funcionaria.pk, "item": self.item.pk,
             "cantidad": 4, "motivo": "Apoyo a operativo de invierno"}
        d.update(extra)
        return d

    def test_meta_personal_reemplaza_la_del_cargo(self):
        """EF-Metas por funcionario | Metas por funcionario | Meta 10 del cargo Gestor Social; funcionaria con 3 actividades | El delegado asigna a la funcionaria una meta personal de 4 | El semáforo usa la meta 4 (75 %, amarillo) y marca la meta como personalizada; la del cargo sigue en 10 para los demás"""
        self.crear_actividades(3)
        self.assertEqual(semaforo.resumen_funcionario(self.funcionaria, self.trimestre)["color"], "ROJO")
        self.entrar("delegado")
        r = self.client.post("/metas-funcionario/nuevo/", self.datos())
        self.assertEqual(r.status_code, 302)
        meta = MetaFuncionario.objects.get()
        self.assertEqual((meta.asignado_por.username, meta.meta_cargo), ("delegado", 10))
        item = semaforo.resumen_funcionario(self.funcionaria, self.trimestre)["items"][0]
        self.assertEqual((item["meta"], item["personal"], item["meta_cargo"], item["cumplimiento"], item["color"]),
                         (4, True, 10, 0.75, "AMARILLO"))
        r = self.client.get(f"/dashboard/funcionario/?funcionario={self.funcionaria.pk}&trimestre={self.trimestre.pk}")
        self.assertContains(r, "Personalizada")
        self.assertEqual(MetaTrimestre.objects.get(trimestre=self.trimestre, item=self.item).cantidad, 10)

    def test_meta_personal_en_item_sin_meta_de_cargo(self):
        """EF-Metas por funcionario | Semáforo | El cargo no tiene meta en «Talleres y actividades con organizaciones» | Asignar a la funcionaria una meta personal de 2 en ese ítem | El ítem aparece en su semáforo y en el de la delegación"""
        MetaFuncionario.objects.create(trimestre=self.trimestre, funcionario=self.funcionaria, item=self.item_ges,
                                       cantidad=2, motivo="Taller especial", asignado_por=self.funcionaria)
        items = [i["item"] for i in semaforo.resumen_funcionario(self.funcionaria, self.trimestre)["items"]]
        self.assertIn(self.item_ges, items)
        self.assertIn(self.item_ges, [i["item"] for i in semaforo.resumen_delegacion(self.del01, self.trimestre)["items"]])

    def test_reglas_y_permisos(self):
        """EF-Metas por funcionario | Metas por funcionario | Meta personal ya asignada | Repetir la meta, asignarla en un trimestre cerrado, a un funcionario de otra delegación y como funcionaria; luego como coordinador | Se rechazan el duplicado, el trimestre cerrado y el funcionario ajeno; la funcionaria recibe 403; el coordinador sí puede asignar"""
        self.entrar("delegado")
        self.client.post("/metas-funcionario/nuevo/", self.datos())
        r = self.client.post("/metas-funcionario/nuevo/", self.datos(cantidad=6))
        self.assertContains(r, "ya tiene una meta personalizada")
        self.trimestre.estado = "CERRADO"
        self.trimestre.save()
        r = self.client.post("/metas-funcionario/nuevo/", self.datos(item=self.item_ges.pk))
        self.assertEqual(r.status_code, 200)
        self.trimestre.estado = "ABIERTO"
        self.trimestre.save()
        ajeno = Usuario.objects.get(username="funcionario2")
        r = self.client.post("/metas-funcionario/nuevo/", self.datos(funcionario=ajeno.pk, item=self.item_ges.pk))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(MetaFuncionario.objects.count(), 1)
        self.client.logout()
        self.entrar("funcionario")
        self.assertEqual(self.client.get("/metas-funcionario/").status_code, 403)
        self.client.logout()
        self.entrar("coordinador")
        r = self.client.post("/metas-funcionario/nuevo/", self.datos(item=self.item_ges.pk, cantidad=3))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(MetaFuncionario.objects.latest("pk").asignado_por.username, "coordinador")

    def test_migracion_agrega_permiso(self):
        """EF-Roles | Migración de permisos | Rol Delegado sin el módulo nuevo | Ejecutar la migración de la entrega final | El delegado y el coordinador reciben los permisos de «Metas por funcionario» sin perder los suyos"""
        for nombre in ("Delegado municipal", "Coordinador"):
            rol = Rol.objects.get(nombre=nombre)
            rol.permisos = ["inicio.ver"]
            rol.save()
        importlib.import_module("matriz.migrations.0004_permisos_metas_funcionario").actualizar(registro, None)
        for nombre in ("Delegado municipal", "Coordinador"):
            permisos = Rol.objects.get(nombre=nombre).permisos
            self.assertIn("inicio.ver", permisos)
            self.assertIn("metas_funcionario.crear", permisos)


class DashboardCoordinadorTests(MatrizBase):
    def test_ranking_y_alertas(self):
        """EF-Dashboard coordinador | Dashboards | Coordinador con 3 delegaciones autorizadas; funcionaria con 2 de 10 | Abrir el dashboard coordinador | Ve solo sus 3 delegaciones ordenadas por cumplimiento y a la funcionaria en las alertas (rojo); delegado y funcionario reciben 403"""
        for i in range(2):
            Actividad.objects.create(trimestre=self.trimestre, funcionario=self.funcionaria, registrado_por=self.funcionaria,
                                     delegacion=self.del01, item=self.item, fecha=date(2026, 11, 3 + i),
                                     descripcion="x", puntaje=1)
        self.entrar("coordinador")
        r = self.client.get(f"/dashboard/coordinador/?trimestre={self.trimestre.pk}")
        self.assertContains(r, "Dashboard coordinador")
        resumen = r.context["resumen"]
        self.assertEqual(len(resumen["delegaciones"]), 3)
        totales = [d["total"] or 0 for d in resumen["ranking"] if d["total"] is not None]
        self.assertEqual(totales, sorted(totales, reverse=True))
        self.assertIn(self.funcionaria, [a["funcionario"] for a in resumen["alertas"]])
        self.assertContains(r, "Alertas")
        for usuario in ("delegado", "funcionario"):
            self.client.logout()
            self.entrar(usuario)
            self.assertEqual(self.client.get("/dashboard/coordinador/").status_code, 403)


class ApiEntregaFinalTests(MatrizBase):
    def cabecera(self, usuario="funcionario"):
        r = self.client.post("/api/v1/token/", json.dumps({"identificador": usuario, "clave": CLAVE}),
                             content_type="application/json")
        return {"HTTP_AUTHORIZATION": f"Token {r.json()['token']}"}

    def post(self, url, datos, cab):
        return self.client.post(url, json.dumps(datos), content_type="application/json", **cab)

    def test_formulario_y_crear_compromiso(self):
        """EF-App móvil | API REST | Funcionaria de DEL-00001 con token | Pedir los datos del formulario y crear un compromiso sin indicar responsable | Recibe su delegación, responsables y áreas; el compromiso queda Ingresado, a su nombre y con historial"""
        cab = self.cabecera()
        f = self.client.get("/api/v1/formulario/", **cab).json()
        self.assertTrue(f["puede_crear"])
        self.assertEqual([d["codigo"] for d in f["delegaciones"]], [self.del01.codigo])
        self.assertIn(self.funcionaria.pk, [r["id"] for r in f["delegaciones"][0]["responsables"]])
        area = AreaApoyo.objects.filter(activo=True).first()
        r = self.post("/api/v1/compromisos/", {"titulo": "Retiro de escombros", "solicitante": "JJVV El Llano",
                                               "descripcion": "Frente a la sede.", "area_apoyo": area.pk}, cab)
        self.assertEqual(r.status_code, 201, r.content)
        c = Compromiso.objects.get(pk=r.json()["id"])
        self.assertEqual((c.estado, c.responsable, c.delegacion, c.area_apoyo), ("INGRESADO", self.funcionaria, self.del01, area))
        self.assertTrue(HistorialCompromiso.objects.filter(compromiso=c).exists())

    def test_crear_compromiso_validaciones(self):
        """EF-App móvil | API REST | Funcionaria con token | Crear sin título, con responsable de otra delegación, en una delegación no autorizada y sin permiso de crear | Responde 400 con el campo con error en los tres primeros casos y 403 en el último; no se crea nada"""
        cab = self.cabecera()
        base = {"titulo": "Poda", "solicitante": "Vecino"}
        r = self.post("/api/v1/compromisos/", {**base, "titulo": " "}, cab)
        self.assertEqual((r.status_code, "titulo" in r.json()["campos"]), (400, True))
        ajeno = Usuario.objects.get(username="funcionario2")
        r = self.post("/api/v1/compromisos/", {**base, "responsable": ajeno.pk}, cab)
        self.assertEqual((r.status_code, "responsable" in r.json()["campos"]), (400, True))
        r = self.post("/api/v1/compromisos/", {**base, "delegacion": self.del02.pk}, cab)
        self.assertEqual((r.status_code, "delegacion" in r.json()["campos"]), (400, True))
        rol = Rol.objects.get(nombre="Funcionario")
        rol.permisos = [p for p in rol.permisos if p != "tubo.crear"]
        rol.save()
        self.assertEqual(self.post("/api/v1/compromisos/", base, cab).status_code, 403)
        self.assertEqual(Compromiso.objects.count(), 0)

    def test_cierre_desde_la_app(self):
        """EF-App móvil | Cierre de compromisos | Compromiso Ingresado de la funcionaria | Avanzarlo desde la app hasta En proceso, intentar cerrarlo sin evidencia, subir foto, aprobarla el delegado y cerrarlo | Avanza de a una etapa; el cierre se rechaza sin evidencia aprobada y se acepta después"""
        c = Compromiso.objects.create(titulo="Luminaria", solicitante="Vecina", delegacion=self.del01,
                                      responsable=self.funcionaria, creado_por=self.funcionaria)
        cab = self.cabecera()
        url = f"/api/v1/compromisos/{c.pk}/avanzar/"
        self.assertEqual(self.post(url, {}, cab).json()["estado"], "PENDIENTE")
        self.assertEqual(self.post(url, {}, cab).json()["estado"], "EN_PROCESO")
        r = self.post(url, {}, cab)
        self.assertEqual(r.status_code, 400)
        self.assertIn("evidencia", r.json()["error"])
        self.client.post(f"/api/v1/compromisos/{c.pk}/evidencias/", {"foto": png()}, **cab)
        Evidencia.objects.update(estado="APROBADA")
        r = self.post(url, {}, cab)
        self.assertEqual((r.status_code, r.json()["estado"], r.json()["siguiente"]), (200, "REALIZADO", None))
        self.assertEqual(self.client.get(f"/api/v1/compromisos/{c.pk}/", **cab).json()["tiene_evidencia_aprobada"], True)


class AppMovilWebTests(PruebaSGR):
    """La web app (PWA) se sirve sin sesión: la autenticación la hace la API con token."""

    def test_shell_manifiesto_y_service_worker(self):
        """EF-App móvil | Web app móvil (PWA) | Sin sesión iniciada | Pedir /app/, /app/manifest.webmanifest y /app/sw.js | Responden 200 sin pedir login; el manifiesto es instalable (standalone, ámbito /app/, color #C41230, ícono 512) y el service worker no guarda en caché la API"""
        r = self.client.get("/app/")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'rel="manifest"')
        self.assertContains(r, "app.js")

        r = self.client.get("/app/manifest.webmanifest")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "application/manifest+json")
        m = json.loads(r.content)
        self.assertEqual(m["start_url"], "/app/")
        self.assertEqual(m["scope"], "/app/")
        self.assertEqual(m["display"], "standalone")
        self.assertEqual(m["theme_color"].upper(), "#C41230")
        self.assertTrue(any(i["sizes"] == "512x512" for i in m["icons"]))

        r = self.client.get("/app/sw.js")
        self.assertEqual(r.status_code, 200)
        self.assertIn("javascript", r["Content-Type"])
        self.assertEqual(r["Service-Worker-Allowed"], "/app/")
        cuerpo = r.content.decode()
        self.assertIn("/api/", cuerpo)  # la API se excluye de la caché
        # La copia sin conexión usa las mismas URL versionadas que pide la página.
        pagina = self.client.get("/app/").content.decode()
        self.assertIn("app/app.js?v=", pagina)
        self.assertIn("app/app.js?v=", cuerpo)
