// tema.js — modo día/noche y color de acento: lectura, aplicación y
// persistencia. Compartido entre main.jsx (antes del primer render, sin
// parpadeo) y App.jsx (estado de los selectores).
export const CLAVE_TEMA = "itn_tema";
export const CLAVE_ACENTO = "itn_acento";

export function temaInicial() {
  try {
    const g = localStorage.getItem(CLAVE_TEMA);
    if (g === "claro" || g === "oscuro") return g;
  } catch {
    /* sin localStorage */
  }
  return window.matchMedia("(prefers-color-scheme: light)").matches
    ? "claro"
    : "oscuro";
}

export function aplicarTema(t) {
  document.documentElement.setAttribute("data-tema", t);
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) {
    meta.setAttribute("content", t === "claro" ? "#eef3fa" : "#05080e");
  }
}

// Acentos disponibles (el color mostrado es el del modo noche; en modo día
// la CSS usa una variante más profunda para mantener el contraste).
export const ACENTOS = [
  { id: "cian", color: "#22d3ee", nombre: "Cian" },
  { id: "azul", color: "#38bdf8", nombre: "Azul" },
  { id: "esmeralda", color: "#34d399", nombre: "Esmeralda" },
  { id: "violeta", color: "#a78bfa", nombre: "Violeta" },
  { id: "rosa", color: "#f472b6", nombre: "Rosa" },
  { id: "ambar", color: "#fbbf24", nombre: "Ámbar" },
];

export function acentoInicial() {
  try {
    const g = localStorage.getItem(CLAVE_ACENTO);
    if (ACENTOS.some((a) => a.id === g)) return g;
  } catch {
    /* sin localStorage */
  }
  return "cian";
}

export function aplicarAcento(a) {
  document.documentElement.setAttribute("data-acento", a);
}
