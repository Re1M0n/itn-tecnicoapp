import { useEffect, useState } from "react";
import { Check, Warning, Info, X } from "@phosphor-icons/react";

/* ------------------------------------------------------------------ badges */
const COLORES = {
  // órdenes
  Recibido: "cielo",
  "En diagnóstico": "violeta",
  "En reparación": "ambar",
  "Esperando repuesto": "naranja",
  Listo: "verde",
  Entregado: "gris",
  Cancelado: "rojo",
  // tickets
  Abierto: "cielo",
  "En progreso": "ambar",
  Resuelto: "verde",
  Cerrado: "gris",
  // retiros
  Pendiente: "ambar",
  "En camino": "cielo",
  Completado: "verde",
  // presupuestos
  Aprobado: "verde",
  Rechazado: "rojo",
  Vencido: "ambar",
  // equipos
  "En uso": "verde",
  "En taller": "ambar",
  "Listo para retirar": "cielo",
  Baja: "rojo",
};

export function Badge({ texto, clase }) {
  return (
    <span className={`badge b-${clase || COLORES[texto] || "gris"}`}>{texto}</span>
  );
}

export function Prioridad({ nivel }) {
  const mapa = { Urgente: "rojo", Alta: "naranja", Media: "ambar", Baja: "gris" };
  return <span className={`badge b-${mapa[nivel] || "gris"}`}>{nivel}</span>;
}

/* ------------------------------------------------------------------ toast */
export function toast(mensaje, tipo = "ok") {
  window.dispatchEvent(new CustomEvent("itn-toast", { detail: { mensaje, tipo } }));
}

export function Toasts() {
  const [items, setItems] = useState([]);
  useEffect(() => {
    const fn = (e) => {
      const id = Date.now() + Math.random();
      setItems((v) => [...v, { id, ...e.detail }]);
      setTimeout(() => setItems((v) => v.filter((t) => t.id !== id)), 4000);
    };
    window.addEventListener("itn-toast", fn);
    return () => window.removeEventListener("itn-toast", fn);
  }, []);
  const Icono = ({ t }) =>
    t === "ok" ? <Check size={15} weight="bold" /> : t === "error" ? <Warning size={15} weight="bold" /> : <Info size={15} weight="bold" />;
  return (
    <div className="toasts" aria-live="polite">
      {items.map((t) => (
        <div key={t.id} className={`toast toast-${t.tipo}`} role="status">
          <Icono t={t.tipo} />
          <span>{t.mensaje}</span>
        </div>
      ))}
    </div>
  );
}

/* ------------------------------------------------------------------ modal */
export function Modal({ titulo, onCerrar, children, pie, ancho }) {
  return (
    <div
      className="modal-fondo"
      onMouseDown={(e) => e.target === e.currentTarget && onCerrar()}
    >
      <div className="modal" style={ancho ? { maxWidth: ancho } : undefined} role="dialog" aria-modal="true">
        <div className="modal-cab">
          <strong>{titulo}</strong>
          <button className="btn btn-mini" onClick={onCerrar} aria-label="Cerrar">
            <X size={15} />
          </button>
        </div>
        <div className="modal-cuerpo">{children}</div>
        {pie && <div className="modal-pie">{pie}</div>}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ campo */
export function Campo({ etiqueta, ayuda, children, completo }) {
  return (
    <label className={`campo${completo ? " completo" : ""}`}>
      <span>{etiqueta}</span>
      {children}
      {ayuda && <span className="ayuda">{ayuda}</span>}
    </label>
  );
}

export function Cargando({ texto = "Cargando…" }) {
  return <div className="cargando">{texto}</div>;
}

/* ------------------------------------------------------------- vacío ---- */
export function Vacio({ icono, titulo, detalle, accion }) {
  return (
    <div className="vacio">
      {icono && <span className="ico">{icono}</span>}
      <strong>{titulo}</strong>
      {detalle && <span style={{ maxWidth: 430 }}>{detalle}</span>}
      {accion}
    </div>
  );
}

/* --------------------------------------------------- encabezado ---- */
export function Pagina({ etiqueta, titulo, sub, acciones }) {
  return (
    <header className="encabezado">
      <div>
        <span className="etiqueta">{etiqueta}</span>
        <h1>{titulo}</h1>
        {sub && <p className="sub">{sub}</p>}
      </div>
      {acciones && <div className="fila-acciones">{acciones}</div>}
    </header>
  );
}

/* ------------------------------------------------------------ panel ---- */
export function Panel({ titulo, acciones, children, cuerpo }) {
  return (
    <section className="panel">
      {(titulo || acciones) && (
        <div className="panel-cab">
          {titulo && <strong>{titulo}</strong>}
          {acciones}
        </div>
      )}
      {cuerpo !== false && <div className="panel-cuerpo">{children}</div>}
    </section>
  );
}

/* ------------------------------------------------------- equipo ---- */
export function EquipoForm({ inicial, onGuardar, onCancelar }) {
  const [f, setF] = useState({
    tipo: inicial?.tipo || "PC de escritorio",
    marca: inicial?.marca || "",
    modelo: inicial?.modelo || "",
    serial: inicial?.serial || "",
    notas: inicial?.notas || "",
  });
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const tipos = ["PC de escritorio", "Notebook", "All-in-One", "Impresora", "Servidor / Red", "Celular / Tablet", "CCTV", "POS", "Otro"];

  const guardar = async () => {
    try {
      await onGuardar(f);
    } catch (e) {
      toast(e.message, "error");
    }
  };

  return (
    <>
      <div className="rejilla">
        <Campo etiqueta="Tipo">
          <select value={f.tipo} onChange={set("tipo")}>
            {tipos.map((t) => (
              <option key={t}>{t}</option>
            ))}
          </select>
        </Campo>
        <Campo etiqueta="Marca">
          <input value={f.marca} onChange={set("marca")} placeholder="HP, Lenovo…" />
        </Campo>
        <Campo etiqueta="Modelo">
          <input value={f.modelo} onChange={set("modelo")} placeholder="ProDesk 400" />
        </Campo>
        <Campo etiqueta="N° de serie">
          <input className="mono" value={f.serial} onChange={set("serial")} />
        </Campo>
        <Campo etiqueta="Notas" completo>
          <textarea rows={2} value={f.notas} onChange={set("notas")} />
        </Campo>
      </div>
      <div className="modal-pie" style={{ padding: 0, border: "none", marginTop: 4 }}>
        <button className="btn" onClick={onCancelar}>
          Cancelar
        </button>
        <button className="btn btn-primario" onClick={guardar}>
          {inicial ? "Guardar" : "Agregar equipo"}
        </button>
      </div>
    </>
  );
}
