import { useEffect, useRef, useState } from "react";
import { api, dinero, fechaLinda, parseMoney, urlPresupuesto } from "../api.js";
import { AjusteEntrada, Badge, Campo, Cargando, ClienteBuscador, EquipoForm, Modal, Pagina, Panel, Vacio, toast, valorAjuste } from "../components.jsx";
import { navegar } from "../router.jsx";
import {
  Receipt, Plus, MagnifyingGlass, Trash, Printer, WhatsappLogo, ArrowRight, ClipboardText, PencilSimple,
} from "@phosphor-icons/react";

const MODALIDADES = ["En taller", "Servicio a domicilio", "Remoto"];

/* ============================================================ lista ==== */
export function PresupuestosLista({ estado = "abiertos" }) {
  const [pest, setPest] = useState(estado);
  const [lista, setLista] = useState(null);
  const [error, setError] = useState("");

  const cargar = (e) => {
    setPest(e);
    api
      .presupuestos(e)
      .then(setLista)
      .catch((er) => setError(er.message));
  };

  useEffect(() => {
    cargar(pest);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const totalAbierto = (lista || []).reduce((a, p) => a + (p.estado === "Pendiente" ? p.total || 0 : 0), 0);

  return (
    <>
      <Pagina
        etiqueta="Comercial"
        titulo="Presupuestos"
        sub={
          lista
            ? `${lista.length} presupuestos · pendientes por ${dinero(totalAbierto)}`
            : "…"
        }
        acciones={
          <button className="btn btn-primario" onClick={() => navegar("/presupuestos/nueva")}>
            <Plus size={16} weight="bold" /> Nuevo presupuesto
          </button>
        }
      />
      <div className="chips">
        {[
          ["abiertos", "Abiertos"],
          ["todos", "Todos"],
        ].map(([k, l]) => (
          <button key={k} className={`chip${pest === k ? " activo" : ""}`} onClick={() => cargar(k)}>
            {l}
          </button>
        ))}
      </div>

      {error && <Vacio titulo="Error" detalle={error} />}
      {!lista && !error && <Cargando texto="Cargando presupuestos…" />}
      {lista && lista.length === 0 && (
        <Vacio
          icono={<Receipt size={30} />}
          titulo="No hay presupuestos"
          detalle="Armá un presupuesto con la lista de precios y aprobalo para convertirlo en orden."
          accion={
            <button className="btn btn-primario" onClick={() => navegar("/presupuestos/nueva")}>
              <Plus size={16} /> Nuevo presupuesto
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
                  <th>Presupuesto</th>
                  <th>Cliente</th>
                  <th>Equipo</th>
                  <th>Modalidad</th>
                  <th>Estado</th>
                  <th className="num">Total</th>
                </tr>
              </thead>
              <tbody>
                {lista.map((p) => (
                  <tr className="clicable" key={p.id} onClick={() => navegar(`/presupuestos/${p.id}`)}>
                    <td className="id-celda">{p.id}</td>
                    <td>{p.cliente_nombre}</td>
                    <td className="dim" style={{ maxWidth: 170 }}>
                      <span style={{ display: "inline-block", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", maxWidth: 170 }}>
                        {p.equipo_txt || "—"}
                      </span>
                    </td>
                    <td className="dim">{p.modalidad}</td>
                    <td>
                      <Badge texto={p.estado} />
                    </td>
                    <td className="num">{dinero(p.total)}</td>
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
export function PresupuestoNueva({ clienteInicial = "" }) {
  const [equipos, setEquipos] = useState([]);
  const [f, setF] = useState({
    cliente_id: clienteInicial || "",
    equipo_id: "",
    modalidad: "En taller",
    problema: "",
    validez_dias: 30,
  });
  const [items, setItems] = useState([]);
  const [selector, setSelector] = useState(false);
  const [manual, setManual] = useState({ descripcion: "", cantidad: 1, precio_unitario: "" });
  const [ajuste, setAjuste] = useState({
    desc: { modo: "$", monto: "", pct: "" },
    rec: { modo: "$", monto: "", pct: "" },
  });
  const [enviando, setEnviando] = useState(false);
  const [proveedores, setProveedores] = useState([]);

  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  useEffect(() => {
    api.proveedores().then(setProveedores).catch(() => {});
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

  // Al agregar desde la lista de precios: con control de stock es un repuesto;
  // con stock 0 arranca directo como "a pedir" (proveedor), igual que en órdenes.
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
      const p = await api.crearPresupuesto({
        ...f,
        validez_dias: parseInt(f.validez_dias, 10) || 30,
        items,
        descuento: dAjuste.monto,
        descuento_pct: dAjuste.pct,
        recargo: rAjuste.monto,
        recargo_pct: rAjuste.pct,
      });
      toast("Presupuesto creado.");
      navegar(`/presupuestos/${p.id}`);
    } catch (e) {
      toast(e.message, "error");
      setEnviando(false);
    }
  };

  return (
    <>
      <div className="miga">
        <a onClick={() => navegar("/presupuestos")}>Presupuestos</a> / Nuevo
      </div>
      <Pagina
        etiqueta="Comercial"
        titulo="Nuevo presupuesto"
        sub="Cliente, equipo y los ítems del presupuesto."
        acciones={
          <button className="btn btn-primario" onClick={guardar} disabled={enviando}>
            <ClipboardText size={16} /> Guardar presupuesto
          </button>
        }
      />

      <div className="dos-col" style={{ marginBottom: 16 }}>
        <Panel titulo="Datos del presupuesto">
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
              <select value={f.equipo_id} onChange={set("equipo_id")} disabled={!f.cliente_id}>
                <option value="">Sin equipo / no aplica</option>
                {equipos.map((e) => (
                  <option key={e.id} value={e.id}>
                    {e.tipo} {e.marca} {e.modelo} ({e.id})
                  </option>
                ))}
              </select>
            </Campo>
            <Campo etiqueta="Modalidad">
              <select value={f.modalidad} onChange={set("modalidad")}>
                {MODALIDADES.map((m) => (
                  <option key={m}>{m}</option>
                ))}
              </select>
            </Campo>
            <Campo etiqueta="Validez (días)">
              <input className="mono" type="number" min="1" value={f.validez_dias} onChange={set("validez_dias")} />
            </Campo>
            <Campo etiqueta="Problema / motivo" completo>
              <textarea rows={2} value={f.problema} onChange={set("problema")} placeholder="Ej: no enciende tras un corte de luz" />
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
    </>
  );
}

/* ========================================================== detalle ==== */
export function PresupuestoDetalle({ id }) {
  const [d, setD] = useState(null);
  const [error, setError] = useState("");
  const [selector, setSelector] = useState(false);
  const [ajuste, setAjuste] = useState({
    desc: { modo: "$", monto: "", pct: "" },
    rec: { modo: "$", monto: "", pct: "" },
  });
  const [editandoAjuste, setEditandoAjuste] = useState(false);
  const [proveedores, setProveedores] = useState([]);
  const [editandoDatos, setEditandoDatos] = useState(false);
  const [datos, setDatos] = useState(null);
  const [equiposEdit, setEquiposEdit] = useState([]);

  const cargar = () =>
    api
      .presupuesto(id)
      .then((r) => {
        setD(r);
        setAjuste({
          desc: {
            modo: (r.presupuesto.descuento_pct || 0) > 0 ? "%" : "$",
            monto: String(r.presupuesto.descuento ?? 0),
            pct: String(r.presupuesto.descuento_pct ?? 0),
          },
          rec: {
            modo: (r.presupuesto.recargo_pct || 0) > 0 ? "%" : "$",
            monto: String(r.presupuesto.recargo ?? 0),
            pct: String(r.presupuesto.recargo_pct ?? 0),
          },
        });
      })
      .catch((e) => setError(e.message));

  useEffect(() => {
    cargar();
    api.proveedores().then(setProveedores).catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  if (error) return <Vacio titulo="Presupuesto no encontrado" detalle={error} />;
  if (!d) return <Cargando texto="Cargando presupuesto…" />;
  const p = d.presupuesto;

  const cambiarEstado = async (nuevo) => {
    try {
      await api.estadoPresupuesto(id, nuevo);
      toast(`Presupuesto → ${nuevo}`);
      cargar();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const agregarItem = (item) => {
    const tipo = item.stock >= 0 ? "repuesto" : "servicio";
    const origen = item.stock === 0 ? "proveedor" : item.stock >= 0 ? "taller" : "";
    api
      .agregarItemPresupuesto(id, {
        descripcion: item.descripcion, cantidad: 1, precio_unitario: item.precio,
        tipo, codigo: item.codigo || "", origen,
        proveedor: origen === "proveedor" ? item.proveedor || proveedores[0]?.nombre || "" : "",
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
    api.quitarItemPresupuesto(id, idx).then(cargar).catch((e) => toast(e.message, "error"));
  };

  const guardarAjuste = async () => {
    const d = valorAjuste(ajuste.desc);
    const r = valorAjuste(ajuste.rec);
    try {
      await api.ajustePresupuesto(id, {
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

  const cargarEquiposEdit = (cid) => {
    if (!cid) return setEquiposEdit([]);
    api.cliente(cid).then((x) => setEquiposEdit(x.equipos || [])).catch(() => setEquiposEdit([]));
  };

  const abrirEditarDatos = () => {
    setDatos({
      cliente_id: p.cliente_id,
      equipo_id: p.equipo_id || "",
      modalidad: p.modalidad,
      problema: p.problema || "",
      validez_dias: String(p.validez_dias ?? 30),
    });
    cargarEquiposEdit(p.cliente_id);
    setEditandoDatos(true);
  };

  const guardarDatos = async () => {
    if (!datos.cliente_id) return toast("Elegí el cliente.", "error");
    try {
      await api.editarPresupuesto(id, {
        ...datos,
        validez_dias: parseInt(datos.validez_dias, 10) || 30,
      });
      toast("Datos del presupuesto actualizados.");
      setEditandoDatos(false);
      cargar();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const convertir = async () => {
    if (!confirm(`¿Crear la orden de reparación a partir de ${id}?`)) return;
    try {
      const r = await api.convertirPresupuesto(id);
      toast("Presupuesto convertido en orden.");
      navegar(`/ordenes/${r.orden_id}`);
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const avisarWhatsapp = async () => {
    try {
      const r = await api.whatsappPresupuesto(id);
      window.open(r.url, "_blank");
    } catch (e) {
      toast(e.message, "error");
    }
  };

  return (
    <>
      <div className="miga">
        <a onClick={() => navegar("/presupuestos")}>Presupuestos</a> / {id}
      </div>
      <Pagina
        etiqueta="Presupuesto"
        titulo={
          <span className="detalle-cab">
            <span className="detalle-titulo">{id}</span>
            <Badge texto={p.estado} />
          </span>
        }
        sub={`${p.modalidad} · creado ${fechaLinda(p.creado)} · válido por ${p.validez_dias} días`}
        acciones={
          <>
            <button
              className="btn"
              onClick={() => navegar(`/presupuestos/${id}/editar`)}
              title="Editar el presupuesto completo: datos, ítems y descuentos/aumentos"
            >
              <PencilSimple size={16} /> Editar presupuesto
            </button>
            {p.estados_posibles.map((e) => (
              <button key={e} className="btn btn-primario" onClick={() => cambiarEstado(e)}>
                Pasar a «{e}»
              </button>
            ))}
            {p.estado === "Aprobado" && !p.orden_id && (
              <button className="btn" onClick={convertir}>
                <ArrowRight size={16} /> Convertir en orden
              </button>
            )}
          </>
        }
      />

      <div className="dos-col" style={{ marginBottom: 16 }}>
        <Panel
          titulo="Información"
          acciones={
            <button className="btn btn-mini" onClick={abrirEditarDatos} title="Editar cliente, equipo, modalidad, problema y validez">
              <PencilSimple size={14} weight="bold" /> Editar datos
            </button>
          }
        >
          <div className="info-grid">
            <div className="campo-dato">
              <div className="clave">Cliente</div>
              <div className="valor">
                <a onClick={() => navegar(`/clientes/${p.cliente_id}`)}>{d.cliente?.nombre}</a>
                <span className="dim mono" style={{ marginLeft: 6, fontSize: 12 }}>{d.cliente?.telefono || ""}</span>
              </div>
            </div>
            <div className="campo-dato">
              <div className="clave">Equipo</div>
              <div className="valor">{d.equipo ? `${d.equipo.tipo} ${d.equipo.marca} ${d.equipo.modelo}` : "—"}</div>
            </div>
            <div className="campo-dato" style={{ gridColumn: "1 / -1" }}>
              <div className="clave">Problema / motivo</div>
              <div className="valor">{p.problema || "—"}</div>
            </div>
            <div className="campo-dato">
              <div className="clave">Orden vinculada</div>
              <div className="valor">
                {p.orden_id ? (
                  <a onClick={() => navegar(`/ordenes/${p.orden_id}`)}>{p.orden_id}</a>
                ) : (
                  "—"
                )}
              </div>
            </div>
            <div className="campo-dato">
              <div className="clave">Validez</div>
              <div className="valor mono">{p.validez_dias} días</div>
            </div>
          </div>
        </Panel>

        <Panel titulo="Totales">
          <div className="info-grid">
            <div className="campo-dato">
              <div className="clave">Subtotal</div>
              <div className="valor mono">{dinero(p.subtotal)}</div>
            </div>
            <div className="campo-dato">
              <div className="clave">Descuento</div>
              <div className="valor mono" style={{ color: (p.descuento || 0) > 0 || (p.descuento_pct || 0) > 0 ? "var(--rojo)" : undefined }}>
                {(p.descuento || 0) > 0 || (p.descuento_pct || 0) > 0
                  ? `−${[p.descuento ? dinero(p.descuento) : null, p.descuento_pct ? `${p.descuento_pct}%` : null].filter(Boolean).join(" ")}`
                  : dinero(0)}
              </div>
            </div>
            <div className="campo-dato">
              <div className="clave">Aumento</div>
              <div className="valor mono" style={{ color: (p.recargo || 0) > 0 || (p.recargo_pct || 0) > 0 ? "var(--ambar)" : undefined }}>
                {(p.recargo || 0) > 0 || (p.recargo_pct || 0) > 0
                  ? `+${[p.recargo ? dinero(p.recargo) : null, p.recargo_pct ? `${p.recargo_pct}%` : null].filter(Boolean).join(" ")}`
                  : dinero(0)}
              </div>
            </div>
            <div className="campo-dato">
              <div className="clave">Total del presupuesto</div>
              <div className="valor grande mono">{dinero(p.total)}</div>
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
            <div className="campo-dato" style={{ gridColumn: "1 / -1" }}>
              <div className="clave">Pasos</div>
              <div className="valor" style={{ fontSize: 13, lineHeight: 1.7 }}>
                <div>1. Creá el presupuesto en <strong>Pendiente</strong>.</div>
                <div>2. Aprobá el presupuesto (o rechazalo).</div>
                <div>3. Desde «Aprobado» lo convertís en una orden de reparación.</div>
              </div>
            </div>
          </div>

          <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 14, borderTop: "1px solid var(--borde)", paddingTop: 12 }}>
            {p.estado === "Pendiente" && (
              <button className="btn" onClick={avisarWhatsapp} disabled={!d.cliente?.telefono}>
                <WhatsappLogo size={16} /> Enviar por WhatsApp
              </button>
            )}
            <a className="btn" href={urlPresupuesto(id)} target="_blank" rel="noreferrer">
              <Printer size={16} /> Imprimir / PDF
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
                {d.items.map((it, i) => (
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
                    <td style={{ textAlign: "right" }}>
                      <button className="btn btn-enlace peligro" onClick={() => quitarItem(i)}>
                        <Trash size={14} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>

      <Panel titulo="Historial" cuerpo={false}>
        <div style={{ padding: "10px 16px 16px" }}>
          <div className="historial">
            {(p.historial || []).map((h, i) => {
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
            <Campo etiqueta="Validez (días)">
              <input
                className="mono"
                type="number"
                min="1"
                value={datos.validez_dias}
                onChange={(e) => setDatos({ ...datos, validez_dias: e.target.value })}
              />
            </Campo>
            <Campo etiqueta="Problema / motivo" completo>
              <textarea rows={2} value={datos.problema} onChange={(e) => setDatos({ ...datos, problema: e.target.value })} placeholder="Ej: no enciende tras un corte de luz" />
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

/* ===================================================== editar completo ==== */
export function PresupuestoEditar({ id }) {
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
  const [enviando, setEnviando] = useState(false);
  const [equipoNuevo, setEquipoNuevo] = useState(false);

  const cargarEquipos = (cid) => {
    if (!cid) return setEquipos([]);
    api.cliente(cid).then((x) => setEquipos(x.equipos || [])).catch(() => setEquipos([]));
  };

  useEffect(() => {
    api
      .presupuesto(id)
      .then((r) => {
        const p = r.presupuesto;
        setD(r);
        setF({
          cliente_id: p.cliente_id,
          equipo_id: p.equipo_id || "",
          modalidad: p.modalidad,
          problema: p.problema || "",
          validez_dias: String(p.validez_dias ?? 30),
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
        setAjuste({
          desc: {
            modo: (p.descuento_pct || 0) > 0 ? "%" : "$",
            monto: String(p.descuento ?? 0),
            pct: String(p.descuento_pct ?? 0),
          },
          rec: {
            modo: (p.recargo_pct || 0) > 0 ? "%" : "$",
            monto: String(p.recargo ?? 0),
            pct: String(p.recargo_pct ?? 0),
          },
        });
        cargarEquipos(p.cliente_id);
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

  const guardar = async () => {
    if (!f?.cliente_id) return toast("Elegí el cliente.", "error");
    if (items.length === 0) return toast("Agregá al menos un ítem.", "error");
    if (items.some((it) => !(it.descripcion || "").trim()))
      return toast("Ningún ítem puede quedar sin descripción.", "error");
    setEnviando(true);
    try {
      await api.editarPresupuestoCompleta(id, {
        ...f,
        validez_dias: parseInt(f.validez_dias, 10) || 30,
        descuento: dAjuste.monto,
        descuento_pct: dAjuste.pct,
        recargo: rAjuste.monto,
        recargo_pct: rAjuste.pct,
        items,
      });
      toast("Presupuesto actualizado.");
      navegar(`/presupuestos/${id}`);
    } catch (e) {
      toast(e.message, "error");
      setEnviando(false);
    }
  };

  if (error) return <Vacio titulo="Presupuesto no encontrado" detalle={error} />;
  if (!d || !f) return <Cargando texto="Cargando presupuesto…" />;

  return (
    <>
      <div className="miga">
        <a onClick={() => navegar("/presupuestos")}>Presupuestos</a> / <a onClick={() => navegar(`/presupuestos/${id}`)}>{id}</a> / Editar
      </div>
      <Pagina
        etiqueta="Comercial"
        titulo={`Editar presupuesto ${id}`}
        sub="Todo en una pantalla: datos, ítems y descuentos/aumentos."
        acciones={
          <button className="btn btn-primario" onClick={guardar} disabled={enviando}>
            <ClipboardText size={16} /> {enviando ? "Guardando…" : "Guardar cambios"}
          </button>
        }
      />

      <div className="dos-col" style={{ marginBottom: 16 }}>
        <Panel titulo="Datos del presupuesto">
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
            <Campo etiqueta="Validez (días)">
              <input
                className="mono"
                type="number"
                min="1"
                value={f.validez_dias}
                onChange={set("validez_dias")}
              />
            </Campo>
            <Campo etiqueta="Problema / motivo" completo>
              <textarea rows={2} value={f.problema} onChange={set("problema")} placeholder="Ej: no enciende tras un corte de luz" />
            </Campo>
          </div>
        </Panel>

        <Panel titulo="Ítems del presupuesto">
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
