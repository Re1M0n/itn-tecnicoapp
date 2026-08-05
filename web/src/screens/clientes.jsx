import { useEffect, useRef, useState } from "react";
import { api, dinero, fechaLinda } from "../api.js";
import { Badge, Campo, Cargando, Modal, Pagina, Panel, Prioridad, Vacio, toast } from "../components.jsx";
import { navegar } from "../router.jsx";
import { Users, Plus, MagnifyingGlass, PencilSimple, Trash, Monitor, Wrench, Ticket, Truck } from "@phosphor-icons/react";

const TIPOS = ["Particular", "Empresa"];

function FormularioCliente({ inicial, onGuardar, onCancelar }) {
  const [f, setF] = useState({
    nombre: inicial?.nombre || "",
    tipo: inicial?.tipo || "Particular",
    telefono: inicial?.telefono || "",
    email: inicial?.email || "",
    direccion: inicial?.direccion || "",
    notas: inicial?.notas || "",
  });
  const [enviando, setEnviando] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const guardar = async () => {
    if (!f.nombre.trim()) return toast("El nombre es obligatorio.", "error");
    setEnviando(true);
    try {
      await onGuardar(f);
    } catch (e) {
      toast(e.message, "error");
    } finally {
      setEnviando(false);
    }
  };

  return (
    <>
      <div className="rejilla">
        <Campo etiqueta="Nombre *" completo>
          <input autoFocus value={f.nombre} onChange={set("nombre")} placeholder="Ej: Librería El Sol" />
        </Campo>
        <Campo etiqueta="Tipo">
          <select value={f.tipo} onChange={set("tipo")}>
            {TIPOS.map((t) => (
              <option key={t}>{t}</option>
            ))}
          </select>
        </Campo>
        <Campo etiqueta="Teléfono">
          <input className="mono" value={f.telefono} onChange={set("telefono")} placeholder="11 2233-4455" />
        </Campo>
        <Campo etiqueta="Email">
          <input value={f.email} onChange={set("email")} placeholder="info@…" />
        </Campo>
        <Campo etiqueta="Dirección" completo>
          <input value={f.direccion} onChange={set("direccion")} placeholder="Calle 1234, Ciudad" />
        </Campo>
        <Campo etiqueta="Notas" completo>
          <textarea rows={2} value={f.notas} onChange={set("notas")} />
        </Campo>
      </div>
      <div className="modal-pie" style={{ padding: 0, border: "none", marginTop: 4 }}>
        <button className="btn" onClick={onCancelar}>
          Cancelar
        </button>
        <button className="btn btn-primario" onClick={guardar} disabled={enviando}>
          {inicial ? "Guardar cambios" : "Crear cliente"}
        </button>
      </div>
    </>
  );
}

export function ClientesLista() {
  const [lista, setLista] = useState(null);
  const [q, setQ] = useState("");
  const [modal, setModal] = useState(false);
  const tiempo = useRef(null);

  const cargar = (texto = "") =>
    api.clientes(texto).then(setLista).catch((e) => toast(e.message, "error"));

  useEffect(() => {
    cargar();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const onBuscar = (e) => {
    setQ(e.target.value);
    clearTimeout(tiempo.current);
    tiempo.current = setTimeout(() => cargar(e.target.value), 250);
  };

  const crear = async (f) => {
    await api.crearCliente(f);
    setModal(false);
    toast("Cliente creado.");
    cargar();
  };

  return (
    <>
      <Pagina
        etiqueta="Gestión"
        titulo="Clientes"
        sub={`${lista ? lista.length : "…"} registrados`}
        acciones={
          <button className="btn btn-primario" onClick={() => setModal(true)}>
            <Plus size={16} weight="bold" /> Nuevo cliente
          </button>
        }
      />
      <div className="buscador" style={{ maxWidth: 420, marginBottom: 16 }}>
        <MagnifyingGlass size={16} weight="bold" />
        <input value={q} onChange={onBuscar} placeholder="Buscar por nombre, teléfono o email…" />
      </div>

      {!lista ? (
        <Cargando texto="Cargando clientes…" />
      ) : lista.length === 0 ? (
        <Vacio
          icono={<Users size={30} />}
          titulo="Todavía no hay clientes"
          detalle="Cargá el primer cliente para empezar a crear órdenes y tickets."
          accion={
            <button className="btn btn-primario" onClick={() => setModal(true)}>
              <Plus size={16} /> Cargar cliente
            </button>
          }
        />
      ) : (
        <section className="panel">
          <div className="tabla-envoltura">
            <table className="tabla">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Nombre</th>
                  <th>Tipo</th>
                  <th>Teléfono</th>
                  <th>Email</th>
                  <th>Creado</th>
                </tr>
              </thead>
              <tbody>
                {lista.map((c) => (
                  <tr className="clicable" key={c.id} onClick={() => navegar(`/clientes/${c.id}`)}>
                    <td className="id-celda">{c.id}</td>
                    <td>
                      <strong>{c.nombre}</strong>
                    </td>
                    <td>{c.tipo}</td>
                    <td className="mono">{c.telefono || "—"}</td>
                    <td className="dim">{c.email || "—"}</td>
                    <td className="dim">{fechaLinda(c.creado)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {modal && (
        <Modal titulo="Nuevo cliente" onCerrar={() => setModal(false)}>
          <FormularioCliente onGuardar={crear} onCancelar={() => setModal(false)} />
        </Modal>
      )}
    </>
  );
}

function EquipoForm({ inicial, onGuardar, onCancelar }) {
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

export function ClienteDetalle({ id }) {
  const [d, setD] = useState(null);
  const [error, setError] = useState("");
  const [editar, setEditar] = useState(false);
  const [equipoForm, setEquipoForm] = useState(null);

  const cargar = () =>
    api
      .cliente(id)
      .then(setD)
      .catch((e) => setError(e.message));

  useEffect(() => {
    cargar();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  if (error) return <Vacio titulo="Cliente no encontrado" detalle={error} />;
  if (!d) return <Cargando texto="Cargando cliente…" />;
  const c = d.cliente;

  const guardarCliente = async (f) => {
    await api.editarCliente(id, f);
    setEditar(false);
    toast("Cliente actualizado.");
    cargar();
  };

  const borrarCliente = async () => {
    if (!confirm(`¿Borrar a ${c.nombre}? Esta acción no se puede deshacer.`)) return;
    try {
      await api.borrarCliente(id);
      toast("Cliente borrado.");
      navegar("/clientes");
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const crearEquipo = async (f) => {
    await api.crearEquipo(id, f);
    setEquipoForm(false);
    toast("Equipo agregado.");
    cargar();
  };

  const borrarEquipo = async (eid) => {
    if (!confirm("¿Borrar este equipo?")) return;
    try {
      await api.borrarEquipo(eid);
      toast("Equipo borrado.");
      cargar();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  return (
    <>
      <div className="miga">
        <a onClick={() => navegar("/clientes")}>Clientes</a> / {c.nombre}
      </div>
      <Pagina
        etiqueta="Cliente"
        titulo={c.nombre}
        sub={`${c.id} · ${c.tipo}`}
        acciones={
          <>
            <button className="btn" onClick={() => setEditar(true)}>
              <PencilSimple size={16} /> Editar
            </button>
            <button className="btn btn-peligro" onClick={borrarCliente}>
              <Trash size={16} /> Borrar
            </button>
          </>
        }
      />

      <div className="dos-col" style={{ marginBottom: 16 }}>
        <Panel titulo="Contacto">
          <div className="info-grid">
            <div className="campo-dato">
              <div className="clave">Teléfono</div>
              <div className="valor mono">{c.telefono || "—"}</div>
            </div>
            <div className="campo-dato">
              <div className="clave">Email</div>
              <div className="valor">{c.email || "—"}</div>
            </div>
            <div className="campo-dato">
              <div className="clave">Dirección</div>
              <div className="valor">{c.direccion || "—"}</div>
            </div>
            <div className="campo-dato">
              <div className="clave">Alta</div>
              <div className="valor mono">{fechaLinda(c.creado)}</div>
            </div>
            {c.notas && (
              <div className="campo-dato" style={{ gridColumn: "1 / -1" }}>
                <div className="clave">Notas</div>
                <div className="valor">{c.notas}</div>
              </div>
            )}
          </div>
        </Panel>

        <Panel
          titulo={`Equipos (${d.equipos.length})`}
          acciones={
            <button className="btn btn-mini" onClick={() => setEquipoForm({})}>
              <Plus size={14} weight="bold" /> Equipo
            </button>
          }
        >
          {d.equipos.length === 0 ? (
            <p className="dim" style={{ margin: 0 }}>
              Sin equipos cargados.
            </p>
          ) : (
            <div className="tabla-envoltura">
              <table className="tabla">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Equipo</th>
                    <th>Serie</th>
                    <th>Estado</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {d.equipos.map((e) => (
                    <tr key={e.id}>
                      <td className="id-celda">{e.id}</td>
                      <td>
                        <Monitor size={14} style={{ verticalAlign: "-2px", marginRight: 6 }} />
                        {e.tipo} {e.marca} {e.modelo}
                      </td>
                      <td className="mono dim">{e.serial || "—"}</td>
                      <td>
                        <Badge texto={e.estado} />
                      </td>
                      <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                        <button className="btn btn-enlace" onClick={() => setEquipoForm(e)}>
                          Editar
                        </button>
                        <button className="btn btn-enlace peligro" onClick={() => borrarEquipo(e.id)}>
                          Borrar
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Panel>
      </div>

      <div className="dos-col">
        <Panel titulo={`Órdenes (${d.ordenes.length})`}>
          {d.ordenes.length === 0 ? (
            <p className="dim" style={{ margin: 0 }}>
              Sin órdenes.{" "}
              <a onClick={() => navegar("/ordenes/nueva?cliente=" + id)}>Crear orden →</a>
            </p>
          ) : (
            <div className="tabla-envoltura">
              <table className="tabla">
                <thead>
                  <tr>
                    <th>Orden</th>
                    <th>Estado</th>
                    <th className="num">Total</th>
                  </tr>
                </thead>
                <tbody>
                  {d.ordenes.map((o) => (
                    <tr className="clicable" key={o.id} onClick={() => navegar(`/ordenes/${o.id}`)}>
                      <td className="id-celda">{o.id}</td>
                      <td>
                        <Badge texto={o.estado} />
                      </td>
                      <td className="num">{dinero(o.total)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Panel>

        <Panel titulo="Actividad reciente">
          {d.tickets.length === 0 && d.retiros.length === 0 ? (
            <p className="dim" style={{ margin: 0 }}>
              Sin tickets ni retiros.
            </p>
          ) : (
            <div className="historial">
              {d.tickets.map((t) => (
                <div className="h-item" key={"t" + t.id}>
                  <span className="h-fecha">{fechaLinda(t.creado)}</span>
                  <span>
                    <Ticket size={13} style={{ verticalAlign: "-2px", marginRight: 4 }} />
                    {t.asunto} · <Prioridad nivel={t.prioridad} />
                  </span>
                </div>
              ))}
              {d.retiros.map((r) => (
                <div className="h-item" key={"r" + r.id}>
                  <span className="h-fecha">{fechaLinda(r.fecha)}</span>
                  <span>
                    <Truck size={13} style={{ verticalAlign: "-2px", marginRight: 4 }} />
                    {r.tipo} de equipo · <Badge texto={r.estado} />
                  </span>
                </div>
              ))}
            </div>
          )}
        </Panel>
      </div>

      {editar && (
        <Modal titulo="Editar cliente" onCerrar={() => setEditar(false)}>
          <FormularioCliente inicial={c} onGuardar={guardarCliente} onCancelar={() => setEditar(false)} />
        </Modal>
      )}
      {equipoForm && (
        <Modal titulo={equipoForm.id ? "Editar equipo" : "Nuevo equipo"} onCerrar={() => setEquipoForm(null)}>
          <EquipoForm
            inicial={equipoForm}
            onGuardar={async (f) => {
              if (equipoForm.id) {
                await api.editarEquipo(equipoForm.id, f);
                toast("Equipo actualizado.");
              } else {
                await crearEquipo(f);
                return;
              }
              setEquipoForm(null);
              cargar();
            }}
            onCancelar={() => setEquipoForm(null)}
          />
        </Modal>
      )}
    </>
  );
}
