/* Web app móvil SGR: compromisos, nuevo compromiso, evidencias con cámara y cierre. Usa la API REST v1. */
(function () {
  "use strict";
  var API = "/api/v1/";
  var vista = document.getElementById("vista");
  var titulo = document.getElementById("titulo-barra");
  var btnVolver = document.getElementById("btn-volver");
  var btnSalir = document.getElementById("btn-salir");
  var pestanas = document.getElementById("pestanas");
  var ESTADOS = [["INGRESADO", "Ingresado"], ["PENDIENTE", "Pendiente"], ["EN_PROCESO", "En proceso"], ["REALIZADO", "Realizado"]];
  var filtro = "mios";
  var formulario = null;

  // ---------- Utilidades ----------
  function guardar(clave, valor) { try { valor == null ? localStorage.removeItem(clave) : localStorage.setItem(clave, valor); } catch (e) {} }
  function leer(clave) { try { return localStorage.getItem(clave); } catch (e) { return null; } }
  function esc(t) {
    return String(t == null ? "" : t).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function fecha(iso) {
    try { return new Date(iso).toLocaleString("es-CL", { dateStyle: "short", timeStyle: "short" }); } catch (e) { return iso; }
  }
  function aviso(icono, tituloTxt, texto) {
    if (window.Swal) return Swal.fire({ icon: icono, title: tituloTxt, text: texto, confirmButtonColor: "#C41230", confirmButtonText: "Aceptar" });
    window.alert(tituloTxt + "\n" + (texto || "")); return Promise.resolve({});
  }
  function confirmar(tituloTxt, texto, boton) {
    if (!window.Swal) return Promise.resolve(window.confirm(tituloTxt + "\n" + texto));
    return Swal.fire({ icon: "question", title: tituloTxt, text: texto, showCancelButton: true, confirmButtonText: boton,
      cancelButtonText: "Cancelar", confirmButtonColor: "#C41230", reverseButtons: true }).then(function (r) { return r.isConfirmed; });
  }
  function token() { return leer("sgr_token"); }

  function api(ruta, opciones) {
    opciones = opciones || {};
    var cabeceras = opciones.headers || {};
    if (token()) cabeceras.Authorization = "Token " + token();
    if (opciones.json !== undefined) { cabeceras["Content-Type"] = "application/json"; opciones.body = JSON.stringify(opciones.json); }
    return fetch(API + ruta, { method: opciones.method || "GET", headers: cabeceras, body: opciones.body })
      .catch(function () { throw { estado: 0, error: "Sin conexión con el servidor. Revise su internet e intente de nuevo." }; })
      .then(function (r) {
        return r.json().catch(function () { return {}; }).then(function (datos) {
          if (r.status === 401 && ruta !== "token/") { salir(true); throw { estado: 401, error: "Su sesión venció. Ingrese nuevamente." }; }
          if (!r.ok) throw { estado: r.status, error: datos.error || "No se pudo completar la operación.", campos: datos.campos || {} };
          return datos;
        });
      });
  }

  function chipEstado(estado, texto) { return '<span class="estado estado--' + esc(estado) + '">' + esc(texto) + "</span>"; }

  function marco(opc) {
    titulo.textContent = opc.titulo || "SGR";
    btnVolver.hidden = !opc.volver;
    btnSalir.hidden = !token();
    pestanas.hidden = !token();
    document.getElementById("tab-nuevo").hidden = !(formulario && formulario.puede_crear);
    pestanas.querySelectorAll("a").forEach(function (a) {
      if (a.dataset.tab === opc.tab) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
    });
    window.scrollTo(0, 0);
  }

  function cargarFormulario() {
    if (formulario) return Promise.resolve(formulario);
    return api("formulario/").then(function (f) { formulario = f; return f; });
  }

  // ---------- Ingreso ----------
  function vistaIngreso(mensaje) {
    marco({ titulo: "Ingresar" });
    vista.innerHTML =
      '<div class="portada"><h1>Tubo de trabajo</h1><p class="ayuda">Compromisos y evidencias desde terreno.</p></div>' +
      '<form class="tarjeta" id="form-ingreso" novalidate>' +
      (mensaje ? '<p class="error-campo">' + esc(mensaje) + "</p>" : "") +
      '<label for="ident">Usuario o correo</label><input id="ident" name="identificador" autocomplete="username" autocapitalize="none" required>' +
      '<label for="clave">Contraseña</label><input id="clave" name="clave" type="password" autocomplete="current-password" required>' +
      '<button class="btn" type="submit">Ingresar</button>' +
      '<p class="ayuda">Si tiene una clave provisoria, cámbiela primero en el sitio web.</p></form>';
    document.getElementById("form-ingreso").addEventListener("submit", function (e) {
      e.preventDefault();
      var ident = this.identificador.value.trim(), clave = this.clave.value;
      if (!ident || !clave) { aviso("warning", "Complete los datos", "Ingrese su usuario o correo y su contraseña."); return; }
      var boton = this.querySelector("button"); boton.disabled = true; boton.textContent = "Ingresando…";
      api("token/", { method: "POST", json: { identificador: ident, clave: clave } }).then(function (d) {
        guardar("sgr_token", d.token); guardar("sgr_usuario", d.usuario.nombre + " · " + d.usuario.rol);
        formulario = null;
        location.hash = "#/compromisos";
      }).catch(function (err) {
        boton.disabled = false; boton.textContent = "Ingresar";
        aviso("error", "No se pudo ingresar", err.error);
      });
    });
  }

  var mensajeIngreso = "";
  function salir(vencido) {
    // El token se olvida en este dispositivo (en el servidor vence solo a los 30 días).
    guardar("sgr_token", null); guardar("sgr_usuario", null); formulario = null;
    mensajeIngreso = vencido ? "Su sesión venció. Ingrese nuevamente." : "";
    if (location.hash === "#/ingresar") enrutar(); else location.hash = "#/ingresar";
  }

  // ---------- Listado ----------
  function vistaCompromisos() {
    marco({ titulo: "Compromisos", tab: "compromisos" });
    vista.innerHTML = '<p class="ayuda">' + esc(leer("sgr_usuario") || "") + "</p>" +
      '<div class="filtros" role="group" aria-label="Filtrar">' +
      [["mios", "Asignados a mí"], ["todos", "Todos"], ["EN_PROCESO", "En proceso"], ["REALIZADO", "Realizados"]].map(function (f) {
        return '<button class="filtro" type="button" data-filtro="' + f[0] + '" aria-pressed="' + (filtro === f[0]) + '">' + f[1] + "</button>";
      }).join("") + '</div><div id="lista"><p class="cargando">Cargando compromisos…</p></div>';
    vista.querySelectorAll(".filtro").forEach(function (b) {
      b.addEventListener("click", function () { filtro = b.dataset.filtro; vistaCompromisos(); });
    });
    var q = filtro === "mios" ? "?asignados=1" : (filtro === "todos" ? "" : "?estado=" + filtro);
    cargarFormulario().then(function () { marco({ titulo: "Compromisos", tab: "compromisos" }); return api("compromisos/" + q); })
      .then(function (d) {
        var lista = document.getElementById("lista");
        if (!d.resultados.length) { lista.innerHTML = '<div class="vacio">No hay compromisos con este filtro.</div>'; return; }
        lista.innerHTML = d.resultados.map(function (c) {
          return '<a class="tarjeta compromiso" href="#/compromiso/' + c.id + '">' +
            '<div class="compromiso__fila"><span class="codigo">' + esc(c.codigo) + "</span>" + chipEstado(c.estado, c.estado_texto) + "</div>" +
            "<h2>" + esc(c.titulo) + "</h2>" +
            '<p class="meta-linea">Solicitante: ' + esc(c.solicitante) + "</p>" +
            '<p class="meta-linea">Responsable: ' + esc(c.responsable) + " · " + esc(c.delegacion) + "</p></a>";
        }).join("");
      }).catch(function (err) { if (err.estado !== 401) document.getElementById("lista").innerHTML = '<div class="vacio">' + esc(err.error) + "</div>"; });
  }

  // ---------- Detalle, evidencias y cierre ----------
  function vistaDetalle(id) {
    marco({ titulo: "Compromiso", volver: true });
    vista.innerHTML = '<p class="cargando">Cargando…</p>';
    Promise.all([cargarFormulario(), api("compromisos/" + id + "/")]).then(function (r) {
      var f = r[0], c = r[1];
      marco({ titulo: c.codigo, volver: true });
      var idx = ESTADOS.findIndex(function (e) { return e[0] === c.estado; });
      var html = '<section class="tarjeta"><div class="compromiso__fila"><span class="codigo">' + esc(c.codigo) +
        (c.referencia ? " · " + esc(c.referencia) : "") + "</span>" + chipEstado(c.estado, c.estado_texto) + "</div>" +
        "<h1>" + esc(c.titulo) + "</h1>" +
        '<div class="pasos" aria-label="Avance">' + ESTADOS.map(function (e, i) {
          return '<span class="paso' + (i <= idx ? " paso--hecho" : "") + '">' + e[1] + "</span>"; }).join("") + "</div>" +
        '<dl class="datos"><dt>Solicitante</dt><dd>' + esc(c.solicitante) + "</dd>" +
        "<dt>Responsable</dt><dd>" + esc(c.responsable) + "</dd>" +
        "<dt>Delegación</dt><dd>" + esc(c.delegacion) + "</dd>" +
        (c.area_apoyo ? "<dt>Área de apoyo</dt><dd>" + esc(c.area_apoyo) + "</dd>" : "") +
        (c.descripcion ? "<dt>Detalle</dt><dd>" + esc(c.descripcion) + "</dd>" : "") +
        "<dt>Ingresado</dt><dd>" + esc(fecha(c.creado)) + "</dd></dl></section>";

      html += '<section class="tarjeta"><h2>Evidencias fotográficas (' + c.evidencias.length + ")</h2>" +
        (c.evidencias.length ? c.evidencias.map(function (e) {
          return '<div class="evidencia"><div><strong>' + esc(e.descripcion || "Foto de evidencia") + '</strong><p class="meta-linea">' +
            esc(fecha(e.subida_en)) + (e.origen === "APP" ? " · desde la app" : "") + "</p>" +
            (e.comentario_revision ? '<p class="meta-linea">Revisión: ' + esc(e.comentario_revision) + "</p>" : "") + "</div>" +
            chipEstado(e.estado, { PENDIENTE: "Pendiente", APROBADA: "Aprobada", RECHAZADA: "Rechazada" }[e.estado] || e.estado) + "</div>";
        }).join("") : '<p class="ayuda">Aún no hay evidencias.</p>');
      if (f.puede_editar && c.estado !== "REALIZADO") {
        html += '<form id="form-foto" novalidate><h3 class="subtitulo">Adjuntar evidencia</h3>' +
          '<input class="selector-foto" id="foto" name="foto" type="file" accept="image/jpeg,image/png,image/webp" capture="environment">' +
          '<label class="btn btn--neutro" for="foto" id="etiqueta-foto">Tomar o elegir foto</label>' +
          '<img class="vista-previa" id="previa" alt="Vista previa de la foto" hidden>' +
          '<label for="desc-foto">Descripción (opcional)</label><input id="desc-foto" name="descripcion" maxlength="200" placeholder="Ej.: trabajo terminado">' +
          '<button class="btn" type="submit">Subir evidencia</button>' +
          '<p class="ayuda">La foto queda pendiente hasta que el delegado la apruebe. JPG, PNG o WEBP.</p></form>';
      }
      html += "</section>";

      if (f.puede_editar && c.siguiente) {
        var cierre = c.siguiente.estado === "REALIZADO";
        html += '<section class="tarjeta"><h2>' + (cierre ? "Cierre del compromiso" : "Avance") + "</h2>" +
          '<p class="ayuda">' + (cierre ? (c.tiene_evidencia_aprobada ? "Tiene evidencia aprobada: puede cerrarlo."
            : "Para cerrarlo necesita al menos una evidencia aprobada por el delegado.") :
            "Las etapas avanzan de una en una y quedan en el historial.") + "</p>" +
          '<button class="btn' + (cierre ? "" : " btn--secundario") + '" id="btn-avanzar" type="button"' +
          (cierre && !c.tiene_evidencia_aprobada ? " disabled" : "") + ">" +
          (cierre ? "Marcar como realizado" : "Mover a «" + esc(c.siguiente.texto) + "»") + "</button></section>";
      }
      vista.innerHTML = html;
      enlazarFoto(c);
      var b = document.getElementById("btn-avanzar");
      if (b) b.addEventListener("click", function () {
        confirmar("Mover compromiso", "¿Mover " + c.codigo + " a «" + c.siguiente.texto + "»? Quedará en su historial.", "Mover")
          .then(function (ok) {
            if (!ok) return;
            b.disabled = true;
            api("compromisos/" + c.id + "/avanzar/", { method: "POST", json: {} }).then(function (d) {
              aviso("success", "Listo", d.mensaje).then(function () { vistaDetalle(c.id); });
            }).catch(function (err) { b.disabled = false; aviso("error", "No se pudo mover", err.error); });
          });
      });
    }).catch(function (err) { if (err.estado !== 401) vista.innerHTML = '<div class="vacio">' + esc(err.error) + "</div>"; });
  }

  // Reduce la foto (máx. 1600 px, JPEG) antes de subirla: ahorra datos móviles y respeta el límite de 8 MB.
  function comprimir(archivo) {
    return new Promise(function (ok) {
      if (!archivo || !/^image\//.test(archivo.type) || !window.createImageBitmap) return ok(archivo);
      createImageBitmap(archivo).then(function (img) {
        var lado = Math.min(1, 1600 / Math.max(img.width, img.height));
        var canvas = document.createElement("canvas");
        canvas.width = Math.round(img.width * lado); canvas.height = Math.round(img.height * lado);
        canvas.getContext("2d").drawImage(img, 0, 0, canvas.width, canvas.height);
        canvas.toBlob(function (blob) {
          ok(blob && blob.size < archivo.size ? new File([blob], "evidencia.jpg", { type: "image/jpeg" }) : archivo);
        }, "image/jpeg", 0.85);
      }).catch(function () { ok(archivo); });
    });
  }

  function enlazarFoto(c) {
    var form = document.getElementById("form-foto");
    if (!form) return;
    var input = form.foto, previa = document.getElementById("previa");
    input.addEventListener("change", function () {
      var etiqueta = document.getElementById("etiqueta-foto");
      if (input.files[0]) { previa.src = URL.createObjectURL(input.files[0]); previa.hidden = false; etiqueta.textContent = "Cambiar foto"; }
      else { previa.hidden = true; etiqueta.textContent = "Tomar o elegir foto"; }
    });
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      if (!input.files[0]) { aviso("warning", "Falta la foto", "Tome o elija una foto de evidencia."); return; }
      var boton = form.querySelector("button"); boton.disabled = true; boton.textContent = "Subiendo…";
      comprimir(input.files[0]).then(function (foto) {
        var datos = new FormData();
        datos.append("foto", foto, foto.name || "evidencia.jpg");
        datos.append("descripcion", form.descripcion.value.trim());
        return api("compromisos/" + c.id + "/evidencias/", { method: "POST", body: datos });
      }).then(function (d) {
        aviso("success", "Evidencia enviada", d.mensaje).then(function () { vistaDetalle(c.id); });
      }).catch(function (err) {
        boton.disabled = false; boton.textContent = "Subir evidencia";
        aviso("error", "No se pudo subir", err.error);
      });
    });
  }

  // ---------- Nuevo compromiso ----------
  function opciones(lista, elegido, vacio) {
    return (vacio ? '<option value="">' + esc(vacio) + "</option>" : "") + lista.map(function (o) {
      return '<option value="' + o.id + '"' + (String(o.id) === String(elegido) ? " selected" : "") + ">" +
        esc(o.codigo ? o.codigo + " · " + o.nombre : o.nombre) + "</option>";
    }).join("");
  }

  function vistaNuevo() {
    marco({ titulo: "Nuevo compromiso", tab: "nuevo" });
    vista.innerHTML = '<p class="cargando">Cargando…</p>';
    cargarFormulario().then(function (f) {
      marco({ titulo: "Nuevo compromiso", tab: "nuevo" });
      if (!f.puede_crear) { vista.innerHTML = '<div class="vacio">Su perfil no permite crear compromisos.</div>'; return; }
      var del = f.delegaciones[0];
      vista.innerHTML = '<form class="tarjeta" id="form-nuevo" novalidate>' +
        '<p class="ayuda">Los campos con * son obligatorios. El código TUB se asigna automáticamente.</p>' +
        '<label for="titulo">Compromiso *</label><input id="titulo" name="titulo" maxlength="150" placeholder="Ej.: Retiro de microbasural">' +
        '<div class="error-campo" data-error="titulo"></div>' +
        '<label for="solicitante">Solicitante *</label><input id="solicitante" name="solicitante" maxlength="120" placeholder="Vecino, JJVV u organización">' +
        '<div class="error-campo" data-error="solicitante"></div>' +
        '<label for="descripcion">Detalle</label><textarea id="descripcion" name="descripcion" maxlength="1500"></textarea>' +
        (f.delegaciones.length > 1 ? '<label for="delegacion">Delegación *</label><select id="delegacion" name="delegacion">' +
          opciones(f.delegaciones, del.id) + "</select>" : '<input type="hidden" name="delegacion" value="' + del.id + '">') +
        '<div class="error-campo" data-error="delegacion"></div>' +
        '<label for="responsable">Responsable *</label><select id="responsable" name="responsable"></select>' +
        '<div class="error-campo" data-error="responsable"></div>' +
        '<label for="area">Área de apoyo</label><select id="area" name="area_apoyo">' + opciones(f.areas_apoyo, "", "Sin área de apoyo") + "</select>" +
        '<div class="error-campo" data-error="area_apoyo"></div>' +
        '<button class="btn" type="submit">Ingresar al tubo</button></form>';
      var form = document.getElementById("form-nuevo");
      function responsables() {
        var d = f.delegaciones.find(function (x) { return String(x.id) === String(form.delegacion.value); }) || del;
        form.responsable.innerHTML = opciones(d.responsables, f.usuario_id);
      }
      responsables();
      if (form.delegacion.tagName === "SELECT") form.delegacion.addEventListener("change", responsables);
      form.addEventListener("input", function (e) {
        var err = e.target.name && form.querySelector('[data-error="' + e.target.name + '"]');
        if (err) err.textContent = "";
      });
      form.addEventListener("submit", function (e) {
        e.preventDefault();
        form.querySelectorAll("[data-error]").forEach(function (x) { x.textContent = ""; });
        var datos = { titulo: form.titulo.value.trim(), solicitante: form.solicitante.value.trim(), descripcion: form.descripcion.value.trim(),
          delegacion: form.delegacion.value, responsable: form.responsable.value, area_apoyo: form.area_apoyo.value || null };
        var faltan = [];
        if (!datos.titulo) faltan.push(["titulo", "Indique el compromiso."]);
        if (!datos.solicitante) faltan.push(["solicitante", "Indique el solicitante."]);
        if (faltan.length) {
          faltan.forEach(function (x) { form.querySelector('[data-error="' + x[0] + '"]').textContent = x[1]; });
          aviso("warning", "Complete los datos requeridos", faltan.map(function (x) { return x[1]; }).join(" ")); return;
        }
        var boton = form.querySelector("button"); boton.disabled = true; boton.textContent = "Guardando…";
        api("compromisos/", { method: "POST", json: datos }).then(function (c) {
          aviso("success", "Compromiso ingresado", c.mensaje).then(function () { location.hash = "#/compromiso/" + c.id; });
        }).catch(function (err) {
          boton.disabled = false; boton.textContent = "Ingresar al tubo";
          Object.keys(err.campos || {}).forEach(function (k) {
            var el = form.querySelector('[data-error="' + k + '"]'); if (el) el.textContent = err.campos[k];
          });
          aviso("error", "No se pudo guardar", err.error);
        });
      });
    }).catch(function (err) { if (err.estado !== 401) vista.innerHTML = '<div class="vacio">' + esc(err.error) + "</div>"; });
  }

  // ---------- Navegación ----------
  function enrutar() {
    var h = location.hash || "#/compromisos";
    if (!token()) {
      if (h !== "#/ingresar") { location.hash = "#/ingresar"; return; }
      vistaIngreso(mensajeIngreso); mensajeIngreso = ""; return;
    }
    var m = h.match(/^#\/compromiso\/(\d+)$/);
    if (m) vistaDetalle(m[1]);
    else if (h === "#/nuevo") vistaNuevo();
    else if (h === "#/ingresar") location.hash = "#/compromisos";
    else vistaCompromisos();
  }
  btnVolver.addEventListener("click", function () { if (history.length > 1) history.back(); else location.hash = "#/compromisos"; });
  btnSalir.addEventListener("click", function () {
    confirmar("Cerrar sesión", "Se cerrará la sesión en este dispositivo.", "Salir").then(function (ok) { if (ok) salir(false); });
  });
  window.addEventListener("hashchange", enrutar);
  enrutar();
})();
