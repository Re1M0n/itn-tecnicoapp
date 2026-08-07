import { useEffect, useRef, useState } from "react";
import { api, dinero, fechaLinda, parseMoney, urlRecibo, urlTicketOrden } from "../api.js";
import { AjusteEntrada, Badge, Campo, Cargando, ClienteBuscador, EquipoForm, Modal, Pagina, Panel, Vacio, toast, valorAjuste } from "../components.jsx";
import { navegar } from "../router.jsx";
import {
  Wrench, Plus, MagnifyingGlass, Trash, Printer, WhatsappLogo, FileText, ClipboardText, PencilSimple,
} from "@phosphor-icons/react";

const MODALIDADES = ["En taller", "Servicio a domicilio", "Remoto"];

/* ============================================================ lista ==== */
export function OrdenesLista({ estado = "activas" }) {
  const [pest, setPest] = useState(estado);
  const [lista, setLista] = useState(null);
  const [error, setError] = useState("");

  const cargar = (e) => {
    setPest(e);
    api
      .ordenes(e)
      .then(setLista)
      .catch((er) => setError(er.message));
  };

  useEffect(() => {
    cargar(pest);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const totalSaldo = (lista || []).reduce((a, o) => a + (o.saldo || 0), 0);

  return (
    <>
      <Pagina
        etiqueta="Operación"
        titulo="Órdenes de reparación"
        sub={
          lista
            ? `${lista.length} órdenes · saldo por cobrar ${dinero(totalSaldo)}`
            : "…"
        }
        acciones={
          <button className="btn btn-primario" onClick={() => navegar("/ordenes/nueva")}>
            <Plus size={16} weight="bold" /> Nueva orden
          </button>
        }
      />
      <div className="chips">
        {[
          ["activas", "Activas"],
          ["todas", "Todas"],
        ].map(([k, l]) => (
          <button key={k} className={`chip${pest === k ? " activo" : ""}`} onClick={() => cargar(k)}>
            {l}
          </button>
        ))}
      </div>

      {error && <Vacio titulo="Error" detalle={error} />}
      {!lista && !error && <Cargando texto="Cargando órdenes…" />}
      {lista && lista.length === 0 && (
        <Vacio
          icono={<Wrench size={30} />}
          titulo={pest === "activas" ? "No hay órdenes activas" : "No hay órdenes"}
          detalle="Recibí un equipo y creá la orden de reparación."
          accion={
            <button className="btn btn-primario" onClick={() => navegar("/ordenes/nueva")}>
              <Plus size={16} /> Nueva orden
            </button>
          }
        />
      )}
      {lista && lista.length > 0 && (
        <section className="panel">
          <div className="tabla-envoltura">
            <table className="tabla">
              <thead>
                <tr>
                  <th>Orden</th>
                  <th>Cliente</th>
                  <th>Equipo</th>
                  <th>Modalidad</th>
                  <th>Estado</th>
                  <th className="num">Total</th>
                  <th className="num">Saldo</th>
                </tr>
              </thead>
              <tbody>
                {lista.map((o) => (
                  <tr className="clicable" key={o.id} onClick={() => navegar(`/ordenes/${o.id}`)}>
                    <td className="id-celda">{o.id}</td>
                    <td>{o.cliente_nombre}</td>
                    <td className="dim" style={{ maxWidth: 170 }}>
                      <span style={{ display: "inline-block", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", maxWidth: 170 }}>
                        {o.equipo_txt || "—"}
                      </span>
                    </td>
                    <td className="dim">{o.modalidad}</td>
                    <td>
                      <Badge texto={o.estado} />
                    </td>
                    <td className="num">{dinero(o.total)}</td>
                    <td className="num" style={{ color: o.saldo > 0 ? "var(--ambar)" : "var(--verde)" }}>
                      {dinero(o.saldo)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </>
  );
}

/* ==================================================== selector precios ==== */
function SelectorPrecios({ onElegir, onCerrar }) {
  const [precios, setPrecios] = useState(null);
  const [q, setQ] = useState("");
  const tiempo = useRef(null);

  useEffect(() => {
    api.precios().then(setPrecios).catch((e) => toast(e.message, "error"));
  }, []);

  const buscar = (t) => {
    setQ(t);
    clearTimeout(tiempo.current);
    tiempo.current = setTimeout(() => api.precios(t).then(setPrecios).catch(() => {}), 200);
  };

  const grupos = (precios || []).reduce((acc, p) => {
    (acc[p.categoria] = acc[p.categoria] || []).push(p);
    return acc;
  }, {});

  return (
    <Modal titulo="Agregar desde la lista de precios" onCerrar={onCerrar} ancho="560px">
      <div className="buscador">
        <MagnifyingGlass size={15} weight="bold" />
        <input value={q} onChange={(e) => buscar(e.target.value)} placeholder="Buscar servicio o repuesto…" autoFocus />
      </div>
      <div className="panel" style={{ maxHeight: 380, overflowY: "auto" }}>
        {!precios ? (
          <Cargando texto="Cargando precios…" />
        ) : (
          Object.entries(grupos).map(([cat, items]) => (
            <div key={cat}>
              <div className="etiqueta" style={{ padding: "10px 14px 2px" }}>
                {cat}
              </div>
              {items.map((p) => (
                <div
                  key={p.id}
                  className="h-item"
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    gap: 10,
                    padding: "8px 14px",
                    cursor: "pointer",
                    borderBottom: "1px solid var(--borde)",
                  }}
                  onClick={() => onElegir(p)}
                >
                  <span>
                    {p.descripcion}
                    {p.codigo ? <span className="dim mono" style={{ marginLeft: 6, fontSize: 11 }}>{p.codigo}</span> : null}
                  </span>
                  <span className="num" style={{ fontWeight: 700 }}>
                    {dinero(p.precio)}
                  </span>
                </div>
              ))}
            </div>
          ))
        )}
      </div>
      <div className="modal-pie" style={{ padding: 0, border: "none" }}>
        <button className="btn" onClick={onCerrar}>
          Cancelar
        </button>
      </div>
    </Modal>
  );
}

/* ============================================================ nueva ==== */
export function OrdenNueva({ clienteInicial = "" }) {
  const [equipos, setEquipos] = useState([]);
  const [proveedores, setProveedores] = useState([]);
  const [f, setF] = useState({
    cliente_id: clienteInicial || "",
    equipo_id: "",
    modalidad: "En taller",
    problema: "",
    diagnostico: "",
    fecha_prometida: "",
  });
  const [items, setItems] = useState([]);
  const [selector, setSelector] = useState(false);
  const [manual, setManual] = useState({ descripcion: "", cantidad: 1, precio_unitario: "" });
  const [ajuste, setAjuste] = useState({
    desc: { modo: "$", monto: "", pct: "" },
    rec: { modo: "$", monto: "", pct: "" },
  });
  const [enviando, setEnviando] = useState(false);
  const [equipoNuevo, setEquipoNuevo] = useState(false);

  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  useEffect(() => {
    api.proveedores().then(setProveedores).catch(() => {});
  }, []);

  // Si la orden se abre con un cliente pre-seleccionado (desde su detalle),
  // cargá los equipos de ese cliente desde el arranque.
  useEffect(() => {
    if (f.cliente_id) {
      api
        .cliente(f.cliente_id)
        .then((d) => setEquipos(d.equipos || []))
        .catch(() => setEquipos([]));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const elegirCliente = async (cid) => {
    setF({ ...f, cliente_id: cid, equipo_id: "" });
    if (!cid) return setEquipos([]);
    try {
      const d = await api.cliente(cid);
      setEquipos(d.equipos || []);
    } catch {
      setEquipos([]);
    }
  };

  const crearEquipo = async (frm) => {
    if (!f.cliente_id) return;
    try {
      const nuevo = await api.crearEquipo(f.cliente_id, frm);
      // Refresco optimista: el equipo ya existe; el fetch completo después es
      // por si el cliente tenía más equipos (no debe tumbar el cierre del modal).
      setEquipos((prev) => (nuevo && !prev.some((e) => e.id === nuevo.id) ? [...prev, nuevo] : prev));
      setF((prev) => ({ ...prev, equipo_id: nuevo?.id || "" }));
      setEquipoNuevo(false);
      toast("Equipo agregado.");
      api
        .cliente(f.cliente_id)
        .then((d) => setEquipos(d.equipos || []))
        .catch(() => {});
    } catch (e) {
      toast(e.message, "error");
    }
  };

  // Al agregar desde la lista de precios: si el ítem tiene control de stock
  // es un repuesto; con stock 0 arranca directo como "a pedir" (proveedor).
  const agregar = (p) => {
    const tipo = p.stock >= 0 ? "repuesto" : "servicio";
    const origen = p.stock === 0 ? "proveedor" : p.stock >= 0 ? "taller" : "";
    setItems((v) => [
      ...v,
      {
        descripcion: p.descripcion, cantidad: 1, precio_unitario: p.precio,
        tipo, codigo: p.codigo || "", origen,
        proveedor: origen === "proveedor" ? p.proveedor || proveedores[0]?.nombre || "" : "",
      },
    ]);
    setSelector(false);
    toast("Ítem agregado.");
  };

  const cambiarItem = (i, k, v) => {
    setItems((arr) =>
      arr.map((it, j) => {
        if (j !== i) return it;
        const next = { ...it, [k]: v };
        if (k === "tipo" && v === "servicio") next.origen = "";
        if (k === "origen" && v === "taller") next.proveedor = "";
        if (k === "origen" && v === "proveedor" && !next.proveedor && proveedores[0]) {
          next.proveedor = proveedores[0].nombre;
        }
        return next;
      })
    );
  };

  const agregarManual = () => {
    if (!manual.descripcion.trim()) return;
    setItems((v) => [
      ...v,
      {
        descripcion: manual.descripcion, cantidad: Math.max(1, parseInt(manual.cantidad, 10) || 1),
        precio_unitario: parseMoney(manual.precio_unitario), tipo: "servicio", codigo: "", origen: "", proveedor: "",
      },
    ]);
    setManual({ descripcion: "", cantidad: 1, precio_unitario: "" });
  };

  const subtotal = items.reduce((a, it) => a + it.cantidad * it.precio_unitario, 0);
  const dAjuste = valorAjuste(ajuste.desc, subtotal);
  const rAjuste = valorAjuste(ajuste.rec, subtotal);
  const total = Math.max(0, subtotal - dAjuste.total + rAjuste.total);

  const guardar = async () => {
    if (!f.cliente_id) return toast("Elegí el cliente.", "error");
    if (items.length === 0) return toast("Agregá al menos un ítem.", "error");
    setEnviando(true);
    try {
      const o = await api.crearOrden({
        ...f,
        items,
        descuento: dAjuste.monto,
        descuento_pct: dAjuste.pct,
        recargo: rAjuste.monto,
        recargo_pct: rAjuste.pct,
      });
      toast("Orden creada.");
      navegar(`/ordenes/${o.id}`);
    } catch (e) {
      toast(e.message, "error");
      setEnviando(false);
    }
  };

  return (
    <>
      <div className="miga">
        <a onClick={() => navegar("/ordenes")}>Órdenes</a> / Nueva
      </div>
      <Pagina
        etiqueta="Operación"
        titulo="Nueva orden de reparación"
        sub="Cliente, equipo y los ítems del presupuesto."
        acciones={
          <button className="btn btn-primario" onClick={guardar} disabled={enviando}>
            <ClipboardText size={16} /> Guardar orden
          </button>
        }
      />

      <div className="dos-col" style={{ marginBottom: 16 }}>
        <Panel titulo="Datos de la reparación">
          <div className="rejilla">
            <Campo etiqueta="Cliente *" completo>
              <ClienteBuscador valor={f.cliente_id} onElegir={elegirCliente} autoFocus />
              {!f.cliente_id && (
                <span className="ayuda">
                  Escribí el nombre, teléfono o email y elegí una coincidencia. ¿No está?{" "}
                  <a onClick={() => navegar("/clientes")}>Cargalo en Clientes</a>
                </span>
              )}
            </Campo>
            <Campo etiqueta="Equipo">
              <div style={{ display: "flex", gap: 8 }}>
                <select value={f.equipo_id} onChange={set("equipo_id")} disabled={!f.cliente_id} style={{ flex: 1 }}>
                  <option value="">Sin equipo / no aplica</option>
                  {equipos.map((e) => (
                    <option key={e.id} value={e.id}>
                      {e.tipo} {e.marca} {e.modelo} ({e.id})
                    </option>
                  ))}
                </select>
                <button
                  className="btn btn-mini"
                  disabled={!f.cliente_id}
                  onClick={() => setEquipoNuevo(true)}
                  title="Agregar equipo a este cliente"
                >
                  <Plus size={14} weight="bold" /> Equipo
                </button>
              </div>
              {f.cliente_id && equipos.length === 0 && (
                <span className="ayuda">
                  Este cliente no tiene equipos cargados. Agregá uno con «+ Equipo», o dejá "Sin equipo" para servicios remotos.
                </span>
              )}
            </Campo>
            <Campo etiqueta="Modalidad">
              <select value={f.modalidad} onChange={set("modalidad")}>
                {MODALIDADES.map((m) => (
                  <option key={m}>{m}</option>
                ))}
              </select>
            </Campo>
            <Campo etiqueta="Fecha prometida">
              <input type="date" value={f.fecha_prometida} onChange={set("fecha_prometida")} />
            </Campo>
            <Campo etiqueta="Problema que trae el equipo" completo>
              <textarea rows={2} value={f.problema} onChange={set("problema")} placeholder="Ej: no enciende tras un corte de luz" />
            </Campo>
            <Campo etiqueta="Diagnóstico / presupuesto" completo>
              <textarea rows={2} value={f.diagnostico} onChange={set("diagnostico")} placeholder="Lo que encontrás al revisar (opcional)" />
            </Campo>
          </div>
        </Panel>

        <Panel titulo="Ítems del presupuesto">
          {items.length === 0 ? (
            <Vacio
              titulo="Sin ítems todavía"
              detalle="Agregá servicios o repuestos desde la lista de precios o a mano."
            />
          ) : (
            <div className="tabla-envoltura">
              <table className="tabla">
                <thead>
                  <tr>
                    <th>Descripción</th>
                    <th>Tipo</th>
                    <th>Origen</th>
                    <th className="num">Cant</th>
                    <th className="num">P. unit</th>
                    <th className="num">Subtotal</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((it, i) => (
                    <tr key={i}>
                      <td>{it.descripcion}</td>
                      <td>
                        <select
                          style={{ fontSize: 12, padding: "3px 4px", maxWidth: 96 }}
                          value={it.tipo}
                          onChange={(e) => cambiarItem(i, "tipo", e.target.value)}
                          title="Tipo de ítem"
                        >
                          <option value="servicio">Servicio</option>
                          <option value="repuesto">Repuesto</option>
                          <option value="insumo">Insumo</option>
                        </select>
                      </td>
                      <td>
                        {it.tipo === "servicio" ? (
                          <span className="dim">—</span>
                        ) : (
                          <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                            <select
                              style={{ fontSize: 12, padding: "3px 4px", maxWidth: 104 }}
                              value={it.origen}
                              onChange={(e) => cambiarItem(i, "origen", e.target.value)}
                              title="¿De dónde sale el repuesto/insumo?"
                            >
                              <option value="taller">En taller</option>
                              <option value="proveedor">A pedir</option>
                            </select>
                            {it.origen === "proveedor" && (
                              <select
                                style={{ fontSize: 12, padding: "3px 4px", maxWidth: 130 }}
                                value={it.proveedor}
                                onChange={(e) => cambiarItem(i, "proveedor", e.target.value)}
                                title="Proveedor"
                              >
                                {proveedores.length === 0 && <option value="">—</option>}
                                {proveedores.map((p) => (
                                  <option key={p.id} value={p.nombre}>
                                    {p.nombre}
                                  </option>
                                ))}
                              </select>
                            )}
                          </div>
                        )}
                      </td>
                      <td className="num">{it.cantidad}</td>
                      <td className="num">{dinero(it.precio_unitario)}</td>
                      <td className="num">{dinero(it.cantidad * it.precio_unitario)}</td>
                      <td style={{ textAlign: "right" }}>
                        <button
                          className="btn btn-enlace peligro"
                          onClick={() => setItems((v) => v.filter((_, j) => j !== i))}
                        >
                          <Trash size={14} />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div style={{ display: "flex", gap: 8, margin: "12px 0", flexWrap: "wrap" }}>
            <button className="btn" onClick={() => setSelector(true)}>
              <MagnifyingGlass size={15} /> Desde la lista de precios
            </button>
            <button
              className="btn"
              onClick={agregarManual}
              disabled={!manual.descripcion.trim()}
            >
              <Plus size={15} /> Agregar manual
            </button>
          </div>

          <div className="rejilla">
            <Campo etiqueta="Descripción (manual)">
              <input
                value={manual.descripcion}
                onChange={(e) => setManual({ ...manual, descripcion: e.target.value })}
                placeholder="Ej: cambio de pasta térmica"
              />
            </Campo>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
              <Campo etiqueta="Cant.">
                <input
                  className="mono"
                  type="number"
                  min="1"
                  value={manual.cantidad}
                  onChange={(e) => setManual({ ...manual, cantidad: e.target.value })}
                />
              </Campo>
              <Campo etiqueta="Precio">
                <input
                  className="mono"
                  value={manual.precio_unitario}
                  onChange={(e) => setManual({ ...manual, precio_unitario: e.target.value })}
                  placeholder="15000"
                />
              </Campo>
            </div>
          </div>

          <div className="rejilla" style={{ marginBottom: 10 }}>
            <AjusteEntrada
              etiqueta="Descuento"
              valor={ajuste.desc}
              onCambio={(v) => setAjuste({ ...ajuste, desc: v })}
            />
            <AjusteEntrada
              etiqueta="Aumento"
              valor={ajuste.rec}
              onCambio={(v) => setAjuste({ ...ajuste, rec: v })}
            />
          </div>

          <div
            style={{
              display: "grid",
              gap: 5,
              borderTop: "1px solid var(--borde)",
              marginTop: 14,
              paddingTop: 12,
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between" }}>
              <span className="dim">SUBTOTAL</span>
              <span className="mono">{dinero(subtotal)}</span>
            </div>
            {dAjuste.total > 0 && (
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <span className="dim">Descuento</span>
                <span className="mono" style={{ color: "var(--rojo)" }}>
                  −{dinero(dAjuste.total)}{dAjuste.pct > 0 ? ` (${dAjuste.pct}%)` : ""}
                </span>
              </div>
            )}
            {rAjuste.total > 0 && (
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <span className="dim">Aumento</span>
                <span className="mono" style={{ color: "var(--ambar)" }}>
                  +{dinero(rAjuste.total)}{rAjuste.pct > 0 ? ` (${rAjuste.pct}%)` : ""}
                </span>
              </div>
            )}
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <span className="dim">TOTAL</span>
              <span className="mono" style={{ fontSize: 20, fontWeight: 700 }}>
                {dinero(total)}
              </span>
            </div>
          </div>
        </Panel>
      </div>

      {selector && <SelectorPrecios onElegir={agregar} onCerrar={() => setSelector(false)} />}
      {equipoNuevo && (
        <Modal titulo="Nuevo equipo" onCerrar={() => setEquipoNuevo(false)}>
          <EquipoForm inicial={null} onGuardar={crearEquipo} onCancelar={() => setEquipoNuevo(false)} />
        </Modal>
      )}
    </>
  );
}

export function OrdenDetalle({ id }) {
  const [d, setD] = useState(null);
  const [error, setError] = useState("");
  const [selector, setSelector] = useState(false);
  const [adelanto, setAdelanto] = useState("");
  const [editandoAdelanto, setEditandoAdelanto] = useState(false);
  const [ajuste, setAjuste] = useState({
    desc: { modo: "$", monto: "", pct: "" },
    rec: { modo: "$", monto: "", pct: "" },
  });
  const [editandoAjuste, setEditandoAjuste] = useState(false);
  const [proveedores, setProveedores] = useState([]);
  const [editandoDatos, setEditandoDatos] = useState(false);
  const [datos, setDatos] = useState(null);
  const [equiposEdit, setEquiposEdit] = useState([]);
  const [editandoItem, setEditandoItem] = useState(-1);
  const [itemForm, setItemForm] = useState(null);

  const cargar = () =>
    api
      .orden(id)
      .then((r) => {
        setD(r);
        setAdelanto(String(r.orden.adelanto ?? 0));
        setAjuste({
          desc: {
            modo: (r.orden.descuento_pct || 0) > 0 ? "%" : "$",
            monto: String(r.orden.descuento ?? 0),
            pct: String(r.orden.descuento_pct ?? 0),
          },
          rec: {
            modo: (r.orden.recargo_pct || 0) > 0 ? "%" : "$",
            monto: String(r.orden.recargo ?? 0),
            pct: String(r.orden.recargo_pct ?? 0),
          },
        });
      })
      .catch((e) => setError(e.message));

  useEffect(() => {
    cargar();
    api.proveedores().then(setProveedores).catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  if (error) return <Vacio titulo="Orden no encontrada" detalle={error} />;
  if (!d) return <Cargando texto="Cargando orden…" />;
  const o = d.orden;

  const cambiarEstado = async (nuevo) => {
    try {
      await api.estadoOrden(id, nuevo);
      toast(`Orden → ${nuevo}`);
      cargar();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const agregarItem = (p) => {
    const tipo = p.stock >= 0 ? "repuesto" : "servicio";
    const origen = p.stock === 0 ? "proveedor" : p.stock >= 0 ? "taller" : "";
    api
      .agregarItem(id, {
        descripcion: p.descripcion, cantidad: 1, precio_unitario: p.precio,
        tipo, codigo: p.codigo || "", origen,
        proveedor: origen === "proveedor" ? p.proveedor || proveedores[0]?.nombre || "" : "",
      })
      .then(() => {
        setSelector(false);
        toast("Ítem agregado.");
        cargar();
      })
      .catch((e) => toast(e.message, "error"));
  };

  const quitarItem = (idx) => {
    if (!confirm("¿Quitar este ítem?")) return;
    api.quitarItem(id, idx).then(cargar).catch((e) => toast(e.message, "error"));
  };

  const cargarEquiposEdit = (cid) => {
    if (!cid) return setEquiposEdit([]);
    api.cliente(cid).then((x) => setEquiposEdit(x.equipos || [])).catch(() => setEquiposEdit([]));
  };

  const abrirEditarDatos = () => {
    setDatos({
      cliente_id: o.cliente_id,
      equipo_id: o.equipo_id || "",
      modalidad: o.modalidad,
      problema: o.problema || "",
      diagnostico: o.diagnostico || "",
      fecha_prometida: o.fecha_prometida || "",
    });
    cargarEquiposEdit(o.cliente_id);
    setEditandoDatos(true);
  };

  const guardarDatos = async () => {
    if (!datos.cliente_id) return toast("Elegí el cliente.", "error");
    try {
      await api.editarOrden(id, datos);
      toast("Datos de la reparación actualizados.");
      setEditandoDatos(false);
      cargar();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const abrirItem = (i) => {
    const it = d.items[i];
    setItemForm({
      descripcion: it.descripcion,
      cantidad: String(it.cantidad),
      precio_unitario: String(it.precio_unitario),
      tipo: it.tipo || "servicio",
      origen: it.origen || "",
      proveedor: it.proveedor || "",
    });
    setEditandoItem(i);
  };

  const guardarItem = async (i) => {
    const f = itemForm;
    if (!(f?.descripcion || "").trim()) return toast("La descripción no puede quedar vacía.", "error");
    try {
      await api.editarItem(id, i, {
        descripcion: (f?.descripcion || "").trim(),
        cantidad: Math.max(1, parseInt(f?.cantidad, 10) || 1),
        precio_unitario: parseMoney(f?.precio_unitario),
        tipo: f?.tipo || "servicio",
        origen: f?.origen || "",
        proveedor: f?.proveedor || "",
      });
      toast("Ítem actualizado.");
      setEditandoItem(-1);
      cargar();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const guardarAdelanto = async () => {
    try {
      await api.adelanto(id, parseMoney(adelanto));
      toast("Adelanto guardado.");
      setEditandoAdelanto(false);
      cargar();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const guardarAjuste = async () => {
    const d = valorAjuste(ajuste.desc);
    const r = valorAjuste(ajuste.rec);
    try {
      await api.ajusteOrden(id, {
        descuento: d.monto,
        descuento_pct: d.pct,
        recargo: r.monto,
        recargo_pct: r.pct,
      });
      toast("Ajuste guardado.");
      setEditandoAjuste(false);
      cargar();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const avisarWhatsapp = async () => {
    try {
      const r = await api.whatsapp(id);
      window.open(r.url, "_blank");
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const saldo = Math.max(0, o.saldo);

  return (
    <>
      <div className="miga">
        <a onClick={() => navegar("/ordenes")}>Órdenes</a> / {id}
      </div>
      <Pagina
        etiqueta="Orden de reparación"
        titulo={
          <span className="detalle-cab">
            <span className="detalle-titulo">{id}</span>
            <Badge texto={o.estado} />
          </span>
        }
        sub={`${o.modalidad} · creada ${fechaLinda(o.creado)}`}
        acciones={
          <>
            <button className="btn" onClick={() => navegar(`/ordenes/${id}/editar`)} title="Editar la orden completa: datos, ítems, adelanto y descuentos/aumentos">
              <PencilSimple size={16} /> Editar orden
            </button>
            {o.estados_posibles.map((e) => (
              <button key={e} className="btn btn-primario" onClick={() => cambiarEstado(e)}>
                Pasar a «{e}»
              </button>
            ))}
          </>
        }
      />

      <div className="dos-col" style={{ marginBottom: 16 }}>
        <Panel
          titulo="Información"
          acciones={
            <button className="btn btn-mini" onClick={abrirEditarDatos} title="Editar cliente, equipo, problema y fechas">
              <PencilSimple size={14} weight="bold" /> Editar datos
            </button>
          }
        >
          <div className="info-grid">
            <div className="campo-dato">
              <div className="clave">Cliente</div>
              <div className="valor">
                <a onClick={() => navegar(`/clientes/${o.cliente_id}`)}>{d.cliente?.nombre}</a>
                <span className="dim mono" style={{ marginLeft: 6, fontSize: 12 }}>{d.cliente?.telefono || ""}</span>
              </div>
            </div>
            <div className="campo-dato">
              <div className="clave">Equipo</div>
              <div className="valor">{d.equipo ? `${d.equipo.tipo} ${d.equipo.marca} ${d.equipo.modelo}` : "—"}</div>
            </div>
            <div className="campo-dato" style={{ gridColumn: "1 / -1" }}>
              <div className="clave">Problema</div>
              <div className="valor">{o.problema || "—"}</div>
            </div>
            {o.diagnostico && (
              <div className="campo-dato" style={{ gridColumn: "1 / -1" }}>
                <div className="clave">Diagnóstico</div>
                <div className="valor">{o.diagnostico}</div>
              </div>
            )}
            <div className="campo-dato">
              <div className="clave">Fecha prometida</div>
              <div className="valor mono">{o.fecha_prometida || "—"}</div>
            </div>
            <div className="campo-dato">
              <div className="clave">Entregada</div>
              <div className="valor mono">{o.entregado_fecha ? fechaLinda(o.entregado_fecha) : "—"}</div>
            </div>
          </div>
        </Panel>

        <Panel titulo="Totales">
          <div className="info-grid">
            <div className="campo-dato">
              <div className="clave">Subtotal</div>
              <div className="valor mono">{dinero(o.subtotal)}</div>
            </div>
            <div className="campo-dato">
              <div className="clave">Saldo a abonar</div>
              <div className="valor grande mono" style={{ color: saldo > 0 ? "var(--ambar)" : "var(--verde)" }}>
                {dinero(saldo)}
              </div>
            </div>
            <div className="campo-dato">
              <div className="clave">Descuento</div>
              <div className="valor mono" style={{ color: (o.descuento || 0) > 0 || (o.descuento_pct || 0) > 0 ? "var(--rojo)" : undefined }}>
                {(o.descuento || 0) > 0 || (o.descuento_pct || 0) > 0
                  ? `−${[o.descuento ? dinero(o.descuento) : null, o.descuento_pct ? `${o.descuento_pct}%` : null].filter(Boolean).join(" ")}`
                  : dinero(0)}
              </div>
            </div>
            <div className="campo-dato">
              <div className="clave">Aumento</div>
              <div className="valor mono" style={{ color: (o.recargo || 0) > 0 || (o.recargo_pct || 0) > 0 ? "var(--ambar)" : undefined }}>
                {(o.recargo || 0) > 0 || (o.recargo_pct || 0) > 0
                  ? `+${[o.recargo ? dinero(o.recargo) : null, o.recargo_pct ? `${o.recargo_pct}%` : null].filter(Boolean).join(" ")}`
                  : dinero(0)}
              </div>
            </div>
            <div className="campo-dato">
              <div className="clave">Total a cobrar</div>
              <div className="valor grande mono">{dinero(o.total)}</div>
            </div>
            <div className="campo-dato" style={{ gridColumn: "1 / -1" }}>
              <div className="clave">Adelanto</div>
              {editandoAdelanto ? (
                <div style={{ display: "flex", gap: 6, marginTop: 4 }}>
                  <input
                    className="mono"
                    style={{ width: 130, background: "var(--bg)", border: "1px solid var(--borde2)", borderRadius: 6, color: "var(--texto)", padding: "5px 8px" }}
                    value={adelanto}
                    onChange={(e) => setAdelanto(e.target.value)}
                    autoFocus
                  />
                  <button className="btn btn-mini btn-primario" onClick={guardarAdelanto}>
                    Guardar
                  </button>
                  <button className="btn btn-mini" onClick={() => setEditandoAdelanto(false)}>
                    Cancelar
                  </button>
                </div>
              ) : (
                <div className="valor">
                  <span className="mono" style={{ fontWeight: 700 }}>{dinero(o.adelanto)}</span>{" "}
                  <button className="btn btn-enlace" onClick={() => setEditandoAdelanto(true)}>
                    Editar
                  </button>
                </div>
              )}
            </div>
            <div className="campo-dato" style={{ gridColumn: "1 / -1" }}>
              <div className="clave">Ajuste (descuento / aumento)</div>
              {editandoAjuste ? (
                <div style={{ display: "flex", gap: 6, marginTop: 4, flexWrap: "wrap", alignItems: "flex-start" }}>
                  <div style={{ display: "grid", gap: 6, flex: 1, minWidth: 210 }}>
                    <AjusteEntrada
                      etiqueta="Descuento"
                      valor={ajuste.desc}
                      onCambio={(v) => setAjuste({ ...ajuste, desc: v })}
                    />
                    <AjusteEntrada
                      etiqueta="Aumento"
                      valor={ajuste.rec}
                      onCambio={(v) => setAjuste({ ...ajuste, rec: v })}
                    />
                  </div>
                  <button className="btn btn-mini btn-primario" onClick={guardarAjuste}>
                    Guardar
                  </button>
                  <button className="btn btn-mini" onClick={() => setEditandoAjuste(false)}>
                    Cancelar
                  </button>
                </div>
              ) : (
                <div className="valor">
                  <button className="btn btn-enlace" onClick={() => setEditandoAjuste(true)}>
                    Editar descuento / aumento
                  </button>
                </div>
              )}
            </div>
          </div>

          <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 14, borderTop: "1px solid var(--borde)", paddingTop: 12 }}>
            {o.estado === "Listo" && (
              <button className="btn" onClick={avisarWhatsapp} disabled={!d.cliente?.telefono}>
                <WhatsappLogo size={16} /> Avisar por WhatsApp
              </button>
            )}
            <a className="btn" href={urlTicketOrden(id)} target="_blank" rel="noreferrer" title="Impresora térmica de escritorio (80 mm)">
              <Printer size={16} /> Ticket 80 mm
            </a>
            <a className="btn" href={urlTicketOrden(id, 58)} target="_blank" rel="noreferrer" title="Posnet o mini impresora portátil (58 mm)">
              <Printer size={16} /> Ticket 58 mm
            </a>
            <a className="btn" href={urlRecibo(id)} target="_blank" rel="noreferrer">
              <FileText size={16} /> Recibo A4
            </a>
          </div>
        </Panel>
      </div>

      <Panel
        titulo={`Ítems (${d.items.length})`}
        acciones={
          <button className="btn btn-mini" onClick={() => setSelector(true)}>
            <Plus size={14} weight="bold" /> Agregar
          </button>
        }
        cuerpo
      >
        {d.items.length === 0 ? (
          <p className="dim" style={{ margin: 0 }}>
            Sin ítems.
          </p>
        ) : (
          <div className="tabla-envoltura">
            <table className="tabla">
              <thead>
                <tr>
                  <th>#</th>
                  <th>Descripción</th>
                  <th>Tipo</th>
                  <th>Origen</th>
                  <th className="num">Cant</th>
                  <th className="num">P. unit</th>
                  <th className="num">Subtotal</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {d.items.map((it, i) =>
                  editandoItem === i ? (
                    <tr key={i}>
                      <td className="dim mono">{i + 1}</td>
                      <td className="celda-editar" style={{ minWidth: 180 }}>
                        <input
                          value={itemForm?.descripcion || ""}
                          onChange={(e) => setItemForm({ ...itemForm, descripcion: e.target.value })}
                          placeholder="Descripción"
                          autoFocus
                        />
                      </td>
                      <td className="celda-editar">
                        <select
                          value={itemForm?.tipo || "servicio"}
                          onChange={(e) =>
                            setItemForm({
                              ...itemForm,
                              tipo: e.target.value,
                              ...(e.target.value === "servicio" ? { origen: "" } : {}),
                            })
                          }
                        >
                          <option value="servicio">Servicio</option>
                          <option value="repuesto">Repuesto</option>
                          <option value="insumo">Insumo</option>
                        </select>
                      </td>
                      <td className="celda-editar">
                        {itemForm?.tipo === "servicio" ? (
                          <span className="dim">—</span>
                        ) : (
                          <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                            <select
                              value={itemForm?.origen || "taller"}
                              onChange={(e) =>
                                setItemForm({
                                  ...itemForm,
                                  origen: e.target.value,
                                  ...(e.target.value === "taller"
                                    ? { proveedor: "" }
                                    : e.target.value === "proveedor" && !itemForm?.proveedor && proveedores[0]
                                      ? { proveedor: proveedores[0].nombre }
                                      : {}),
                                })
                              }
                            >
                              <option value="taller">En taller</option>
                              <option value="proveedor">A pedir</option>
                            </select>
                            {itemForm?.origen === "proveedor" && (
                              <select
                                value={itemForm?.proveedor || ""}
                                onChange={(e) => setItemForm({ ...itemForm, proveedor: e.target.value })}
                              >
                                {proveedores.length === 0 && <option value="">—</option>}
                                {proveedores.map((p) => (
                                  <option key={p.id} value={p.nombre}>
                                    {p.nombre}
                                  </option>
                                ))}
                              </select>
                            )}
                          </div>
                        )}
                      </td>
                      <td className="celda-editar" style={{ width: 66 }}>
                        <input
                          className="mono"
                          type="number"
                          min="1"
                          value={itemForm?.cantidad}
                          onChange={(e) => setItemForm({ ...itemForm, cantidad: e.target.value })}
                        />
                      </td>
                      <td className="celda-editar" style={{ width: 96 }}>
                        <input
                          className="mono"
                          value={itemForm?.precio_unitario}
                          onChange={(e) => setItemForm({ ...itemForm, precio_unitario: e.target.value })}
                          placeholder="15000"
                        />
                      </td>
                      <td className="num">
                        {dinero((parseInt(itemForm?.cantidad, 10) || 1) * parseMoney(itemForm?.precio_unitario))}
                      </td>
                      <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                        <button className="btn btn-mini btn-primario" onClick={() => guardarItem(i)}>
                          Guardar
                        </button>{" "}
                        <button className="btn btn-mini" onClick={() => setEditandoItem(-1)}>
                          Cancelar
                        </button>
                      </td>
                    </tr>
                  ) : (
                    <tr key={i}>
                      <td className="dim mono">{i + 1}</td>
                      <td>{it.descripcion}</td>
                      <td>
                        {it.tipo === "servicio" || !it.tipo ? (
                          <span className="dim">Servicio</span>
                        ) : (
                          <Badge texto={it.tipo === "repuesto" ? "Repuesto" : "Insumo"} clase={it.tipo === "repuesto" ? "ambar" : "cielo"} />
                        )}
                      </td>
                      <td>
                        {it.origen === "taller" ? (
                          <Badge texto="En taller" clase="verde" />
                        ) : it.origen === "proveedor" ? (
                          <span className="badge b-naranja">{it.proveedor ? `A pedir · ${it.proveedor}` : "A pedir"}</span>
                        ) : (
                          <span className="dim">—</span>
                        )}
                      </td>
                      <td className="num">{it.cantidad}</td>
                      <td className="num">{dinero(it.precio_unitario)}</td>
                      <td className="num">{dinero(it.cantidad * it.precio_unitario)}</td>
                      <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                        <button className="btn btn-enlace" onClick={() => abrirItem(i)} title="Editar ítem">
                          <PencilSimple size={14} />
                        </button>{" "}
                        <button className="btn btn-enlace peligro" onClick={() => quitarItem(i)}>
                          <Trash size={14} />
                        </button>
                      </td>
                    </tr>
                  )
                )}
              </tbody>
            </table>
          </div>
        )}
      </Panel>

      <Panel titulo="Historial" cuerpo={false}>
        <div style={{ padding: "10px 16px 16px" }}>
          <div className="historial">
            {(o.historial || []).map((h, i) => {
              const sep = h.indexOf("·");
              return (
                <div className="h-item" key={i}>
                  <span className="h-fecha">{sep > 0 ? h.slice(0, sep).trim() : ""}</span>
                  <span className="h-txt">{sep > 0 ? h.slice(sep + 1).trim() : h}</span>
                </div>
              );
            })}
          </div>
        </div>
      </Panel>

      {selector && <SelectorPrecios onElegir={agregarItem} onCerrar={() => setSelector(false)} />}

      {editandoDatos && datos && (
        <Modal titulo={`Editar datos · ${id}`} onCerrar={() => setEditandoDatos(false)} ancho="620px">
          <div className="rejilla">
            <Campo etiqueta="Cliente *" completo>
              <ClienteBuscador
                valor={datos.cliente_id}
                onElegir={(cid) => {
                  setDatos({ ...datos, cliente_id: cid, equipo_id: "" });
                  cargarEquiposEdit(cid);
                }}
              />
            </Campo>
            <Campo etiqueta="Equipo">
              <select
                value={datos.equipo_id}
                onChange={(e) => setDatos({ ...datos, equipo_id: e.target.value })}
                disabled={!datos.cliente_id}
              >
                <option value="">Sin equipo / no aplica</option>
                {equiposEdit.map((e) => (
                  <option key={e.id} value={e.id}>
                    {e.tipo} {e.marca} {e.modelo} ({e.id})
                  </option>
                ))}
              </select>
            </Campo>
            <Campo etiqueta="Modalidad">
              <select value={datos.modalidad} onChange={(e) => setDatos({ ...datos, modalidad: e.target.value })}>
                {MODALIDADES.map((m) => (
                  <option key={m}>{m}</option>
                ))}
              </select>
            </Campo>
            <Campo etiqueta="Fecha prometida">
              <input type="date" value={datos.fecha_prometida} onChange={(e) => setDatos({ ...datos, fecha_prometida: e.target.value })} />
            </Campo>
            <Campo etiqueta="Problema que trae el equipo" completo>
              <textarea rows={2} value={datos.problema} onChange={(e) => setDatos({ ...datos, problema: e.target.value })} placeholder="Ej: no enciende tras un corte de luz" />
            </Campo>
            <Campo etiqueta="Diagnóstico / presupuesto" completo>
              <textarea rows={2} value={datos.diagnostico} onChange={(e) => setDatos({ ...datos, diagnostico: e.target.value })} placeholder="Lo que encontrás al revisar (opcional)" />
            </Campo>
          </div>
          <div className="modal-pie">
            <button className="btn" onClick={() => setEditandoDatos(false)}>
              Cancelar
            </button>
            <button className="btn btn-primario" onClick={guardarDatos}>
              <PencilSimple size={15} /> Guardar cambios
            </button>
          </div>
        </Modal>
      )}
    </>
  );
}

export function OrdenEditar({ id }) {
  const [d, setD] = useState(null);
  const [error, setError] = useState("");
  const [equipos, setEquipos] = useState([]);
  const [proveedores, setProveedores] = useState([]);
  const [f, setF] = useState(null);
  const [items, setItems] = useState([]);
  const [selector, setSelector] = useState(false);
  const [manual, setManual] = useState({ descripcion: "", cantidad: "1", precio_unitario: "" });
  const [ajuste, setAjuste] = useState({
    desc: { modo: "$", monto: "", pct: "" },
    rec: { modo: "$", monto: "", pct: "" },
  });
  const [adelanto, setAdelanto] = useState("0");
  const [enviando, setEnviando] = useState(false);
  const [equipoNuevo, setEquipoNuevo] = useState(false);

  const cargarEquipos = (cid) => {
    if (!cid) return setEquipos([]);
    api.cliente(cid).then((x) => setEquipos(x.equipos || [])).catch(() => setEquipos([]));
  };

  useEffect(() => {
    api
      .orden(id)
      .then((r) => {
        const o = r.orden;
        setD(r);
        setF({
          cliente_id: o.cliente_id,
          equipo_id: o.equipo_id || "",
          modalidad: o.modalidad,
          problema: o.problema || "",
          diagnostico: o.diagnostico || "",
          fecha_prometida: o.fecha_prometida || "",
        });
        setItems(
          r.items.map((it) => ({
            descripcion: it.descripcion,
            cantidad: String(it.cantidad),
            precio_unitario: String(it.precio_unitario),
            tipo: it.tipo || "servicio",
            origen: it.origen || "",
            proveedor: it.proveedor || "",
          }))
        );
        setAdelanto(String(o.adelanto ?? 0));
        setAjuste({
          desc: {
            modo: (o.descuento_pct || 0) > 0 ? "%" : "$",
            monto: String(o.descuento ?? 0),
            pct: String(o.descuento_pct ?? 0),
          },
          rec: {
            modo: (o.recargo_pct || 0) > 0 ? "%" : "$",
            monto: String(o.recargo ?? 0),
            pct: String(o.recargo_pct ?? 0),
          },
        });
        cargarEquipos(o.cliente_id);
      })
      .catch((e) => setError(e.message));
    api.proveedores().then(setProveedores).catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const elegirCliente = async (cid) => {
    setF((prev) => ({ ...prev, cliente_id: cid, equipo_id: "" }));
    cargarEquipos(cid);
  };

  const crearEquipo = async (frm) => {
    if (!f.cliente_id) return;
    try {
      const nuevo = await api.crearEquipo(f.cliente_id, frm);
      setEquipos((prev) => (nuevo && !prev.some((e) => e.id === nuevo.id) ? [...prev, nuevo] : prev));
      setF((prev) => ({ ...prev, equipo_id: nuevo?.id || "" }));
      setEquipoNuevo(false);
      toast("Equipo agregado.");
      cargarEquipos(f.cliente_id);
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const agregar = (p) => {
    const tipo = p.stock >= 0 ? "repuesto" : "servicio";
    const origen = p.stock === 0 ? "proveedor" : p.stock >= 0 ? "taller" : "";
    setItems((v) => [
      ...v,
      {
        descripcion: p.descripcion, cantidad: "1", precio_unitario: String(p.precio),
        tipo, codigo: p.codigo || "", origen,
        proveedor: origen === "proveedor" ? p.proveedor || proveedores[0]?.nombre || "" : "",
      },
    ]);
    setSelector(false);
    toast("Ítem agregado.");
  };

  const cambiarItem = (i, k, v) => {
    setItems((arr) =>
      arr.map((it, j) => {
        if (j !== i) return it;
        const next = { ...it, [k]: v };
        if (k === "tipo" && v === "servicio") next.origen = "";
        if (k === "origen" && v === "taller") next.proveedor = "";
        if (k === "origen" && v === "proveedor" && !next.proveedor && proveedores[0]) {
          next.proveedor = proveedores[0].nombre;
        }
        return next;
      })
    );
  };

  const agregarManual = () => {
    if (!manual.descripcion.trim()) return;
    setItems((v) => [
      ...v,
      {
        descripcion: manual.descripcion,
        cantidad: String(Math.max(1, parseInt(manual.cantidad, 10) || 1)),
        precio_unitario: String(parseMoney(manual.precio_unitario)),
        tipo: "servicio", codigo: "", origen: "", proveedor: "",
      },
    ]);
    setManual({ descripcion: "", cantidad: "1", precio_unitario: "" });
  };

  const subtotal = items.reduce((a, it) => a + (parseInt(it.cantidad, 10) || 1) * parseMoney(it.precio_unitario), 0);
  const dAjuste = valorAjuste(ajuste.desc, subtotal);
  const rAjuste = valorAjuste(ajuste.rec, subtotal);
  const total = Math.max(0, subtotal - dAjuste.total + rAjuste.total);
  const saldo = Math.max(0, total - parseMoney(adelanto));

  const guardar = async () => {
    if (!f?.cliente_id) return toast("Elegí el cliente.", "error");
    if (items.length === 0) return toast("Agregá al menos un ítem.", "error");
    if (items.some((it) => !(it.descripcion || "").trim()))
      return toast("Ningún ítem puede quedar sin descripción.", "error");
    setEnviando(true);
    try {
      await api.editarOrdenCompleta(id, {
        ...f,
        adelanto: parseMoney(adelanto),
        descuento: dAjuste.monto,
        descuento_pct: dAjuste.pct,
        recargo: rAjuste.monto,
        recargo_pct: rAjuste.pct,
        items,
      });
      toast("Orden actualizada.");
      navegar(`/ordenes/${id}`);
    } catch (e) {
      toast(e.message, "error");
      setEnviando(false);
    }
  };

  if (error) return <Vacio titulo="Orden no encontrada" detalle={error} />;
  if (!d || !f) return <Cargando texto="Cargando orden…" />;

  return (
    <>
      <div className="miga">
        <a onClick={() => navegar("/ordenes")}>Órdenes</a> / <a onClick={() => navegar(`/ordenes/${id}`)}>{id}</a> / Editar
      </div>
      <Pagina
        etiqueta="Operación"
        titulo={`Editar orden ${id}`}
        sub="Todo en una pantalla: datos, ítems, adelanto y descuentos/aumentos."
        acciones={
          <button className="btn btn-primario" onClick={guardar} disabled={enviando}>
            <ClipboardText size={16} /> {enviando ? "Guardando…" : "Guardar cambios"}
          </button>
        }
      />

      <div className="dos-col" style={{ marginBottom: 16 }}>
        <Panel titulo="Datos de la reparación">
          <div className="rejilla">
            <Campo etiqueta="Cliente *" completo>
              <ClienteBuscador valor={f.cliente_id} onElegir={elegirCliente} />
            </Campo>
            <Campo etiqueta="Equipo">
              <div style={{ display: "flex", gap: 8 }}>
                <select value={f.equipo_id} onChange={set("equipo_id")} disabled={!f.cliente_id} style={{ flex: 1 }}>
                  <option value="">Sin equipo / no aplica</option>
                  {equipos.map((e) => (
                    <option key={e.id} value={e.id}>
                      {e.tipo} {e.marca} {e.modelo} ({e.id})
                    </option>
                  ))}
                </select>
                <button
                  className="btn btn-mini"
                  disabled={!f.cliente_id}
                  onClick={() => setEquipoNuevo(true)}
                  title="Agregar equipo a este cliente"
                >
                  <Plus size={14} weight="bold" /> Equipo
                </button>
              </div>
            </Campo>
            <Campo etiqueta="Modalidad">
              <select value={f.modalidad} onChange={set("modalidad")}>
                {MODALIDADES.map((m) => (
                  <option key={m}>{m}</option>
                ))}
              </select>
            </Campo>
            <Campo etiqueta="Fecha prometida">
              <input type="date" value={f.fecha_prometida} onChange={set("fecha_prometida")} />
            </Campo>
            <Campo etiqueta="Problema que trae el equipo" completo>
              <textarea rows={2} value={f.problema} onChange={set("problema")} placeholder="Ej: no enciende tras un corte de luz" />
            </Campo>
            <Campo etiqueta="Diagnóstico / presupuesto" completo>
              <textarea rows={2} value={f.diagnostico} onChange={set("diagnostico")} placeholder="Lo que encontrás al revisar (opcional)" />
            </Campo>
          </div>
        </Panel>

        <Panel titulo="Ítems de la orden">
          {items.length === 0 ? (
            <Vacio titulo="Sin ítems todavía" detalle="Agregá servicios o repuestos desde la lista de precios o a mano." />
          ) : (
            <div className="tabla-envoltura">
              <table className="tabla">
                <thead>
                  <tr>
                    <th>Descripción</th>
                    <th>Tipo</th>
                    <th>Origen</th>
                    <th className="num">Cant</th>
                    <th className="num">P. unit</th>
                    <th className="num">Subtotal</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((it, i) => (
                    <tr key={i}>
                      <td className="celda-editar" style={{ minWidth: 190 }}>
                        <input
                          value={it.descripcion}
                          onChange={(e) => cambiarItem(i, "descripcion", e.target.value)}
                          placeholder="Descripción"
                        />
                      </td>
                      <td className="celda-editar">
                        <select value={it.tipo} onChange={(e) => cambiarItem(i, "tipo", e.target.value)}>
                          <option value="servicio">Servicio</option>
                          <option value="repuesto">Repuesto</option>
                          <option value="insumo">Insumo</option>
                        </select>
                      </td>
                      <td className="celda-editar">
                        {it.tipo === "servicio" ? (
                          <span className="dim">—</span>
                        ) : (
                          <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                            <select
                              value={it.origen}
                              onChange={(e) => cambiarItem(i, "origen", e.target.value)}
                            >
                              <option value="taller">En taller</option>
                              <option value="proveedor">A pedir</option>
                            </select>
                            {it.origen === "proveedor" && (
                              <select
                                value={it.proveedor}
                                onChange={(e) => cambiarItem(i, "proveedor", e.target.value)}
                              >
                                {proveedores.length === 0 && <option value="">—</option>}
                                {proveedores.map((p) => (
                                  <option key={p.id} value={p.nombre}>
                                    {p.nombre}
                                  </option>
                                ))}
                              </select>
                            )}
                          </div>
                        )}
                      </td>
                      <td className="celda-editar" style={{ width: 64 }}>
                        <input
                          className="mono"
                          type="number"
                          min="1"
                          value={it.cantidad}
                          onChange={(e) => cambiarItem(i, "cantidad", e.target.value)}
                        />
                      </td>
                      <td className="celda-editar" style={{ width: 92 }}>
                        <input
                          className="mono"
                          value={it.precio_unitario}
                          onChange={(e) => cambiarItem(i, "precio_unitario", e.target.value)}
                          placeholder="15000"
                        />
                      </td>
                      <td className="num">{dinero((parseInt(it.cantidad, 10) || 1) * parseMoney(it.precio_unitario))}</td>
                      <td style={{ textAlign: "right" }}>
                        <button className="btn btn-enlace peligro" onClick={() => setItems((v) => v.filter((_, j) => j !== i))}>
                          <Trash size={14} />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div style={{ display: "flex", gap: 8, margin: "12px 0", flexWrap: "wrap" }}>
            <button className="btn" onClick={() => setSelector(true)}>
              <MagnifyingGlass size={15} /> Desde la lista de precios
            </button>
            <button className="btn" onClick={agregarManual} disabled={!manual.descripcion.trim()}>
              <Plus size={15} /> Agregar manual
            </button>
          </div>

          <div className="rejilla">
            <Campo etiqueta="Descripción (manual)">
              <input
                value={manual.descripcion}
                onChange={(e) => setManual({ ...manual, descripcion: e.target.value })}
                placeholder="Ej: cambio de pasta térmica"
              />
            </Campo>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
              <Campo etiqueta="Cant.">
                <input
                  className="mono"
                  type="number"
                  min="1"
                  value={manual.cantidad}
                  onChange={(e) => setManual({ ...manual, cantidad: e.target.value })}
                />
              </Campo>
              <Campo etiqueta="Precio">
                <input
                  className="mono"
                  value={manual.precio_unitario}
                  onChange={(e) => setManual({ ...manual, precio_unitario: e.target.value })}
                  placeholder="15000"
                />
              </Campo>
            </div>
          </div>

          <div className="rejilla" style={{ marginBottom: 10 }}>
            <AjusteEntrada
              etiqueta="Descuento"
              valor={ajuste.desc}
              onCambio={(v) => setAjuste({ ...ajuste, desc: v })}
            />
            <AjusteEntrada
              etiqueta="Aumento"
              valor={ajuste.rec}
              onCambio={(v) => setAjuste({ ...ajuste, rec: v })}
            />
          </div>

          <div className="rejilla" style={{ marginBottom: 10 }}>
            <Campo etiqueta="Adelanto">
              <input
                className="mono"
                value={adelanto}
                onChange={(e) => setAdelanto(e.target.value)}
                placeholder="0"
              />
            </Campo>
            <Campo etiqueta="">
              <span className="dim" style={{ fontSize: 12 }}>
                Descuentos y aumentos aceptan monto fijo o porcentaje.
              </span>
            </Campo>
          </div>

          <div
            style={{
              display: "grid",
              gap: 5,
              borderTop: "1px solid var(--borde)",
              marginTop: 14,
              paddingTop: 12,
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between" }}>
              <span className="dim">SUBTOTAL</span>
              <span className="mono">{dinero(subtotal)}</span>
            </div>
            {dAjuste.total > 0 && (
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <span className="dim">Descuento</span>
                <span className="mono" style={{ color: "var(--rojo)" }}>
                  −{dinero(dAjuste.total)}{dAjuste.pct > 0 ? ` (${dAjuste.pct}%)` : ""}
                </span>
              </div>
            )}
            {rAjuste.total > 0 && (
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <span className="dim">Aumento</span>
                <span className="mono" style={{ color: "var(--ambar)" }}>
                  +{dinero(rAjuste.total)}{rAjuste.pct > 0 ? ` (${rAjuste.pct}%)` : ""}
                </span>
              </div>
            )}
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <span className="dim">TOTAL</span>
              <span className="mono" style={{ fontSize: 20, fontWeight: 700 }}>
                {dinero(total)}
              </span>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between" }}>
              <span className="dim">SALDO A ABONAR</span>
              <span className="mono" style={{ color: saldo > 0 ? "var(--ambar)" : "var(--verde)", fontWeight: 700 }}>
                {dinero(saldo)}
              </span>
            </div>
          </div>
        </Panel>
      </div>

      {selector && <SelectorPrecios onElegir={agregar} onCerrar={() => setSelector(false)} />}
      {equipoNuevo && (
        <Modal titulo="Nuevo equipo" onCerrar={() => setEquipoNuevo(false)}>
          <EquipoForm inicial={null} onGuardar={crearEquipo} onCancelar={() => setEquipoNuevo(false)} />
        </Modal>
      )}
    </>
  );
}

