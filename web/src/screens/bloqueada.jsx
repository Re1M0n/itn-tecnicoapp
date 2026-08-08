import { useEffect, useState } from "react";
import { api, dinero } from "../api.js";
import { toast } from "../components.jsx";
import { Hourglass, CreditCard, Bank, Warning, ArrowSquareOut } from "@phosphor-icons/react";

// El negocio venció su prueba de 14 días y quedó cerrado (no se borró nada):
// esta pantalla le ofrece pagar para activar la suscripción.
export function CuentaBloqueada({ slug }) {
  const [info, setInfo] = useState(null);
  const [err, setErr] = useState("");
  const [generando, setGenerando] = useState(false);
  const [link, setLink] = useState(null);

  useEffect(() => {
    let vivo = true;
    api
      .cuentaBloqueada({ slug })
      .then((r) => vivo && setInfo(r))
      .catch((e) => vivo && setErr(e.message));
    return () => {
      vivo = false;
    };
  }, [slug]);

  const pagarMp = async () => {
    setGenerando(true);
    try {
      const r = await api.cuentaBloqueadaLinkPago({ slug });
      setLink(r);
      toast("Link de pago generado: se abre en una pestaña nueva.");
      window.open(r.url, "_blank", "noopener");
    } catch (e) {
      toast(e.message, "error");
    } finally {
      setGenerando(false);
    }
  };

  const tipo = info?.cobranza?.tipo || "";
  const tr = info?.cobranza || {};

  return (
    <div className="login">
      <div className="login-caja" style={{ maxWidth: 470 }}>
        <section className="panel">
          <div className="panel-cab">
            <span>
              <span className="marca-txt" style={{ display: "block" }}>
                {info?.nombre ? info.nombre.toUpperCase() : "TECNICOAPP · SAAS"}
              </span>
              <span className="marca-sub">Suscripción pausada</span>
            </span>
          </div>
          <div className="panel-cuerpo" style={{ padding: "26px 22px" }}>
            <div style={{ color: "var(--rojo)", display: "flex", justifyContent: "center" }}>
              <Hourglass size={44} weight="duotone" />
            </div>
            <h2 style={{ margin: "14px 0 8px", fontSize: 20, textAlign: "center" }}>
              Tu período de prueba terminó
            </h2>
            {info && (
              <p className="dim" style={{ margin: "0 0 14px", lineHeight: 1.7, fontSize: 13.5 }}>
                La prueba de 14 días venció el <strong>{String(info.trial_hasta).slice(0, 10)}</strong> y la
                suscripción quedó <strong>pausada</strong> (tu negocio sigue intacto, con todos sus datos). Para
                seguir usando la app, activá tu suscripción de{" "}
                <strong>{info.precio > 0 ? dinero(info.precio) : "tu plan"} por mes</strong>
                {info.deuda > 0 ? <> — hay <strong style={{ color: "var(--rojo)" }}>{dinero(info.deuda)}</strong> acumulados</> : ""}.
              </p>
            )}
            {err && <p style={{ color: "var(--rojo)", fontSize: 13, margin: "0 0 12px" }}>{err}</p>}
            {info && (
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                {tipo === "mercadopago" && tr.mp_configurado ? (
                  <>
                    <button
                      className="btn btn-primario"
                      onClick={pagarMp}
                      disabled={generando}
                      style={{ justifyContent: "center", width: "100%" }}
                    >
                      <CreditCard size={16} /> {generando ? "Generando…" : "Pagar con MercadoPago y activar"}
                    </button>
                    {link && (
                      <div style={{ display: "flex", gap: 6 }}>
                        <input readOnly value={link.url} style={{ flex: 1, fontSize: 12 }} />
                        <a className="btn btn-mini" href={link.url} target="_blank" rel="noreferrer" title="Abrir el link de pago">
                          <ArrowSquareOut size={13} /> Abrir
                        </a>
                      </div>
                    )}
                  </>
                ) : tipo === "transferencia" ? (
                  <div style={{ padding: "10px 12px", borderRadius: 8, background: "var(--fondo-campo)", fontSize: 13 }}>
                    <div className="dim" style={{ marginBottom: 4 }}>
                      Pagá por transferencia bancaria y avisá a tu proveedor:
                    </div>
                    {tr.banco && <div><strong>Banco:</strong> {tr.banco}</div>}
                    {tr.cbu && <div><strong>CBU:</strong> <span className="mono">{tr.cbu}</span></div>}
                    {tr.alias && <div><strong>Alias:</strong> <span className="mono">{tr.alias}</span></div>}
                    {tr.titular && <div><strong>Titular:</strong> {tr.titular}</div>}
                    {info.deuda > 0 && (
                      <div style={{ marginTop: 6 }}>
                        <strong>Monto:</strong> {dinero(info.deuda)}
                      </div>
                    )}
                  </div>
                ) : (
                  <div
                    className="dim"
                    style={{
                      padding: "10px 12px",
                      borderRadius: 8,
                      background: "var(--fondo-campo)",
                      fontSize: 13,
                      lineHeight: 1.6,
                      display: "flex",
                      gap: 8,
                    }}
                  >
                    <Warning size={16} weight="bold" style={{ color: "var(--ambar)", flexShrink: 0 }} />
                    <span>
                      Todavía no se configuró el cobro online. Contactá al administrador para activar tu suscripción.
                    </span>
                  </div>
                )}
                <p className="dim" style={{ fontSize: 12, margin: "6px 0 0", textAlign: "center" }}>
                  Al registrar el pago, tu negocio se reactiva automáticamente.
                </p>
              </div>
            )}
            {info && (
              <div style={{ display: "flex", justifyContent: "center", marginTop: 16 }}>
                <button className="btn" onClick={() => window.location.reload()} title="Volver a intentar">
                  Reintentar acceso
                </button>
              </div>
            )}
          </div>
        </section>
      </div>
    </div>
  );
}
