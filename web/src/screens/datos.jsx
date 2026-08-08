import { useEffect, useRef, useState } from "react";
import { api, redimensionarLogo, urlLogo, validarClave } from "../api.js";
import { Badge, Campo, Cargando, Pagina, Panel, Vacio, toast } from "../components.jsx";
import { Database, Plus, ArrowCounterClockwise, Info, Storefront } from "@phosphor-icons/react";

// Datos del negocio (nombre, tagline, teléfono, logo y clave): todo editable.
function NegocioForm({ config, alGuardar }) {
  const [nombre, setNombre] = useState(config?.nombre || "");
  const [tagline, setTagline] = useState(config?.tagline || "");
  const [telefono, setTelefono] = useState(config?.telefono || "");
  const [clave, setClave] = useState("");
  const [clave2, setClave2] = useState("");
  const [logo, setLogo] = useState(null);
  const [logoPrev, setLogoPrev] = useState(null);
  const [err, setErr] = useState("");
  const [enviando, setEnviando] = useState(false);
  const refLogo = useRef(null);

  const elegirLogo = async (e) => {
    const f = e.target.files?.[0];
    if (!f) return;
    try {
      const blob = await redimensionarLogo(f);
      setLogo(blob);
      setLogoPrev(URL.createObjectURL(blob));
    } catch (ex) {
      setErr(ex.message);
    }
  };

  const quitarLogo = async () => {
    try {
      await api.borrarLogo();
    } catch {
      /* se limpia igual el preview */
    }
    setLogo(null);
    setLogoPrev(null);
    if (refLogo.current) refLogo.current.value = "";
  };

  const guardar = async (e) => {
    e.preventDefault();
    if (!nombre.trim()) return setErr("El nombre del negocio es obligatorio.");
    if (clave) {
      const errClave = validarClave(clave, nombre);
      if (errClave) return setErr(errClave);
    }
    if (clave !== clave2) return setErr("Las claves no coinciden.");
    setEnviando(true);
    setErr("");
    try {
      if (logo) {
        const fd = new FormData();
        fd.append("archivo", logo, "logo.png");
        await api.subirLogo(fd);
      }
      await api.setup({
        nombre: nombre.trim(),
        tagline: tagline.trim(),
        telefono: telefono.trim(),
        clave,
      });
      toast("Datos del negocio guardados.");
      setClave("");
      setClave2("");
      alGuardar && alGuardar();
    } catch (ex) {
      setErr(ex.message);
    } finally {
      setEnviando(false);
    }
  };

  return (
    <form onSubmit={guardar}>
      <div className="rejilla">
        <Campo etiqueta="Nombre del negocio *" completo>
          <input value={nombre} onChange={(e) => setNombre(e.target.value)} placeholder="Ej: ITN" />
        </Campo>
        <Campo etiqueta="Tagline" completo>
          <input value={tagline} onChange={(e) => setTagline(e.target.value)} placeholder="Ej: Informatizá tu negocio" />
        </Campo>
        <Campo etiqueta="Tel / WhatsApp (sale en tickets y recibos)" completo>
          <input className="mono" value={telefono} onChange={(e) => setTelefono(e.target.value)} placeholder="+54 11 6246-5566" />
        </Campo>
        <Campo etiqueta="Logo" completo>
          <div style={{ display: "flex", gap: 12, alignItems: "center" }}>
            {logoPrev ? (
              <img src={logoPrev} alt="Logo elegido" style={{ width: 56, height: 56, borderRadius: 10, objectFit: "contain", background: "var(--bg2)", border: "1px solid var(--borde2)" }} />
            ) : config?.logo ? (
              <img src={urlLogo()} alt="Logo actual" style={{ width: 56, height: 56, borderRadius: 10, objectFit: "contain", background: "var(--bg2)", border: "1px solid var(--borde2)" }} />
            ) : (
              <span style={{ width: 56, height: 56, borderRadius: 10, display: "grid", placeItems: "center", background: "var(--bg2)", border: "1px solid var(--borde2)", color: "var(--dim2)", fontSize: 11, textAlign: "center" }}>
                (sin logo)
              </span>
            )}
            <div style={{ display: "grid", gap: 6, flex: 1 }}>
              <input ref={refLogo} type="file" accept="image/*" onChange={elegirLogo} />
              <span className="ayuda" style={{ fontSize: 11.5 }}>
                Se ajusta solo a 256×256. Si no coincide, se escala.
              </span>
              {(logoPrev || config?.logo) && (
                <button className="btn btn-enlace" type="button" onClick={quitarLogo}>
                  Quitar logo
                </button>
              )}
            </div>
          </div>
        </Campo>
        <Campo etiqueta="Nueva clave (opcional)" ayuda="Dejá vacío si no querés cambiarla. Si la cambiás, debe ser compleja: mínimo 8 caracteres con mayúscula, minúscula, número y símbolo.">
          <input type="password" value={clave} onChange={(e) => setClave(e.target.value)} placeholder="••••••" autoComplete="new-password" />
        </Campo>
        <Campo etiqueta="Repetí la clave">
          <input type="password" value={clave2} onChange={(e) => setClave2(e.target.value)} placeholder="••••••" autoComplete="new-password" />
        </Campo>
      </div>
      {err && <span style={{ color: "var(--rojo)", fontSize: 13 }}>{err}</span>}
      <div style={{ marginTop: 12, display: "flex", gap: 8 }}>
        <button className="btn btn-primario" type="submit" disabled={enviando}>
          <Storefront size={15} /> {enviando ? "Guardando…" : "Guardar cambios"}
        </button>
      </div>
    </form>
  );
}

export function Datos() {
  const [lista, setLista] = useState(null);
  const [config, setConfig] = useState(null);

  const cargar = () => api.respaldos().then(setLista).catch((e) => toast(e.message, "error"));

  useEffect(() => {
    cargar();
    api.auth().then((r) => setConfig(r.config || {})).catch(() => setConfig({}));
  }, []);

  const crear = async () => {
    try {
      await api.crearRespaldo();
      toast("Respaldo creado.");
      cargar();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const restaurar = async (nombre) => {
    if (!confirm(`¿Restaurar el respaldo ${nombre}?\n\nSe reemplaza la base actual por la del respaldo. Esta acción no se puede deshacer (hacé un respaldo antes si tenés dudas).`)) return;
    try {
      await api.restaurarRespaldo(nombre);
      toast("Respaldo restaurado. Recargá la página.");
      setTimeout(() => location.reload(), 800);
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const host = typeof location !== "undefined" ? location.host : "";

  return (
    <>
      <Pagina
        etiqueta="Sistema"
        titulo="Datos y respaldos"
        sub="La base SQLite vive en data/ de esta instalación. Hacé respaldos seguido."
        acciones={
          <button className="btn btn-primario" onClick={crear}>
            <Plus size={16} weight="bold" /> Crear respaldo
          </button>
        }
      />

      <section className="panel" style={{ marginBottom: 16 }}>
        <div className="panel-cab">
          <strong>Datos del negocio</strong>
        </div>
        <div className="panel-cuerpo">
          {!config ? (
            <Cargando texto="Cargando datos del negocio…" />
          ) : (
            <NegocioForm config={config} alGuardar={() => api.auth().then((r) => setConfig(r.config || {}))} />
          )}
        </div>
      </section>

      <div className="dos-col">
        <Panel titulo="Respaldos (.zip)">
          {!lista ? (
            <Cargando texto="Cargando respaldos…" />
          ) : lista.length === 0 ? (
            <Vacio
              icono={<Database size={30} />}
              titulo="Sin respaldos todavía"
              detalle="Se guardan automáticamente al apagar el servidor, y podés crear uno cuando quieras."
            />
          ) : (
            <div className="tabla-envoltura">
              <table className="tabla">
                <thead>
                  <tr>
                    <th>Archivo</th>
                    <th className="num">Tamaño</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {lista.map((b) => (
                    <tr key={b.nombre}>
                      <td className="mono" style={{ fontSize: 12.5 }}>
                        {b.nombre}
                      </td>
                      <td className="num dim">{b.kb} KB</td>
                      <td style={{ textAlign: "right" }}>
                        <button className="btn btn-mini" onClick={() => restaurar(b.nombre)} title="Restaurar este respaldo">
                          <ArrowCounterClockwise size={14} /> Restaurar
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Panel>

        <Panel titulo="Acceso a esta instalación">
          <div className="info-grid">
            <div className="campo-dato" style={{ gridColumn: "1 / -1" }}>
              <div className="clave">Estás viendo</div>
              <div className="valor mono">http://{host}</div>
            </div>
            <div className="campo-dato" style={{ gridColumn: "1 / -1" }}>
              <div className="clave">Carpeta de datos</div>
              <div className="valor mono">data/ (itn.db, backups, recibos)</div>
            </div>
          </div>
          <div
            style={{
              marginTop: 12,
              border: "1px solid var(--borde)",
              borderRadius: 8,
              padding: "10px 12px",
              display: "flex",
              gap: 10,
              fontSize: 12.5,
              color: "var(--dim)",
            }}
          >
            <Info size={16} style={{ flexShrink: 0, marginTop: 1 }} />
            <span>
              Desde cualquier dispositivo de la red del local entrás con la IP de esta PC (ej.{" "}
              <span className="mono">http://192.168.1.50:8080</span>). Para usarla desde afuera
              mirá la sección "Modo web" del README (Cloudflare Tunnel).
            </span>
          </div>
          <div style={{ marginTop: 12 }}>
            <Badge texto="La base nunca se sube al repo" clase="verde" />
          </div>
        </Panel>
      </div>
    </>
  );
}
