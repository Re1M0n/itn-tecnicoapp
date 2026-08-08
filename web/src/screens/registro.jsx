import { useState } from "react";
import { api, validarClave } from "../api.js";
import { toast } from "../components.jsx";
import { Storefront, CheckCircle, XCircle, EnvelopeSimple } from "@phosphor-icons/react";

// Requisitos en vivo de la clave compleja (igual que el backend).
const REGLAS = (c) => [
  { txt: "Mínimo 8 caracteres", ok: c.length >= 8 },
  { txt: "Una letra mayúscula (A-Z)", ok: /[A-Z]/.test(c) },
  { txt: "Una letra minúscula (a-z)", ok: /[a-z]/.test(c) },
  { txt: "Un número (0-9)", ok: /[0-9]/.test(c) },
  { txt: "Un símbolo (! @ # $ …)", ok: /[^A-Za-z0-9]/.test(c) },
];

export function Registro({ slugInicial = "", dominio = "", enSubdominio = false }) {
  const [f, setF] = useState({ slug: slugInicial, nombre: "", email: "", telefono: "", clave: "", clave2: "" });
  const [err, setErr] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [hecho, setHecho] = useState(null); // { email, enviado } tras el alta
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const reglas = REGLAS(f.clave);

  const guardar = async (e) => {
    e.preventDefault();
    if (!f.nombre.trim()) return setErr("El nombre del negocio es obligatorio.");
    if (!f.slug.trim()) return setErr("Elegí la URL de tu negocio.");
    if (!/^[a-z0-9][a-z0-9-]{1,30}$/.test(f.slug))
      return setErr("La URL debe tener entre 2 y 31 caracteres: minúsculas, números y guiones.");
    if (f.email && !/^\S+@\S+\.\S+$/.test(f.email)) return setErr("El email no es válido.");
    const errClave = validarClave(f.clave, `${f.nombre} ${f.slug}`);
    if (errClave) return setErr(errClave);
    if (f.clave !== f.clave2) return setErr("Las claves no coinciden.");
    setEnviando(true);
    setErr("");
    try {
      const r = await api.registro({
        slug: f.slug.trim(),
        nombre: f.nombre.trim(),
        email: f.email.trim(),
        telefono: f.telefono.trim(),
        clave: f.clave,
      });
      // El negocio queda pendiente hasta confirmar el email: mostramos el aviso.
      toast(r.enviado ? "Revisá tu email para activar tu negocio." : "Negocio creado pendiente de confirmar el email.");
      setHecho({ email: f.email.trim(), enviado: r.enviado });
    } catch (ex) {
      setErr(ex.message);
      setEnviando(false);
    }
  };

  // Tras el alta: aviso de confirmar el email (mismo criterio de contenedor
  // que el formulario: sin .login al estar dentro de NoEncontrado).
  if (hecho) {
    const aviso = (
      <div className="login-caja" style={{ maxWidth: 440 }}>
        <section className="panel">
          <div className="panel-cab">
            <span>
              <span className="marca-txt" style={{ display: "block" }}>
                TECNICOAPP · SAAS
              </span>
              <span className="marca-sub">Confirmá tu email</span>
            </span>
          </div>
          <div className="panel-cuerpo" style={{ textAlign: "center", padding: "26px 22px" }}>
            <div style={{ color: "var(--acento)", display: "flex", justifyContent: "center" }}>
              <EnvelopeSimple size={44} weight="duotone" />
            </div>
            <h2 style={{ margin: "14px 0 8px", fontSize: 19 }}>Revisá tu casilla</h2>
            <p className="dim" style={{ margin: 0, lineHeight: 1.7 }}>
              Tu negocio se creó pero todavía no está activo. Te enviamos un link de confirmación a{" "}
              <strong>{hecho.email}</strong>: entrá a ese link para activarlo y empezar la prueba gratis de{" "}
              <strong>14 días</strong>. Revisá también la carpeta de spam.
            </p>
            {!hecho.enviado && (
              <p style={{ fontSize: 13, margin: "12px 0 0", lineHeight: 1.6 }}>
                No se pudo enviar el correo automáticamente (falta configurar el envío). Contactá al
                administrador para activar tu negocio.
              </p>
            )}
          </div>
        </section>
      </div>
    );
    return enSubdominio ? aviso : <div className="login">{aviso}</div>;
  }

  // En el subdominio (NoEncontrado) el formulario va dentro de la pantalla ya
  // centrada; en el dominio raíz (#/registro) lleva su propio contenedor .login.
  const formulario = (
    <form className="login-caja" onSubmit={guardar} style={{ maxWidth: 500 }}>
        <section className="panel">
          <div className="panel-cab">
            <span>
              <span className="marca-txt" style={{ display: "block" }}>
                TECNICOAPP · SAAS
              </span>
              <span className="marca-sub">Creá tu negocio · gratis 14 días</span>
            </span>
          </div>
          <div className="panel-cuerpo">
            <p className="dim" style={{ margin: "0 0 12px", fontSize: 13, lineHeight: 1.6 }}>
              Cada negocio tiene su propia base de datos y su URL. Probá todo gratis durante{" "}
              <strong>14 días</strong>; el cobro arranca recién al terminar la prueba.
            </p>
            <label className="campo">
              <span>Nombre del negocio *</span>
              <input value={f.nombre} onChange={set("nombre")} placeholder="Ej: Taller de Ana" autoFocus />
            </label>
            <label className="campo">
              <span>URL única *</span>
              {enSubdominio ? (
                <div
                  className="mono dim"
                  style={{ padding: "9px 10px", background: "var(--fondo-campo)", borderRadius: 8 }}
                >
                  {f.slug}.{dominio}
                </div>
              ) : (
                <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                  <input
                    className="mono"
                    value={f.slug}
                    onChange={set("slug")}
                    placeholder="taller-de-ana"
                    style={{ minWidth: 0, flex: 1 }}
                  />
                  {dominio && (
                    <span className="dim" style={{ whiteSpace: "nowrap" }}>
                      .{dominio}
                    </span>
                  )}
                </div>
              )}
              <span className="ayuda">Minúsculas, números y guiones. Es la dirección que vas a compartir con tus clientes.</span>
            </label>
            <label className="campo">
              <span>Email (para tu comprobante de pago)</span>
              <input type="email" value={f.email} onChange={set("email")} placeholder="dueño@negocio.com" />
            </label>
            <label className="campo">
              <span>Teléfono / WhatsApp (opcional)</span>
              <input inputMode="tel" value={f.telefono} onChange={set("telefono")} placeholder="Ej: 5491155551234" />
            </label>
            <label className="campo">
              <span>Clave *</span>
              <input
                type="password"
                value={f.clave}
                onChange={set("clave")}
                placeholder="Elegí una clave compleja"
                autoComplete="new-password"
              />
              <div style={{ display: "flex", flexWrap: "wrap", gap: "4px 14px", marginTop: 6 }}>
                {reglas.map((r) => (
                  <span
                    key={r.txt}
                    style={{
                      display: "flex",
                      alignItems: "center",
                      gap: 4,
                      fontSize: 12,
                      color: r.ok ? "var(--verde)" : "var(--dim)",
                    }}
                  >
                    {r.ok ? <CheckCircle size={12} weight="bold" /> : <XCircle size={12} />} {r.txt}
                  </span>
                ))}
              </div>
            </label>
            <label className="campo">
              <span>Repetí la clave *</span>
              <input
                type="password"
                value={f.clave2}
                onChange={set("clave2")}
                placeholder="Repetí la clave"
                autoComplete="new-password"
              />
            </label>
            {err && <span style={{ color: "var(--rojo)", fontSize: 13 }}>{err}</span>}
            <button className="btn btn-primario" type="submit" disabled={enviando} style={{ justifyContent: "center", width: "100%" }}>
              <Storefront size={16} /> {enviando ? "Creando…" : "Crear mi negocio gratis"}
            </button>
            {dominio && (
              <p className="dim" style={{ fontSize: 12, margin: "10px 0 0", textAlign: "center" }}>
                ¿Ya tenés cuenta? <a href={`https://${dominio}`}>Ingresá al panel</a>
              </p>
            )}
          </div>
        </section>
      </form>
  );
  if (enSubdominio) return formulario;
  return <div className="login">{formulario}</div>;
}
