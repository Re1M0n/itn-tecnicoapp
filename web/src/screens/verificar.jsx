import { useEffect, useState } from "react";
import { api, setSesion } from "../api.js";
import { toast } from "../components.jsx";
import { EnvelopeSimple, CheckCircle, XCircle, ArrowClockwise, Hourglass } from "@phosphor-icons/react";

function Marco({ sub, children }) {
  return (
    <div className="login">
      <div className="login-caja" style={{ maxWidth: 440 }}>
        <section className="panel">
          <div className="panel-cab">
            <span>
              <span className="marca-txt" style={{ display: "block" }}>
                TECNICOAPP · SAAS
              </span>
              <span className="marca-sub">{sub}</span>
            </span>
          </div>
          <div className="panel-cuerpo" style={{ textAlign: "center", padding: "26px 22px" }}>
            {children}
          </div>
        </section>
      </div>
    </div>
  );
}

// Llegada desde el link del correo: confirma el email y activa la prueba.
export function VerificarCuenta({ slug, token }) {
  const [estado, setEstado] = useState("verificando"); // verificando | ok | error
  const [err, setErr] = useState("");

  useEffect(() => {
    let vivo = true;
    api
      .registroVerificar({ slug, token })
      .then((r) => {
        if (!vivo) return;
        setSesion(r.sesion);
        setEstado("ok");
        toast("¡Email confirmado! Tu negocio quedó activado con la prueba de 14 días.");
        setTimeout(() => window.location.reload(), 1000);
      })
      .catch((e) => {
        if (!vivo) return;
        setErr(e.message);
        setEstado("error");
      });
    return () => {
      vivo = false;
    };
  }, [slug, token]);

  if (estado === "verificando")
    return (
      <Marco sub="Confirmando tu email…">
        <div style={{ color: "var(--acento)", display: "flex", justifyContent: "center" }}>
          <Hourglass size={40} weight="duotone" />
        </div>
        <p className="dim" style={{ margin: "12px 0 0" }}>
          Estamos activando tu negocio y su prueba de 14 días.
        </p>
      </Marco>
    );
  if (estado === "ok")
    return (
      <Marco sub="Email confirmado">
        <div style={{ color: "var(--verde)", display: "flex", justifyContent: "center" }}>
          <CheckCircle size={40} weight="duotone" />
        </div>
        <p style={{ margin: "12px 0 0", lineHeight: 1.6 }}>
          ¡Listo! Tu negocio quedó activado. Te estamos llevando a tu app…
        </p>
      </Marco>
    );
  return (
    <Marco sub="No se pudo verificar">
      <div style={{ color: "var(--rojo)", display: "flex", justifyContent: "center" }}>
        <XCircle size={40} weight="duotone" />
      </div>
      <p style={{ margin: "12px 0 0", lineHeight: 1.6 }}>{err}</p>
      <button
        className="btn"
        style={{ justifyContent: "center", width: "100%", marginTop: 16 }}
        onClick={() => api.reenviarVerificacion({ slug }).then(() => toast("Link reenviado: revisá tu casilla (y spam).")).catch((e) => toast(e.message, "error"))}
      >
        <ArrowClockwise size={15} /> Reenviar link de confirmación
      </button>
    </Marco>
  );
}

// El negocio todavía no confirmó su email: aviso + reenviar.
export function VerificarEmail({ slug }) {
  const [enviando, setEnviando] = useState(false);
  const [mensaje, setMensaje] = useState("");

  const reenviar = async () => {
    setEnviando(true);
    setMensaje("");
    try {
      const r = await api.reenviarVerificacion({ slug });
      setMensaje(
        r.enviado
          ? "Link reenviado. Revisá tu casilla (y la carpeta de spam)."
          : "No se pudo enviar el correo automáticamente (falta configurar el envío). Contactá al administrador para activar tu negocio."
      );
    } catch (e) {
      setMensaje(e.message);
    } finally {
      setEnviando(false);
    }
  };

  return (
    <Marco sub="Confirmá tu email">
      <div style={{ color: "var(--acento)", display: "flex", justifyContent: "center" }}>
        <EnvelopeSimple size={44} weight="duotone" />
      </div>
      <h2 style={{ margin: "14px 0 8px", fontSize: 19 }}>Revisá tu casilla</h2>
      <p className="dim" style={{ margin: 0, lineHeight: 1.7 }}>
        Tu negocio se creó pero todavía no está activo. Te enviamos un link de confirmación a tu
        email: entrá a ese link para activarlo y empezar la prueba gratis de 14 días. Revisá también
        la carpeta de spam.
      </p>
      <button
        className="btn"
        style={{ justifyContent: "center", width: "100%", marginTop: 18 }}
        onClick={reenviar}
        disabled={enviando}
      >
        <ArrowClockwise size={15} /> {enviando ? "Reenviando…" : "Reenviar link de confirmación"}
      </button>
      {mensaje && <p style={{ fontSize: 13, margin: "12px 0 0", lineHeight: 1.6 }}>{mensaje}</p>}
    </Marco>
  );
}
