import { useEffect, useRef, useState } from "react";
import { api, setSesion, setToken, urlLogo, haySesion, redimensionarLogo, validarClave } from "./api.js";
import {
  CLAVE_TEMA,
  CLAVE_ACENTO,
  temaInicial,
  aplicarTema,
  acentoInicial,
  aplicarAcento,
  ACENTOS,
} from "./tema.js";
import { useRuta, navegar } from "./router.jsx";
import { Toasts, toast } from "./components.jsx";
import { Dashboard } from "./screens/dashboard.jsx";
import { ClientesLista, ClienteDetalle } from "./screens/clientes.jsx";
import { OrdenesLista, OrdenNueva, OrdenDetalle, OrdenEditar } from "./screens/ordenes.jsx";
import { PresupuestosLista, PresupuestoNueva, PresupuestoDetalle, PresupuestoEditar } from "./screens/presupuestos.jsx";
import { Tickets, Retiros, TicketEditar } from "./screens/soporte.jsx";
import { Precios } from "./screens/precios.jsx";
import { Datos } from "./screens/datos.jsx";
import { Knowledge } from "./screens/knowledge.jsx";
import { Cuenta } from "./screens/cuenta.jsx";
import { SuperadminPanel } from "./screens/superadmin.jsx";
import { Registro } from "./screens/registro.jsx";
import { VerificarCuenta, VerificarEmail } from "./screens/verificar.jsx";
import { CuentaBloqueada } from "./screens/bloqueada.jsx";
import { NoEncontrado } from "./screens/noencontrado.jsx";
import {
  SquaresFour, Wrench, Ticket, Truck, Users, Tag, Database, Lock, Receipt,
  List, X, Storefront, SignOut, FolderSimple, Sun, Moon, CreditCard,
} from "@phosphor-icons/react";

// Selector de tema: sol en modo noche (cambia a día) y luna en modo día.
function TemaToggle({ tema, cambiar, icono = false, etiqueta = false }) {
  const noche = tema !== "claro";
  const accion = noche ? "Cambiar a modo día" : "Cambiar a modo noche";
  return (
    <button
      type="button"
      className={`tema-toggle${icono ? " icono" : ""}`}
      onClick={cambiar}
      title={accion}
      aria-label={accion}
    >
      <span className="tema-ico" aria-hidden="true">
        <Sun className="tema-sol" size={icono ? 19 : 17} weight="bold" />
        <Moon className="tema-luna" size={icono ? 19 : 17} weight="bold" />
      </span>
      {etiqueta && <span>{noche ? "Modo día" : "Modo noche"}</span>}
    </button>
  );
}

// Selector de color de acento: puntos con el color de cada paleta.
function AcentoPicker({ acento, cambiar }) {
  return (
    <div className="acento-picker" role="radiogroup" aria-label="Color de acento">
      {ACENTOS.map((a) => (
        <button
          key={a.id}
          type="button"
          role="radio"
          aria-checked={acento === a.id}
          aria-label={`Acento ${a.nombre}`}
          title={a.nombre}
          className={`acento-punto${acento === a.id ? " activo" : ""}`}
          style={{ "--punto": a.color }}
          onClick={() => cambiar(a.id)}
        />
      ))}
    </div>
  );
}

function AcentoBloque({ acento, cambiar }) {
  return (
    <div className="acento-bloque">
      <span className="acento-titulo">Acento de color</span>
      <AcentoPicker acento={acento} cambiar={cambiar} />
    </div>
  );
}

function LogoImg({ tam = "caja" }) {
  return <img className={`marca-logo marca-logo-${tam}`} src={urlLogo()} alt="Logo del negocio" />;
}

function Marca({ nombre, tagline, config, compacto = false }) {
  const inicial = (nombre || "T").trim().slice(0, 3).toUpperCase() || "T";
  return (
    <span className="marca">
      <span className="marca-caja">
        {config?.logo ? <LogoImg /> : inicial}
      </span>
      <span>
        <span className="marca-txt">{(nombre || "Tecnicoapp").toUpperCase()}</span>
        {!compacto && (
          <>
            <br />
            <span className="marca-sub">{tagline || "Gestión de taller"}</span>
          </>
        )}
      </span>
    </span>
  );
}

function Login({ config, alEntrar, tema, cambiar }) {
  const [u, setU] = useState("");
  const [c, setC] = useState("");
  const [err, setErr] = useState("");
  const [enviando, setEnviando] = useState(false);

  const entrar = async (e) => {
    e.preventDefault();
    if (!u.trim() || !c) return setErr("Ingresá usuario y clave.");
    setEnviando(true);
    setErr("");
    try {
      const r = await api.login(u.trim(), c);
      setSesion(r.sesion);
      alEntrar(r);
    } catch (ex) {
      setErr(ex.message);
    } finally {
      setEnviando(false);
    }
  };

  return (
    <div className="login">
      <div className="login-tema">
        <TemaToggle tema={tema} cambiar={cambiar} icono />
      </div>
      <form className="login-caja" onSubmit={entrar}>
        <section className="panel">
          <div className="panel-cab">
            <Marca nombre={config.nombre} tagline={config.tagline} config={config} />
          </div>
          <div className="panel-cuerpo">
            <p className="dim" style={{ margin: 0, fontSize: 13 }}>
              Accedé con tu usuario y clave de administrador.
            </p>
            <label className="campo">
              <span>Usuario</span>
              <input
                autoFocus
                value={u}
                onChange={(e) => setU(e.target.value)}
                placeholder="admin"
                autoComplete="username"
              />
            </label>
            <label className="campo">
              <span>Clave</span>
              <input
                type="password"
                value={c}
                onChange={(e) => setC(e.target.value)}
                placeholder="••••••"
                autoComplete="current-password"
              />
            </label>
            {err && <span style={{ color: "var(--rojo)", fontSize: 13 }}>{err}</span>}
            <button
              className="btn btn-primario"
              type="submit"
              disabled={enviando}
              style={{ justifyContent: "center" }}
            >
              <Lock size={16} /> {enviando ? "Entrando…" : "Entrar"}
            </button>
          </div>
        </section>
      </form>
    </div>
  );
}

function Setup({ config, alCompletar, tema, cambiar }) {
  const [nombre, setNombre] = useState(config.nombre || "");
  const [tagline, setTagline] = useState(config.tagline || "");
  const [telefono, setTelefono] = useState("");
  const [clave, setClave] = useState("");
  const [clave2, setClave2] = useState("");
  const [logo, setLogo] = useState(null); // blob reescalado pendiente de subir
  const [logoPrev, setLogoPrev] = useState(null); // URL de preview
  const [err, setErr] = useState("");
  const [enviando, setEnviando] = useState(false);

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



  const refLogo = useRef(null);

  const quitarLogo = async () => {
    // Si la instalación ya tenía un logo, borrarlo del servidor.
    if (config.logo) {
      try {
        await api.borrarLogo();
      } catch {
        /* si falla, se limpia igual el preview */
      }
    }
    setLogo(null);
    setLogoPrev(null);
    if (refLogo.current) refLogo.current.value = "";
  };

  const guardar = async (e) => {
    e.preventDefault();
    if (!nombre.trim()) return setErr("El nombre del negocio es obligatorio.");
    const errClave = validarClave(clave, nombre);
    if (errClave) return setErr(errClave);
    if (clave !== clave2) return setErr("Las claves no coinciden.");
    setEnviando(true);
    setErr("");
    try {
      if (logo) {
        const fd = new FormData();
        fd.append("archivo", logo, "logo.png");
        await api.subirLogo(fd);
      }
      const r = await api.setup({
        nombre: nombre.trim(),
        tagline: tagline.trim(),
        telefono: telefono.trim(),
        clave,
      });
      toast("Instalación configurada. ¡A trabajar!");
      alCompletar(r.config);
    } catch (ex) {
      setErr(ex.message);
    } finally {
      setEnviando(false);
    }
  };

  return (
    <div className="login">
      <div className="login-tema">
        <TemaToggle tema={tema} cambiar={cambiar} icono />
      </div>
      <form className="login-caja" onSubmit={guardar}>
        <section className="panel">
          <div className="panel-cab">
            <span>
              <span className="marca-txt" style={{ display: "block" }}>
                PRIMERA CONFIGURACIÓN
              </span>
              <span className="marca-sub">Definí tu negocio y tu clave</span>
            </span>
          </div>
          <div className="panel-cuerpo" style={{ display: "grid", gap: 12 }}>
            <p className="dim" style={{ margin: 0, fontSize: 13 }}>
              Bienvenido. Estos datos reemplazan al nombre de fábrica y salen en
              la interfaz, los recibos y los tickets.
            </p>
            <label className="campo">
              <span>Nombre del negocio *</span>
              <input
                autoFocus
                value={nombre}
                onChange={(e) => setNombre(e.target.value)}
                placeholder="Ej: ITN"
              />
            </label>
            <label className="campo">
              <span>Tagline (opcional)</span>
              <input
                value={tagline}
                onChange={(e) => setTagline(e.target.value)}
                placeholder="Ej: Informatizá tu negocio"
              />
            </label>
            <label className="campo">
              <span>Tel/WhatsApp para tickets (opcional)</span>
              <input
                value={telefono}
                onChange={(e) => setTelefono(e.target.value)}
                placeholder="+54 11 6246-5566"
              />
            </label>
            <label className="campo">
              <span>Logo (opcional)</span>
              <div style={{ display: "flex", gap: 12, alignItems: "center" }}>
                {logoPrev ? (
                  <img
                    src={logoPrev}
                    alt="Logo elegido"
                    style={{
                      width: 56, height: 56, borderRadius: 10,
                      objectFit: "contain", background: "var(--bg2)",
                      border: "1px solid var(--borde2)",
                    }}
                  />
                ) : (
                  <span
                    style={{
                      width: 56, height: 56, borderRadius: 10, display: "grid",
                      placeItems: "center", background: "var(--bg2)",
                      border: "1px solid var(--borde2)", color: "var(--dim2)",
                      fontSize: 11, textAlign: "center",
                    }}
                  >
                    (sin logo)
                  </span>
                )}
                <div style={{ display: "grid", gap: 6, flex: 1 }}>
                  <input ref={refLogo} type="file" accept="image/*" onChange={elegirLogo} />
                  <span className="ayuda" style={{ fontSize: 11.5 }}>
                    Se ajusta solo a 256×256. Si no coincide, se escala.
                  </span>
                  {(logoPrev || config.logo) && (
                    <button className="btn btn-enlace" type="button" onClick={quitarLogo}>
                      Quitar logo
                    </button>
                  )}
                </div>
              </div>
            </label>
            <div style={{ borderTop: "1px solid var(--borde)", marginTop: 4, paddingTop: 12 }}>
              <p className="dim" style={{ margin: 0, fontSize: 13, marginBottom: 12 }}>
                Cambiá la clave por defecto <span className="mono">$1234$</span> por una propia y compleja:
                mínimo 8 caracteres con mayúscula, minúscula, número y símbolo.
              </p>
              <div style={{ display: "grid", gap: 12 }}>
                <label className="campo">
                  <span>Nueva clave *</span>
                  <input
                    type="password"
                    value={clave}
                    onChange={(e) => setClave(e.target.value)}
                    placeholder="Mínimo 8 caracteres, mayúscula, número y símbolo"
                    autoComplete="new-password"
                  />
                </label>
                <label className="campo">
                  <span>Repetí la clave *</span>
                  <input
                    type="password"
                    value={clave2}
                    onChange={(e) => setClave2(e.target.value)}
                    placeholder="••••••"
                    autoComplete="new-password"
                  />
                </label>
              </div>
            </div>
            {err && <span style={{ color: "var(--rojo)", fontSize: 13 }}>{err}</span>}
            <button
              className="btn btn-primario"
              type="submit"
              disabled={enviando}
              style={{ justifyContent: "center" }}
            >
              <Storefront size={16} /> {enviando ? "Guardando…" : "Guardar configuración"}
            </button>
          </div>
        </section>
      </form>
    </div>
  );
}

function Logo({ config, compacto = false }) {
  return (
    <a
      className="marca marca-enlace"
      role="link"
      tabIndex={0}
      onClick={() => navegar("/")}
      onKeyDown={(e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          navegar("/");
        }
      }}
      title="Ir al panel de control"
      aria-label="Ir al panel de control"
    >
      <span className="marca-caja">
        {config.logo ? <LogoImg /> : (config.nombre || "T").slice(0, 3).toUpperCase()}
      </span>
      <span>
        <span className="marca-txt">{(config.nombre || "Tecnicoapp").toUpperCase()}</span>
        {!compacto && (
          <>
            <br />
            <span className="marca-sub">{config.tagline || "Gestión de taller"}</span>
          </>
        )}
      </span>
    </a>
  );
}

// Fuente única de la navegación completa (lateral desktop + drawer móvil).
const SECCIONES = [
  {
    grupo: "Operación",
    items: [
      { r: "/", l: "Panel", i: <SquaresFour size={18} /> },
      { r: "/ordenes", l: "Órdenes", i: <Wrench size={18} /> },
      { r: "/retiros", l: "Retiros / Entregas", i: <Truck size={18} /> },
      { r: "/tickets", l: "Tickets · Domicilio · Remoto", i: <Ticket size={18} /> },
    ],
  },
  {
    grupo: "Comercial",
    items: [
      { r: "/presupuestos", l: "Presupuestos", i: <Receipt size={18} /> },
      { r: "/clientes", l: "Clientes", i: <Users size={18} /> },
      { r: "/precios", l: "Precios", i: <Tag size={18} /> },
    ],
  },
  {
    grupo: "Sistema",
    items: [
      { r: "/knowledge", l: "Knowledge base", i: <FolderSimple size={18} /> },
      { r: "/datos", l: "Datos", i: <Database size={18} /> },
      { r: "/cuenta", l: "Mi cuenta", i: <CreditCard size={18} /> },
    ],
  },
];

// Barra inferior móvil: solo lo frecuente; el resto vive en la hamburguesa.
const NAV_INFERIOR = [
  { r: "/", l: "Panel", i: <SquaresFour size={21} /> },
  { r: "/clientes", l: "Clientes", i: <Users size={21} /> },
  { r: "/ordenes", l: "Órdenes", i: <Wrench size={21} /> },
  { r: "/precios", l: "Precios", i: <Tag size={21} /> },
];

function Salir({ i }) {
  return (
    <a
      className="nav-item"
      style={{ marginTop: "auto", "--i": i }}
      onClick={async () => {
        try {
          await api.logout();
        } catch {
          /* sin sesión */
        }
        setSesion("");
        setToken("");
        location.reload();
      }}
      title="Cerrar sesión"
    >
      <SignOut size={18} /> Salir
    </a>
  );
}

export default function App() {
  const ruta = useRuta();
  const [listo, setListo] = useState(false);
  const [modo, setModo] = useState("standalone");
  const [noEncontrado, setNoEncontrado] = useState(false);
  const [verifPendiente, setVerifPendiente] = useState(false);
  const [cuentaBloqueada, setCuentaBloqueada] = useState(false);
  const [tenantSlug, setTenantSlug] = useState("");
  const [autenticado, setAutenticado] = useState(false);
  const [setupPendiente, setSetupPendiente] = useState(false);
  const [config, setConfig] = useState({ nombre: "Tecnicoapp", tagline: "" });
  const [drawer, setDrawer] = useState(false);
  const [tema, setTema] = useState(temaInicial);
  const [acento, setAcento] = useState(acentoInicial);

  useEffect(() => {
    aplicarTema(tema);
    try {
      localStorage.setItem(CLAVE_TEMA, tema);
    } catch {
      /* sin localStorage */
    }
  }, [tema]);

  useEffect(() => {
    aplicarAcento(acento);
    try {
      localStorage.setItem(CLAVE_ACENTO, acento);
    } catch {
      /* sin localStorage */
    }
  }, [acento]);

  const cambiarTema = () => {
    const nuevo = tema === "oscuro" ? "claro" : "oscuro";
    setTema(nuevo); // se aplica al instante en este dispositivo
    // Se guarda como preferencia de instalación solo con sesión: en la
    // pantalla de login el toggle es local (no hay sesión todavía).
    if (haySesion()) {
      api.setTema(nuevo).catch(() => {
        toast("No se pudo guardar el modo día/noche en la instalación.", "error");
      });
    }
  };
  const cambiarAcento = (a) => {
    if (a === acento) return; // ya está elegido
    setAcento(a); // se aplica al instante en este dispositivo
    api.setAcento(a).catch(() => {
      toast("No se pudo guardar el color en la instalación.", "error");
    });
  };

  useEffect(() => {
    api
      .auth()
      .then((r) => {
        setModo(r.modo || "standalone");
        setTenantSlug(r.tenant?.slug || "");
        // Un auto-registro sin confirmar no puede entrar: pantalla «verificá tu email».
        setVerifPendiente(!!r.verif_pendiente);
        // Prueba vencida sin pagar: pantalla de activación de suscripción.
        setCuentaBloqueada(!!r.cuenta_bloqueada);
        // El dominio raíz del SaaS viaja aparte del config: se guarda junto
        // para que #/registro pueda mostrar el sufijo de la URL.
        setConfig({ ...(r.config || config), dominio: r.dominio || "" });
        // El acento y el modo día/noche son preferencias de instalación:
        // si la base ya tiene valor, vale en todos los dispositivos (pisa
        // la preferencia local de este navegador).
        if (r.config?.acento) setAcento(r.config.acento);
        if (r.config?.tema) setTema(r.config.tema);
        if (r.autenticado) {
          setAutenticado(true);
          setSetupPendiente(!!r.setup_pendiente);
        }
        setListo(true);
      })
      .catch((e) => {
        // Subdominio del SaaS sin negocio registrado (o host no reconocido):
        // el backend responde 404 → pantalla dedicada en vez del login genérico.
        if (e && e.status === 404) setNoEncontrado(true);
        setAutenticado(false);
        setListo(true);
      });
  }, []);

  useEffect(() => {
    document.title = `${config.nombre || "Tecnicoapp"} · Tecnicoapp`;
  }, [config.nombre]);

  useEffect(() => {
    setDrawer(false); // cerrar el drawer al navegar
  }, [ruta]);

  useEffect(() => {
    if (!drawer) return;
    const fn = (e) => e.key === "Escape" && setDrawer(false);
    window.addEventListener("keydown", fn);
    return () => window.removeEventListener("keydown", fn);
  }, [drawer]);

  if (!listo) return null;
  if (noEncontrado) return <NoEncontrado />;
  // En el dominio raíz del SaaS se muestra el panel del superadmin (con su
  // propio login); #/registro es público y permite crear un negocio gratis.
  if (modo === "superadmin") return ruta.startsWith("/registro") ? <Registro dominio={config.dominio || ""} /> : <SuperadminPanel />;
  // Link del correo de confirmación: valida el token y activa el negocio.
  if (modo === "tenant" && ruta.startsWith("/verificar")) {
    const q = ruta.includes("?") ? new URLSearchParams(ruta.split("?")[1]) : null;
    return <VerificarCuenta slug={tenantSlug || window.location.host.split(".")[0]} token={q?.get("token") || ""} />;
  }
  // Auto-registro sin confirmar: todavía no puede entrar.
  if (verifPendiente) return <VerificarEmail slug={tenantSlug} />;
  // Prueba vencida sin pagar: el negocio quedó cerrado, se ofrece el pago.
  if (cuentaBloqueada) return <CuentaBloqueada slug={tenantSlug} />;
  if (!autenticado)
    return <Login config={config} tema={tema} cambiar={cambiarTema} alEntrar={(r) => {
      setConfig(r.config || config);
      setAutenticado(true);
      setSetupPendiente(!!r.setup_pendiente);
    }} />;
  if (setupPendiente)
    return (
      <Setup
        config={config}
        tema={tema}
        cambiar={cambiarTema}
        alCompletar={(cfg) => {
          setConfig(cfg || config);
          setSetupPendiente(false);
        }}
      />
    );

  const activa = (r) => (r === "/" ? ruta === "/" : ruta.startsWith(r));
  // «Mi cuenta» es solo del SaaS: en una instalación única no hay suscripción.
  const secciones = SECCIONES.map((s) => ({
    ...s,
    items: modo === "tenant" ? s.items : s.items.filter((it) => it.r !== "/cuenta"),
  }));

  let pantalla;
  if (ruta.startsWith("/clientes/")) {
    pantalla = <ClienteDetalle id={ruta.split("/")[2]} />;
  } else if (ruta.startsWith("/clientes")) {
    pantalla = <ClientesLista />;
  } else if (ruta.startsWith("/ordenes/nueva")) {
    const params = new URLSearchParams(ruta.split("?")[1] || "");
    pantalla = <OrdenNueva clienteInicial={params.get("cliente") || ""} />;
  } else if (ruta.startsWith("/ordenes/") && ruta.split("/")[3] === "editar") {
    pantalla = <OrdenEditar id={ruta.split("/")[2]} />;
  } else if (ruta.startsWith("/ordenes/")) {
    pantalla = <OrdenDetalle id={ruta.split("/")[2]} />;
  } else if (ruta.startsWith("/ordenes")) {
    pantalla = <OrdenesLista />;
  } else if (ruta.startsWith("/presupuestos/nueva")) {
    pantalla = <PresupuestoNueva />;
  } else if (ruta.startsWith("/presupuestos/") && ruta.split("/")[3] === "editar") {
    pantalla = <PresupuestoEditar id={ruta.split("/")[2]} />;
  } else if (ruta.startsWith("/presupuestos/")) {
    pantalla = <PresupuestoDetalle id={ruta.split("/")[2]} />;
  } else if (ruta.startsWith("/presupuestos")) {
    pantalla = <PresupuestosLista />;
  } else if (ruta.startsWith("/tickets/") && ruta.split("/")[3] === "editar") {
    pantalla = <TicketEditar id={ruta.split("/")[2]} />;
  } else if (ruta.startsWith("/tickets")) {
    pantalla = <Tickets />;
  } else if (ruta.startsWith("/retiros")) {
    pantalla = <Retiros />;
  } else if (ruta.startsWith("/precios")) {
    pantalla = <Precios />;
  } else if (ruta.startsWith("/knowledge")) {
    pantalla = <Knowledge />;
  } else if (ruta.startsWith("/datos")) {
    pantalla = <Datos />;
  } else if (ruta.startsWith("/cuenta")) {
    pantalla = <Cuenta />;
  } else {
    pantalla = <Dashboard />;
  }

  const ir = (r) => {
    navegar(r);
    setDrawer(false);
  };

  return (
    <div className="cuerpo">
      <aside className="lateral">
        <Logo config={config} />
        {secciones.map((s) => (
          <div key={s.grupo}>
            <div className="nav-seccion">{s.grupo}</div>
            {s.items.map((it) => (
              <a
                key={it.r}
                className={`nav-item${activa(it.r) ? " activo" : ""}`}
                onClick={() => navegar(it.r)}
              >
                {it.i} {it.l}
              </a>
            ))}
          </div>
        ))}
        <div className="lateral-pie">
          <TemaToggle tema={tema} cambiar={cambiarTema} etiqueta />
          <AcentoBloque acento={acento} cambiar={cambiarAcento} />
          <Salir />
        </div>
      </aside>

      {/* topbar móvil + hamburguesa */}
      <div className="topbar-movil">
        <Logo config={config} compacto />
        <div className="topbar-acciones">
          <TemaToggle tema={tema} cambiar={cambiarTema} icono />
          <button
            className={`btn-burger${drawer ? " abierto" : ""}`}
            onClick={() => setDrawer((v) => !v)}
            aria-label={drawer ? "Cerrar menú" : "Abrir menú"}
            aria-expanded={drawer}
          >
            <span className="burger-iconos" aria-hidden="true">
              <List className="burger-abrir" size={20} weight="bold" />
              <X className="burger-cerrar" size={20} weight="bold" />
            </span>
          </button>
        </div>
      </div>

      {/* drawer móvil con la navegación completa */}
      <div
        className={`drawer-fondo${drawer ? " abierto" : ""}`}
        onClick={() => setDrawer(false)}
        aria-hidden="true"
      />
      <aside className={`drawer${drawer ? " abierto" : ""}`} aria-hidden={!drawer}>
        <div className="drawer-cab">
          <Logo config={config} compacto />
          <button className="btn btn-mini" onClick={() => setDrawer(false)} aria-label="Cerrar menú">
            <X size={15} weight="bold" />
          </button>
        </div>
        {(() => {
          let i = 0;
          return secciones.map((s) => (
            <div key={s.grupo}>
              <div className="nav-seccion" style={{ "--i": i++ }}>
                {s.grupo}
              </div>
              {s.items.map((it) => (
                <a
                  key={it.r}
                  className={`nav-item${activa(it.r) ? " activo" : ""}`}
                  style={{ "--i": i++ }}
                  onClick={() => ir(it.r)}
                >
                  {it.i} {it.l}
                </a>
              ))}
            </div>
          ));
        })()}
        <div className="lateral-pie">
          <TemaToggle tema={tema} cambiar={cambiarTema} etiqueta />
          <AcentoBloque acento={acento} cambiar={cambiarAcento} />
          <Salir i={13} />
        </div>
      </aside>

      <main className="contenido">
        <div key={ruta} className="pantalla">
          {pantalla}
        </div>
        <footer className="pie">
          desarrollado por{" "}
          <a href="https://www.itn.com.ar" target="_blank" rel="noopener noreferrer">
            &lsquo;@Re1Mon&rsquo;
          </a>
        </footer>
      </main>

      <nav className="nav-inferior" aria-label="Navegación principal">
        {NAV_INFERIOR.map((it) => (
          <a key={it.r} className={activa(it.r) ? "activo" : ""} onClick={() => navegar(it.r)}>
            {it.i} {it.l}
          </a>
        ))}
      </nav>

      <Toasts />
    </div>
  );
}
