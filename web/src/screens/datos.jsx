import { useEffect, useState } from "react";
import { api } from "../api.js";
import { Badge, Cargando, Pagina, Panel, Vacio, toast } from "../components.jsx";
import { Database, Plus, ArrowCounterClockwise, Info } from "@phosphor-icons/react";

export function Datos() {
  const [lista, setLista] = useState(null);

  const cargar = () => api.respaldos().then(setLista).catch((e) => toast(e.message, "error"));

  useEffect(() => {
    cargar();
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
