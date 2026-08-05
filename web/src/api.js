// Cliente HTTP de la API de ITN Tecnicoapp.
// Si la instalación exige token, se manda en el header X-ITN-Token
// (y como ?token= en los enlaces directos a HTML, tipo tickets).

let token = localStorage.getItem("itn_token") || "";

export function setToken(t) {
  token = t;
  localStorage.setItem("itn_token", t);
}

export function hayToken() {
  return !!token;
}

export class ApiError extends Error {
  constructor(status, detalle) {
    super(detalle);
    this.status = status;
  }
}

async function req(method, ruta, cuerpo) {
  const headers = { Accept: "application/json" };
  let body;
  if (cuerpo instanceof FormData) {
    body = cuerpo;
  } else if (cuerpo !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(cuerpo);
  }
  if (token) headers["X-ITN-Token"] = token;
  const res = await fetch("/api" + ruta, { method, headers, body });
  if (res.status === 401) {
    throw new ApiError(401, "Acceso restringido: ingresá el token de la instalación.");
  }
  if (!res.ok) {
    let detalle = res.statusText;
    try {
      const j = await res.json();
      detalle = j.detalle || j.error || detalle;
    } catch {
      /* cuerpo no JSON */
    }
    throw new ApiError(res.status, detalle);
  }
  const ct = res.headers.get("content-type") || "";
  if (ct.includes("application/json")) return res.json();
  return res.text();
}

export const api = {
  auth: () => req("GET", "/auth"),
  resumen: () => req("GET", "/resumen"),

  // clientes
  clientes: (q = "") => req("GET", `/clientes?q=${encodeURIComponent(q)}`),
  cliente: (id) => req("GET", `/clientes/${id}`),
  crearCliente: (d) => req("POST", "/clientes", d),
  editarCliente: (id, d) => req("PUT", `/clientes/${id}`, d),
  borrarCliente: (id) => req("DELETE", `/clientes/${id}`),

  // equipos
  crearEquipo: (cid, d) => req("POST", `/clientes/${cid}/equipos`, d),
  editarEquipo: (id, d) => req("PUT", `/equipos/${id}`, d),
  borrarEquipo: (id) => req("DELETE", `/equipos/${id}`),

  // órdenes
  ordenes: (estado = "activas") => req("GET", `/ordenes?estado=${estado}`),
  orden: (id) => req("GET", `/ordenes/${id}`),
  crearOrden: (d) => req("POST", "/ordenes", d),
  estadoOrden: (id, nuevo) => req("POST", `/ordenes/${id}/estado`, { nuevo }),
  agregarItem: (id, d) => req("POST", `/ordenes/${id}/items`, d),
  quitarItem: (id, idx) => req("DELETE", `/ordenes/${id}/items/${idx}`),
  adelanto: (id, valor) => req("POST", `/ordenes/${id}/adelanto`, { adelanto: valor }),
  whatsapp: (id) => req("GET", `/ordenes/${id}/whatsapp`),

  // presupuestos
  presupuestos: (estado = "abiertos") => req("GET", `/presupuestos?estado=${estado}`),
  presupuesto: (id) => req("GET", `/presupuestos/${id}`),
  crearPresupuesto: (d) => req("POST", "/presupuestos", d),
  estadoPresupuesto: (id, nuevo) => req("POST", `/presupuestos/${id}/estado`, { nuevo }),
  agregarItemPresupuesto: (id, d) => req("POST", `/presupuestos/${id}/items`, d),
  quitarItemPresupuesto: (id, idx) => req("DELETE", `/presupuestos/${id}/items/${idx}`),
  convertirPresupuesto: (id) => req("POST", `/presupuestos/${id}/convertir`),
  whatsappPresupuesto: (id) => req("GET", `/presupuestos/${id}/whatsapp`),

  // tickets
  tickets: (estado = "abiertos") => req("GET", `/tickets?estado=${estado}`),
  crearTicket: (d) => req("POST", "/tickets", d),
  estadoTicket: (id, nuevo) => req("POST", `/tickets/${id}/estado`, { nuevo }),
  avanceTicket: (id, texto) => req("POST", `/tickets/${id}/avance`, { texto }),
  borrarTicket: (id) => req("DELETE", `/tickets/${id}`),

  // retiros
  retiros: (estado = "pendientes") => req("GET", `/retiros?estado=${estado}`),
  crearRetiro: (d) => req("POST", "/retiros", d),
  estadoRetiro: (id, nuevo) => req("POST", `/retiros/${id}/estado`, { nuevo }),
  borrarRetiro: (id) => req("DELETE", `/retiros/${id}`),

  // precios
  precios: (q = "", cat = "") =>
    req("GET", `/precios?q=${encodeURIComponent(q)}&categoria=${encodeURIComponent(cat)}`),
  categoriasPrecio: () => req("GET", "/precios/categorias"),
  crearPrecio: (d) => req("POST", "/precios", d),
  editarPrecio: (id, d) => req("PUT", `/precios/${id}`, d),
  borrarPrecio: (id) => req("DELETE", `/precios/${id}`),
  stockPrecio: (id, stock) => req("POST", `/precios/${id}/stock`, { stock }),
  importarPrecios: (fd, reemplazar) =>
    req("POST", `/precios/importar?reemplazar=${reemplazar ? "true" : "false"}`, fd),
  porcentajePrecios: (categoria, pct) =>
    req("POST", "/precios/porcentaje", { categoria, pct }),

  // respaldos
  respaldos: () => req("GET", "/respaldos"),
  crearRespaldo: () => req("POST", "/respaldos"),
  restaurarRespaldo: (archivo) => req("POST", "/respaldos/restaurar", { archivo }),
};

// Enlaces a HTML servido por el backend (tickets, recibos, plantilla).
// Abren en pestaña nueva; llevan el token como parámetro si hace falta.
export function urlConToken(u) {
  return token ? u + (u.includes("?") ? "&" : "?") + "token=" + encodeURIComponent(token) : u;
}

export const urlTicketOrden = (id) => urlConToken(`/api/ordenes/${id}/ticket`);
export const urlPresupuesto = (id) => urlConToken(`/api/presupuestos/${id}/imprimir`);
export const urlRecibo = (id) => urlConToken(`/api/ordenes/${id}/recibo`);
export const urlTicketRetiro = (id) => urlConToken(`/api/retiros/${id}/ticket`);
export const urlPlantilla = () => urlConToken(`/api/precios/plantilla?v=${Date.now()}`);

// ------------------------------------------------------------ utilidades ----
export function dinero(n) {
  n = Number(n) || 0;
  const negativo = n < 0;
  const abs = Math.abs(n);
  const entero = Math.floor(abs);
  const dec = Math.round((abs - entero) * 100);
  const miles = entero.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  const parte = dec > 0 ? "," + String(dec).padStart(2, "0").replace(/0$/, "") : "";
  return (negativo ? "-" : "") + "$" + miles + parte;
}

export function parseMoney(s) {
  if (s == null || String(s).trim() === "") return 0;
  const t = String(s)
    .trim()
    .replace(/[$.\s]/g, "")
    .replace(",", ".");
  const n = parseFloat(t);
  return Number.isNaN(n) ? 0 : Math.max(0, n);
}

export function hoy() {
  return new Date().toISOString().slice(0, 10);
}

export function fechaLinda(iso) {
  if (!iso) return "—";
  const d = iso.slice(0, 10);
  const h = iso.length > 10 ? iso.slice(11, 16) : "";
  return h ? `${d} ${h}` : d;
}
