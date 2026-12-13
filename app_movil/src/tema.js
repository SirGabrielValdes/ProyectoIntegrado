// Paleta institucional: Rojo Heráldico + neutros. Verde y ámbar solo para los estados del tubo.
export const color = {
  rojo: "#C41230",
  rojoOscuro: "#8E0D23",
  rosa: "#FBE7EA",
  tinta: "#1F1F1F",
  gris: "#5F6368",
  gris200: "#E6E6E6",
  fondo: "#F4F2F2",
  blanco: "#FFFFFF",
  verde: "#2E7D32",
  verdeFondo: "#E3F2E5",
  ambar: "#8A5A00",
  ambarFondo: "#FFF1D6",
};

export const estados = {
  INGRESADO: { fondo: color.gris200, texto: color.tinta },
  PENDIENTE: { fondo: color.rosa, texto: color.rojoOscuro },
  EN_PROCESO: { fondo: color.ambarFondo, texto: color.ambar },
  REALIZADO: { fondo: color.verdeFondo, texto: color.verde },
  APROBADA: { fondo: color.verdeFondo, texto: color.verde },
  RECHAZADA: { fondo: color.rosa, texto: color.rojoOscuro },
};

export const PASOS = [
  ["INGRESADO", "Ingresado"],
  ["PENDIENTE", "Pendiente"],
  ["EN_PROCESO", "En proceso"],
  ["REALIZADO", "Realizado"],
];

export function fecha(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  const p = (n) => String(n).padStart(2, "0");
  return `${p(d.getDate())}-${p(d.getMonth() + 1)}-${d.getFullYear()} ${p(d.getHours())}:${p(d.getMinutes())}`;
}
