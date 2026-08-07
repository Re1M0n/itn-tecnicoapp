import { useEffect, useState } from "react";
import { api, fechaLinda, hoy, urlTicketRetiro } from "../api.js";
import { Badge, Campo, Cargando, ClienteBuscador, Modal, Pagina, Panel, Prioridad, Vacio, toast } from "../components.jsx";
import { navegar } from "../router.jsx";
import { Ticket, Truck, Plus, Printer, Trash, ArrowCounterClockwise, PencilSimple } from "@phosphor-icons/react";

/* ============================================================ tickets ==== */
export function Tickets() {
  const [pest, setPest] = useState("abiertos");
  const [lista, setLista] = useState(null);
  const [modal, setModal] = useState(false);
  const [editando, setEditando] = useState(null);
  const [avanceDe, setAvanceDe] = useState(null);
  const [textoAvance, setTextoAvance] = useState("");

  const cargar = (e = pest) => {
    setPest(e);
    api.tickets(e).then(setLista).catch((er) => toast(er.message, "error"));
  };

  useEffect(() => {
    cargar();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const cambiar = async (tid, nuevo) => {
    try {
      await api.estadoTicket(tid, nuevo);
      toast(`Ticket → ${nuevo}`);
      cargar();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const guardarAvance = async () => {
    if (!textoAvance.trim()) return;
    try {
      await api.avanceTicket(avanceDe.id, textoAvance.trim());
      toast("Avance registrado.");
      setAvanceDe(null);
      setTextoAvance("");
      cargar();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const borrar = async (t) => {
    if (!confirm(`¿Borrar el ticket ${t.id}?`)) return;
    try {
      await api.borrarTicket(t.id);
      toast("Ticket borrado.");
      cargar();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const crear = async (f) => {
    await api.crearTicket(f);
    setModal(false);
    toast("Ticket creado.");
    cargar();
  };

  const guardarEdicion = async (f) => {
    await api.editarTicket(editando.id, f);
    setEditando(null);
    toast("Ticket actualizado.");
    cargar();
  };

  return (
    <>
      <Pagina
        etiqueta="Operación"
        titulo="Tickets de soporte"
        sub={lista ? `${lista.length} tickets` : "…"}
        acciones={
          <button className="btn btn-primario" onClick={() => setModal(true)}>
            <Plus size={16} weight="bold" /> Nuevo ticket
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

      {!lista && <Cargando texto="Cargando tickets…" />}
      {lista && lista.length === 0 && (
        <Vacio
          icono={<Ticket size={30} />}
          titulo="Sin tickets"
          detalle="Soporte remoto, consultas por WhatsApp… creá el primer ticket."
          accion={
            <button className="btn btn-primario" onClick={() => setModal(true)}>
              <Plus size={16} /> Nuevo ticket
            </button>
          }
        />
      )}

      {lista &&
        lista.map((t) => (
          <section className="panel" key={t.id} style={{ marginBottom: 12 }}>
            <div className="panel-cuerpo" style={{ padding: "14px 16px" }}>
              <div style={{ display: "flex", justifyContent: "space-between", gap: 10, flexWrap: "wrap", alignItems: "flex-start" }}>
                <div style={{ minWidth: 0 }}>
                  <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
                    <span
                      className="id-celda clicable"
                      style={{ cursor: "pointer" }}
                      onClick={() => navegar(`/tickets/${t.id}/editar`)}
                      title="Editar ticket completo"
                    >
                      {t.id}
                    </span>
                    <strong
                      className="clicable"
                      style={{ cursor: "pointer" }}
                      onClick={() => navegar(`/tickets/${t.id}/editar`)}
                      title="Editar ticket completo"
                    >
                      {t.asunto}
                    </strong>
                  </div>
                  <div className="dim" style={{ fontSize: 12.5, marginTop: 4 }}>
                    {t.cliente_nombre} · {t.modo}
                    {t.sesion_remota && (
                      <span className="mono" style={{ marginLeft: 8 }} title="Sesión remota (clic para copiar)">
                        <button
                          className="btn btn-enlace"
                          onClick={() => {
                            navigator.clipboard?.writeText(t.sesion_remota);
                            toast("Sesión copiada.");
                          }}
                        >
                          sesión {t.sesion_remota}
                        </button>
                      </span>
                    )}
                  </div>
                  {t.descripcion && <div className="dim" style={{ marginTop: 6 }}>{t.descripcion}</div>}
                  {t.historial.length > 1 && (
                    <details style={{ marginTop: 8 }}>
                      <summary className="dim" style={{ cursor: "pointer", fontSize: 12 }}>
                        Historial ({t.historial.length})
                      </summary>
                      <div className="historial" style={{ marginTop: 6 }}>
                        {t.historial.map((h, i) => {
                          const sep = h.indexOf("·");
                          return (
                            <div className="h-item" key={i}>
                              <span className="h-fecha">{sep > 0 ? h.slice(0, sep).trim() : ""}</span>
                              <span className="h-txt">{sep > 0 ? h.slice(sep + 1).trim() : h}</span>
                            </div>
                          );
                        })}
                      </div>
                    </details>
                  )}
                </div>
                <div style={{ display: "flex", gap: 6, alignItems: "center", flexWrap: "wrap" }}>
                  <Prioridad nivel={t.prioridad} />
                  <Badge texto={t.estado} />
                </div>
              </div>
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 12 }}>
                {t.estado === "Abierto" && (
                  <button className="btn btn-mini" onClick={() => cambiar(t.id, "En progreso")}>
                    En progreso
                  </button>
                )}
                {t.estado !== "Resuelto" && t.estado !== "Cerrado" && (
                  <button className="btn btn-mini btn-primario" onClick={() => cambiar(t.id, "Resuelto")}>
                    Marcar resuelto
                  </button>
                )}
                {t.estado === "Resuelto" && (
                  <button className="btn btn-mini btn-primario" onClick={() => cambiar(t.id, "Cerrado")}>
                    Cerrar ticket
                  </button>
                )}
                <button className="btn btn-mini" onClick={() => setEditando(t)}>
                  <PencilSimple size={14} /> Editar
                </button>
                <button className="btn btn-mini" onClick={() => setAvanceDe(t)}>
                  <ArrowCounterClockwise size={14} /> Agregar avance
                </button>
                <button className="btn btn-mini btn-peligro" onClick={() => borrar(t)}>
                  <Trash size={14} />
                </button>
              </div>
            </div>
          </section>
        ))}

      {modal && (
        <Modal titulo="Nuevo ticket" onCerrar={() => setModal(false)}>
          <TicketForm onGuardar={crear} onCancelar={() => setModal(false)} />
        </Modal>
      )}

      {editando && (
        <Modal titulo={`Editar ticket · ${editando.id}`} onCerrar={() => setEditando(null)}>
          <TicketForm inicial={editando} onGuardar={guardarEdicion} onCancelar={() => setEditando(null)} />
        </Modal>
      )}

      {avanceDe && (
        <Modal titulo={`Avance — ${avanceDe.id}`} onCerrar={() => setAvanceDe(null)}>
          <Campo etiqueta="Qué pasó con este ticket">
            <textarea
              rows={3}
              autoFocus
              value={textoAvance}
              onChange={(e) => setTextoAvance(e.target.value)}
              placeholder="Ej: reinicié el router y quedó andando; esperando respuesta del cliente"
            />
          </Campo>
          <div className="modal-pie" style={{ padding: 0, border: "none", marginTop: 4 }}>
            <button className="btn" onClick={() => setAvanceDe(null)}>
              Cancelar
            </button>
            <button className="btn btn-primario" onClick={guardarAvance} disabled={!textoAvance.trim()}>
              Guardar avance
            </button>
          </div>
        </Modal>
      )}
    </>
  );
}

function TicketForm({ inicial, onGuardar, onCancelar }) {
  const [f, setF] = useState({
    cliente_id: inicial?.cliente_id || "",
    asunto: inicial?.asunto || "",
    modo: inicial?.modo || "Remoto",
    prioridad: inicial?.prioridad || "Media",
    descripcion: inicial?.descripcion || "",
    sesion_remota: inicial?.sesion_remota || "",
  });
  const [enviando, setEnviando] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const guardar = async () => {
    if (!f.cliente_id) return toast("Elegí el cliente.", "error");
    if (!f.asunto.trim()) return toast("El asunto es obligatorio.", "error");
    setEnviando(true);
    try {
      await onGuardar(f);
    } catch (e) {
      toast(e.message, "error");
      setEnviando(false);
    }
  };

  return (
    <>
      <div className="rejilla">
        <Campo etiqueta="Cliente *" completo>
          <ClienteBuscador
            valor={f.cliente_id}
            onElegir={(cid) => setF((prev) => ({ ...prev, cliente_id: cid }))}
            autoFocus
          />
        </Campo>
        <Campo etiqueta="Asunto *" completo>
          <input value={f.asunto} onChange={set("asunto")} placeholder="Ej: no sincroniza el correo" />
        </Campo>
        <Campo etiqueta="Modo">
          <select value={f.modo} onChange={set("modo")}>
            {["Remoto", "Teléfono", "WhatsApp", "Correo", "Presencial"].map((m) => (
              <option key={m}>{m}</option>
            ))}
          </select>
        </Campo>
        <Campo etiqueta="Prioridad">
          <select value={f.prioridad} onChange={set("prioridad")}>
            {["Baja", "Media", "Alta", "Urgente"].map((m) => (
              <option key={m}>{m}</option>
            ))}
          </select>
        </Campo>
        {f.modo === "Remoto" && (
          <Campo etiqueta="Sesión remota (AnyDesk / TeamViewer)" completo>
            <input className="mono" value={f.sesion_remota} onChange={set("sesion_remota")} placeholder="Ej: AnyDesk 123 456 789" />
          </Campo>
        )}
        <Campo etiqueta="Descripción" completo>
          <textarea rows={2} value={f.descripcion} onChange={set("descripcion")} />
        </Campo>
      </div>
      <div className="modal-pie" style={{ padding: 0, border: "none", marginTop: 4 }}>
        <button className="btn" onClick={onCancelar}>
          Cancelar
        </button>
        <button className="btn btn-primario" onClick={guardar} disabled={enviando}>
          {inicial ? "Guardar cambios" : "Crear ticket"}
        </button>
      </div>
    </>
  );
}

/* ============================================================ retiros ==== */
export function Retiros() {
  const [pest, setPest] = useState("pendientes");
  const [lista, setLista] = useState(null);
  const [modal, setModal] = useState(false);
  const [editando, setEditando] = useState(null);

  const cargar = (e = pest) => {
    setPest(e);
    api.retiros(e).then(setLista).catch((er) => toast(er.message, "error"));
  };

  useEffect(() => {
    cargar();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const cambiar = async (rid, nuevo) => {
    try {
      await api.estadoRetiro(rid, nuevo);
      toast(`${rid} → ${nuevo}`);
      cargar();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const borrar = async (r) => {
    if (!confirm(`¿Borrar el retiro ${r.id}?`)) return;
    try {
      await api.borrarRetiro(r.id);
      toast("Retiro borrado.");
      cargar();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const crear = async (f) => {
    await api.crearRetiro(f);
    setModal(false);
    toast(f.tipo === "Retiro" ? "Retiro programado." : "Entrega programada.");
    cargar();
  };

  const guardarEdicion = async (f) => {
    await api.editarRetiro(editando.id, f);
    setEditando(null);
    toast("Retiro actualizado.");
    cargar();
  };

  return (
    <>
      <Pagina
        etiqueta="Operación"
        titulo="Retiros y entregas"
        sub={lista ? `${lista.length} movimientos` : "…"}
        acciones={
          <button className="btn btn-primario" onClick={() => setModal(true)}>
            <Plus size={16} weight="bold" /> Programar
          </button>
        }
      />
      <div className="chips">
        {[
          ["pendientes", "Pendientes"],
          ["todos", "Todos"],
        ].map(([k, l]) => (
          <button key={k} className={`chip${pest === k ? " activo" : ""}`} onClick={() => cargar(k)}>
            {l}
          </button>
        ))}
      </div>

      {!lista && <Cargando texto="Cargando retiros…" />}
      {lista && lista.length === 0 && (
        <Vacio
          icono={<Truck size={30} />}
          titulo="Sin movimientos"
          detalle="Programá el retiro de un equipo o una entrega, y llevate el ticket para imprimir en el lugar."
        />
      )}

      {lista && lista.length > 0 && (
        <section className="panel">
          <div className="tabla-envoltura">
            <table className="tabla">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Tipo</th>
                  <th>Fecha</th>
                  <th>Cliente</th>
                  <th>Dirección</th>
                  <th>Estado</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {lista.map((r) => (
                  <tr key={r.id}>
                    <td className="id-celda">{r.id}</td>
                    <td>{r.tipo === "Retiro" ? "Retiro" : "Entrega"}</td>
                    <td className="mono">{fechaLinda(r.fecha)}</td>
                    <td>
                      {r.cliente_nombre}
                      <span className="dim mono" style={{ marginLeft: 6, fontSize: 12 }}>{r.telefono}</span>
                    </td>
                    <td className="dim" style={{ maxWidth: 220 }}>
                      <span style={{ display: "inline-block", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", maxWidth: 220 }}>
                        {r.direccion || "—"}
                      </span>
                    </td>
                    <td>
                      <Badge texto={r.estado} />
                    </td>
                    <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                      {r.estado === "Pendiente" && (
                        <button className="btn btn-mini" onClick={() => cambiar(r.id, "En camino")}>
                          En camino
                        </button>
                      )}
                      {r.estado === "En camino" && (
                        <button className="btn btn-mini btn-primario" onClick={() => cambiar(r.id, "Completado")}>
                          Completado
                        </button>
                      )}
                      {(r.estado === "Pendiente" || r.estado === "En camino") && (
                        <>
                          <a className="btn btn-mini" href={urlTicketRetiro(r.id)} target="_blank" rel="noreferrer" title="Imprimir ticket 80 mm (térmica de escritorio)">
                            <Printer size={14} />
                          </a>
                          <a className="btn btn-mini" href={urlTicketRetiro(r.id, 58)} target="_blank" rel="noreferrer" title="Imprimir ticket 58 mm (posnet / mini impresora)">
                            <Printer size={14} />
                            <span style={{ fontSize: 10, fontWeight: 700, marginLeft: 2 }}>58</span>
                          </a>
                        </>
                      )}
                      <button className="btn btn-enlace" onClick={() => setEditando(r)} title="Editar retiro/entrega">
                        <PencilSimple size={14} />
                      </button>
                      <button className="btn btn-enlace peligro" onClick={() => borrar(r)}>
                        <Trash size={14} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {modal && (
        <Modal titulo="Programar retiro / entrega" onCerrar={() => setModal(false)}>
          <RetiroForm onGuardar={crear} onCancelar={() => setModal(false)} />
        </Modal>
      )}

      {editando && (
        <Modal
          titulo={`Editar ${editando.tipo === "Retiro" ? "retiro" : "entrega"} · ${editando.id}`}
          onCerrar={() => setEditando(null)}
        >
          <RetiroForm inicial={editando} onGuardar={guardarEdicion} onCancelar={() => setEditando(null)} />
        </Modal>
      )}
    </>
  );
}

function RetiroForm({ inicial, onGuardar, onCancelar }) {
  const [f, setF] = useState({
    cliente_id: inicial?.cliente_id || "",
    tipo: inicial?.tipo || "Retiro",
    fecha: inicial?.fecha ? String(inicial.fecha).slice(0, 10) : hoy(),
    direccion: inicial?.direccion || "",
    descripcion: inicial?.descripcion || "",
    orden_id: inicial?.orden_id || "",
  });
  const [enviando, setEnviando] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const guardar = async () => {
    if (!f.cliente_id) return toast("Elegí el cliente.", "error");
    setEnviando(true);
    try {
      await onGuardar(f);
    } catch (e) {
      toast(e.message, "error");
      setEnviando(false);
    }
  };

  return (
    <>
      <div className="rejilla">
        <Campo etiqueta="Cliente *" completo>
          <ClienteBuscador
            valor={f.cliente_id}
            onElegir={(cid) => setF((prev) => ({ ...prev, cliente_id: cid }))}
            autoFocus
          />
        </Campo>
        <Campo etiqueta="Tipo">
          <select value={f.tipo} onChange={set("tipo")}>
            <option>Retiro</option>
            <option>Entrega</option>
          </select>
        </Campo>
        <Campo etiqueta="Fecha">
          <input type="date" className="mono" value={f.fecha} onChange={set("fecha")} />
        </Campo>
        <Campo etiqueta="Dirección" completo>
          <input value={f.direccion} onChange={set("direccion")} placeholder="Calle y número, ciudad" />
        </Campo>
        <Campo etiqueta="Detalle" completo>
          <textarea rows={2} value={f.descripcion} onChange={set("descripcion")} placeholder="Ej: retirar la impresora POS para reparación" />
        </Campo>
      </div>
      <div className="modal-pie" style={{ padding: 0, border: "none", marginTop: 4 }}>
        <button className="btn" onClick={onCancelar}>
          Cancelar
        </button>
        <button className="btn btn-primario" onClick={guardar} disabled={enviando}>
          {inicial ? "Guardar cambios" : "Programar"}
        </button>
      </div>
    </>
  );
}

/* ===================================================== editar completo ==== */
export function TicketEditar({ id }) {
  const [d, setD] = useState(null);
  const [error, setError] = useState("");
  const [f, setF] = useState(null);
  const [avance, setAvance] = useState("");
  const [enviando, setEnviando] = useState(false);

  const cargar = () =>
    api
      .ticket(id)
      .then((t) => {
        setD(t);
        setF({
          cliente_id: t.cliente_id,
          asunto: t.asunto || "",
          modo: t.modo || "Remoto",
          prioridad: t.prioridad || "Media",
          descripcion: t.descripcion || "",
          sesion_remota: t.sesion_remota || "",
        });
      })
      .catch((e) => setError(e.message));

  useEffect(() => {
    cargar();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const cambiarEstado = async (nuevo) => {
    try {
      await api.estadoTicket(id, nuevo);
      toast(`Ticket → ${nuevo}`);
      cargar();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const guardar = async () => {
    if (!f?.cliente_id) return toast("Elegí el cliente.", "error");
    if (!(f?.asunto || "").trim()) return toast("El asunto es obligatorio.", "error");
    setEnviando(true);
    try {
      await api.editarTicketCompleta(id, {
        ...f,
        asunto: f.asunto.trim(),
        avance: avance.trim(),
      });
      toast("Ticket actualizado.");
      setAvance("");
      navegar(`/tickets`);
    } catch (e) {
      toast(e.message, "error");
      setEnviando(false);
    }
  };

  if (error) return <Vacio titulo="Ticket no encontrado" detalle={error} />;
  if (!d || !f) return <Cargando texto="Cargando ticket…" />;

  return (
    <>
      <div className="miga">
        <a onClick={() => navegar("/tickets")}>Tickets</a> / {id}
      </div>
      <Pagina
        etiqueta="Operación"
        titulo={
          <span className="detalle-cab">
            <span className="detalle-titulo">{id}</span>
            <Badge texto={d.estado} />
            <Prioridad nivel={d.prioridad} />
          </span>
        }
        sub={`${d.modo} · creado ${fechaLinda(d.creado)}`}
        acciones={
          <>
            {d.estados_posibles.map((e) => (
              <button key={e} className="btn btn-primario" onClick={() => cambiarEstado(e)}>
                Pasar a «{e}»
              </button>
            ))}
            <button className="btn" onClick={() => navegar("/tickets")}>
              Volver
            </button>
          </>
        }
      />

      <div className="dos-col" style={{ marginBottom: 16 }}>
        <Panel titulo="Datos del ticket">
          <div className="rejilla">
            <Campo etiqueta="Cliente *" completo>
              <ClienteBuscador valor={f.cliente_id} onElegir={(cid) => setF((prev) => ({ ...prev, cliente_id: cid }))} />
            </Campo>
            <Campo etiqueta="Asunto *" completo>
              <input value={f.asunto} onChange={set("asunto")} placeholder="Ej: no sincroniza el correo" />
            </Campo>
            <Campo etiqueta="Modo">
              <select value={f.modo} onChange={set("modo")}>
                {["Remoto", "Teléfono", "WhatsApp", "Correo", "Presencial"].map((m) => (
                  <option key={m}>{m}</option>
                ))}
              </select>
            </Campo>
            <Campo etiqueta="Prioridad">
              <select value={f.prioridad} onChange={set("prioridad")}>
                {["Baja", "Media", "Alta", "Urgente"].map((m) => (
                  <option key={m}>{m}</option>
                ))}
              </select>
            </Campo>
            {f.modo === "Remoto" && (
              <Campo etiqueta="Sesión remota (AnyDesk / TeamViewer)" completo>
                <input className="mono" value={f.sesion_remota} onChange={set("sesion_remota")} placeholder="Ej: AnyDesk 123 456 789" />
              </Campo>
            )}
            <Campo etiqueta="Descripción" completo>
              <textarea rows={3} value={f.descripcion} onChange={set("descripcion")} placeholder="Detalle del problema o consulta" />
            </Campo>
          </div>
        </Panel>

        <Panel titulo="Avances">
          <div className="rejilla">
            <Campo etiqueta="Nuevo avance" completo>
              <textarea
                rows={3}
                value={avance}
                onChange={(e) => setAvance(e.target.value)}
                placeholder="Ej: reinicié el router y quedó andando; esperando respuesta del cliente"
              />
            </Campo>
          </div>
          <div className="historial" style={{ marginTop: 6 }}>
            {(d.historial || []).map((h, i) => {
              const sep = h.indexOf("·");
              return (
                <div className="h-item" key={i}>
                  <span className="h-fecha">{sep > 0 ? h.slice(0, sep).trim() : ""}</span>
                  <span className="h-txt">{sep > 0 ? h.slice(sep + 1).trim() : h}</span>
                </div>
              );
            })}
          </div>
        </Panel>
      </div>

      <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
        <button className="btn btn-primario" onClick={guardar} disabled={enviando}>
          <PencilSimple size={16} /> {enviando ? "Guardando…" : "Guardar cambios"}
        </button>
        <button className="btn" onClick={() => navegar("/tickets")}>
          Cancelar
        </button>
      </div>
    </>
  );
}
