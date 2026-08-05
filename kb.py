"""kb.py — Knowledge base compartida (web y CLI).

Los archivos viven en `data/knowledge/` (gitignored). Este módulo centraliza:

  · rutas seguras (sin escapes ../)
  · listado de carpetas y archivos
  · carpetas de CLIENTE: cada cliente de la base tiene su carpeta
    `C001 — Nombre` en la raíz, con un marcador oculto `.cliente_id`
    dentro. Si el cliente se renombra, la carpeta se renombra; si se
    borra, la carpeta se borra.

La web (servidor.py) y la CLI (app.py) usan estas funciones para que la
Knowledge base quede siempre sincronizada con el padrón de clientes.
"""

from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path

from database import CARPETA_DATOS

CARPETA_KB = CARPETA_DATOS / "knowledge"
KB_MAX_ARCHIVO = 50 * 1024 * 1024  # 50 MB por archivo

# Marcador que identifica una carpeta de cliente dentro de la KB.
_MARCADOR = ".cliente_id"
# Caracteres que no se pueden usar en nombres de archivo/carpeta en Windows.
_NO_ARCHIVO = set('\\/:*?"<>|')
# Nombres reservados de Windows (CON, NUL, AUX, PRN, COM1..9, LPT1..9).
_RESERVADOS = {"CON", "NUL", "AUX", "PRN"} | {f"COM{i}" for i in range(1, 10)} | {f"LPT{i}" for i in range(1, 10)}


# ------------------------------------------------------------- rutas -------
def ruta_kb(ruta: str = "") -> Path:
    """Resuelve una ruta relativa dentro de data/knowledge, sin escapes (..)."""
    limpia = (ruta or "").replace("\\", "/").strip("/")
    partes = [p for p in limpia.split("/") if p and p not in (".", "..")]
    base = CARPETA_KB.resolve()
    cand = (base.joinpath(*partes)).resolve() if partes else base
    if not cand.is_relative_to(base):
        raise ValueError("Ruta no válida.")
    return cand


def _nombre_limpio(nombre: str) -> str:
    """Quita caracteres prohibidos y recorta el nombre para el filesystem."""
    limpio = "".join(c for c in nombre if c not in _NO_ARCHIVO).strip().strip(".")
    limpio = (limpio or "sin nombre")[:80]
    # Los nombres reservados de Windows (CON, NUL…) no sirven como carpeta.
    raiz = limpio.split(".", 1)[0].upper()
    if raiz in _RESERVADOS:
        limpio = "_" + limpio
    return limpio


def _nom_carpeta_cliente(cid: str, nombre: str) -> str:
    """Nombre visible de la carpeta de un cliente: `C001 — Nombre`."""
    return f"{cid} — {_nombre_limpio(nombre)}"


def _indice_por_marcador(carpetas: list[Path]) -> dict[str, Path]:
    """Carpeta de cliente -> cid, leyendo los marcadores una sola vez."""
    indice = {}
    for c in carpetas:
        try:
            cid = c.joinpath(_MARCADOR).read_text(encoding="utf-8").strip()
        except OSError:
            continue
        if cid:
            indice[cid] = c
    return indice


def _carpeta_por_marcador(carpetas: list[Path], cid: str) -> Path | None:
    return _indice_por_marcador(carpetas).get(cid)


# ----------------------------------------------------------- clientes -----
def carpeta_cliente(db, cid: str, indice: dict[str, Path] | None = None) -> tuple[Path, str]:
    """Asegura la carpeta de un cliente. Devuelve (ruta, estado) donde
    estado ∈ {"creada", "renombrada", "existente", "error"}.

    `indice` (opcional) es el diccionario de `_indice_por_marcador` para no
    releer todos los marcadores por cada cliente.

    Nunca borra contenido: si el nombre visible choca con otra carpeta,
    deja la existente como está y lo informa en el estado.
    """
    cliente = db.cliente(cid)
    if not cliente:
        raise ValueError(f"Cliente {cid} no encontrado.")
    base = ruta_kb("")
    base.mkdir(parents=True, exist_ok=True)
    nombre = cliente["nombre"] or cid
    encontrada = (indice or {}).get(cid) or _carpeta_por_marcador(list(base.iterdir()), cid)
    if encontrada:
        # Si el nombre cambió, renombramos para que el nombre visible quede al día.
        destino = base / _nom_carpeta_cliente(cid, nombre)
        if encontrada != destino:
            if destino.exists():
                # Otra carpeta ocupa ese nombre: no tocamos nada (ni borramos).
                return encontrada, "error"
            encontrada.rename(destino)
            return destino, "renombrada"
        return encontrada, "existente"
    try:
        destino = base / _nom_carpeta_cliente(cid, nombre)
        if destino.exists():
            # Colisión con una carpeta manual: no la pisamos, la vinculamos.
            destino.joinpath(_MARCADOR).write_text(cid, encoding="utf-8")
            return destino, "existente"
        destino.mkdir(parents=True, exist_ok=False)
        destino.joinpath(_MARCADOR).write_text(cid, encoding="utf-8")
        return destino, "creada"
    except OSError:
        return base, "error"


def sincronizar_carpetas_cliente(db) -> tuple[int, list[str]]:
    """Crea/renombra las carpetas que falten para todos los clientes.

    Devuelve (creadas_o_renombradas, errores) — los errores se reportan
    en vez de tragarse, para que la garantía "todo cliente tiene carpeta"
    no se rompa en silencio.
    """
    base = ruta_kb("")
    base.mkdir(parents=True, exist_ok=True)
    indice = _indice_por_marcador(list(base.iterdir()))
    hechas = 0
    errores = []
    for c in db.clientes_buscar():
        try:
            _, estado = carpeta_cliente(db, c["id"], indice)
        except Exception as e:  # noqa: BLE001 — reportamos y seguimos
            errores.append(f"{c['id']} ({c['nombre']}): {e}")
            continue
        if estado in ("creada", "renombrada"):
            hechas += 1
            indice[c["id"]] = base / _nom_carpeta_cliente(c["id"], c["nombre"] or c["id"])
        elif estado == "error":
            errores.append(f"{c['id']} ({c['nombre']}): colisión de nombre de carpeta")
    return hechas, errores


def borrar_carpeta_cliente(db, cid: str) -> bool:
    """Borra la carpeta de un cliente (si existe). Devuelve True si había."""
    base = ruta_kb("")
    if not base.is_dir():
        return False
    encontrada = _carpeta_por_marcador(list(base.iterdir()), cid)
    if not encontrada:
        return False
    shutil.rmtree(encontrada)
    return True


# ----------------------------------------------------------- listado -------
def listar(ruta: str) -> dict:
    d = ruta_kb(ruta)
    if not d.exists():
        # La raíz se crea sola en la primera visita; una subcarpeta
        # inexistente es un error real (lo resuelve cada llamador).
        if not ruta:
            d.mkdir(parents=True, exist_ok=True)
        else:
            raise FileNotFoundError("Carpeta no encontrada.")
    if not d.is_dir():
        raise ValueError("No es una carpeta.")
    carpetas, archivos = [], []
    for p in sorted(d.iterdir(), key=lambda x: x.name.lower()):
        if p.name.startswith("."):
            continue
        rel = p.relative_to(CARPETA_KB).as_posix()
        st = p.stat()
        if p.is_dir():
            marcador = ""
            try:
                marcador = p.joinpath(_MARCADOR).read_text(encoding="utf-8").strip()
            except OSError:
                pass
            carpetas.append({
                "nombre": p.name, "ruta": rel, "tipo": "carpeta",
                "cliente_id": marcador,
            })
        else:
            archivos.append({
                "nombre": p.name, "ruta": rel, "tipo": "archivo",
                "ext": p.suffix.lower().lstrip("."), "kb": st.st_size // 1024,
                "modificado": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
            })
    return {"ruta": (ruta or "").strip("/"), "carpetas": carpetas, "archivos": archivos}
