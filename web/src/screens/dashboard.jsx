import { useEffect, useState } from "react";
import { api, dinero } from "../api.js";
import { Badge, Cargando, Pagina, Vacio } from "../components.jsx";
import { navegar } from "../router.jsx";
import { Wrench, Ticket, Truck, Users, Tag, CheckCircle, Coins, WarningCircle } from "@phosphor-icons/react";

// Desglose rápido de clientes con saldo pendiente (aparece al pasar el cursor
// sobre la tarjeta "Saldo por cobrar" del panel).
function SaldoTooltip({ lista }) {
  if (!lista || lista.length === 0) return null;
  const visibles = lista.slice(0, 6);
  const resto = lista.length - visibles.length;
  return (
    <div className="saldo-tooltip" role="tooltip">
      <div className="saldo-tooltip-tit">Clientes con saldo pendiente</div>
      {visibles.map((c) => (
        <div className="saldo-tooltip-fila" key={c.id || c.cliente}>
          <span className="saldo-tooltip-nombre">{c.cliente}</span>
          <span className="saldo-tooltip-monto">{dinero(c.saldo)}</span>
        </div>
      ))}
      {resto > 0 && <div className="saldo-tooltip-resto">y {resto} más…</div>}
    </div>
  );
}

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
    { n: r.ordenes_activas, l: "Órdenes activas", c: "acento", i: <Wrench size={17} />, ruta: "/ordenes" },
    { n: r.listas, l: "Listas para retirar", c: "verde", i: <CheckCircle size={17} />, ruta: "/retiros" },
    { n: r.tickets_abiertos, l: "Tickets abiertos", c: "ambar", i: <Ticket size={17} />, ruta: "/tickets" },
    { n: r.retiros_pendientes, l: "Retiros pendientes", c: "ambar", i: <Truck size={17} />, ruta: "/retiros" },
    { n: dinero(r.facturado_mes), l: "Facturado este mes", c: "verde", i: <Coins size={17} />, ruta: "/ordenes" },
    { n: dinero(r.saldo_pendiente), l: "Saldo por cobrar", c: "acento", i: <Coins size={17} />, ruta: "/ordenes", tooltip: <SaldoTooltip lista={r.saldo_por_cliente} /> },
    { n: r.clientes, l: "Clientes", c: "", i: <Users size={17} />, ruta: "/clientes" },
    { n: r.precios, l: "Precios cargados", c: "", i: <Tag size={17} />, ruta: "/precios" },
    { n: r.sin_stock, l: "Pendientes de proveedor", c: r.sin_stock > 0 ? "ambar" : "", i: <WarningCircle size={17} />, ruta: "/precios" },
  ];

  const haySinStock = (r.sin_stock_items || []).length > 0;

  return (
    <>
      <Pagina
        etiqueta="Panel"
        titulo="Panel de control"
        sub="El estado del taller de un vistazo."
      />
      <div className="tablero">
        {tarjetas.map((t) => (
          <div
            className={`tarjeta tarjeta-clic${t.tooltip ? " tarjeta-tooltip" : ""}`}
            key={t.l}
            role="link"
            tabIndex={0}
            title={`Ir a ${t.l}`}
            onClick={() => navegar(t.ruta)}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                navegar(t.ruta);
              }
            }}
          >
            <div className={`numero${t.c ? " " + t.c : ""}`}>
              {t.n}
            </div>
            <div className="rotulo">
              {t.i} {t.l}
            </div>
            {t.tooltip}
          </div>
        ))}
      </div>

      {haySinStock && (
        <section className="panel" style={{ borderColor: "var(--ambar)", marginBottom: 16 }}>
          <div className="panel-cab">
            <strong style={{ color: "var(--ambar)" }}>
              <WarningCircle size={16} weight="bold" style={{ verticalAlign: -2, marginRight: 6 }} />
              Repuestos agotados — pendientes de consulta con proveedor
            </strong>
            <button className="btn btn-mini" onClick={() => navegar("/precios")}>
              Ver lista de precios
            </button>
          </div>
          <div className="panel-cuerpo">
            <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
              {(r.sin_stock_items || []).map((p) => (
                <span key={p.id} className="badge b-ambar">
                  {p.descripcion}
                  {p.proveedor ? ` · ${p.proveedor}` : ""}
                </span>
              ))}
            </div>
          </div>
        </section>
      )}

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
