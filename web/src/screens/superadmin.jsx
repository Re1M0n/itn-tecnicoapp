import { useEffect, useState } from "react";
import { api, setSesion, setToken, dinero, parseMoney, validarClave } from "../api.js";
import { navegar } from "../router.jsx";
import { Badge, Campo, Cargando, Modal, Pagina, Panel, toast, Toasts, Vacio } from "../components.jsx";
import {
  Storefront,
  Plus,
  Copy,
  Power,
  SignOut,
  Link,
  Key,
  Users,
  Wrench,
  Database,
  Receipt,
  Megaphone,
  EnvelopeSimple,
  WhatsappLogo,
  Warning,
  CreditCard,
  Hourglass,
  Bank,
  ArrowSquareOut,
  DownloadSimple,
  Check,
  ArrowClockwise,
} from "@phosphor-icons/react";

function copiar(texto) {
  navigator.clipboard?.writeText(texto);
  toast("URL copiada.");
}

function tamaño(kb) {
  if (kb == null) return "…";
  return kb >= 1024 ? `${(kb / 1024).toFixed(1).replace(".", ",")} MB` : `${kb} KB`;
}

function contar(n, uno, muchos) {
  if (n == null) return `… ${muchos}`;
  return n === 1 ? `1 ${uno}` : `${n} ${muchos}`;
}

function hace(seg) {
  if (seg == null) return "…";
  const min = Math.floor(seg / 60);
  if (min < 1) return "menos de 1 min";
  if (min < 60) return `${min} min`;
  const h = Math.floor(min / 60);
  if (h < 24) return `${h} h`;
  return `${Math.floor(h / 24)} d`;
}

// Tipos de actividad de la auditoría: etiqueta + color del badge.
const TIPOS_EVENTO = {
  login_ok: { t: "Ingreso", c: "verde" },
  login_fail: { t: "Ingreso fallido", c: "rojo" },
  reset_clave: { t: "Clave reseteada", c: "naranja" },
  anular_pago: { t: "Pago anulado", c: "rojo" },
  respaldo: { t: "Respaldo", c: "cielo" },
  alta_tenant: { t: "Negocio creado", c: "verde" },
  registro: { t: "Registro", c: "verde" },
  registro_verificado: { t: "Email verificado", c: "verde" },
  pago: { t: "Pago", c: "verde" },
  trial: { t: "Trial", c: "cielo" },
  trial_fin: { t: "Fin de prueba", c: "ambar" },
  suspension: { t: "Suspensión", c: "rojo" },
  suspension_reenvio: { t: "Reenvío de suspensión", c: "ambar" },
  link_pago: { t: "Link de pago", c: "cielo" },
  pagos_config: { t: "Cobranza", c: "gris" },
};

function Metricas({ e }) {
  const item = (Icono, txt) => (
    <span style={{ display: "flex", alignItems: "center", gap: 5 }}>
      <Icono size={12} weight="bold" style={{ color: "var(--acento)" }} />
      <span>{txt}</span>
    </span>
  );
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: 12 }}>
      {item(Users, contar(e?.clientes, "cliente", "clientes"))}
      {item(Wrench, contar(e?.ordenes, "orden", "órdenes"))}
      {item(Receipt, contar(e?.presupuestos, "presupuesto", "presupuestos"))}
      {item(Database, tamaño(e?.kb))}
    </div>
  );
}

export function SuperadminPanel() {
  const [estado, setEstado] = useState(null); // null = chequeando sesión
  const [dominio, setDominio] = useState("");
  const [u, setU] = useState("");
  const [c, setC] = useState("");
  const [err, setErr] = useState("");
  const [tenants, setTenants] = useState(null);
  const [modalNuevo, setModalNuevo] = useState(false);
  const [claveDe, setClaveDe] = useState(null);
  const [precioDe, setPrecioDe] = useState(null);
  const [pagoDe, setPagoDe] = useState(null);
  const [pagosDe, setPagosDe] = useState(null);
  const [recordatorioDe, setRecordatorioDe] = useState(null);
  const [recordatoriosDe, setRecordatoriosDe] = useState(null);
  const [sesiones, setSesiones] = useState(null);
  const [cerrando, setCerrando] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const [eventos, setEventos] = useState(null);
  const [fallidos, setFallidos] = useState([]);
  const [seguridad, setSeguridad] = useState(null);
  const [pagosCfg, setPagosCfg] = useState(null);
  const [cfgAbierto, setCfgAbierto] = useState(false);
  const [trialDe, setTrialDe] = useState(null);
  const [cobrarDe, setCobrarDe] = useState(null);

  const cargarSesiones = () => {
    api
      .superadminSesiones()
      .then((r) => setSesiones(r))
      .catch(() => setSesiones({ total: 0, negocios: [], panel: 0 })); // si falla, degrade a estado vacío
  };

  const cargarEventos = () => {
    api
      .superadminEventos(50)
      .then((r) => {
        setEventos(r.eventos || []);
        setFallidos(r.fallidos_por_ip || []);
      })
      .catch(() => {
        setEventos([]);
        setFallidos([]);
      }); // si falla, degrade a estado vacío
  };

  const cargarSeguridad = () => {
    api
      .superadminSeguridad()
      .then((r) => setSeguridad(r))
      .catch(() => setSeguridad(null)); // si falla, el panel muestra el aviso de revisar
  };

  const cargarPagosConfig = () => {
    api
      .superadminPagosConfig()
      .then((r) => setPagosCfg(r))
      .catch(() => setPagosCfg({ mercadopago: { configurado: false }, transferencia: {} })); // degrada a vacío
  };

  const cerrarTodas = async () => {
    if (!confirm("¿Cerrar todas las sesiones de los negocios?\n\nLos equipos tendrán que volver a entrar.")) return;
    setCerrando(true);
    try {
      const r = await api.superadminCerrarSesiones({ todo: true });
      toast(r.cerradas > 0 ? `${r.cerradas} sesión${r.cerradas === 1 ? "" : "es"} cerrada${r.cerradas === 1 ? "" : "s"}.` : "No había sesiones para cerrar.");
      cargarSesiones();
    } catch (e) {
      toast(e.message, "error");
    } finally {
      setCerrando(false);
    }
  };

  const cerrarDe = async (g) => {
    if (!confirm(`¿Cerrar las ${g.n} sesión${g.n === 1 ? "" : "es"} de ${g.nombre}?\n\nEl negocio tendrá que volver a entrar.`)) return;
    setCerrando(true);
    try {
      const r = await api.superadminCerrarSesiones({ slug: g.slug });
      toast(
        r.cerradas > 0
          ? `${r.cerradas} sesión${r.cerradas === 1 ? "" : "es"} cerrada${r.cerradas === 1 ? "" : "s"} de ${g.nombre}.`
          : `No había sesiones abiertas de ${g.nombre}.`
      );
      cargarSesiones();
    } catch (e) {
      toast(e.message, "error");
    } finally {
      setCerrando(false);
    }
  };

  const cargar = () => {
    setTenants(null);
    api
      .superadminTenants()
      .then((r) => {
        // Morosos al tope del listado; el resto conserva el orden de creación.
        const lista = [...(r.tenants || [])].sort((a, b) => (b.moroso ? 1 : 0) - (a.moroso ? 1 : 0));
        setTenants(lista);
        setDominio(r.dominio || dominio);
      })
      .catch((e) => {
        toast(e.message, "error");
        // Sesión expirada o inválida: volver al login en vez de quedarse
        // mostrando el spinner de carga para siempre.
        setEstado("login");
      });
    cargarSesiones();
    cargarEventos();
    cargarSeguridad();
    cargarPagosConfig();
  };

  useEffect(() => {
    api
      .superadminAuth()
      .then((r) => {
        setDominio(r.dominio || "");
        if (r.autenticado) {
          setEstado("dentro");
          cargar();
        } else {
          setEstado("login");
        }
      })
      .catch(() => setEstado("login"));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const entrar = async (e) => {
    e.preventDefault();
    if (!u.trim() || !c) return setErr("Ingresá usuario y clave.");
    setEnviando(true);
    setErr("");
    try {
      const r = await api.superadminLogin(u.trim(), c);
      setSesion(r.sesion);
      setEstado("dentro");
      cargar();
    } catch (ex) {
      setErr(ex.message);
    } finally {
      setEnviando(false);
    }
  };

  const salir = async () => {
    try {
      await api.superadminLogout();
    } catch {
      /* sin sesión */
    }
    setSesion("");
    setToken("");
    setEstado("login");
  };

  const verificarTenant = async (t) => {
    try {
      await api.superadminVerificarTenant(t.id);
      toast(`Email de ${t.nombre} confirmado — arrancó la prueba de 14 días.`);
      cargar();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const reenviarVerif = async (t) => {
    try {
      const r = await api.reenviarVerificacion({ slug: t.slug });
      if (r.enviado) toast(`Link reenviado a ${t.email || t.slug}.`);
      else toast("No se pudo enviar el correo (SMTP no configurado).", "error");
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const reenviarSusp = async (t) => {
    try {
      const r = await api.superadminReenviarSuspension(t.id);
      toast(`Link de pago enviado a ${r.email}.`);
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const toggleActivo = async (t) => {
    try {
      const r = await api.superadminEditarTenant(t.id, { activo: !t.activo });
      toast(r.tenant.activo ? `${t.nombre} activado.` : `${t.nombre} desactivado.`);
      setTenants((v) => v.map((x) => (x.id === t.id ? { ...x, activo: r.tenant.activo } : x)));
    } catch (e) {
      toast(e.message, "error");
    }
  };

  const creado = async (f) => {
    try {
      const r = await api.superadminCrearTenant(f);
      toast(`Negocio creado: ${r.url}`);
      setModalNuevo(false);
      cargar();
    } catch (e) {
      toast(e.message, "error");
      throw e;
    }
  };

  if (estado === null) return <Cargando texto="Cargando panel…" />;

  if (estado === "login") {
    return (
      <div className="login">
        <form className="login-caja" onSubmit={entrar}>
          <section className="panel">
            <div className="panel-cab">
              <span>
                <span className="marca-txt" style={{ display: "block" }}>
                  TECNICOAPP · SAAS
                </span>
                <span className="marca-sub">Panel del superadmin</span>
              </span>
            </div>
            <div className="panel-cuerpo">
              <p className="dim" style={{ margin: 0, fontSize: 13 }}>
                {dominio ? `Administrá los negocios de ${dominio}.` : "Administrá los negocios del SaaS."}
              </p>
              <label className="campo">
                <span>Usuario</span>
                <input autoFocus value={u} onChange={(e) => setU(e.target.value)} placeholder="superadmin" autoComplete="username" />
              </label>
              <label className="campo">
                <span>Clave</span>
                <input type="password" value={c} onChange={(e) => setC(e.target.value)} placeholder="••••••" autoComplete="current-password" />
              </label>
              {err && <span style={{ color: "var(--rojo)", fontSize: 13 }}>{err}</span>}
              <button className="btn btn-primario" type="submit" disabled={enviando} style={{ justifyContent: "center" }}>
                <Storefront size={16} /> {enviando ? "Entrando…" : "Entrar"}
              </button>
              <button
                className="btn btn-enlace"
                type="button"
                onClick={() => navegar("/registro")}
                style={{ justifyContent: "center" }}
              >
                <Storefront size={15} /> ¿Querés tu propio negocio? Creá tu cuenta gratis · 14 días de prueba
              </button>
            </div>
          </section>
        </form>
      </div>
    );
  }

  const activos = (tenants || []).filter((t) => t.activo).length;
  const morosos = (tenants || []).filter((t) => t.moroso).length;
  const porCobrar = (tenants || []).reduce((s, t) => s + (t.deuda || 0), 0);
  // Cobranza configurada = token de MercadoPago, o algún dato de transferencia.
  // Hasta que no lo esté, no se pueden crear negocios (primer arranque).
  const cobranzaOk = !!(
    pagosCfg &&
    (pagosCfg.mercadopago?.configurado ||
      (pagosCfg.transferencia && Object.values(pagosCfg.transferencia).some((v) => v)))
  );
  const abrirNuevo = () => {
    if (!cobranzaOk) {
      toast("Configurá la cobranza primero (MercadoPago o transferencia).", "error");
      setCfgAbierto(true);
      return;
    }
    setModalNuevo(true);
  };

  return (
    <>
      <Pagina
        etiqueta="SaaS"
        titulo="Superadmin · Negocios"
        sub={`${tenants ? tenants.length : "…"} negocios · ${activos} activos · ${tenants ? `${morosos} moroso${morosos === 1 ? "" : "s"}` : "…"} · ${tenants ? dinero(porCobrar) : "…"} por cobrar · dominio ${dominio || ""}`}
        acciones={
          <>
            <button
              className={cobranzaOk ? "btn" : "btn btn-primario"}
              onClick={() => setCfgAbierto(true)}
              title="Configurá cómo cobrás: MercadoPago o transferencia bancaria"
            >
              <Bank size={15} /> Cobranza
            </button>
            <button
              className={cobranzaOk ? "btn btn-primario" : "btn"}
              onClick={abrirNuevo}
              title={cobranzaOk ? undefined : "Primero configurá la cobranza"}
            >
              <Plus size={16} weight="bold" /> Nuevo negocio
            </button>
            <button className="btn" onClick={salir} title="Salir del panel">
              <SignOut size={16} /> Salir
            </button>
          </>
        }
      />

      {pagosCfg &&
        !pagosCfg.mercadopago?.configurado &&
        !(pagosCfg.transferencia && Object.values(pagosCfg.transferencia).some((v) => v)) && (
          <section
            className="panel"
            style={{
              padding: "12px 16px",
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              gap: 10,
              border: "1px solid var(--ambar-borde)",
              background: "var(--ambar-fondo)",
            }}
          >
            <span style={{ fontSize: 13.5 }}>
              <strong>Primer paso:</strong> configurá cómo cobrás las mensualidades — MercadoPago (link de pago con
              registro automático) o transferencia bancaria (los datos para compartir). No podés crear negocios
              hasta configurarla.
            </span>
            <button className="btn btn-primario btn-mini" onClick={() => setCfgAbierto(true)}>
              <Bank size={13} /> Configurar cobranza
            </button>
          </section>
        )}

      {!tenants && <Cargando texto="Cargando negocios…" />}
      {tenants && tenants.length === 0 && (
        <Vacio
          icono={<Storefront size={30} />}
          titulo="Todavía no hay negocios"
          detalle="Creá el primero: cada negocio recibe su propia URL y su base de datos separada."
          accion={
            <button className={cobranzaOk ? "btn btn-primario" : "btn"} onClick={abrirNuevo}>
              <Plus size={16} /> Nuevo negocio
            </button>
          }
        />
      )}

      {tenants && tenants.length > 0 && (
        <section className="panel">
          <div className="tabla-envoltura">
            <table className="tabla">
              <thead>
                <tr>
                  <th>Negocio</th>
                  <th>URL</th>
                  <th>Email</th>
                  <th>Métricas</th>
                  <th>Cuenta</th>
                  <th>Estado</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {tenants.map((t) => (
                  <tr key={t.id} style={t.moroso ? { background: "var(--rojo-fondo)" } : undefined}>
                    <td style={t.moroso ? { borderLeft: "3px solid var(--rojo)" } : undefined}>
                      <strong>{t.nombre}</strong>
                      {t.moroso && (
                        <span
                          title={`Debe ${dinero(t.deuda)} · ${String(t.meses_deuda).replace(".", ",").replace(/,0$/, "")} meses`}
                          style={{ marginLeft: 6 }}
                        >
                          <Badge texto="MOROSO" clase="rojo" />
                        </span>
                      )}
                      <span className="dim mono" style={{ marginLeft: 6, fontSize: 11 }}>{t.id}</span>
                    </td>
                    <td>
                      <span className="mono" style={{ fontSize: 12.5 }}>
                        {t.slug}.{dominio}
                      </span>{" "}
                      <button className="btn btn-enlace" onClick={() => copiar(`${t.slug}.${dominio}`)} title="Copiar URL">
                        <Copy size={13} />
                      </button>
                    </td>
                    <td className="dim">{t.email || "—"}</td>
                    <td>
                      <Metricas e={t.estadisticas} />
                    </td>
                    <td>
                      <div style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: 12 }}>
                        {t.verif_pendiente ? (
                          <>
                            <span style={{ color: "var(--rojo)", fontWeight: 700 }}>
                              ⚠ Pendiente de verificar el email
                            </span>
                            <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                              <button
                                className="btn btn-mini"
                                onClick={() => verificarTenant(t)}
                                title="Confirmar el email a mano (si el correo no llegó)"
                              >
                                <Check size={13} weight="bold" /> Verificar
                              </button>
                              <button
                                className="btn btn-mini"
                                onClick={() => reenviarVerif(t)}
                                title="Reenviar el link de confirmación al email del dueño"
                              >
                                <ArrowClockwise size={13} /> Reenviar email
                              </button>
                            </div>
                          </>
                        ) : (
                          <>
                            <button
                              className="btn btn-enlace"
                              onClick={() => setPrecioDe(t)}
                              title="Editar la cuenta: mensualidad, desde cuándo se cobra y teléfono/email del dueño"
                              style={{ justifyContent: "flex-start", padding: 0 }}
                            >
                          Mensual: <strong style={{ marginLeft: 4 }}>{dinero(t.precio || 0)}</strong>
                        </button>
                        <span
                          style={{
                            color: t.suspendido || t.deuda > 0 ? "var(--rojo)" : "var(--verde)",
                            fontWeight: t.suspendido || t.deuda > 0 || t.en_trial ? 600 : 500,
                          }}
                        >
                          {t.en_trial
                            ? `Trial hasta ${t.trial_hasta} · quedan ${t.trial_dias_restantes} d`
                            : t.suspendido
                              ? `Prueba terminada · Debe ${dinero(t.deuda)}` +
                                (t.moroso ? ` · ${String(t.meses_deuda).replace(".", ",").replace(/,0$/, "")} meses` : "")
                              : t.deuda > 0
                                ? `Debe ${dinero(t.deuda)}` +
                                  (t.moroso ? ` · ${String(t.meses_deuda).replace(".", ",").replace(/,0$/, "")} meses` : "")
                                : "Al día"}
                        </span>
                        <span className="dim">
                          {t.pagos_n > 0 ? (
                            <button
                              className="btn btn-enlace"
                              onClick={() => setPagosDe(t)}
                              title="Ver el detalle de cada cobro"
                              style={{ justifyContent: "flex-start", padding: 0 }}
                            >
                              {`${t.pagos_n} pago${t.pagos_n === 1 ? "" : "s"} · ${dinero(t.pagos_total)}`}
                              {t.ultimo_pago ? ` · últ. ${String(t.ultimo_pago).slice(0, 10)}` : ""}
                            </button>
                          ) : (
                            "Sin pagos"
                          )}
                          {t.recordatorios_n > 0 ? (
                            <button
                              className="btn btn-enlace"
                              onClick={() => setRecordatoriosDe(t)}
                              title="Ver el detalle de cada aviso"
                              style={{ justifyContent: "flex-start", padding: 0, marginLeft: 4 }}
                            >
                              {` · ${t.recordatorios_n} recordatorio${t.recordatorios_n === 1 ? "" : "s"}`}
                              {t.ultimo_recordatorio ? ` (${String(t.ultimo_recordatorio).slice(0, 10)})` : ""}
                            </button>
                          ) : (
                            ""
                          )}
                        </span>
                        <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                          <button
                            className="btn btn-mini"
                            onClick={() => setCobrarDe(t)}
                            title="Cobrar por MercadoPago (link de pago) o transferencia bancaria"
                          >
                            <CreditCard size={13} weight="bold" /> Cobrar
                          </button>
                          <button className="btn btn-mini" onClick={() => setPagoDe(t)} title="Registrar un pago recibido">
                            <Plus size={13} weight="bold" /> Pago
                          </button>
                          <button
                            className="btn btn-mini"
                            onClick={() => setRecordatorioDe(t)}
                            title="Enviar recordatorio de deuda por WhatsApp o email"
                          >
                            <Megaphone size={13} weight="bold" /> Recordatorio
                          </button>
                          <button
                            className="btn btn-mini"
                            onClick={() => setTrialDe(t)}
                            title="Activar el período de prueba de 14 días"
                          >
                            <Hourglass size={13} weight="bold" /> Trial
                          </button>
                        </div>
                          </>
                        )}
                      </div>
                    </td>
                    <td>
                      {t.suspendido ? (
                        <>
                          <Badge texto="Prueba terminada" />{" "}
                          <button
                            className="btn btn-mini"
                            onClick={() => reenviarSusp(t)}
                            title="Enviar por email el link de pago para reactivar la suscripción"
                          >
                            <EnvelopeSimple size={13} /> Reenviar email
                          </button>
                        </>
                      ) : t.activo ? (
                        <Badge texto="Activo" clase="verde" />
                      ) : (
                        <Badge texto="Desactivado" />
                      )}
                    </td>
                    <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                      <button
                        className="btn btn-mini"
                        onClick={() => setClaveDe(t)}
                        title="Resetear la clave del admin (la recupera el negocio)"
                      >
                        <Key size={14} /> Clave
                      </button>{" "}
                      <button
                        className={`btn btn-mini${t.activo ? " btn-peligro" : ""}`}
                        onClick={() => toggleActivo(t)}
                        title={t.activo ? "Desactivar (el negocio no podrá entrar)" : "Reactivar"}
                      >
                        <Power size={14} /> {t.activo ? "Desactivar" : "Activar"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <Panel titulo="Sesiones activas" cuerpo={false}>
        <div style={{ padding: "12px 16px 16px" }}>
          {sesiones == null ? (
            <Cargando texto="Leyendo sesiones…" />
          ) : (
            <>
              <div
                style={{
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "space-between",
                  gap: 8,
                  marginBottom: 10,
                }}
              >
                <span style={{ fontSize: 13 }}>
                  <strong>{sesiones.total}</strong> sesión{sesiones.total === 1 ? "" : "es"} de negocios
                  {sesiones.panel > 0 ? ` · ${sesiones.panel} del panel` : ""}
                </span>
                <button
                  className="btn btn-mini btn-peligro"
                  onClick={cerrarTodas}
                  disabled={cerrando || sesiones.total === 0}
                  title="Cerrar todas las sesiones de los negocios (los equipos tendrán que volver a entrar)"
                >
                  <Power size={13} /> Cerrar todas
                </button>
              </div>
              {sesiones.negocios.length === 0 ? (
                <div className="dim" style={{ fontSize: 13 }}>
                  No hay sesiones abiertas de negocios.
                </div>
              ) : (
                <div style={{ display: "flex", flexDirection: "column" }}>
                  {sesiones.negocios.map((g, i) => (
                    <div
                      key={g.slug}
                      style={{
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "space-between",
                        gap: 8,
                        padding: "8px 0",
                        borderTop: i > 0 ? "1px solid var(--borde)" : undefined,
                        fontSize: 13,
                      }}
                    >
                      <span>
                        <strong>{g.nombre}</strong>{" "}
                        <span className="dim mono" style={{ fontSize: 11 }}>
                          {g.slug}
                        </span>
                      </span>
                      <span style={{ display: "flex", alignItems: "center", gap: 10 }}>
                        <span className="dim">
                          {g.n === 1 ? "1 sesión" : `${g.n} sesiones`} · la más vieja hace {hace(g.mas_vieja)}
                        </span>
                        <button
                          className="btn btn-enlace"
                          onClick={() => cerrarDe(g)}
                          disabled={cerrando}
                          title={`Cerrar las sesiones de ${g.nombre}`}
                          style={{ color: "var(--rojo)" }}
                        >
                          Cerrar
                        </button>
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </>
          )}
        </div>
      </Panel>

      <Panel titulo="Seguridad" cuerpo={false}>
        <div style={{ padding: "12px 16px 16px" }}>
          {seguridad == null ? (
            <div className="dim" style={{ fontSize: 13 }}>
              No se pudo revisar la seguridad. Tocá Actualizar para reintentar.
            </div>
          ) : (
            <>
              <div
                style={{
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "space-between",
                  gap: 8,
                  marginBottom: 8,
                }}
              >
                <Badge
                  texto={
                    seguridad.general.color === "verde"
                      ? "En orden"
                      : seguridad.general.color === "ambar"
                        ? "Con avisos"
                        : "Atención"
                  }
                  clase={seguridad.general.color}
                />
                <span className="dim" style={{ fontSize: 13 }}>
                  {seguridad.general.verdes} de {seguridad.general.total} verificaciones en verde
                </span>
                <button className="btn btn-mini" onClick={cargarSeguridad} title="Volver a revisar la seguridad">
                  Actualizar
                </button>
              </div>
              <div style={{ display: "flex", flexDirection: "column" }}>
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: 10,
                    padding: "7px 0",
                    borderTop: "1px solid var(--borde)",
                    fontSize: 13,
                  }}
                >
                  <Badge texto={seguridad.superadmin.color === "verde" ? "OK" : "Riesgo"} clase={seguridad.superadmin.color} />
                  <span>
                    <strong>Clave del superadmin: </strong>
                    <span className="dim">{seguridad.superadmin.detalle}</span>
                  </span>
                </div>
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: 10,
                    padding: "7px 0",
                    borderTop: "1px solid var(--borde)",
                    fontSize: 13,
                  }}
                >
                  <Badge texto={seguridad.https.color === "verde" ? "OK" : "Aviso"} clase={seguridad.https.color} />
                  <span>
                    <strong>HTTPS: </strong>
                    <span className="dim">{seguridad.https.detalle}</span>
                  </span>
                </div>
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: 10,
                    padding: "7px 0",
                    borderTop: "1px solid var(--borde)",
                    fontSize: 13,
                  }}
                >
                  <Badge
                    texto={seguridad.mercadopago.color === "verde" ? "OK" : "Riesgo"}
                    clase={seguridad.mercadopago.color}
                  />
                  <span>
                    <strong>MercadoPago: </strong>
                    <span className="dim">{seguridad.mercadopago.detalle}</span>
                  </span>
                </div>
              </div>
              <div className="dim" style={{ fontSize: 12.5, margin: "10px 0 4px" }}>
                Por negocio
              </div>
              <div style={{ display: "flex", flexDirection: "column" }}>
                {seguridad.tenants.map((t, i) => (
                  <div
                    key={t.id}
                    style={{
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "space-between",
                      gap: 8,
                      padding: "7px 0",
                      borderTop: i > 0 ? "1px solid var(--borde)" : undefined,
                      fontSize: 13,
                    }}
                  >
                    <span>
                      <strong>{t.nombre}</strong>{" "}
                      <span className="dim mono" style={{ fontSize: 11 }}>
                        {t.slug}
                      </span>
                    </span>
                    <span style={{ display: "flex", alignItems: "center", gap: 6, flexWrap: "wrap", justifyContent: "flex-end" }}>
                      {t.clave_defecto ? (
                        <Badge texto="Clave por defecto" clase="rojo" />
                      ) : t.clave_debil ? (
                        <Badge texto={t.clave_debil === "rojo" ? "Clave trivial" : "Clave débil"} clase={t.clave_debil} />
                      ) : (
                        <Badge texto="Clave OK" clase="verde" />
                      )}
                      {t.respaldo_dias == null ? (
                        <Badge texto="Sin respaldos" clase="rojo" />
                      ) : (
                        <Badge
                          texto={
                            t.respaldo_dias === 0
                              ? "Respaldo hoy"
                              : t.respaldo_dias === 1
                                ? "Respaldo ayer"
                                : `Respaldo hace ${t.respaldo_dias} d`
                          }
                          clase={t.respaldo_color}
                        />
                      )}
                    </span>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      </Panel>

      <Panel titulo="Auditoría" cuerpo={false}>
        <div style={{ padding: "12px 16px 16px" }}>
          {eventos == null ? (
            <Cargando texto="Leyendo actividades…" />
          ) : eventos.length === 0 ? (
            <div className="dim" style={{ fontSize: 13 }}>
              Todavía no hay actividades registradas.
            </div>
          ) : (
            <>
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8, marginBottom: 4 }}>
                <span className="dim" style={{ fontSize: 13 }}>
                  Últimas {eventos.length} actividades (ingresos, pagos, anulaciones, resets de clave y respaldos).
                </span>
                <button
                  className="btn btn-mini"
                  onClick={cargarEventos}
                  title="Volver a leer las últimas actividades"
                >
                  Actualizar
                </button>
              </div>
              {fallidos.length > 0 && (
                <div
                  style={{
                    marginTop: 6,
                    marginBottom: 6,
                    padding: "8px 10px",
                    borderRadius: 8,
                    background: "var(--rojo-fondo)",
                    border: "1px solid var(--rojo-borde)",
                    fontSize: 12.5,
                  }}
                >
                  <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 2 }}>
                    <Warning size={13} weight="bold" style={{ color: "var(--rojo)" }} />
                    <strong style={{ fontSize: 12.5 }}>Intentos fallidos por IP</strong>
                  </div>
                  {fallidos.map((f) => (
                    <div
                      key={f.ip}
                      style={{ display: "flex", alignItems: "center", gap: 8, padding: "3px 0", fontSize: 12.5 }}
                    >
                      <Badge
                        texto={`${f.n} ${f.n === 1 ? "intento" : "intentos"}`}
                        clase={f.n >= 3 ? "rojo" : f.n === 2 ? "ambar" : "gris"}
                      />
                      <span className="mono" style={{ fontSize: 12 }}>
                        {f.ip}
                      </span>
                      {f.tenants.length > 0 && (
                        <span className="dim" style={{ fontSize: 12 }}>
                          · {f.tenants.join(", ")}
                        </span>
                      )}
                      {f.ultimo && (
                        <span className="dim" style={{ fontSize: 11, marginLeft: "auto", whiteSpace: "nowrap" }}>
                          último {String(f.ultimo).slice(0, 16)}
                        </span>
                      )}
                    </div>
                  ))}
                </div>
              )}
              <div style={{ display: "flex", flexDirection: "column" }}>
                {eventos.map((e, i) => {
                  const info = TIPOS_EVENTO[e.tipo] || { t: e.tipo, c: "gris" };
                  const nIp = e.tipo === "login_fail" ? (fallidos.find((f) => f.ip === e.ip)?.n || 0) : 0;
                  return (
                    <div
                      key={e.id}
                      style={{
                        display: "flex",
                        alignItems: "center",
                        gap: 10,
                        padding: e.repetido ? "7px 10px" : "7px 0",
                        borderTop: i > 0 ? "1px solid var(--borde)" : undefined,
                        borderLeft: e.repetido ? "3px solid var(--rojo)" : undefined,
                        background: e.repetido ? "var(--rojo-fondo)" : undefined,
                        fontSize: 13,
                      }}
                    >
                      <Badge texto={info.t} clase={info.c} />
                      <span style={{ flex: 1, minWidth: 0 }}>
                        {e.tenant ? <strong>{e.tenant}</strong> : null}{" "}
                        <span className="dim">{e.detalle}</span>
                      </span>
                      {e.ip ? (
                        <span className="dim mono" style={{ fontSize: 11 }}>
                          {e.ip}
                          {nIp >= 2 && (
                            <span style={{ color: "var(--rojo)", fontWeight: 700, marginLeft: 4 }}>×{nIp}</span>
                          )}
                        </span>
                      ) : null}
                      <span className="dim" style={{ fontSize: 11, whiteSpace: "nowrap" }}>
                        {String(e.fecha).slice(0, 16)}
                      </span>
                    </div>
                  );
                })}
              </div>
            </>
          )}
        </div>
      </Panel>

      <Panel titulo="Cómo funciona" cuerpo={false}>
        <div style={{ padding: "12px 16px 16px", fontSize: 13.5, lineHeight: 1.8 }}>
          <div>
            <Link size={14} style={{ verticalAlign: -2, marginRight: 6 }} />
            Cada negocio entra por su URL propia: <span className="mono">https://{"<slug>"}.{dominio}</span> con usuario{" "}
            <span className="mono">admin</span> y la clave que definís al crearlo (puede cambiarla desde el panel Datos de su app).
          </div>
          <div style={{ marginTop: 6 }}>
            Cada negocio tiene su <strong>base de datos SQLite separada</strong> — sus clientes, órdenes, precios y
            configuración no se mezclan con los de los demás. Lo que ves acá son solo los <strong>totales</strong> de
            cada uno; su información interna es privada.
          </div>
          <div style={{ marginTop: 6 }}>
            <strong>Cuenta:</strong> la mensualidad acumula por mes calendario desde «Cobra desde» (el alta por
            defecto). La deuda es <span className="mono">meses × mensualidad − pagos registrados</span> — registrá
            cada cobro con el botón <strong>Pago</strong> para mantenerla al día.
          </div>
          <div style={{ marginTop: 6 }}>
            <Megaphone size={14} style={{ verticalAlign: -2, marginRight: 6 }} />
            <strong>Recordatorio:</strong> si un negocio se atrasa, el botón Recordatorio te arma el aviso con la deuda y
            los meses — por WhatsApp (con el teléfono del dueño) o por email (SMTP propio si lo configuraste, o tu correo).
          </div>
        </div>
      </Panel>

      {modalNuevo && <NuevoTenant dominio={dominio} onGuardar={creado} onCerrar={() => setModalNuevo(false)} />}
      {claveDe && <ModalClave tenant={claveDe} onCerrar={() => setClaveDe(null)} />}
      {precioDe && <ModalPrecio tenant={precioDe} onGuardar={cargar} onCerrar={() => setPrecioDe(null)} />}
      {pagoDe && <ModalPago tenant={pagoDe} onGuardar={cargar} onCerrar={() => setPagoDe(null)} />}
      {pagosDe && <ModalPagos tenant={pagosDe} onGuardar={cargar} onCerrar={() => setPagosDe(null)} />}
      {recordatorioDe && <ModalRecordatorio tenant={recordatorioDe} onGuardar={cargar} onCerrar={() => setRecordatorioDe(null)} />}
      {recordatoriosDe && <ModalRecordatorios tenant={recordatoriosDe} onCerrar={() => setRecordatoriosDe(null)} />}
      {cfgAbierto && <ModalPagosConfig cfg={pagosCfg} onGuardar={cargarPagosConfig} onCerrar={() => setCfgAbierto(false)} />}
      {trialDe && <ModalTrial tenant={trialDe} onGuardar={cargar} onCerrar={() => setTrialDe(null)} />}
      {cobrarDe && <ModalCobrar tenant={cobrarDe} pagosCfg={pagosCfg} onGuardar={cargar} onCerrar={() => setCobrarDe(null)} />}
      {/* El panel no pasa por el layout de App (que monta <Toasts/>): sin esto,
          los toast() del panel (crear negocio, verificar, reenviar, cobros…)
          se perdían sin mostrar nada. */}
      <Toasts />
    </>
  );
}

function ModalPrecio({ tenant, onGuardar, onCerrar }) {
  const [f, setF] = useState({
    precio: tenant.precio ? String(tenant.precio).replace(".", ",") : "",
    desde: tenant.desde || "",
    telefono: tenant.telefono || "",
  });
  const [enviando, setEnviando] = useState(false);

  const guardar = async () => {
    const precio = parseMoney(f.precio);
    setEnviando(true);
    try {
      await api.superadminEditarTenant(tenant.id, {
        precio,
        desde: f.desde || undefined,
        telefono: f.telefono.trim(),
      });
      toast("Cuenta actualizada.");
      onGuardar();
      onCerrar();
    } catch (e) {
      toast(e.message, "error");
      setEnviando(false);
    }
  };

  return (
    <Modal titulo={`Cuenta — ${tenant.nombre}`} onCerrar={onCerrar} ancho="420px">
      <div className="rejilla">
        <Campo etiqueta="Mensualidad ($)" completo>
          <input
            inputMode="decimal"
            value={f.precio}
            onChange={(e) => setF({ ...f, precio: e.target.value })}
            placeholder="Ej: 15000"
            autoFocus
          />
          <span className="ayuda">Lo que el negocio paga por mes. Podés escribirlo con punto o coma decimal.</span>
        </Campo>
        <Campo etiqueta="Cobra desde" completo>
          <input type="date" value={f.desde} onChange={(e) => setF({ ...f, desde: e.target.value })} />
          <span className="ayuda">La mensualidad acumula por mes calendario desde esta fecha (por defecto el alta).</span>
        </Campo>
        <Campo etiqueta="Teléfono del dueño (WhatsApp)" completo>
          <input
            inputMode="tel"
            value={f.telefono}
            onChange={(e) => setF({ ...f, telefono: e.target.value })}
            placeholder="Ej: 5491155551234 (con código de país)"
          />
          <span className="ayuda">Se usa para los recordatorios de deuda por WhatsApp.</span>
        </Campo>
      </div>
      <div className="modal-pie">
        <button className="btn" onClick={onCerrar}>
          Cancelar
        </button>
        <button className="btn btn-primario" onClick={guardar} disabled={enviando}>
          {enviando ? "Guardando…" : "Guardar"}
        </button>
      </div>
    </Modal>
  );
}

function ModalPagosConfig({ cfg, onGuardar, onCerrar }) {
  const [f, setF] = useState({
    mp_token: "",
    banco: cfg?.transferencia?.banco || "",
    cbu: cfg?.transferencia?.cbu || "",
    alias: cfg?.transferencia?.alias || "",
    titular: cfg?.transferencia?.titular || "",
  });
  const [enviando, setEnviando] = useState(false);
  const mpOk = cfg?.mercadopago?.configurado;

  const guardar = async () => {
    if (!f.mp_token && !f.banco && !f.cbu && !f.alias && !f.titular)
      return toast("Poné al menos un token de MercadoPago o los datos de la transferencia.", "error");
    setEnviando(true);
    try {
      await api.superadminGuardarPagosConfig({
        tipo: f.mp_token ? "mercadopago" : "transferencia",
        mp_token: f.mp_token.trim(),
        banco: f.banco.trim(),
        cbu: f.cbu.trim(),
        alias: f.alias.trim(),
        titular: f.titular.trim(),
      });
      toast("Configuración de cobros guardada.");
      onGuardar();
      onCerrar();
    } catch (e) {
      toast(e.message, "error");
    } finally {
      setEnviando(false);
    }
  };

  return (
    <Modal titulo="Cobranza — cómo cobrás las mensualidades" onCerrar={onCerrar} ancho="520px">
      <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
        <Campo etiqueta="MercadoPago — Access Token (opcional)" completo>
          <input
            type="password"
            value={f.mp_token}
            onChange={(e) => setF({ ...f, mp_token: e.target.value })}
            placeholder={
              mpOk
                ? `Configurado (termina en ${cfg.mercadopago.token_ultimos}) — escribí uno nuevo solo si lo cambiás`
                : "APP_USR-… (token de acceso)"
            }
            autoComplete="off"
          />
        </Campo>
        <div className="dim" style={{ fontSize: 12.5, lineHeight: 1.5 }}>
          Con el token configurado, el botón <strong>Cobrar</strong> de cada negocio genera un link de pago por su
          deuda; al pagarse, el cobro se registra solo y el negocio se reactiva automáticamente (MercadoPago avisa al
          servidor). El token nunca se muestra.
        </div>
        {cfg?.notificacion_url ? (
          <div className="dim" style={{ fontSize: 12.5, lineHeight: 1.5 }}>
            <strong>URL del webhook</strong> — pegá esta dirección en el panel de MercadoPago
            (Productos &gt; Webhooks) para recibir los avisos de pago:
            <div style={{ display: "flex", gap: 6, marginTop: 4 }}>
              <code
                style={{ flex: 1, fontSize: 11.5, wordBreak: "break-all", padding: "3px 6px", background: "var(--fondo2, #0d1117)", borderRadius: 6 }}
              >
                {cfg.notificacion_url}
              </code>
              <button className="btn btn-mini" onClick={() => copiar(cfg.notificacion_url)} title="Copiar URL">
                <Copy size={13} /> Copiar
              </button>
            </div>
          </div>
        ) : null}
        <div className="dim" style={{ fontSize: 12.5 }}>
          …o por transferencia bancaria (compartís estos datos y registrás el pago cuando llega):
        </div>
        <Campo etiqueta="Banco" completo>
          <input value={f.banco} onChange={(e) => setF({ ...f, banco: e.target.value })} placeholder="Ej: Banco Provincia" />
        </Campo>
        <Campo etiqueta="CBU" completo>
          <input value={f.cbu} onChange={(e) => setF({ ...f, cbu: e.target.value })} placeholder="00000000000000000000" />
        </Campo>
        <Campo etiqueta="Alias" completo>
          <input value={f.alias} onChange={(e) => setF({ ...f, alias: e.target.value })} placeholder="Ej: taller.mensual" />
        </Campo>
        <Campo etiqueta="Titular" completo>
          <input value={f.titular} onChange={(e) => setF({ ...f, titular: e.target.value })} placeholder="Nombre del titular de la cuenta" />
        </Campo>
      </div>
      <div style={{ display: "flex", justifyContent: "flex-end", gap: 8, marginTop: 14 }}>
        <button className="btn" onClick={onCerrar}>
          Cancelar
        </button>
        <button className="btn btn-primario" onClick={guardar} disabled={enviando}>
          {enviando ? "Guardando…" : "Guardar"}
        </button>
      </div>
    </Modal>
  );
}

function ModalTrial({ tenant, onGuardar, onCerrar }) {
  const [enviando, setEnviando] = useState(false);

  const activar = async () => {
    setEnviando(true);
    try {
      const r = await api.superadminTrial(tenant.id, 14);
      toast(`Prueba de 14 días activada para ${tenant.nombre} (hasta ${r.tenant.trial_hasta}).`);
      onGuardar();
      onCerrar();
    } catch (e) {
      toast(e.message, "error");
    } finally {
      setEnviando(false);
    }
  };

  return (
    <Modal titulo={`Período de prueba — ${tenant.nombre}`} onCerrar={onCerrar} ancho="440px">
      {tenant.en_trial ? (
        <div
          style={{
            marginBottom: 12,
            padding: "10px 12px",
            borderRadius: 8,
            background: "var(--cielo-fondo)",
            border: "1px solid var(--cielo-borde)",
            fontSize: 13,
          }}
        >
          Está en prueba hasta <strong>{tenant.trial_hasta}</strong> ({tenant.trial_dias_restantes} días restantes).
          Podés extenderla (el cobro arranca al terminar la prueba).
        </div>
      ) : (
        <div className="dim" style={{ marginBottom: 12, fontSize: 13 }}>
          Durante la prueba el negocio no debe nada; el cobro arranca al terminar. La prueba del SaaS es de{" "}
          <strong>14 días</strong>:
        </div>
      )}
      <button
        className="btn btn-primario"
        onClick={activar}
        disabled={enviando}
        style={{ justifyContent: "center", width: "100%" }}
      >
        <Hourglass size={15} weight="bold" />
        {enviando ? "Activando…" : tenant.en_trial ? "Extender 14 días" : "Activar 14 días de prueba"}
      </button>
      <div style={{ display: "flex", justifyContent: "flex-end", gap: 8, marginTop: 14 }}>
        <button className="btn" onClick={onCerrar}>
          Cancelar
        </button>
      </div>
    </Modal>
  );
}

function ModalCobrar({ tenant, pagosCfg, onGuardar, onCerrar }) {
  const [link, setLink] = useState(null);
  const [generando, setGenerando] = useState(false);
  const mpOk = pagosCfg?.mercadopago?.configurado;
  const transf = pagosCfg?.transferencia || {};
  const tieneTransf = Object.values(transf).some((v) => v);

  const generar = async () => {
    setGenerando(true);
    try {
      const r = await api.superadminLinkPago(tenant.id);
      setLink(r);
    } catch (e) {
      toast(e.message, "error");
    } finally {
      setGenerando(false);
    }
  };

  return (
    <Modal titulo={`Cobrar — ${tenant.nombre}`} onCerrar={onCerrar} ancho="480px">
      {tenant.en_trial ? (
        <div className="dim" style={{ fontSize: 13, lineHeight: 1.6 }}>
          Este negocio está en <strong>período de prueba</strong> (hasta {tenant.trial_hasta}) — todavía no debe nada.
        </div>
      ) : tenant.deuda > 0 ? (
        <>
          <div style={{ fontSize: 13, marginBottom: 10 }}>
            Deuda actual: <strong>{dinero(tenant.deuda)}</strong>
          </div>
          {mpOk && (
            <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
              <button
                className="btn btn-primario"
                onClick={generar}
                disabled={generando}
                style={{ justifyContent: "center" }}
              >
                <CreditCard size={15} /> {generando ? "Generando…" : link ? "Regenerar link de pago" : "Generar link de pago (MercadoPago)"}
              </button>
              {link && (
                <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                  <div style={{ display: "flex", gap: 6 }}>
                    <input readOnly value={link.url} style={{ flex: 1, fontSize: 12 }} />
                    <button className="btn btn-mini" onClick={() => copiar(link.url)} title="Copiar el link">
                      <Copy size={13} /> Copiar
                    </button>
                    <a className="btn btn-mini" href={link.url} target="_blank" rel="noreferrer" title="Abrir el link de pago">
                      <ArrowSquareOut size={13} /> Abrir
                    </a>
                  </div>
                  <span className="dim" style={{ fontSize: 12 }}>
                    Cuando el cliente pague, el cobro se registra solo. Si el aviso no llegara, podés verificar el pago
                    con su ID en <span className="mono">…/mercadopago/pagos/&#123;id&#125;</span>.
                  </span>
                </div>
              )}
            </div>
          )}
          {tieneTransf && (
            <div
              style={{
                marginTop: mpOk ? 12 : 0,
                padding: "10px 12px",
                borderRadius: 8,
                background: "var(--fondo-campo)",
                fontSize: 13,
              }}
            >
              <div className="dim" style={{ marginBottom: 4 }}>
                …o por transferencia bancaria:
              </div>
              {transf.banco && (
                <div>
                  <strong>Banco:</strong> {transf.banco}
                </div>
              )}
              {transf.cbu && (
                <div>
                  <strong>CBU:</strong> <span className="mono">{transf.cbu}</span>
                </div>
              )}
              {transf.alias && (
                <div>
                  <strong>Alias:</strong> <span className="mono">{transf.alias}</span>
                </div>
              )}
              {transf.titular && (
                <div>
                  <strong>Titular:</strong> {transf.titular}
                </div>
              )}
              <div className="dim" style={{ marginTop: 6, fontSize: 12 }}>
                Cuando llegue la transferencia, registrala con el botón <strong>Pago</strong> de la fila.
              </div>
            </div>
          )}
          {!mpOk && !tieneTransf && (
            <div className="dim" style={{ fontSize: 13 }}>
              Todavía no configuraste la cobranza. Tocá el botón <strong>Cobranza</strong> de arriba para poner tu token
              de MercadoPago o los datos de la transferencia.
            </div>
          )}
        </>
      ) : (
        <div className="dim" style={{ fontSize: 13 }}>
          Este negocio está al día: no hay nada para cobrar.
        </div>
      )}
      <div style={{ display: "flex", justifyContent: "flex-end", gap: 8, marginTop: 14 }}>
        <button className="btn" onClick={onCerrar}>
          Cerrar
        </button>
      </div>
    </Modal>
  );
}

function ModalPago({ tenant, onGuardar, onCerrar }) {
  const [f, setF] = useState({ monto: tenant.precio ? String(tenant.precio).replace(".", ",") : "", nota: "" });
  const [enviando, setEnviando] = useState(false);

  const guardar = async () => {
    const monto = parseMoney(f.monto);
    if (monto <= 0) return toast("Poné un monto mayor a cero.", "error");
    setEnviando(true);
    try {
      await api.superadminRegistrarPago(tenant.id, { monto, nota: f.nota.trim() });
      toast(`Pago de ${dinero(monto)} registrado.`);
      onGuardar();
      onCerrar();
    } catch (e) {
      toast(e.message, "error");
      setEnviando(false);
    }
  };

  return (
    <Modal titulo={`Registrar pago — ${tenant.nombre}`} onCerrar={onCerrar} ancho="420px">
      <div className="rejilla">
        <Campo etiqueta="Monto ($)" completo>
          <input
            inputMode="decimal"
            value={f.monto}
            onChange={(e) => setF({ ...f, monto: e.target.value })}
            placeholder="Ej: 15000"
            autoFocus
          />
        </Campo>
        <Campo etiqueta="Nota (opcional)" completo>
          <input value={f.nota} onChange={(e) => setF({ ...f, nota: e.target.value })} placeholder="Ej: transferencia, efectivo…" />
        </Campo>
        <span className="ayuda">
          Debe {dinero(tenant.deuda || 0)} — este pago baja la deuda calculada.
        </span>
      </div>
      <div className="modal-pie">
        <button className="btn" onClick={onCerrar}>
          Cancelar
        </button>
        <button className="btn btn-primario" onClick={guardar} disabled={enviando}>
          <Plus size={15} /> {enviando ? "Guardando…" : "Registrar pago"}
        </button>
      </div>
    </Modal>
  );
}

function ModalClave({ tenant, onCerrar }) {
  const [clave, setClave] = useState("");
  const [confirma, setConfirma] = useState("");
  const [enviando, setEnviando] = useState(false);

  const guardar = async () => {
    const errClave = validarClave(clave, `${tenant.nombre} ${tenant.slug}`);
    if (errClave) return toast(errClave, "error");
    if (clave !== confirma) return toast("Las claves no coinciden.", "error");
    setEnviando(true);
    try {
      await api.superadminEditarTenant(tenant.id, { clave });
      toast(`Clave de ${tenant.nombre} actualizada.`);
      onCerrar();
    } catch (e) {
      toast(e.message, "error");
      setEnviando(false);
    }
  };

  return (
    <Modal titulo={`Nueva clave — ${tenant.nombre}`} onCerrar={onCerrar} ancho="420px">
      <div className="rejilla">
        <Campo etiqueta="Nueva clave del admin *" completo>
          <input
            type="password"
            value={clave}
            onChange={(e) => setClave(e.target.value)}
            placeholder="Mínimo 8 caracteres, mayúscula, número y símbolo"
            autoFocus
            autoComplete="new-password"
          />
        </Campo>
        <Campo etiqueta="Repetí la clave *" completo>
          <input
            type="password"
            value={confirma}
            onChange={(e) => setConfirma(e.target.value)}
            placeholder="Repetí la clave nueva"
            autoComplete="new-password"
          />
        </Campo>
        <span className="ayuda">
          Clave compleja obligatoria (mínimo 8 caracteres con mayúscula, minúscula, número y símbolo). El admin
          entra con usuario <span className="mono">admin</span> y esta clave nueva. Se la podés
          pasar al negocio por otro medio (WhatsApp, mail). El cambio es inmediato.
        </span>
      </div>
      <div className="modal-pie">
        <button className="btn" onClick={onCerrar}>
          Cancelar
        </button>
        <button className="btn btn-primario" onClick={guardar} disabled={enviando}>
          <Key size={15} /> {enviando ? "Guardando…" : "Guardar clave"}
        </button>
      </div>
    </Modal>
  );
}

function ModalPagos({ tenant, onGuardar, onCerrar }) {
  const [pagos, setPagos] = useState(null);
  const [anulando, setAnulando] = useState(null);
  // Deuda local: el prop `tenant` es una foto de cuando se abrió el modal;
  // al anular un cobro la deuda sube y hay que reflejarlo sin re-abrirlo.
  const [deuda, setDeuda] = useState(tenant.deuda || 0);

  const cargar = () => {
    api
      .superadminPagos(tenant.id)
      .then((r) => setPagos(r.pagos || []))
      .catch((e) => {
        toast(e.message, "error");
        onCerrar();
      });
  };
  useEffect(() => {
    cargar();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tenant.id]);

  const anular = async (p) => {
    if (
      !confirm(
        `¿Anular el cobro de ${dinero(p.monto)} del ${String(p.fecha).slice(0, 10)}?\n\nSe borra del historial y la deuda del negocio se recalcula al instante.`
      )
    )
      return;
    setAnulando(p.id);
    try {
      const r = await api.superadminAnularPago(tenant.id, p.id);
      toast(r.recordatorio ? "Pago anulado. Aviso automático de mora registrado." : `Pago ${p.id} anulado.`);
      setDeuda((d) => d + (p.monto || 0)); // la deuda sube en el monto anulado
      onGuardar(); // refresca la deuda y el panel
      cargar(); // refresca el historial abierto
    } catch (e) {
      toast(e.message, "error");
      setAnulando(null);
    }
  };
  const descargar = async (p) => {
    try {
      await api.superadminComprobante(tenant.id, p.id);
    } catch (e) {
      toast(e.message || "No se pudo generar el comprobante.", "error");
    }
  };
  const total = (pagos || []).reduce((s, p) => s + (p.monto || 0), 0);

  return (
    <Modal titulo={`Pagos — ${tenant.nombre}`} onCerrar={onCerrar} ancho="440px">
      {pagos === null ? (
        <Cargando texto="Cargando pagos…" />
      ) : pagos.length === 0 ? (
        <Vacio titulo="Sin pagos" detalle="Todavía no hay cobros registrados para este negocio." />
      ) : (
        <>
          <div className="dim" style={{ marginBottom: 8, fontSize: 12.5 }}>
            {pagos.length} pago{pagos.length === 1 ? "" : "s"} · {dinero(total)} cobrados en total · Deuda actual:{" "}
            {deuda > 0 ? (
              <strong style={{ color: "var(--rojo)" }}>{dinero(deuda)}</strong>
            ) : (
              <strong style={{ color: "var(--verde)" }}>Al día</strong>
            )}
          </div>
          <div style={{ display: "flex", flexDirection: "column", maxHeight: 320, overflowY: "auto" }}>
            {/* La lista viene del más reciente al más viejo: el saldo tras cada
                cobro es la deuda actual más los pagos posteriores a ese cobro.
                (Con sobrepago —deuda 0— el saldo histórico es aproximado.) */}
            {(() => {
              let saldo = deuda;
              return pagos.map((p, i) => {
                const tras = saldo; // deuda que quedaba justo después de este cobro
                saldo += p.monto || 0;
                return (
                  <div
                    key={p.id}
                    style={{
                      display: "flex",
                      alignItems: "flex-start",
                      justifyContent: "space-between",
                      gap: 12,
                      padding: "9px 2px",
                      borderTop: i === 0 ? "none" : "1px solid var(--borde)",
                    }}
                  >
                    <div style={{ display: "flex", flexDirection: "column", gap: 2, minWidth: 0 }}>
                      <span className="mono dim" style={{ fontSize: 11.5 }}>
                        {p.id} · {String(p.fecha).slice(0, 16)}
                      </span>
                      <span className="dim" style={{ fontSize: 12.5 }}>
                        {p.nota ? p.nota : "Sin nota"}
                      </span>
                    </div>
                    <div
                      style={{
                        display: "flex",
                        flexDirection: "column",
                        alignItems: "flex-end",
                        gap: 2,
                        whiteSpace: "nowrap",
                      }}
                    >
                      <strong>{dinero(p.monto)}</strong>
                      <span className="dim" style={{ fontSize: 11.5 }}>
                        Saldo: {dinero(tras)}
                      </span>
                      <button
                        className="btn btn-enlace"
                        onClick={() => descargar(p)}
                        title="Descargar comprobante PDF de este cobro"
                        style={{ justifyContent: "flex-end", padding: 0, fontSize: 11.5, color: "var(--verde)" }}
                      >
                        <DownloadSimple size={13} /> Comprobante
                      </button>
                      <button
                        className="btn btn-enlace"
                        onClick={() => anular(p)}
                        disabled={anulando === p.id}
                        title="Anular este cobro (registrado por error)"
                        style={{ justifyContent: "flex-end", padding: 0, fontSize: 11.5, color: "var(--rojo)", marginTop: 2 }}
                      >
                        {anulando === p.id ? "Anulando…" : "Anular"}
                      </button>
                    </div>
                  </div>
                );
              });
            })()}
          </div>
        </>
      )}
      <div className="modal-pie">
        <button className="btn" onClick={onCerrar}>
          Listo
        </button>
      </div>
    </Modal>
  );
}

function ModalRecordatorios({ tenant, onCerrar }) {
  const [regs, setRegs] = useState(null);
  useEffect(() => {
    api
      .superadminRecordatorios(tenant.id)
      .then((r) => setRegs(r.recordatorios || []))
      .catch((e) => {
        toast(e.message, "error");
        onCerrar();
      });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tenant.id]);
  const wa = (regs || []).filter((r) => r.canal === "whatsapp").length;
  const em = (regs || []).filter((r) => r.canal === "email").length;
  const au = (regs || []).filter((r) => r.canal === "auto").length;

  return (
    <Modal titulo={`Recordatorios — ${tenant.nombre}`} onCerrar={onCerrar} ancho="460px">
      {regs === null ? (
        <Cargando texto="Cargando recordatorios…" />
      ) : regs.length === 0 ? (
        <Vacio titulo="Sin recordatorios" detalle="Todavía no se enviaron avisos de deuda a este negocio." />
      ) : (
        <>
          <div className="dim" style={{ marginBottom: 8, fontSize: 12.5 }}>
            {regs.length} recordatorio{regs.length === 1 ? "" : "s"} · {wa} WhatsApp · {em} Email
            {au ? ` · ${au} automático${au === 1 ? "" : "s"}` : ""}
          </div>
          <div style={{ display: "flex", flexDirection: "column", maxHeight: 320, overflowY: "auto" }}>
            {regs.map((r, i) => (
              <div
                key={r.id}
                style={{
                  display: "flex",
                  alignItems: "flex-start",
                  justifyContent: "space-between",
                  gap: 12,
                  padding: "9px 2px",
                  borderTop: i === 0 ? "none" : "1px solid var(--borde)",
                }}
              >
                <div style={{ display: "flex", flexDirection: "column", gap: 3, minWidth: 0 }}>
                  <span className="mono dim" style={{ fontSize: 11.5 }}>
                    {r.id} · {String(r.fecha).slice(0, 16)}
                  </span>
                  <span
                    className="dim"
                    title={r.mensaje}
                    style={{
                      fontSize: 12.5,
                      lineHeight: 1.45,
                      display: "-webkit-box",
                      WebkitLineClamp: 2,
                      WebkitBoxOrient: "vertical",
                      overflow: "hidden",
                    }}
                  >
                    {r.mensaje || "—"}
                  </span>
                </div>
                <div
                  style={{
                    display: "flex",
                    flexDirection: "column",
                    alignItems: "flex-end",
                    gap: 4,
                    whiteSpace: "nowrap",
                  }}
                >
                  <Badge
                    texto={r.canal === "whatsapp" ? "WhatsApp" : r.canal === "email" ? "Email" : "Automático"}
                    clase={r.canal === "whatsapp" ? "verde" : r.canal === "email" ? "cielo" : "ambar"}
                  />
                  <span className="dim" style={{ fontSize: 11.5 }}>
                    Deuda: {dinero(r.deuda || 0)}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </>
      )}
      <div className="modal-pie">
        <button className="btn" onClick={onCerrar}>
          Listo
        </button>
      </div>
    </Modal>
  );
}

function ModalRecordatorio({ tenant, onGuardar, onCerrar }) {
  const [canal, setCanal] = useState("whatsapp");
  const [enviando, setEnviando] = useState(false);
  const [listo, setListo] = useState(null); // { url | mailto, destino } tras generarlo
  const meses = String(tenant.meses_deuda).replace(".", ",").replace(/,0$/, "");
  const [mensaje, setMensaje] = useState(
    `¡Hola! Te recordamos que ${tenant.nombre} tiene una deuda pendiente de ${dinero(tenant.deuda)} (${meses} meses). Si ya la regularizaste, ignorá este mensaje. ¡Gracias!`
  );
  const destino = canal === "whatsapp" ? tenant.telefono : tenant.email;

  const enviar = async () => {
    if (!destino || !destino.trim()) {
      return toast(
        canal === "whatsapp"
          ? "Cargá el teléfono del negocio (botón «Mensual» de la fila) para enviar por WhatsApp."
          : "Cargá el email del negocio (botón «Mensual» de la fila) para enviar por email.",
        "error"
      );
    }
    setEnviando(true);
    try {
      const r = await api.superadminRecordatorio(tenant.id, { canal, mensaje: mensaje.trim() });
      // El link se muestra como enlace real (target=_blank): nunca lo bloquea
      // el bloqueador de popups, a diferencia de window.open tras un await.
      setListo(r);
      onGuardar();
    } catch (e) {
      toast(e.message, "error");
      setEnviando(false);
    }
  };

  return (
    <Modal titulo={`Recordatorio de deuda — ${tenant.nombre}`} onCerrar={onCerrar} ancho="460px">
      <div className="rejilla">
        <Campo etiqueta="Canal" completo>
          <div style={{ display: "flex", gap: 8 }}>
            {[
              { k: "whatsapp", n: "WhatsApp", icono: <WhatsappLogo size={15} /> },
              { k: "email", n: "Email", icono: <EnvelopeSimple size={15} /> },
            ].map((c) => (
              <button
                key={c.k}
                className={`btn btn-mini${canal === c.k ? " btn-primario" : ""}`}
                onClick={() => setCanal(c.k)}
                style={{ gap: 6 }}
              >
                {c.icono} {c.n}
              </button>
            ))}
          </div>
          <span className="ayuda">
            {canal === "whatsapp"
              ? `WhatsApp ${tenant.telefono ? `(${tenant.telefono})` : "— sin teléfono cargado"}. Se abre el chat con el mensaje listo.`
              : `Email ${tenant.email ? `(${tenant.email})` : "— sin email cargado"}. Se envía por SMTP si está configurado; si no, se abre tu correo.`}
          </span>
        </Campo>
        <Campo etiqueta="Mensaje" completo>
          {listo ? (
            <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
              <span className="dim">
                Recordatorio generado para <strong>{listo.destino}</strong>. Abrí el chat para enviarlo:
              </span>
              {listo.url ? (
                <a
                  className="btn btn-primario"
                  href={listo.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  style={{ justifyContent: "center", width: "100%" }}
                >
                  <WhatsappLogo size={15} /> Abrir WhatsApp
                </a>
              ) : (
                <a
                  className="btn btn-primario"
                  href={listo.mailto}
                  style={{ justifyContent: "center", width: "100%" }}
                >
                  <EnvelopeSimple size={15} /> Abrir correo
                </a>
              )}
            </div>
          ) : (
            <textarea
              rows={4}
              value={mensaje}
              onChange={(e) => setMensaje(e.target.value)}
              style={{ width: "100%", resize: "vertical" }}
            />
          )}
          <span className="ayuda">
            {listo
              ? "El recordatorio quedó registrado en la cuenta del negocio."
              : `Debe ${dinero(tenant.deuda)} · ${meses} meses. Podés editar el texto antes de enviar.`}
          </span>
        </Campo>
      </div>
      <div className="modal-pie">
        <button className="btn" onClick={onCerrar}>
          {listo ? "Listo" : "Cancelar"}
        </button>
        {!listo && (
          <button className="btn btn-primario" onClick={enviar} disabled={enviando}>
            <Megaphone size={15} /> {enviando ? "Enviando…" : "Enviar recordatorio"}
          </button>
        )}
      </div>
    </Modal>
  );
}

function NuevoTenant({ dominio, onGuardar, onCerrar }) {
  const [f, setF] = useState({ slug: "", nombre: "", email: "", clave: "", precio: "", telefono: "" });
  const [enviando, setEnviando] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const guardar = async () => {
    if (!f.nombre.trim()) return toast("El nombre del negocio es obligatorio.", "error");
    if (!f.slug.trim()) return toast("Definí la URL del negocio.", "error");
    const errClave = validarClave(f.clave, `${f.nombre} ${f.slug}`);
    if (errClave) return toast(errClave, "error");
    const precio = parseMoney(f.precio);
    setEnviando(true);
    try {
      await onGuardar({ ...f, precio });
    } catch {
      setEnviando(false);
    }
  };

  return (
    <Modal titulo="Nuevo negocio (tenant)" onCerrar={onCerrar} ancho="560px">
      <div className="rejilla">
        <Campo etiqueta="Nombre del negocio *" completo>
          <input value={f.nombre} onChange={set("nombre")} placeholder="Ej: Taller de Ana" autoFocus />
        </Campo>
        <Campo etiqueta="URL única *" completo>
          <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
            <span className="dim" style={{ whiteSpace: "nowrap" }}>https://</span>
            <input className="mono" value={f.slug} onChange={set("slug")} placeholder="taller-de-ana" style={{ minWidth: 0, flex: 1 }} />
            <span className="dim" style={{ whiteSpace: "nowrap" }}>.{dominio}</span>
          </div>
          {f.slug && (
            <span className="ayuda">
              El negocio entrará en <span className="mono">{f.slug}.{dominio}</span> — minúsculas, números y guiones.
            </span>
          )}
        </Campo>
        <Campo etiqueta="Email del dueño" completo>
          <input type="email" value={f.email} onChange={set("email")} placeholder="dueño@negocio.com" />
          <span className="ayuda">Se usa para los recordatorios de deuda por email.</span>
        </Campo>
        <Campo etiqueta="Teléfono del dueño (WhatsApp)" completo>
          <input inputMode="tel" value={f.telefono} onChange={set("telefono")} placeholder="Ej: 5491155551234 (con código de país)" />
          <span className="ayuda">Se usa para los recordatorios de deuda por WhatsApp.</span>
        </Campo>
        <Campo etiqueta="Clave del admin *" completo>
          <input type="password" value={f.clave} onChange={set("clave")} placeholder="Mínimo 8 caracteres, mayúscula, número y símbolo" autoComplete="new-password" />
          <span className="ayuda">
            Clave compleja obligatoria: mínimo 8 caracteres con mayúscula, minúscula, número y símbolo. El admin
            entra con usuario <span className="mono">admin</span> y esta clave. La puede cambiar después desde el panel Datos.
          </span>
        </Campo>
        <Campo etiqueta="Mensualidad ($)" completo>
          <input
            inputMode="decimal"
            value={f.precio}
            onChange={set("precio")}
            placeholder="Ej: 15000 (dejalo vacío si todavía no cobrás)"
          />
          <span className="ayuda">Lo que el negocio te pagará por mes. Arranca a cobrar desde hoy.</span>
        </Campo>
      </div>
      <div className="modal-pie">
        <button className="btn" onClick={onCerrar}>
          Cancelar
        </button>
        <button className="btn btn-primario" onClick={guardar} disabled={enviando}>
          <Plus size={15} /> {enviando ? "Creando…" : "Crear negocio"}
        </button>
      </div>
    </Modal>
  );
}
