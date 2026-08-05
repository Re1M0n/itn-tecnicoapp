import { useEffect, useState } from "react";
import { api, setToken, hayToken } from "./api.js";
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
  List, X,
} from "@phosphor-icons/react";

function Login() {
  const [v, setV] = useState("");
  const [err, setErr] = useState(false);

  const entrar = async (e) => {
    e.preventDefault();
    setToken(v.trim());
    try {
      await api.auth();
      location.reload();
    } catch {
      setToken("");
      setErr(true);
    }
  };

  return (
    <div className="login">
      <form className="login-caja" onSubmit={entrar}>
        <section className="panel">
          <div className="panel-cab">
            <span className="marca">
              <span className="marca-caja">ITN</span>
              <span>
                <span className="marca-txt">TECNICOAPP</span>
                <br />
                <span className="marca-sub">Informatizá tu negocio</span>
              </span>
            </span>
          </div>
          <div className="panel-cuerpo">
            <p className="dim" style={{ margin: 0, fontSize: 13 }}>
              Esta instalación está protegida. Ingresá el token que definió el
              administrador (en <span className="mono">iniciar_web.bat</span> o el comando{" "}
              <span className="mono">--token</span>).
            </p>
            <input
              className="token-input"
              autoFocus
              type="password"
              value={v}
              onChange={(e) => {
                setV(e.target.value);
                setErr(false);
              }}
              placeholder="Token de acceso"
              style={{
                background: "var(--bg)",
                border: `1px solid ${err ? "#f87171" : "var(--borde2)"}`,
                color: "var(--texto)",
                borderRadius: 8,
                padding: "10px 12px",
                fontSize: 15,
              }}
            />
            {err && <span style={{ color: "#f87171", fontSize: 13 }}>Token incorrecto.</span>}
            <button className="btn btn-primario" type="submit" style={{ justifyContent: "center" }}>
              <Lock size={16} /> Entrar
            </button>
          </div>
        </section>
      </form>
    </div>
  );
}

function Logo({ compacto = false }) {
  return (
    <div className="marca">
      <span className="marca-caja">ITN</span>
      <span>
        <span className="marca-txt">TECNICOAPP</span>
        {!compacto && (
          <>
            <br />
            <span className="marca-sub">Informatizá tu negocio</span>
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

export default function App() {
  const ruta = useRuta();
  const [listo, setListo] = useState(false);
  const [requiereToken, setRequiereToken] = useState(false);
  const [drawer, setDrawer] = useState(false);

  useEffect(() => {
    api
      .auth()
      .then((r) => {
        setRequiereToken(r.requiere_token);
        setListo(true);
      })
      .catch(() => {
        // La API rechazó el token guardado: se limpia y se pide de nuevo.
        if (hayToken()) {
          setToken("");
          location.reload();
        } else {
          setRequiereToken(true);
          setListo(true);
        }
      });
  }, []);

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
  if (requiereToken && !hayToken()) return <Login />;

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
        <Logo />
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
      </aside>

      {/* topbar móvil + hamburguesa */}
      <div className="topbar-movil">
        <Logo compacto />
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
          <Logo compacto />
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
