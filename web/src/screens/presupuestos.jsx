import { useEffect, useRef, useState } from "react";
import { api, dinero, fechaLinda, parseMoney, urlPresupuesto } from "../api.js";
import { Badge, Campo, Cargando, Modal, Pagina, Panel, Vacio, toast } from "../components.jsx";
import { navegar } from "../router.jsx";
import {
  Receipt, Plus, MagnifyingGlass, Trash, Printer, WhatsappLogo, ArrowRight, ClipboardText,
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
  const [clientes, setClientes] = useState(null);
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
  const [enviando, setEnviando] = useState(false);
  const [proveedores, setProveedores] = useState([]);

  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  useEffect(() => {
    api.clientes().then(setClientes).catch((e) => toast(e.message, "error"));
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

  const total = items.reduce((a, it) => a + it.cantidad * it.precio_unitario, 0);

  const guardar = async () => {
    if (!f.cliente_id) return toast("Elegí el cliente.", "error");
    if (items.length === 0) return toast("Agregá al menos un ítem.", "error");
    setEnviando(true);
    try {
      const p = await api.crearPresupuesto({ ...f, validez_dias: parseInt(f.validez_dias, 10) || 30, items });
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
              <select value={f.cliente_id} onChange={(e) => elegirCliente(e.target.value)}>
                <option value="">— Elegí un cliente —</option>
                {(clientes || []).map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.nombre} ({c.id})
                  </option>
                ))}
              </select>
              {!f.cliente_id && (
                <span className="ayuda">
                  ¿No está? <a onClick={() => navegar("/clientes")}>Cargalo en Clientes</a>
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

          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              borderTop: "1px solid var(--borde)",
              marginTop: 14,
              paddingTop: 12,
            }}
          >
            <span className="dim">TOTAL</span>
            <span className="mono" style={{ fontSize: 20, fontWeight: 700 }}>
              {dinero(total)}
            </span>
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
  const [proveedores, setProveedores] = useState([]);

  const cargar = () =>
    api
      .presupuesto(id)
      .then(setD)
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
        <Panel titulo="Información">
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
              <div className="clave">Total del presupuesto</div>
              <div className="valor grande mono">{dinero(p.total)}</div>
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
    </>
  );
}
