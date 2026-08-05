import { useEffect, useState } from "react";
import { api, setSesion, setToken } from "./api.js";
import { useRuta, navegar } from "./router.jsx";
import { Toasts, toast } from "./components.jsx";
import { Dashboard } from "./screens/dashboard.jsx";
import { ClientesLista, ClienteDetalle } from "./screens/clientes.jsx";
import { OrdenesLista, OrdenNueva, OrdenDetalle } from "./screens/ordenes.jsx";
import { PresupuestosLista, PresupuestoNueva, PresupuestoDetalle } from "./screens/presupuestos.jsx";
import { Tickets, Retiros } from "./screens/soporte.jsx";
import { Precios } from "./screens/precios.jsx";
import { Datos } from "./screens/datos.jsx";
import {
  SquaresFour, Wrench, Ticket, Truck, Users, Tag, Database, Lock, Receipt,
  List, X, Storefront, SignOut,
} from "@phosphor-icons/react";

function Marca({ nombre, tagline, compacto = false }) {
  const inicial = (nombre || "T").trim().slice(0, 3).toUpperCase() || "T";
  return (
    <span className="marca">
      <span className="marca-caja">{inicial}</span>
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

function Login({ config, alEntrar }) {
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
      <form className="login-caja" onSubmit={entrar}>
        <section className="panel">
          <div className="panel-cab">
            <Marca nombre={config.nombre} tagline={config.tagline} />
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
            {err && <span style={{ color: "#f87171", fontSize: 13 }}>{err}</span>}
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

function Setup({ config, alCompletar }) {
  const [nombre, setNombre] = useState(config.nombre || "");
  const [tagline, setTagline] = useState(config.tagline || "");
  const [telefono, setTelefono] = useState("");
  const [clave, setClave] = useState("");
  const [clave2, setClave2] = useState("");
  const [err, setErr] = useState("");
  const [enviando, setEnviando] = useState(false);

  const guardar = async (e) => {
    e.preventDefault();
    if (!nombre.trim()) return setErr("El nombre del negocio es obligatorio.");
    if (clave.length < 4) return setErr("Cambiá la clave por defecto por una propia (mínimo 4 caracteres).");
    if (clave !== clave2) return setErr("Las claves no coinciden.");
    setEnviando(true);
    setErr("");
    try {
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
            <div style={{ borderTop: "1px solid var(--borde)", marginTop: 4, paddingTop: 12 }}>
              <p className="dim" style={{ margin: 0, fontSize: 13, marginBottom: 12 }}>
                Cambiá la clave por defecto <span className="mono">$1234$</span> por una propia.
              </p>
              <div style={{ display: "grid", gap: 12 }}>
                <label className="campo">
                  <span>Nueva clave *</span>
                  <input
                    type="password"
                    value={clave}
                    onChange={(e) => setClave(e.target.value)}
                    placeholder="Mínimo 4 caracteres"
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
            {err && <span style={{ color: "#f87171", fontSize: 13 }}>{err}</span>}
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
    <div className="marca">
      <span className="marca-caja">{(config.nombre || "T").slice(0, 3).toUpperCase()}</span>
      <span>
        <span className="marca-txt">{(config.nombre || "Tecnicoapp").toUpperCase()}</span>
        {!compacto && (
          <>
            <br />
            <span className="marca-sub">{config.tagline || "Gestión de taller"}</span>
          </>
        )}
      </span>
    </div>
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
    items: [{ r: "/datos", l: "Datos", i: <Database size={18} /> }],
  },
];

// Barra inferior móvil: solo lo frecuente; el resto vive en la hamburguesa.
const NAV_INFERIOR = [
  { r: "/", l: "Panel", i: <SquaresFour size={21} /> },
  { r: "/clientes", l: "Clientes", i: <Users size={21} /> },
  { r: "/ordenes", l: "Órdenes", i: <Wrench size={21} /> },
  { r: "/precios", l: "Precios", i: <Tag size={21} /> },
];

function Salir() {
  return (
    <a
      className="nav-item"
      style={{ marginTop: "auto" }}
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
  const [autenticado, setAutenticado] = useState(false);
  const [setupPendiente, setSetupPendiente] = useState(false);
  const [config, setConfig] = useState({ nombre: "Tecnicoapp", tagline: "" });
  const [drawer, setDrawer] = useState(false);

  useEffect(() => {
    api
      .auth()
      .then((r) => {
        setConfig(r.config || config);
        if (r.autenticado) {
          setAutenticado(true);
          setSetupPendiente(!!r.setup_pendiente);
        }
        setListo(true);
      })
      .catch(() => {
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
  if (!autenticado)
    return <Login config={config} alEntrar={(r) => {
      setConfig(r.config || config);
      setAutenticado(true);
      setSetupPendiente(!!r.setup_pendiente);
    }} />;
  if (setupPendiente)
    return (
      <Setup
        config={config}
        alCompletar={(cfg) => {
          setConfig(cfg || config);
          setSetupPendiente(false);
        }}
      />
    );

  const activa = (r) => (r === "/" ? ruta === "/" : ruta.startsWith(r));

  let pantalla;
  if (ruta.startsWith("/clientes/")) {
    pantalla = <ClienteDetalle id={ruta.split("/")[2]} />;
  } else if (ruta.startsWith("/clientes")) {
    pantalla = <ClientesLista />;
  } else if (ruta.startsWith("/ordenes/nueva")) {
    const params = new URLSearchParams(ruta.split("?")[1] || "");
    pantalla = <OrdenNueva clienteInicial={params.get("cliente") || ""} />;
  } else if (ruta.startsWith("/ordenes/")) {
    pantalla = <OrdenDetalle id={ruta.split("/")[2]} />;
  } else if (ruta.startsWith("/ordenes")) {
    pantalla = <OrdenesLista />;
  } else if (ruta.startsWith("/presupuestos/nueva")) {
    pantalla = <PresupuestoNueva />;
  } else if (ruta.startsWith("/presupuestos/")) {
    pantalla = <PresupuestoDetalle id={ruta.split("/")[2]} />;
  } else if (ruta.startsWith("/presupuestos")) {
    pantalla = <PresupuestosLista />;
  } else if (ruta.startsWith("/tickets")) {
    pantalla = <Tickets />;
  } else if (ruta.startsWith("/retiros")) {
    pantalla = <Retiros />;
  } else if (ruta.startsWith("/precios")) {
    pantalla = <Precios />;
  } else if (ruta.startsWith("/datos")) {
    pantalla = <Datos />;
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
        {SECCIONES.map((s) => (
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
        <Salir />
      </aside>

      {/* topbar móvil + hamburguesa */}
      <div className="topbar-movil">
        <Logo config={config} compacto />
        <button
          className={`btn-burger${drawer ? " abierto" : ""}`}
          onClick={() => setDrawer((v) => !v)}
          aria-label={drawer ? "Cerrar menú" : "Abrir menú"}
          aria-expanded={drawer}
        >
          {drawer ? <X size={20} weight="bold" /> : <List size={20} weight="bold" />}
        </button>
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
        {SECCIONES.map((s) => (
          <div key={s.grupo}>
            <div className="nav-seccion">{s.grupo}</div>
            {s.items.map((it) => (
              <a
                key={it.r}
                className={`nav-item${activa(it.r) ? " activo" : ""}`}
                onClick={() => ir(it.r)}
              >
                {it.i} {it.l}
              </a>
            ))}
          </div>
        ))}
        <Salir />
      </aside>

      <main className="contenido">{pantalla}</main>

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
