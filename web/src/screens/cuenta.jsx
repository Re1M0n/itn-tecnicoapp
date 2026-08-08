import { useEffect, useState } from "react";
import { api, dinero } from "../api.js";
import { Badge, Cargando, Pagina, Panel, Vacio, toast } from "../components.jsx";
import { CreditCard, Bank, CheckCircle, Clock, DownloadSimple } from "@phosphor-icons/react";

export function Cuenta() {
  const [c, setC] = useState(null);
  const [err, setErr] = useState("");
  const [generando, setGenerando] = useState(false);

  useEffect(() => {
    api
      .cuenta()
      .then(setC)
      .catch((e) => setErr(e?.detalle || "No se pudo cargar tu cuenta."));
  }, []);

  if (err)
    return (
      <>
        <Pagina etiqueta="Cuenta" titulo="Mi cuenta" />
        <Vacio icono={<CreditCard size={30} />} titulo="Sin acceso" detalle={err} />
      </>
    );
  if (!c) return <Cargando texto="Cargando tu cuenta…" />;

  const descargar = async (pid) => {
    try {
      await api.cuentaComprobante(pid);
    } catch (e) {
      toast(e?.detalle || "No se pudo generar el comprobante.", "error");
    }
  };

  const pagarMp = async () => {
    setGenerando(true);
    try {
      const r = await api.cuentaLinkPago();
      if (r?.url) window.open(r.url, "_blank", "noopener");
    } catch (e) {
      toast(e?.detalle || "No se pudo generar el link de pago.", "error");
    } finally {
      setGenerando(false);
    }
  };

  const cobranza = c.cobranza || {};
  const hayDeuda = c.deuda > 0;
  const filaDetalle = (k, v) => (
    <div key={k} style={{ display: "flex", gap: 8 }}>
      <span style={{ color: "var(--dim2)", minWidth: 64 }}>{k}</span>
      <strong style={{ fontWeight: 600, userSelect: "all" }}>{v}</strong>
    </div>
  );

  return (
    <>
      <Pagina etiqueta="Cuenta" titulo="Mi cuenta" sub="Estado de tu suscripción y cómo pagar" />

      <div className="tablero" style={{ marginBottom: 16 }}>
        <section className="panel">
          <div className="panel-cab">
            <strong>Mensualidad</strong>
          </div>
          <div className="panel-cuerpo">
            <div className="numero" style={{ fontSize: 26 }}>{dinero(c.precio)}</div>
            <p className="dim" style={{ margin: "6px 0 0" }}>por mes{c.desde ? `, desde ${c.desde}` : ""}</p>
          </div>
        </section>
        <section className="panel">
          <div className="panel-cab">
            <strong>Estado</strong>
          </div>
          <div className="panel-cuerpo">
            {c.en_trial ? (
              <>
                <div className="numero" style={{ fontSize: 26, color: "var(--verde)" }}>Trial</div>
                <p className="dim" style={{ margin: "6px 0 0" }}>
                  Período de prueba hasta {c.trial_hasta} · quedan {c.trial_dias_restantes} d
                </p>
              </>
            ) : (
              <>
                <div
                  className="numero"
                  style={{ fontSize: 26, color: hayDeuda ? "var(--rojo)" : "var(--verde)" }}
                >
                  {hayDeuda ? dinero(c.deuda) : "Al día"}
                </div>
                <p className="dim" style={{ margin: "6px 0 0" }}>
                  {hayDeuda
                    ? `${c.meses_deuda} ${c.meses_deuda === 1 ? "mes" : "meses"} de deuda`
                    : "Sin deuda pendiente"}
                </p>
              </>
            )}
          </div>
        </section>
        <section className="panel">
          <div className="panel-cab">
            <strong>Total pagado</strong>
          </div>
          <div className="panel-cuerpo">
            <div className="numero" style={{ fontSize: 26 }}>{dinero(c.pagos_total)}</div>
            <p className="dim" style={{ margin: "6px 0 0" }}>{c.pagos?.length || 0} cobros registrados</p>
          </div>
        </section>
      </div>

      {(c.avisos?.length > 0) && (
        <Panel titulo="Avisos">
          <div style={{ display: "grid", gap: 8 }}>
            {c.avisos.map((a) => (
              <div key={a.id} style={{ display: "flex", gap: 10, alignItems: "flex-start" }}>
                <Badge texto="Automático" clase="ambar" />
                <div>
                  <p style={{ margin: 0 }}>{a.mensaje}</p>
                  <span className="dim" style={{ fontSize: 11 }}>{a.fecha}</span>
                </div>
              </div>
            ))}
          </div>
        </Panel>
      )}

      <Panel titulo="Cómo pagar">
        {cobranza.tipo === "mercadopago" && cobranza.mp_configurado ? (
          <div style={{ display: "flex", flexWrap: "wrap", gap: 12, alignItems: "center" }}>
            <div style={{ flex: 1, minWidth: 220 }}>
              <p style={{ margin: 0 }}>
                Podés pagar tu deuda online con <strong>MercadoPago</strong>. Se acredita solo.
              </p>
              {!hayDeuda && <p className="dim" style={{ margin: "6px 0 0" }}>No tenés deuda pendiente en este momento.</p>}
            </div>
            <button className="btn" onClick={pagarMp} disabled={generando || !hayDeuda}>
              <CreditCard size={16} />
              {generando ? "Generando link…" : "Pagar con MercadoPago"}
            </button>
          </div>
        ) : cobranza.tipo === "transferencia" ? (
          <div style={{ display: "flex", flexWrap: "wrap", gap: 12, alignItems: "flex-start" }}>
            <div style={{ flex: 1, minWidth: 220 }}>
              <p style={{ margin: 0 }}>
                Transferí tu mensualidad a esta cuenta y el proveedor la registra. Los datos:
              </p>
              <div style={{ display: "grid", gap: 4, marginTop: 10 }}>
                {cobranza.banco && filaDetalle("Banco", cobranza.banco)}
                {cobranza.cbu && filaDetalle("CBU", cobranza.cbu)}
                {cobranza.alias && filaDetalle("Alias", cobranza.alias)}
                {cobranza.titular && filaDetalle("Titular", cobranza.titular)}
              </div>
              {hayDeuda && (
                <p className="dim" style={{ margin: "10px 0 0" }}>
                  Adeudás <strong>{dinero(c.deuda)}</strong>. Al transferir, avisale a tu proveedor para que registre el pago.
                </p>
              )}
            </div>
            <Bank size={40} style={{ color: "var(--dim2)", flexShrink: 0 }} />
          </div>
        ) : (
          <div style={{ display: "flex", gap: 12, alignItems: "center" }}>
            <p style={{ margin: 0, flex: 1 }}>
              Tu proveedor todavía no habilitó el pago online. Contactalo para coordinar el pago.
            </p>
            <Clock size={28} style={{ color: "var(--dim2)", flexShrink: 0 }} />
          </div>
        )}
      </Panel>

      <Panel titulo="Pagos recientes">
        {!c.pagos?.length ? (
          <Vacio icono={<CheckCircle size={26} />} titulo="Sin pagos registrados" detalle="Tus pagos van a aparecer acá." />
        ) : (
          <div style={{ display: "grid", gap: 6 }}>
            {c.pagos.map((p) => (
              <div
                key={p.id}
                style={{ display: "flex", justifyContent: "space-between", gap: 10, alignItems: "center" }}
              >
                <div>
                  <strong>{p.id}</strong>
                  <span className="dim" style={{ marginLeft: 8 }}>{p.fecha}</span>
                  {p.nota && <span className="dim" style={{ marginLeft: 8 }}>{p.nota}</span>}
                </div>
                <div style={{ display: "flex", gap: 10, alignItems: "center", whiteSpace: "nowrap" }}>
                  <button
                    className="btn btn-enlace"
                    onClick={() => descargar(p.id)}
                    title="Descargar comprobante PDF"
                    style={{ padding: 0, fontSize: 11.5, color: "var(--verde)" }}
                  >
                    <DownloadSimple size={13} /> Comprobante
                  </button>
                  <Badge texto={dinero(p.monto)} clase="verde" />
                </div>
              </div>
            ))}
          </div>
        )}
      </Panel>

      {c.en_trial && (
        <p className="dim" style={{ marginTop: 14 }}>
          <Badge texto="Trial" clase="verde" /> Durante la prueba no debés nada; la mensualidad arranca al terminar.
        </p>
      )}
    </>
  );
}
