// Cliente de la API v1 del SGR (autenticación con token: «Authorization: Token <clave>»).
import AsyncStorage from "@react-native-async-storage/async-storage";

let servidor = "";
let token = null;
let alVencer = () => {};

export async function cargarSesion() {
  const [s, t, u] = await AsyncStorage.multiGet(["sgr_servidor", "sgr_token", "sgr_usuario"]);
  servidor = s[1] || "";
  token = t[1] || null;
  return { servidor, token, usuario: u[1] ? JSON.parse(u[1]) : null };
}

export function alVencerSesion(fn) {
  alVencer = fn;
}

// Acepta «18.230.1.5», «http://18.230.1.5:8000/» o una URL completa; devuelve la base sin «/» final.
export function normalizarServidor(texto) {
  let s = (texto || "").trim().replace(/\/+$/, "");
  if (s && !/^https?:\/\//i.test(s)) s = "http://" + s;
  return s.replace(/\/api\/v1$/i, "");
}

export async function ingresar(servidorTexto, identificador, clave) {
  servidor = normalizarServidor(servidorTexto);
  if (!servidor) throw { estado: 0, error: "Indique la dirección del servidor." };
  await AsyncStorage.setItem("sgr_servidor", servidor);
  token = null;
  const d = await api("token/", { method: "POST", json: { identificador, clave } });
  token = d.token;
  await AsyncStorage.multiSet([["sgr_token", d.token], ["sgr_usuario", JSON.stringify(d.usuario)]]);
  return d;
}

export async function salir() {
  token = null;
  await AsyncStorage.multiRemove(["sgr_token", "sgr_usuario"]);
}

export function servidorActual() {
  return servidor;
}

export async function api(ruta, opciones = {}) {
  const cabeceras = { Accept: "application/json" };
  if (token) cabeceras.Authorization = "Token " + token;
  let cuerpo = opciones.body;
  if (opciones.json !== undefined) {
    cabeceras["Content-Type"] = "application/json";
    cuerpo = JSON.stringify(opciones.json);
  }
  let r;
  try {
    r = await fetch(servidor + "/api/v1/" + ruta, { method: opciones.method || "GET", headers: cabeceras, body: cuerpo });
  } catch (e) {
    throw { estado: 0, error: "Sin conexión con el servidor. Revise su internet y la dirección del servidor." };
  }
  let datos = {};
  try {
    datos = await r.json();
  } catch (e) {
    datos = {};
  }
  if (r.status === 401 && ruta !== "token/") {
    await salir();
    alVencer();
    throw { estado: 401, error: "Su sesión venció. Ingrese nuevamente." };
  }
  if (!r.ok) throw { estado: r.status, error: datos.error || "No se pudo completar la operación.", campos: datos.campos || {} };
  return datos;
}
