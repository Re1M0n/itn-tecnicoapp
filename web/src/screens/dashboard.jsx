import { useEffect, useState } from "react";
import { api, dinero } from "../api.js";
import { Badge, Cargando, Pagina, Vacio } from "../components.jsx";
import { navegar } from "../router.jsx";
import { Wrench, Ticket, Truck, Users, Tag, CheckCircle, Coins } from "@phosphor-icons/react";

export function Dashboard() {
  const [r, setR] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .resumen()
      .then(setR)
      .catch((e) => setError(e.message));
  }, []);

  if (error) return <Vacio titulo="No se pudo cargar el panel" detalle={error} />;
  if (!r) return <Cargando texto="Cargando panel…" />;

  const tarjetas = [
    { n: r.ordenes_activas, l: "Órdenes activas", c: "acento", i: <Wrench size={17} /> },
    { n: r.listas, l: "Listas para retirar", c: "verde", i: <CheckCircle size={17} /> },
    { n: r.tickets_abiertos, l: "Tickets abiertos", c: "ambar", i: <Ticket size={17} /> },
    { n: r.retiros_pendientes, l: "Retiros pendientes", c: "ambar", i: <Truck size={17} /> },
    { n: dinero(r.facturado_mes), l: "Facturado este mes", c: "verde", i: <Coins size={17} /> },
    { n: dinero(r.saldo_pendiente), l: "Saldo por cobrar", c: "acento", i: <Coins size={17} /> },
    { n: r.clientes, l: "Clientes", c: "", i: <Users size={17} /> },
    { n: r.precios, l: "Precios cargados", c: "", i: <Tag size={17} /> },
  ];

  return (
    <>
      <Pagina
        etiqueta="Panel"
        titulo="Panel de control"
        sub="El estado del taller de un vistazo."
      />
      <div className="tablero">
        {tarjetas.map((t) => (
          <div className="tarjeta" key={t.l}>
            <div className="numero">
              {t.n}
            </div>
            <div className="rotulo">
              {t.i} {t.l}
            </div>
          </div>
        ))}
      </div>

      <div className="dos-col">
        <section className="panel">
          <div className="panel-cab">
            <strong>Órdenes por estado</strong>
          </div>
          <div className="panel-cuerpo">
            {Object.entries(r.ordenes_por_estado).map(([estado, n]) => {
              const max = Math.max(1, ...Object.values(r.ordenes_por_estado));
              return (
                <div className="barra-fila" key={estado}>
                  <Badge texto={estado} />
                  <span className="mono num">{n}</span>
                  <div className="barra">
                    <i style={{ width: `${(n / max) * 100}%` }} />
                  </div>
                </div>
              );
            })}
          </div>
        </section>

        <section className="panel">
          <div className="panel-cab">
            <strong>Últimas órdenes activas</strong>
            <button className="btn btn-mini" onClick={() => navegar("/ordenes")}>
              Ver todas
            </button>
          </div>
          <div className="panel-cuerpo">
            {r.ultimas_ordenes.length === 0 ? (
              <Vacio
                titulo="Sin órdenes activas"
                detalle="Creá la primera orden de reparación para arrancar."
                accion={
                  <button className="btn btn-primario" onClick={() => navegar("/ordenes/nueva")}>
                    <Wrench size={16} /> Nueva orden
                  </button>
                }
              />
            ) : (
              <div className="tabla-envoltura">
                <table className="tabla">
                  <thead>
                    <tr>
                      <th>Orden</th>
                      <th>Cliente</th>
                      <th>Equipo</th>
                      <th>Estado</th>
                      <th className="num">Total</th>
                    </tr>
                  </thead>
                  <tbody>
                    {r.ultimas_ordenes.map((o) => (
                      <tr
                        className="clicable"
                        key={o.id}
                        onClick={() => navegar(`/ordenes/${o.id}`)}
                      >
                        <td className="id-celda">{o.id}</td>
                        <td>{o.cliente_nombre}</td>
                        <td className="dim" style={{ maxWidth: 180 }}>
                          <span style={{ overflow: "hidden", textOverflow: "ellipsis", display: "inline-block", maxWidth: 180, whiteSpace: "nowrap" }}>
                            {o.equipo_txt || "—"}
                          </span>
                        </td>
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
          </div>
        </section>
      </div>
    </>
  );
}
