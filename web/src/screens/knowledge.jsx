import { useEffect, useRef, useState } from "react";
import { api, urlKb } from "../api.js";
import { Cargando, Campo, Modal, Pagina, Panel, Vacio, toast } from "../components.jsx";
import {
  FolderSimple, FolderPlus, Upload, Download, Trash, PencilSimple,
  FileText, Image as ImageIcon, File, ArrowUp, UserCircle,
} from "@phosphor-icons/react";

const TEXTO = new Set(["txt", "md", "csv", "log", "json", "ini", "conf", "cfg", "html", "htm", "xml", "yml", "yaml", "sql", "ps1", "bat", "sh"]);
const IMAGEN = new Set(["png", "jpg", "jpeg", "gif", "webp", "bmp", "svg", "ico"]);
const VIDEO = new Set(["mp4", "webm", "mov", "avi"]);

function IconoArchivo({ ext }) {
  if (IMAGEN.has(ext)) return <ImageIcon size={20} style={{ color: "var(--violeta)" }} />;
  if (TEXTO.has(ext)) return <FileText size={20} style={{ color: "var(--cielo)" }} />;
  if (VIDEO.has(ext)) return <File size={20} style={{ color: "var(--naranja)" }} />;
  return <File size={20} style={{ color: "var(--dim2)" }} />;
}

function Previsualizar({ item, onCerrar }) {
  const [txt, setTxt] = useState(null);
  const esImagen = IMAGEN.has(item.ext);
  const esTexto = TEXTO.has(item.ext);

  useEffect(() => {
    if (!esTexto) return;
    fetch(urlKb(item.ruta))
      .then((r) => r.text())
      .then((t) => setTxt(t.slice(0, 20000)))
      .catch(() => setTxt("(no se pudo leer)"));
  }, [item.ruta, esTexto]);

  return (
    <Modal titulo={item.nombre} onCerrar={onCerrar} ancho={esImagen ? 720 : 560}>
      {esImagen && (
        <img
          src={urlKb(item.ruta)}
          alt={item.nombre}
          style={{ width: "100%", borderRadius: 8, background: "#00000055" }}
        />
      )}
      {esTexto && (txt === null ? <Cargando texto="Leyendo archivo…" /> : (
        <pre style={{ whiteSpace: "pre-wrap", wordBreak: "break-word", fontSize: 12.5, margin: 0, maxHeight: 420, overflow: "auto" }}>
          {txt}
        </pre>
      ))}
      {!esImagen && !esTexto && (
        <p className="dim" style={{ margin: 0 }}>
          No hay vista previa para este tipo. Descargalo para abrirlo.
        </p>
      )}
      <div className="modal-pie" style={{ padding: 0, border: "none", marginTop: 4 }}>
        <a className="btn" href={urlKb(item.ruta)} download={item.nombre}>
          <Download size={16} /> Descargar
        </a>
      </div>
    </Modal>
  );
}

export function Knowledge() {
  const [estado, setEstado] = useState(null); // {ruta, carpetas, archivos}
  const [ruta, setRuta] = useState("");
  const [arrastrando, setArrastrando] = useState(false);
  const [nueva, setNueva] = useState(false);
  const [renombrar, setRenombrar] = useState(null);
  const [preview, setPreview] = useState(null);
  const refSubir = useRef(null);

  const cargar = (r) => {
    setRuta(r);
    api.kb(r).then(setEstado).catch((e) => toast(e.message, "error"));
  };

  useEffect(() => {
    cargar("");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // migas = ["", "Cliente", "Fábrica Sur"] → el render muestra slice(1),
  // así que i=0 es el primer nivel, i=1 el segundo, etc.
  const migas = ruta ? ["", ...ruta.split("/")] : [""];
  const irA = (i) => cargar(migas.slice(1, i + 2).join("/"));

  const subir = async (archivos) => {
    const lista = [...archivos];
    if (!lista.length) return;
    try {
      const r = await api.kbSubir(ruta, lista);
      const rechazados = r && Array.isArray(r.rechazados) ? r.rechazados : [];
      const n = r && Number.isInteger(r.subidos) ? r.subidos : lista.length;
      if (n > 0) toast(`${n} archivo${n !== 1 ? "s" : ""} subido${n !== 1 ? "s" : ""}.`);
      if (rechazados.length)
        toast(`No se subió: ${rechazados.join("; ")}`, "error");
      cargar(ruta);
    } catch (e) {
      toast(e && e.message ? e.message : "No se pudo subir.", "error");
      cargar(ruta);
    }
  };

  const borrar = async (item) => {
    const tipo = item.tipo === "carpeta" ? "carpeta y todo su contenido" : "archivo";
    if (item.cliente_id) {
      toast("Esa carpeta pertenece a un cliente: se borra al eliminar el cliente.", "error");
      return;
    }
    if (!confirm(`¿Borrar la ${tipo} «${item.nombre}»?`)) return;
    try {
      await api.kbBorrar(item.ruta);
      toast("Borrado.");
      cargar(ruta);
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const guardarCarpeta = async (nombre) => {
    try {
      await api.kbCarpeta(ruta, nombre);
      toast("Carpeta creada.");
      setNueva(false);
      cargar(ruta);
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const guardarRenombre = async (nuevoNombre) => {
    try {
      await api.kbRenombrar(renombrar.ruta, nuevoNombre);
      toast("Renombrado.");
      setRenombrar(null);
      cargar(ruta);
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const entrarCarpeta = (c) => cargar(c.ruta);

  return (
    <>
      <Pagina
        etiqueta="Sistema"
        titulo="Knowledge base"
        sub="Planos, redes, contraseñas y documentación del cliente. Lo que subas queda en data/knowledge/ de esta instalación."
        acciones={
          <>
            <button className="btn" onClick={() => setNueva(true)}>
              <FolderPlus size={16} /> Nueva carpeta
            </button>
            <button className="btn btn-primario" onClick={() => refSubir.current?.click()}>
              <Upload size={16} /> Subir archivos
            </button>
            <input
              ref={refSubir}
              type="file"
              multiple
              hidden
              onChange={(e) => {
                subir(e.target.files);
                e.target.value = "";
              }}
            />
          </>
        }
      />

      {/* migas de pan */}
      <div className="miga" style={{ flexWrap: "wrap" }}>
        <a onClick={() => cargar("")}>Inicio</a>
        {migas.slice(1).map((m, i) => (
          <span key={i} style={{ display: "inline-flex", gap: 6 }}>
            <span>/</span>
            <a onClick={() => irA(i)}>{m}</a>
          </span>
        ))}
        {ruta && <ArrowUp size={14} />}
        {ruta && <a onClick={() => cargar(ruta.split("/").slice(0, -1).join("/"))}>Subir un nivel</a>}
      </div>

      <section
        className="panel"
        onDragOver={(e) => {
          e.preventDefault();
          setArrastrando(true);
        }}
        onDragLeave={() => setArrastrando(false)}
        onDrop={(e) => {
          e.preventDefault();
          setArrastrando(false);
          subir(e.dataTransfer.files);
        }}
        style={{ borderColor: arrastrando ? "var(--acento)" : undefined, outline: arrastrando ? "2px dashed var(--acento)" : undefined, outlineOffset: -2 }}
      >
        <div className="panel-cab">
          <strong>{ruta ? `Contenido de /${ruta}` : "Carpeta raíz"}</strong>
          <span className="dim" style={{ fontSize: 12 }}>
            Arrastrá archivos acá para subirlos
          </span>
        </div>
        <div className="panel-cuerpo" style={{ padding: 8 }}>
          {!estado ? (
            <Cargando texto="Cargando…" />
          ) : estado.carpetas.length === 0 && estado.archivos.length === 0 ? (
            <Vacio
              icono={<FolderSimple size={30} />}
              titulo="Carpeta vacía"
              detalle="Creá una carpeta o subí archivos (txt, planos en imagen, PDF…)."
              accion={
                <button className="btn btn-primario" onClick={() => setNueva(true)}>
                  <FolderPlus size={16} /> Crear carpeta
                </button>
              }
            />
          ) : (
            <div className="kb-lista">
              {estado.carpetas.map((c) => (
                <div key={c.ruta} className="kb-item" onDoubleClick={() => entrarCarpeta(c)}>
                  <span className="kb-ico" style={{ color: "var(--ambar)" }}>
                    <FolderSimple size={22} weight="fill" />
                  </span>
                  <span className="kb-nombre" title="Doble clic para entrar">
                    {c.nombre}
                  </span>
                  <span className="kb-detalle dim">
                    {c.cliente_id ? (
                      <span title={`Carpeta automática del cliente ${c.cliente_id}`}>
                        <UserCircle size={13} style={{ verticalAlign: -2, color: "var(--cielo)" }} />{" "}
                        Cliente {c.cliente_id}
                      </span>
                    ) : (
                      "carpeta"
                    )}
                  </span>
                  <span className="kb-acciones">
                    {!c.cliente_id && (
                      <>
                        <button className="btn btn-mini" onClick={() => setRenombrar(c)} title="Renombrar">
                          <PencilSimple size={13} />
                        </button>
                        <button className="btn btn-mini peligro" onClick={() => borrar(c)} title="Borrar">
                          <Trash size={13} />
                        </button>
                      </>
                    )}
                  </span>
                </div>
              ))}
              {estado.archivos.map((a) => (
                <div key={a.ruta} className="kb-item" onDoubleClick={() => setPreview(a)}>
                  <span className="kb-ico">
                    <IconoArchivo ext={a.ext} />
                  </span>
                  <span className="kb-nombre" title="Doble clic para previsualizar">
                    {a.nombre}
                  </span>
                  <span className="kb-detalle dim">
                    {a.kb} KB · {a.modificado}
                  </span>
                  <span className="kb-acciones">
                    <button className="btn btn-mini" onClick={() => setPreview(a)} title="Ver">
                      <Download size={13} />
                    </button>
                    <button className="btn btn-mini" onClick={() => setRenombrar(a)} title="Renombrar">
                      <PencilSimple size={13} />
                    </button>
                    <button className="btn btn-mini peligro" onClick={() => borrar(a)} title="Borrar">
                      <Trash size={13} />
                    </button>
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>

      {nueva && (
        <Modal titulo="Nueva carpeta" onCerrar={() => setNueva(false)}>
          <FormNombre
            inicial=""
            placeholder="Ej: Cliente Fábrica Sur"
            onGuardar={guardarCarpeta}
            onCancelar={() => setNueva(false)}
            boton="Crear"
          />
        </Modal>
      )}

      {renombrar && (
        <Modal titulo={`Renombrar ${renombrar.tipo}`} onCerrar={() => setRenombrar(null)}>
          <FormNombre
            inicial={renombrar.nombre}
            onGuardar={guardarRenombre}
            onCancelar={() => setRenombrar(null)}
            boton="Guardar"
          />
        </Modal>
      )}

      {preview && <Previsualizar item={preview} onCerrar={() => setPreview(null)} />}
    </>
  );
}

function FormNombre({ inicial, placeholder, onGuardar, onCancelar, boton }) {
  const [v, setV] = useState(inicial);

  const guardar = () => {
    if (!v.trim()) return toast("El nombre es obligatorio.", "error");
    if (v.includes("/") || v.includes("\\")) return toast("El nombre no puede tener / ni \\.", "error");
    onGuardar(v.trim());
  };

  return (
    <>
      <Campo etiqueta="Nombre">
        <input
          autoFocus
          value={v}
          onChange={(e) => setV(e.target.value)}
          placeholder={placeholder}
          onKeyDown={(e) => e.key === "Enter" && guardar()}
        />
      </Campo>
      <div className="modal-pie" style={{ padding: 0, border: "none", marginTop: 4 }}>
        <button className="btn" onClick={onCancelar}>
          Cancelar
        </button>
        <button className="btn btn-primario" onClick={guardar}>
          {boton}
        </button>
      </div>
    </>
  );
}
