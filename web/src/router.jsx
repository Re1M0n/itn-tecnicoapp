import { useEffect, useState } from "react";

// Router por hash (#/ordenes/ORD-0001): cero configuración, funciona servido
// desde cualquier ruta del backend sin reglas de reescritura.
export function useRuta() {
  const [ruta, setRuta] = useState(() => location.hash.slice(1) || "/");
  useEffect(() => {
    const fn = () => setRuta(location.hash.slice(1) || "/");
    window.addEventListener("hashchange", fn);
    return () => window.removeEventListener("hashchange", fn);
  }, []);
  return ruta;
}

export function navegar(ruta) {
  location.hash = ruta;
}
