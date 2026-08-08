// Cliente HTTP de la API de Tecnicoapp.
// Login con usuario/clave: se guarda una sesión en localStorage y se manda
// en el header X-ITN-Sesion (y como ?sesion= en enlaces directos a HTML).
// El token de instalación (--token) sigue soportado como llave maestra.

// Soporta ?sesion= en la URL: al registrarse desde el dominio raíz se salta
// al subdominio del negocio recién creado con la sesión nueva en el query.
// La guardamos en localStorage (mismo origen destino) y limpiamos la URL.
try {
  const _q = new URLSearchParams(location.search);
  const _s = _q.get("sesion");
  if (_s) {
    localStorage.setItem("itn_sesion", _s);
    _q.delete("sesion");
    const _resto = _q.toString();
    history.replaceState(null, "", location.pathname + (_resto ? "?" + _resto : "") + location.hash);
  }
} catch {
  /* sin URL o sin localStorage */
}

let sesion = localStorage.getItem("itn_sesion") || "";
let token = localStorage.getItem("itn_token") || "";

export function setSesion(s) {
  sesion = s;
  if (s) localStorage.setItem("itn_sesion", s);
  else localStorage.removeItem("itn_sesion");
}

export function haySesion() {
  return !!sesion;
}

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

// Regla de claves complejas (igual que saas.validar_clave_compleja): mínimo 8
// caracteres, una mayúscula, una minúscula, un número y un símbolo; además no
// puede contener el nombre del negocio ni la URL. Devuelve el error o "".
export function validarClave(clave, contexto = "") {
  if (!clave || clave.length < 8) return "La clave debe tener al menos 8 caracteres.";
  if (!/[A-Z]/.test(clave)) return "La clave debe incluir una letra mayúscula.";
  if (!/[a-z]/.test(clave)) return "La clave debe incluir una letra minúscula.";
  if (!/[0-9]/.test(clave)) return "La clave debe incluir un número.";
  if (!/[^A-Za-z0-9]/.test(clave)) return "La clave debe incluir un símbolo (ej. ! @ # $ %).";
  const ctx = (contexto || "").toLowerCase().split(/\s+/).filter((x) => x.length >= 4);
  const c = clave.toLowerCase();
  if (ctx.some((x) => c.includes(x))) return "La clave no puede contener el nombre del negocio ni la URL.";
  return "";
}

async function descargar(ruta, nombre) {
  // Descarga un archivo (PDF) con la sesión actual: fetch -> blob -> link.
  const headers = {};
  if (sesion) headers["X-ITN-Sesion"] = sesion;
  if (token) headers["X-ITN-Token"] = token;
  const res = await fetch("/api" + ruta, { headers });
  if (!res.ok) {
    let detalle = res.statusText;
    try {
      const j = await res.json();
      // Igual que req: cubre {"detail"}, {"detalle"} y {"error"}.
      detalle = j.detail || j.detalle || j.error || detalle;
    } catch {
      /* cuerpo no JSON */
    }
    throw new ApiError(res.status, detalle);
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = nombre;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 3000);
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
  if (sesion) headers["X-ITN-Sesion"] = sesion;
  if (token) headers["X-ITN-Token"] = token;
  const res = await fetch("/api" + ruta, { method, headers, body });
  if (res.status === 401) {
    throw new ApiError(401, "Acceso restringido: ingresá con tu usuario y clave.");
  }
  if (!res.ok) {
    let detalle = res.statusText;
    try {
      const j = await res.json();
      // FastAPI responde {"detail"} (inglés); algunos endpoints usan
      // {"detalle"} (español). Se cubren ambas variantes y {"error"}.
      detalle = j.detail || j.detalle || j.error || detalle;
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
  login: (usuario, clave) => req("POST", "/login", { usuario, clave }),
  logout: () => req("POST", "/logout"),
  // Registro público del SaaS: crea el negocio pendiente de confirmar email
  // (prueba de 14 días al verificar) y reenvío del link.
  registro: (d) => req("POST", "/registro", d),
  registroVerificar: (d) => req("POST", "/registro/verificar", d),
  reenviarVerificacion: (d) => req("POST", "/registro/reenviar", d),
  superadminVerificarTenant: (id) => req("POST", `/superadmin/tenants/${id}/verificar`),
  // Superadmin (SaaS): gestiona los negocios con base propia.
  superadminAuth: () => req("GET", "/superadmin/auth"),
  superadminLogin: (usuario, clave) => req("POST", "/superadmin/login", { usuario, clave }),
  superadminLogout: () => req("POST", "/superadmin/logout"),
  superadminTenants: () => req("GET", "/superadmin/tenants"),
  superadminCrearTenant: (d) => req("POST", "/superadmin/tenants", d),
  superadminEditarTenant: (id, d) => req("PUT", `/superadmin/tenants/${id}`, d),
  superadminRegistrarPago: (id, d) => req("POST", `/superadmin/tenants/${id}/pagos`, d),
  superadminPagos: (id) => req("GET", `/superadmin/tenants/${id}/pagos`),
  superadminAnularPago: (tid, pid) => req("DELETE", `/superadmin/tenants/${tid}/pagos/${pid}`),
  superadminRecordatorio: (id, d) => req("POST", `/superadmin/tenants/${id}/recordatorio`, d),
  superadminRecordatorios: (id) => req("GET", `/superadmin/tenants/${id}/recordatorios`),
  superadminSesiones: () => req("GET", "/superadmin/sesiones"),
  superadminCerrarSesiones: (d) => req("POST", "/superadmin/sesiones/cerrar", d),
  superadminEventos: (n = 50) => req("GET", `/superadmin/eventos?n=${n}`),
  superadminSeguridad: () => req("GET", "/superadmin/seguridad"),
  superadminTrial: (id, dias) => req("POST", `/superadmin/tenants/${id}/trial`, { dias }),
  superadminReenviarSuspension: (id) => req("POST", `/superadmin/tenants/${id}/reenviar-suspension`),
  superadminPagosConfig: () => req("GET", "/superadmin/pagos-config"),
  superadminGuardarPagosConfig: (d) => req("PUT", "/superadmin/pagos-config", d),
  superadminLinkPago: (id) => req("POST", `/superadmin/tenants/${id}/link-pago`),
  superadminVerificarPago: (pid) => req("GET", `/superadmin/mercadopago/pagos/${pid}`),
  // Mi cuenta (SaaS): el negocio ve su deuda y paga directo.
  cuenta: () => req("GET", "/cuenta"),
  cuentaLinkPago: () => req("POST", "/cuenta/link-pago"),
  // Negocio cerrado por fin de prueba: pantalla pública de reactivación.
  cuentaBloqueada: (d) => req("POST", "/cuenta/bloqueada", d),
  cuentaBloqueadaLinkPago: (d) => req("POST", "/cuenta/bloqueada/link-pago", d),
  cuentaComprobante: (pid) => descargar(`/cuenta/pagos/${pid}/comprobante`, `comprobante-${pid}.pdf`),
  superadminComprobante: (tid, pid) => descargar(`/superadmin/tenants/${tid}/pagos/${pid}/comprobante`, `comprobante-${pid}.pdf`),
  setup: (d) => req("POST", "/setup", d),
  subirLogo: (fd) => req("POST", "/logo", fd),
  borrarLogo: () => req("DELETE", "/logo"),
  // preferencias de instalación (acento y modo día/noche, valen en todos los dispositivos)
  setAcento: (acento) => req("PUT", "/config/acento", { acento }),
  setTema: (tema) => req("PUT", "/config/tema", { tema }),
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
  editarOrden: (id, d) => req("PUT", `/ordenes/${id}`, d),
  editarOrdenCompleta: (id, d) => req("PUT", `/ordenes/${id}/completa`, d),
  agregarItem: (id, d) => req("POST", `/ordenes/${id}/items`, d),
  editarItem: (id, idx, d) => req("PUT", `/ordenes/${id}/items/${idx}`, d),
  quitarItem: (id, idx) => req("DELETE", `/ordenes/${id}/items/${idx}`),
  adelanto: (id, valor) => req("POST", `/ordenes/${id}/adelanto`, { adelanto: valor }),
  ajusteOrden: (id, d) => req("POST", `/ordenes/${id}/ajuste`, d),
  whatsapp: (id) => req("GET", `/ordenes/${id}/whatsapp`),

  // presupuestos
  presupuestos: (estado = "abiertos") => req("GET", `/presupuestos?estado=${estado}`),
  presupuesto: (id) => req("GET", `/presupuestos/${id}`),
  crearPresupuesto: (d) => req("POST", "/presupuestos", d),
  editarPresupuesto: (id, d) => req("PUT", `/presupuestos/${id}`, d),
  editarPresupuestoCompleta: (id, d) => req("PUT", `/presupuestos/${id}/completa`, d),
  estadoPresupuesto: (id, nuevo) => req("POST", `/presupuestos/${id}/estado`, { nuevo }),
  agregarItemPresupuesto: (id, d) => req("POST", `/presupuestos/${id}/items`, d),
  quitarItemPresupuesto: (id, idx) => req("DELETE", `/presupuestos/${id}/items/${idx}`),
  convertirPresupuesto: (id) => req("POST", `/presupuestos/${id}/convertir`),
  ajustePresupuesto: (id, d) => req("POST", `/presupuestos/${id}/ajuste`, d),
  whatsappPresupuesto: (id) => req("GET", `/presupuestos/${id}/whatsapp`),

  // tickets
  tickets: (estado = "abiertos") => req("GET", `/tickets?estado=${estado}`),
  ticket: (id) => req("GET", `/tickets/${id}`),
  crearTicket: (d) => req("POST", "/tickets", d),
  editarTicket: (id, d) => req("PUT", `/tickets/${id}`, d),
  editarTicketCompleta: (id, d) => req("PUT", `/tickets/${id}/completa`, d),
  estadoTicket: (id, nuevo) => req("POST", `/tickets/${id}/estado`, { nuevo }),
  avanceTicket: (id, texto) => req("POST", `/tickets/${id}/avance`, { texto }),
  borrarTicket: (id) => req("DELETE", `/tickets/${id}`),

  // retiros
  retiros: (estado = "pendientes") => req("GET", `/retiros?estado=${estado}`),
  crearRetiro: (d) => req("POST", "/retiros", d),
  editarRetiro: (id, d) => req("PUT", `/retiros/${id}`, d),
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

  // proveedores
  proveedores: () => req("GET", "/proveedores"),
  crearProveedor: (nombre) => req("POST", "/proveedores", { nombre }),
  editarProveedor: (id, nombre) => req("PUT", `/proveedores/${id}`, { nombre }),
  borrarProveedor: (id) => req("DELETE", `/proveedores/${id}`),

  // respaldos
  respaldos: () => req("GET", "/respaldos"),
  crearRespaldo: () => req("POST", "/respaldos"),
  restaurarRespaldo: (archivo) => req("POST", "/respaldos/restaurar", { archivo }),

  // knowledge base
  kb: (ruta = "") => req("GET", `/knowledge?ruta=${encodeURIComponent(ruta)}`),
  kbCarpeta: (ruta, nombre) => req("POST", "/knowledge/carpeta", { ruta, nombre }),
  kbSubir: (ruta, archivos) => {
    const fd = new FormData();
    for (const a of archivos) fd.append("archivos", a);
    return req("POST", `/knowledge/archivo?ruta=${encodeURIComponent(ruta)}`, fd);
  },
  kbRenombrar: (ruta, nuevoNombre) => req("POST", "/knowledge/renombrar", { ruta, nuevo_nombre: nuevoNombre }),
  kbBorrar: (ruta) => req("DELETE", `/knowledge?ruta=${encodeURIComponent(ruta)}`),
};

// Enlaces a HTML servido por el backend (tickets, recibos, plantilla).
// Abren en pestaña nueva; llevan la sesión (o el token de instalación)
// como parámetro si hace falta.
export function urlConToken(u) {
  if (sesion) return u + (u.includes("?") ? "&" : "?") + "sesion=" + encodeURIComponent(sesion);
  if (token) return u + (u.includes("?") ? "&" : "?") + "token=" + encodeURIComponent(token);
  return u;
}

// Logo del negocio (público). El cache-buster se fija una vez por sesión de
// navegador: al subir/borrar un logo conviene recargar la página.
const _logoTs = Date.now();
export function urlLogo() {
  return `/api/logo?v=${_logoTs}`;
}

// Archivo de la knowledge base (requiere sesión): se abre en pestaña nueva.
export const urlKb = (ruta) => urlConToken(`/api/knowledge/archivo?ruta=${encodeURIComponent(ruta)}`);

// ancho: 80 (térmicas de escritorio) o 58 (posnet / mini impresoras).
export const urlTicketOrden = (id, ancho = 80) => urlConToken(`/api/ordenes/${id}/ticket?ancho=${ancho}`);
export const urlPresupuesto = (id) => urlConToken(`/api/presupuestos/${id}/imprimir`);
export const urlRecibo = (id) => urlConToken(`/api/ordenes/${id}/recibo`);
export const urlTicketRetiro = (id, ancho = 80) => urlConToken(`/api/retiros/${id}/ticket?ancho=${ancho}`);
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

// Reescala una imagen a 256x256 (manteniendo proporción, centrada sobre
// fondo transparente) usando el canvas del navegador. Devuelve un PNG.
// Vive acá (y no en App.jsx) para que las pantallas lo importen sin crear
// un ciclo App.jsx -> pantalla -> App.jsx.
export function redimensionarLogo(archivo) {
  return new Promise((resolver, rechazar) => {
    const img = new Image();
    img.onload = () => {
      const T = 256;
      const canvas = document.createElement("canvas");
      canvas.width = T;
      canvas.height = T;
      const ctx = canvas.getContext("2d");
      const escala = Math.min(T / img.width, T / img.height);
      const w = Math.round(img.width * escala);
      const h = Math.round(img.height * escala);
      ctx.imageSmoothingEnabled = true;
      ctx.imageSmoothingQuality = "high";
      ctx.drawImage(img, (T - w) / 2, (T - h) / 2, w, h);
      canvas.toBlob((blob) => {
        if (blob) resolver(blob);
        else rechazar(new Error("No se pudo generar el logo."));
      }, "image/png");
    };
    img.onerror = () => rechazar(new Error("No se pudo leer la imagen."));
    img.src = URL.createObjectURL(archivo);
  });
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
