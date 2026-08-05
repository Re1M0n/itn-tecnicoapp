import { useEffect, useState } from "react";
import { api, setToken, hayToken } from "./api.js";
import { useRuta, navegar } from "./router.jsx";
import { Toasts, toast } from "./components.jsx";
import { Dashboard } from "./screens/dashboard.jsx";
import { ClientesLista, ClienteDetalle } from "./screens/clientes.jsx";
import { OrdenesLista, OrdenNueva, OrdenDetalle } from "./screens/ordenes.jsx";
import { Tickets, Retiros } from "./screens/soporte.jsx";
import { Precios } from "./screens/precios.jsx";
import { Datos } from "./screens/datos.jsx";
import {
  SquaresFour, Wrench, Ticket, Truck, Users, Tag, Database, Lock,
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

function Logo() {
  return (
    <div className="marca">
      <span className="marca-caja">ITN</span>
      <span>
        <span className="marca-txt">TECNICOAPP</span>
        <br />
        <span className="marca-sub">Informatizá tu negocio</span>
      </span>
    </div>
  );
}

export default function App() {
  const ruta = useRuta();
  const [listo, setListo] = useState(false);
  const [requiereToken, setRequiereToken] = useState(false);

  useEffect(() => {
    api
      .auth()
      .then((r) => {
        setRequiereToken(r.requiere_token);
        if (r.requiere_token && !hayToken()) {
          setListo(true);
          return;
        }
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

  if (!listo) return null;
  if (requiereToken && !hayToken()) return <Login />;

  const secciones = [
    { grupo: "Operación", items: [
      { r: "/", l: "Panel", i: <SquaresFour size={18} /> },
      { r: "/ordenes", l: "Órdenes", i: <Wrench size={18} /> },
      { r: "/tickets", l: "Tickets", i: <Ticket size={18} /> },
      { r: "/retiros", l: "Retiros", i: <Truck size={18} /> },
    ]},
    { grupo: "Gestión", items: [
      { r: "/clientes", l: "Clientes", i: <Users size={18} /> },
      { r: "/precios", l: "Precios", i: <Tag size={18} /> },
    ]},
    { grupo: "Sistema", items: [
      { r: "/datos", l: "Datos", i: <Database size={18} /> },
    ]},
  ];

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

  const navInferior = [
    { r: "/", l: "Panel", i: <SquaresFour size={21} /> },
    { r: "/ordenes", l: "Órdenes", i: <Wrench size={21} /> },
    { r: "/tickets", l: "Tickets", i: <Ticket size={21} /> },
    { r: "/retiros", l: "Retiros", i: <Truck size={21} /> },
    { r: "/precios", l: "Precios", i: <Tag size={21} /> },
  ];

  return (
    <div className="cuerpo">
      <aside className="lateral">
        <Logo />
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
      </aside>

      <main className="contenido">{pantalla}</main>

      <nav className="nav-inferior">
        {navInferior.map((it) => (
          <a key={it.r} className={activa(it.r) ? "activo" : ""} onClick={() => navegar(it.r)}>
            {it.i} {it.l}
          </a>
        ))}
      </nav>

      <Toasts />
    </div>
  );
}
