import { useEffect, useRef, useState } from "react";
import { api, dinero, parseMoney, urlPlantilla } from "../api.js";
import { Campo, Cargando, Modal, Pagina, Panel, Vacio, toast } from "../components.jsx";
import { Tag, Plus, MagnifyingGlass, Upload, Download, Trash, Percent, PencilSimple } from "@phosphor-icons/react";

export function Precios() {
  const [lista, setLista] = useState(null);
  const [cats, setCats] = useState([]);
  const [cat, setCat] = useState("");
  const [q, setQ] = useState("");
  const [importar, setImportar] = useState(false);
  const [nuevo, setNuevo] = useState(false);
  const [pctForm, setPctForm] = useState({ cat: "", pct: "" });
  const tiempo = useRef(null);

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
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const buscar = (t) => {
    setQ(t);
    clearTimeout(tiempo.current);
    tiempo.current = setTimeout(() => api.precios(t, cat).then(setLista).catch(() => {}), 200);
  };

  const editarPrecio = async (p, valor) => {
    try {
      await api.editarPrecio(p.id, {
        codigo: p.codigo || "",
        descripcion: p.descripcion,
        categoria: p.categoria,
        precio: parseMoney(valor),
        unidad: p.unidad || "servicio",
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
              download="plantilla_precios.csv"
              onClick={() => toast("Plantilla generada con la lista actual.")}
              title="CSV abrible con Excel: agregá filas y volvé a importar"
            >
              <Download size={16} /> Plantilla (Excel/CSV)
            </a>
            <button className="btn" onClick={() => setImportar(true)}>
              <Upload size={16} /> Importar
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
        <div className="panel-cuerpo" style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "flex-end" }}>
          <Campo etiqueta="Aplicar aumento a">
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
          <button className="btn" onClick={aplicarPorcentaje}>
            <Percent size={16} /> Aplicar
          </button>
        </div>
      </section>

      {!lista ? (
        <Cargando texto="Cargando precios…" />
      ) : lista.length === 0 ? (
        <Vacio
          icono={<Tag size={30} />}
          titulo="Lista de precios vacía"
          detalle="Generá la plantilla, completala en Excel y volvé a importarla."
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
                  <th>Unidad</th>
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
                    <td className="dim">{p.unidad}</td>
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
      {nuevo && (
        <Modal titulo={nuevo.id ? "Editar precio" : "Nuevo precio"} onCerrar={() => setNuevo(false)}>
          <PrecioForm
            inicial={nuevo.id ? nuevo : null}
            cats={cats}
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

function PrecioEditable({ p, onGuardar }) {
  const [edit, setEdit] = useState(false);
  const [v, setV] = useState(String(p.precio));

  if (!edit)
    return (
      <span className="precio-editable">
        <strong>{dinero(p.precio)}</strong>
        <button className="btn btn-enlace" onClick={() => setEdit(true)} title="Editar precio">
          <PencilSimple size={13} />
        </button>
      </span>
    );

  const guardar = () => {
    setEdit(false);
    if (parseMoney(v) !== p.precio) onGuardar(v);
  };

  return (
    <input
      className="mono"
      autoFocus
      value={v}
      onChange={(e) => setV(e.target.value)}
      onBlur={guardar}
      onKeyDown={(e) => e.key === "Enter" && guardar()}
    />
  );
}

function PrecioForm({ inicial, cats, onGuardar, onCancelar }) {
  const [f, setF] = useState({
    codigo: inicial?.codigo || "",
    descripcion: inicial?.descripcion || "",
    categoria: inicial?.categoria || "General",
    precio: inicial ? String(inicial.precio) : "",
    unidad: inicial?.unidad || "servicio",
  });
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const todas = [...new Set([...cats, "General", ...(inicial ? [inicial.categoria] : [])])];

  const guardar = () => {
    if (!f.descripcion.trim()) return toast("La descripción es obligatoria.", "error");
    onGuardar({ ...f, precio: parseMoney(f.precio) });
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
      toast(`${r.importados} precios importados.`);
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
      </p>
      <Campo etiqueta="Archivo">
        <input ref={ref} type="file" accept=".csv,.txt,.xlsx,.xlsm" />
      </Campo>
      <label style={{ display: "flex", gap: 8, alignItems: "center", fontSize: 13, color: "var(--dim)", cursor: "pointer" }}>
        <input type="checkbox" checked={reemplazar} onChange={(e) => setReemplazar(e.target.checked)} />
        Reemplazar toda la lista (si no, los códigos repetidos se actualizan)
      </label>
      {resultado && resultado.errores && resultado.errores.length > 0 && (
        <div className="panel" style={{ borderColor: "#7f1d1d", padding: "8px 12px" }}>
          <div style={{ color: "#fca5a5", fontWeight: 600, marginBottom: 4 }}>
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
