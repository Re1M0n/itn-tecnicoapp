import { useEffect, useRef, useState } from "react";
import { api, dinero, parseMoney, urlPlantilla } from "../api.js";
import { Campo, Cargando, Modal, Pagina, Panel, Vacio, toast } from "../components.jsx";
import { Tag, Plus, MagnifyingGlass, Upload, Download, Trash, Percent, PencilSimple, Truck } from "@phosphor-icons/react";

export function Precios() {
  const [lista, setLista] = useState(null);
  const [cats, setCats] = useState([]);
  const [cat, setCat] = useState("");
  const [q, setQ] = useState("");
  const [importar, setImportar] = useState(false);
  const [nuevo, setNuevo] = useState(false);
  const [pctForm, setPctForm] = useState({ cat: "", pct: "" });
  const [proveedores, setProveedores] = useState([]);
  const [provModal, setProvModal] = useState(false);
  const tiempo = useRef(null);

  const cargarProveedores = () => api.proveedores().then(setProveedores).catch(() => {});

  const cargar = (texto = q, categoria = cat) => {
    setQ(texto);
    setCat(categoria);
    api
      .precios(texto, categoria)
      .then(setLista)
      .catch((e) => toast(e.message, "error"));
  };

  useEffect(() => {
    cargar();
    api.categoriasPrecio().then(setCats).catch(() => {});
    cargarProveedores();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const buscar = (t) => {
    setQ(t);
    clearTimeout(tiempo.current);
    tiempo.current = setTimeout(() => api.precios(t, cat).then(setLista).catch(() => {}), 200);
  };

  const editarPrecio = async (p, valor) => {
    try {
      // Se mandan TODOS los campos: editar el precio inline no debe resetear
      // el stock ni el proveedor del ítem (bug histórico).
      await api.editarPrecio(p.id, {
        codigo: p.codigo || "",
        descripcion: p.descripcion,
        categoria: p.categoria,
        precio: parseMoney(valor),
        unidad: p.unidad || "servicio",
        stock: p.stock ?? -1,
        proveedor: p.proveedor || "",
      });
      toast(`Precio de ${p.descripcion.slice(0, 40)} actualizado.`);
      cargar(q, cat);
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const borrar = async (p) => {
    if (!confirm(`¿Borrar «${p.descripcion}»?`)) return;
    try {
      await api.borrarPrecio(p.id);
      toast("Precio borrado.");
      cargar(q, cat);
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const ajustarStock = async (p, stock) => {
    try {
      await api.stockPrecio(p.id, stock);
      toast(
        stock < 0
          ? `«${p.descripcion.slice(0, 30)}» sin control de stock.`
          : `Stock de «${p.descripcion.slice(0, 30)}» → ${stock}.`
      );
      cargar(q, cat);
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const aplicarPorcentaje = async () => {
    const pct = parseFloat(pctForm.pct);
    if (Number.isNaN(pct)) return toast("Ingresá un porcentaje válido.", "error");
    const objetivo = pctForm.cat || "Toda la lista";
    if (!confirm(`¿Aplicar ${pct}% a ${objetivo}? No se puede deshacer.`)) return;
    try {
      const r = await api.porcentajePrecios(pctForm.cat || "__todas__", pct);
      toast(`${r.actualizados} precios actualizados ${pct > 0 ? "+" : ""}${pct}%.`);
      setPctForm({ cat: "", pct: "" });
      cargar(q, cat);
    } catch (e) {
      toast(e.message, "error");
    }
  };

  return (
    <>
      <Pagina
        etiqueta="Gestión"
        titulo="Lista de precios"
        sub={lista ? `${lista.length} ítems · ${cats.length} categorías` : "…"}
        acciones={
          <>
            <a
              className="btn"
              href={urlPlantilla()}
              download="plantilla_precios.xlsx"
              onClick={() => toast("Plantilla Excel generada con la lista actual.")}
              title="Excel con celda de ajuste global % (IPC): escribí el porcentaje en B1, guardá y volvé a importar"
            >
              <Download size={16} /> Plantilla Excel
            </a>
            <button className="btn" onClick={() => setImportar(true)}>
              <Upload size={16} /> Importar
            </button>
            <button className="btn" onClick={() => setProvModal(true)} title="Lista de proveedores de repuestos e insumos">
              <Truck size={16} /> Proveedores
            </button>
            <button className="btn btn-primario" onClick={() => setNuevo(true)}>
              <Plus size={16} weight="bold" /> Nuevo
            </button>
          </>
        }
      />

      <div className="buscador" style={{ maxWidth: 420, marginBottom: 12 }}>
        <MagnifyingGlass size={15} weight="bold" />
        <input value={q} onChange={(e) => buscar(e.target.value)} placeholder="Buscar servicio o repuesto…" />
      </div>

      <div className="chips">
        <button className={`chip${cat === "" ? " activo" : ""}`} onClick={() => cargar(q, "")}>
          Todas
        </button>
        {cats.map((c) => (
          <button key={c} className={`chip${cat === c ? " activo" : ""}`} onClick={() => cargar(q, c)}>
            {c}
          </button>
        ))}
      </div>

      <section className="panel" style={{ marginBottom: 16 }}>
        <div className="panel-cab">
          <strong>Ajuste global por porcentaje</strong>
        </div>
        <div className="panel-cuerpo" style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "flex-end" }}>
          <Campo etiqueta="Aplicar a">
            <select value={pctForm.cat} onChange={(e) => setPctForm({ ...pctForm, cat: e.target.value })}>
              <option value="">Toda la lista</option>
              {cats.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </Campo>
          <Campo etiqueta="Porcentaje">
            <input
              className="mono"
              style={{ width: 110 }}
              value={pctForm.pct}
              onChange={(e) => setPctForm({ ...pctForm, pct: e.target.value })}
              placeholder="10"
            />
          </Campo>
          <button className="btn btn-primario" onClick={aplicarPorcentaje}>
            <Percent size={16} /> Aplicar {pctForm.pct ? `${pctForm.pct}%` : ""}
          </button>
          <span className="dim" style={{ fontSize: 12 }}>
            Usá negativo para bajar (ej: -5). En la plantilla Excel podés poner el IPC en la celda B1.
          </span>
        </div>
      </section>

      {!lista ? (
        <Cargando texto="Cargando precios…" />
      ) : lista.length === 0 ? (
        <Vacio
          icono={<Tag size={30} />}
          titulo="Lista de precios vacía"
          detalle="Agregá el primer ítem desde esta pantalla (botón Nuevo)."
          accion={
            <a className="btn btn-primario" href={urlPlantilla()} download>
              <Download size={16} /> Descargar plantilla
            </a>
          }
        />
      ) : (
        <section className="panel">
          <div className="tabla-envoltura">
            <table className="tabla">
              <thead>
                <tr>
                  <th>Código</th>
                  <th>Descripción</th>
                  <th>Categoría</th>
                  <th className="num">Stock</th>
                  <th className="num">Precio</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {lista.map((p) => (
                  <tr key={p.id}>
                    <td className="mono dim">{p.codigo || "—"}</td>
                    <td>{p.descripcion}</td>
                    <td>
                      <span className="dim">{p.categoria}</span>
                    </td>
                    <td className="num">
                      <StockEditable p={p} onGuardar={(v) => ajustarStock(p, v)} />
                    </td>
                    <td className="num">
                      <PrecioEditable p={p} onGuardar={(v) => editarPrecio(p, v)} />
                    </td>
                    <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                      <button className="btn btn-enlace" onClick={() => setNuevo(p)}>
                        <PencilSimple size={14} />
                      </button>
                      <button className="btn btn-enlace peligro" onClick={() => borrar(p)}>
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

      {importar && <ImportarModal onCerrar={() => setImportar(false)} alImportar={() => { cargar("", ""); api.categoriasPrecio().then(setCats).catch(() => {}); }} />}
      {provModal && (
        <Modal titulo="Proveedores" onCerrar={() => setProvModal(false)}>
          <ProveedoresModal
            proveedores={proveedores}
            // Al renombrar/quitar, los badges «Pend. proveedor · X» de la lista
            // también deben refrescarse (el backend actualiza las referencias).
            alCambiar={() => {
              cargarProveedores();
              cargar(q, cat);
            }}
            onCerrar={() => setProvModal(false)}
          />
        </Modal>
      )}
      {nuevo && (
        <Modal titulo={nuevo.id ? "Editar precio" : "Nuevo precio"} onCerrar={() => setNuevo(false)}>
          <PrecioForm
            inicial={nuevo.id ? nuevo : null}
            cats={cats}
            proveedores={proveedores}
            onGuardar={async (f) => {
              try {
                if (nuevo.id) {
                  await api.editarPrecio(nuevo.id, f);
                  toast("Precio actualizado.");
                } else {
                  await api.crearPrecio(f);
                  toast("Precio agregado.");
                }
                setNuevo(false);
                cargar(q, cat);
                api.categoriasPrecio().then(setCats).catch(() => {});
              } catch (e) {
                toast(e.message, "error");
              }
            }}
            onCancelar={() => setNuevo(false)}
          />
        </Modal>
      )}
    </>
  );
}

function StockBadge({ p }) {
  // -1 = sin control de inventario; 0 = agotado; >0 = disponible
  if (p.stock < 0) return <span className="dim" title="Sin control de inventario">—</span>;
  if (p.stock === 0)
    return (
      <span className="badge b-ambar" title="Sin stock">
        {p.proveedor ? `Pend. proveedor · ${p.proveedor}` : "Pend. proveedor"}
      </span>
    );
  return <span className="mono" style={{ color: "var(--verde)", fontWeight: 700 }}>{p.stock}</span>;
}

function StockEditable({ p, onGuardar }) {
  const [edit, setEdit] = useState(false);
  const [v, setV] = useState(String(p.stock >= 0 ? p.stock : ""));

  const guardar = () => {
    setEdit(false);
    const n = v.trim() === "" ? -1 : parseInt(v, 10);
    if (Number.isNaN(n)) return toast("Stock inválido.", "error");
    if (n !== p.stock) onGuardar(n);
  };

  if (!edit)
    return (
      <span className="precio-editable">
        <StockBadge p={p} />
        <button className="btn btn-enlace" onClick={() => setEdit(true)} title="Ajustar stock">
          <PencilSimple size={13} />
        </button>
      </span>
    );

  return (
    <input
      className="mono"
      autoFocus
      type="number"
      min="-1"
      value={v}
      placeholder="-1 = sin control"
      onChange={(e) => setV(e.target.value)}
      onBlur={guardar}
      onKeyDown={(e) => e.key === "Enter" && guardar()}
      style={{ width: 92, textAlign: "right" }}
    />
  );
}

function PrecioEditable({ p, onGuardar }) {
  const [edit, setEdit] = useState(false);
  const [v, setV] = useState(String(p.precio ?? ""));

  const guardar = () => {
    setEdit(false);
    const n = parseMoney(v);
    if (v.trim() === "" || n <= 0) return toast("Precio inválido.", "error");
    if (n !== p.precio) onGuardar(n);
  };

  if (!edit)
    return (
      <span className="precio-editable">
        <span className="mono" style={{ color: "var(--verde)", fontWeight: 700 }}>
          {dinero(p.precio)}
        </span>
        <button className="btn btn-enlace" onClick={() => setEdit(true)} title="Editar precio">
          <PencilSimple size={13} />
        </button>
      </span>
    );

  return (
    <input
      className="mono"
      autoFocus
      value={v}
      placeholder="15000"
      onChange={(e) => setV(e.target.value)}
      onBlur={guardar}
      onKeyDown={(e) => e.key === "Enter" && guardar()}
      style={{ width: 110, textAlign: "right" }}
    />
  );
}

function ProveedoresModal({ proveedores, alCambiar, onCerrar }) {
  const [nombre, setNombre] = useState("");
  const [editando, setEditando] = useState(null);
  const [nombreEdit, setNombreEdit] = useState("");

  const agregar = async () => {
    if (!nombre.trim()) return toast("Escribí el nombre del proveedor.", "error");
    try {
      await api.crearProveedor(nombre.trim());
      setNombre("");
      toast("Proveedor agregado.");
      alCambiar();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const guardar = async (pid) => {
    if (!nombreEdit.trim()) return toast("Escribí el nombre del proveedor.", "error");
    try {
      await api.editarProveedor(pid, nombreEdit.trim());
      setEditando(null);
      toast("Proveedor renombrado.");
      alCambiar();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const borrar = async (p) => {
    if (!confirm(`¿Quitar «${p.nombre}» de la lista?`)) return;
    try {
      await api.borrarProveedor(p.id);
      toast("Proveedor quitado.");
      alCambiar();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  return (
    <>
      <p className="dim" style={{ marginTop: 0 }}>
        La lista de proveedores de repuestos e insumos. Cuando un ítem sale «a pedir»,
        elegís de acá quién lo provee (Mercadolibre viene cargado).
      </p>
      <div style={{ display: "flex", gap: 8, marginBottom: 12 }}>
        <input
          value={nombre}
          onChange={(e) => setNombre(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && agregar()}
          placeholder="Nuevo proveedor… (ej: Distribuidora X)"
          style={{ flex: 1 }}
        />
        <button className="btn btn-primario" onClick={agregar}>
          <Plus size={15} /> Agregar
        </button>
      </div>
      <div>
        {proveedores.length === 0 && (
          <p className="dim" style={{ margin: 0 }}>
            Sin proveedores todavía.
          </p>
        )}
        {proveedores.map((p) =>
          editando === p.id ? (
            <div
              key={p.id}
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                gap: 8,
                padding: "8px 2px",
                borderBottom: "1px solid var(--borde)",
              }}
            >
              <input
                autoFocus
                value={nombreEdit}
                onChange={(e) => setNombreEdit(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && guardar(p.id)}
                style={{ flex: 1 }}
              />
              <button className="btn btn-mini btn-primario" onClick={() => guardar(p.id)}>
                Guardar
              </button>
              <button className="btn btn-mini" onClick={() => setEditando(null)}>
                Cancelar
              </button>
            </div>
          ) : (
            <div
              key={p.id}
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                padding: "8px 2px",
                borderBottom: "1px solid var(--borde)",
              }}
            >
              <span>{p.nombre}</span>
              <span style={{ display: "flex", gap: 4 }}>
                <button className="btn btn-enlace" onClick={() => {
                  setNombreEdit(p.nombre);
                  setEditando(p.id);
                }} title="Renombrar proveedor">
                  <PencilSimple size={14} /> Renombrar
                </button>
                <button className="btn btn-enlace peligro" onClick={() => borrar(p)}>
                  <Trash size={14} /> Quitar
                </button>
              </span>
            </div>
          )
        )}
      </div>
      <div className="modal-pie" style={{ padding: 0, border: "none", marginTop: 4 }}>
        <button className="btn" onClick={onCerrar}>
          Cerrar
        </button>
      </div>
    </>
  );
}

function PrecioForm({ inicial, cats, proveedores, onGuardar, onCancelar }) {
  const [f, setF] = useState({
    codigo: inicial?.codigo || "",
    descripcion: inicial?.descripcion || "",
    categoria: inicial?.categoria || "General",
    precio: inicial ? String(inicial.precio) : "",
    unidad: inicial?.unidad || "servicio",
    stock: inicial ? String(inicial.stock >= 0 ? inicial.stock : "") : "",
    proveedor: inicial?.proveedor || "",
  });
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const todas = [...new Set([...cats, "General", ...(inicial ? [inicial.categoria] : [])])];

  const guardar = () => {
    if (!f.descripcion.trim()) return toast("La descripción es obligatoria.", "error");
    const stock = f.stock.trim() === "" ? -1 : parseInt(f.stock, 10);
    if (Number.isNaN(stock)) return toast("Stock inválido: número entero o vacío.", "error");
    onGuardar({ ...f, precio: parseMoney(f.precio), stock });
  };

  return (
    <>
      <div className="rejilla">
        <Campo etiqueta="Descripción *" completo>
          <input value={f.descripcion} onChange={set("descripcion")} placeholder="Ej: Formateo e instalación de Windows" autoFocus />
        </Campo>
        <Campo etiqueta="Código">
          <input className="mono" value={f.codigo} onChange={set("codigo")} placeholder="SW-01 (opcional)" />
        </Campo>
        <Campo etiqueta="Categoría">
          <select value={f.categoria} onChange={set("categoria")}>
            {todas.map((c) => (
              <option key={c}>{c}</option>
            ))}
          </select>
        </Campo>
        <Campo etiqueta="Precio">
          <input className="mono" value={f.precio} onChange={set("precio")} placeholder="15000" />
        </Campo>
        <Campo etiqueta="Unidad">
          <input value={f.unidad} onChange={set("unidad")} placeholder="servicio / hora / visita" />
        </Campo>
        <Campo etiqueta="Stock (repuestos)" ayuda="Dejá vacío si no se controla. Si falta, marcá «pendiente de proveedor».">
          <input className="mono" value={f.stock === "" ? "" : f.stock} onChange={set("stock")} placeholder="vacío = sin control" />
        </Campo>
        <Campo etiqueta="Proveedor" ayuda="Si el repuesto no está en stock. La lista se administra con «Proveedores».">
          <select value={f.proveedor} onChange={set("proveedor")}>
            <option value="">—</option>
            {f.proveedor && !proveedores.some((p) => p.nombre === f.proveedor) && (
              <option value={f.proveedor}>{f.proveedor} (no está en la lista)</option>
            )}
            {proveedores.map((p) => (
              <option key={p.id} value={p.nombre}>
                {p.nombre}
              </option>
            ))}
          </select>
        </Campo>
      </div>
      <div className="modal-pie" style={{ padding: 0, border: "none", marginTop: 4 }}>
        <button className="btn" onClick={onCancelar}>
          Cancelar
        </button>
        <button className="btn btn-primario" onClick={guardar}>
          {inicial ? "Guardar" : "Agregar"}
        </button>
      </div>
    </>
  );
}

function ImportarModal({ onCerrar, alImportar }) {
  const [reemplazar, setReemplazar] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const [resultado, setResultado] = useState(null);
  const ref = useRef(null);

  const enviar = async () => {
    const archivo = ref.current?.files?.[0];
    if (!archivo) return toast("Elegí un archivo primero.", "error");
    setEnviando(true);
    setResultado(null);
    try {
      const fd = new FormData();
      fd.append("archivo", archivo);
      const r = await api.importarPrecios(fd, reemplazar);
      setResultado(r);
      toast(
        r.ajuste_pct
          ? `${r.importados} precios importados con ajuste ${r.ajuste_pct}%.`
          : `${r.importados} precios importados.`
      );
      alImportar();
    } catch (e) {
      setResultado({ errores: [e.message], importados: 0 });
    } finally {
      setEnviando(false);
    }
  };

  return (
    <Modal titulo="Importar lista de precios" onCerrar={onCerrar}>
      <p className="dim" style={{ margin: 0, fontSize: 13 }}>
        Elegí tu planilla (CSV, TXT o XLSX). Entiende formato argentino:{" "}
        <span className="mono">12.500,50</span>, punto y coma o coma, con o sin
        encabezado. Columnas: <span className="mono">categoria, codigo, descripcion, precio, unidad</span>.
        La plantilla <strong>actualiza precios de ítems existentes</strong>: los ítems
        nuevos se agregan desde esta pantalla.
      </p>
      <Campo etiqueta="Archivo">
        <input ref={ref} type="file" accept=".csv,.txt,.xlsx,.xlsm" />
      </Campo>
      <label style={{ display: "flex", gap: 8, alignItems: "center", fontSize: 13, color: "var(--dim)", cursor: "pointer" }}>
        <input type="checkbox" checked={reemplazar} onChange={(e) => setReemplazar(e.target.checked)} />
        Reemplazar toda la lista (si no, los códigos repetidos se actualizan)
      </label>
      {resultado && resultado.errores && resultado.errores.length > 0 && (
        <div className="panel" style={{ borderColor: "var(--rojo)", padding: "8px 12px" }}>
          <div style={{ color: "var(--rojo)", fontWeight: 600, marginBottom: 4 }}>
            Se importaron {resultado.importados}, con {resultado.errores.length} avisos:
          </div>
          <ul className="dim" style={{ margin: 0, paddingLeft: 18, fontSize: 12.5 }}>
            {resultado.errores.slice(0, 8).map((e, i) => (
              <li key={i}>{e}</li>
            ))}
          </ul>
        </div>
      )}
      <div className="modal-pie" style={{ padding: 0, border: "none", marginTop: 4 }}>
        <button className="btn" onClick={onCerrar}>
          Cerrar
        </button>
        <button className="btn btn-primario" onClick={enviar} disabled={enviando}>
          <Upload size={16} /> {enviando ? "Importando…" : "Importar"}
        </button>
      </div>
    </Modal>
  );
}
