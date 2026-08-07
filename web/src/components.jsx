import { useEffect, useId, useRef, useState } from "react";
import { Check, Warning, Info, MagnifyingGlass, X } from "@phosphor-icons/react";
import { api, parseMoney } from "./api.js";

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

/* ------------------------------------------ buscador de clientes ---- */
// Combobox: se escribe y van apareciendo coincidencias (nombre, teléfono,
// email o id). Reemplaza a los <select> largos en órdenes, presupuestos,
// tickets y retiros.
export function ClienteBuscador({ valor, onElegir, onTexto, placeholder = "Escribí para buscar un cliente…", autoFocus }) {
  const [texto, setTexto] = useState(""); // lo que se ve en el input
  const [nombreSel, setNombreSel] = useState(""); // nombre del cliente elegido (prop valor)
  const [lista, setLista] = useState(null); // null = cargando/sin búsqueda
  const [abierto, setAbierto] = useState(false);
  const [sel, setSel] = useState(0);
  const [pos, setPos] = useState(null); // rect del input para el menú fijo
  const raiz = useRef(null);
  const tiempo = useRef(null);
  const contador = useRef(0); // descarta respuestas de búsquedas viejas
  const buscando = useRef(false); // ¿el usuario está escribiendo una búsqueda?
  const nombrePara = useRef(""); // id del cliente cuyo nombre ya conocemos
  const itemActivo = useRef(null);
  const listaId = useId();

  // Nombre del cliente ya elegido (p. ej. al venir de su ficha). Solo se
  // vuelca al input si no hay una búsqueda en curso, y solo se fetchea si
  // todavía no lo resolvimos (elegir() ya conoce el nombre).
  useEffect(() => {
    if (!valor) {
      setNombreSel("");
      if (!buscando.current) setTexto("");
      return;
    }
    if (nombrePara.current === valor) return;
    let vivo = true;
    api
      .cliente(valor)
      .then((d) => {
        if (!vivo) return;
        const n = d.cliente?.nombre || "";
        nombrePara.current = valor;
        setNombreSel(n);
        if (!buscando.current) setTexto(n);
      })
      .catch(() => {});
    return () => {
      vivo = false;
    };
  }, [valor]);

  // El menú se posiciona fijo sobre el input (funciona también dentro de
  // modales con scroll); se actualiza al scrollear o redimensionar.
  useEffect(() => {
    if (!abierto) return;
    const actualizar = () => {
      if (!raiz.current) return;
      const r = raiz.current.getBoundingClientRect();
      const n = { top: r.bottom + 6, left: r.left, width: r.width };
      setPos((prev) =>
        prev &&
        Math.abs(prev.top - n.top) < 1 &&
        Math.abs(prev.left - n.left) < 1 &&
        Math.abs(prev.width - n.width) < 1
          ? prev
          : n
      );
    };
    actualizar();
    window.addEventListener("scroll", actualizar, true);
    window.addEventListener("resize", actualizar);
    return () => {
      window.removeEventListener("scroll", actualizar, true);
      window.removeEventListener("resize", actualizar);
    };
  }, [abierto]);

  // Mantiene visible el ítem activo con el teclado.
  useEffect(() => {
    itemActivo.current?.scrollIntoView?.({ block: "nearest" });
  }, [sel]);

  // Cerrar sin elegir: si hay un cliente seleccionado se restaura su nombre
  // (evita que quede texto tipeado que no coincide con el cliente real); si
  // no hay selección, se conserva lo tipeado (modo filtro, ej. la lista).
  const cerrarSinElegir = () => {
    if (!buscando.current) return;
    buscando.current = false;
    if (nombreSel) {
      setTexto(nombreSel);
      onTexto?.(nombreSel);
    }
  };

  // Cerrar al hacer clic afuera.
  useEffect(() => {
    const fn = (e) => {
      if (raiz.current && !raiz.current.contains(e.target)) {
        setAbierto(false);
        cerrarSinElegir();
      }
    };
    document.addEventListener("mousedown", fn);
    return () => document.removeEventListener("mousedown", fn);
  }, [nombreSel, onTexto]);

  useEffect(() => () => clearTimeout(tiempo.current), []);

  const buscar = (t) => {
    buscando.current = true;
    setTexto(t);
    onTexto?.(t);
    setAbierto(true);
    setSel(0);
    if (!t.trim()) {
      setLista(null);
      return;
    }
    const marca = ++contador.current;
    clearTimeout(tiempo.current);
    tiempo.current = setTimeout(() => {
      api
        .clientes(t.trim())
        .then((r) => {
          if (marca !== contador.current) return; // respuesta vieja
          setLista(r || []);
          setAbierto(true);
        })
        .catch(() => {
          if (marca === contador.current) setLista([]);
        });
    }, 200);
  };

  const elegir = (c) => {
    buscando.current = false;
    nombrePara.current = c.id;
    setNombreSel(c.nombre);
    setTexto(c.nombre);
    onTexto?.(c.nombre);
    setLista(null);
    setAbierto(false);
    onElegir(c.id);
  };

  const limpiar = () => {
    buscando.current = false;
    nombrePara.current = "";
    setNombreSel("");
    setTexto("");
    onTexto?.("");
    setLista(null);
    setAbierto(false);
    onElegir("");
  };

  const tecla = (e) => {
    if (e.key === "Escape") {
      setAbierto(false);
      cerrarSinElegir();
      return;
    }
    if (!abierto || !lista || lista.length === 0) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setSel((s) => Math.min(s + 1, lista.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setSel((s) => Math.max(s - 1, 0));
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (lista[sel]) elegir(lista[sel]);
    }
  };

  return (
    <div className="cbuscador" ref={raiz}>
      <MagnifyingGlass size={15} weight="bold" />
      <input
        value={texto}
        onChange={(e) => buscar(e.target.value)}
        onFocus={() => {
          if (texto.trim()) buscar(texto);
          else setAbierto(true);
        }}
        onKeyDown={tecla}
        placeholder={placeholder}
        autoFocus={autoFocus}
        role="combobox"
        aria-expanded={abierto}
        aria-autocomplete="list"
        aria-controls={abierto ? listaId : undefined}
        aria-activedescendant={abierto && lista && lista.length > 0 ? `${listaId}-${sel}` : undefined}
      />
      {valor && (
        <button className="cbuscador-limpiar" onClick={limpiar} title="Quitar cliente" aria-label="Quitar cliente">
          <X size={12} weight="bold" />
        </button>
      )}
      {abierto && pos && (
        <div
          id={listaId}
          role="listbox"
          className="cbuscador-lista"
          style={{ position: "fixed", top: pos.top, left: pos.left, width: pos.width, zIndex: 90 }}
        >
          {!lista ? (
            <div className="cbuscador-vacio">{texto.trim() ? "Buscando…" : "Escribí para ver coincidencias…"}</div>
          ) : lista.length === 0 ? (
            <div className="cbuscador-vacio">Sin coincidencias para «{texto}».</div>
          ) : (
            lista.map((c, i) => (
              <div
                key={c.id}
                id={`${listaId}-${i}`}
                role="option"
                aria-selected={i === sel}
                ref={i === sel ? itemActivo : null}
                className={`cbuscador-item${i === sel ? " activo" : ""}`}
                onMouseEnter={() => setSel(i)}
                onMouseDown={(e) => e.preventDefault()}
                onClick={() => elegir(c)}
              >
                <span style={{ minWidth: 0 }}>
                  <strong style={{ display: "block", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{c.nombre}</strong>
                  <span className="mono dim" style={{ fontSize: 11 }}>{c.id}</span>
                </span>
                <span className="dim mono" style={{ fontSize: 12 }}>{c.telefono}</span>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}

/* -------------------------------------------- ajuste de totales ---- */
// Entrada de descuento/aumento con unidad $/% : un monto fijo y/o un
// porcentaje del subtotal. `valor` es { modo: "$" | "%", monto, pct }.
export function AjusteEntrada({ etiqueta, valor, onCambio }) {
  const esPct = valor?.modo === "%";
  return (
    <div className="ajuste-entrada">
      <span className="ajuste-etiqueta">{etiqueta}</span>
      <div className="ajuste-controles">
        <div className="seg" role="group" aria-label={`Unidad de ${etiqueta.toLowerCase()}`}>
          <button
            type="button"
            className={`seg-btn${esPct ? "" : " activo"}`}
            onClick={() => onCambio({ ...valor, modo: "$" })}
            aria-pressed={!esPct}
          >
            $
          </button>
          <button
            type="button"
            className={`seg-btn${esPct ? " activo" : ""}`}
            onClick={() => onCambio({ ...valor, modo: "%" })}
            aria-pressed={esPct}
          >
            %
          </button>
        </div>
        <input
          className="mono"
          inputMode="decimal"
          placeholder="0"
          value={esPct ? valor.pct : valor.monto}
          onChange={(e) => onCambio({ ...valor, [esPct ? "pct" : "monto"]: e.target.value })}
        />
      </div>
    </div>
  );
}

// Desglosa un ajuste { modo, monto, pct } en sus partes y el monto efectivo
// para un subtotal dado: pct% del subtotal + monto fijo. El porcentaje se
// acota a 0–100 igual que en el backend, para que la vista previa coincida
// con lo que se guarda.
export function valorAjuste(v, subtotal = 0) {
  const monto = parseMoney(v?.monto);
  const pct = Math.min(100, Math.max(0, parseFloat(String(v?.pct ?? "0").replace(",", ".")) || 0));
  return { monto, pct, total: (subtotal * pct) / 100 + monto };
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
      {cuerpo !== false ? (
        <div className="panel-cuerpo">{children}</div>
      ) : (
        children
      )}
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
