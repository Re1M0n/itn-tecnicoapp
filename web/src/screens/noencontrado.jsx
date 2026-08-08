import { MagnifyingGlass, House } from "@phosphor-icons/react";
import { Registro } from "./registro.jsx";

function dominioRaiz() {
  // Saca el primer subdominio: inexistente.localhost:8080 → localhost:8080,
  // inexistente.tec-app.itn.com.ar → tec-app.itn.com.ar.
  const host = window.location.host || "";
  const partes = host.split(".");
  // Una IP no tiene dominio que recortar.
  if (partes.every((p) => /^\d+$/.test(p))) return host;
  // Se recorta solo con subdominio real (≥3 etiquetas) o con puerto
  // (sub.localhost:8080); un host de 2 etiquetas sin puerto (ej. un dominio
  // ajeno) se deja tal cual para no navegar a una raíz inexistente.
  if (partes.length > 2 || (partes.length === 2 && host.includes(":"))) {
    return partes.slice(1).join(".");
  }
  return host;
}

// El subdominio elegido: lo que está delante de .<dominio raíz>.
function slugDelHost() {
  const host = (window.location.host || "").toLowerCase();
  const raiz = dominioRaiz().toLowerCase();
  if (!raiz || host.length <= raiz.length + 1) return "";
  if (host.endsWith("." + raiz)) return host.slice(0, host.length - raiz.length - 1);
  return "";
}

export function NoEncontrado() {
  const irAlInicio = () => {
    window.location.href = `${window.location.protocol}//${dominioRaiz()}`;
  };
  const slug = slugDelHost();

  return (
    <div
      className="login"
      style={{ placeItems: "start center", overflowY: "auto", padding: "24px 14px" }}
    >
      <div style={{ display: "flex", flexDirection: "column", gap: 18, alignItems: "center", width: "100%" }}>
        <div className="login-caja" style={{ maxWidth: 470 }}>
          <section className="panel">
            <div className="panel-cab">
              <span>
                <span className="marca-txt" style={{ display: "block" }}>
                  TECNICOAPP · SAAS
                </span>
                <span className="marca-sub">Dirección no registrada</span>
              </span>
            </div>
            <div className="panel-cuerpo" style={{ textAlign: "center", padding: "30px 22px 26px" }}>
              <div style={{ color: "var(--acento)", display: "flex", justifyContent: "center" }}>
                <MagnifyingGlass size={46} weight="duotone" />
              </div>
              <h2 style={{ margin: "14px 0 8px", fontSize: 20 }}>Negocio no encontrado</h2>
              <p className="dim" style={{ margin: 0, lineHeight: 1.7 }}>
                No existe ningún negocio en esta dirección. Revisá que la URL esté bien
                escrita o pedísela a quien te la compartió.
              </p>
              <p className="dim mono" style={{ margin: "14px 0 22px", fontSize: 12.5 }}>
                {window.location.host}
              </p>
              <button
                className="btn btn-primario"
                onClick={irAlInicio}
                style={{ justifyContent: "center", width: "100%" }}
              >
                <House size={16} /> Ir al dominio principal
              </button>
            </div>
          </section>
        </div>
        {slug && <Registro slugInicial={slug} dominio={dominioRaiz()} enSubdominio />}
      </div>
    </div>
  );
}
