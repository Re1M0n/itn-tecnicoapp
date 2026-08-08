"""saas.py — Capa multi-tenant de ITN Tecnicoapp SaaS.

Cada negocio (tenant) tiene su propia base SQLite separada en
`data/tenants/<slug>/itn.db`, su propia clave de admin y su propia URL:

    https://<slug>.<dominio>   → el negocio entra y usa su app con sus datos
    https://<dominio>          → panel del superadmin (crea/edita negocios)

El superadmin se configura con variables de entorno:

    ITN_SUPERADMIN        usuario del superadmin (default: superadmin)
    ITN_SUPERADMIN_CLAVE  clave (si queda vacía, el panel queda desactivado
                          y la app se comporta como instalación única)
    ITN_DOMAIN            dominio base (default: tec-app.itn.com.ar)

El registro de tenants vive en `data/saas.db` (tabla `tenants`). El login de
cada tenant es `admin` + su propia clave (igual que una instalación
standalone, y puede cambiarla desde el panel Datos de su app).
"""

from __future__ import annotations

import datetime
import hmac
import os
import re
import sqlite3
import time

from database import CARPETA_DATOS, DB
from model import ahora

RUTA_SAAS = CARPETA_DATOS / "saas.db"
CARPETA_TENANTS = CARPETA_DATOS / "tenants"
DOMINIO = os.environ.get("ITN_DOMAIN", "tec-app.itn.com.ar").strip().lower()
SUPERADMIN_USUARIO = os.environ.get("ITN_SUPERADMIN", "superadmin").strip()
SUPERADMIN_CLAVE = os.environ.get("ITN_SUPERADMIN_CLAVE", "").strip()

_TENANTS_DDL = """
CREATE TABLE IF NOT EXISTS tenants (
    id TEXT PRIMARY KEY,
    slug TEXT NOT NULL UNIQUE,
    nombre TEXT NOT NULL,
    email TEXT DEFAULT '',
    usuario TEXT DEFAULT 'admin',
    activo INTEGER DEFAULT 1,
    creado TEXT DEFAULT '',
    precio REAL DEFAULT 0,
    desde TEXT DEFAULT '',
    telefono TEXT DEFAULT ''
);
"""

# Pagos que el superadmin registra de cada negocio. La deuda se calcula sola:
# meses calendario desde `desde` × precio mensual − total de pagos.
_PAGOS_DDL = """
CREATE TABLE IF NOT EXISTS pagos (
    id TEXT PRIMARY KEY,
    tid TEXT NOT NULL,
    monto REAL NOT NULL,
    fecha TEXT DEFAULT '',
    nota TEXT DEFAULT ''
);
"""

# Recordatorios de deuda enviados por el superadmin (canal: whatsapp | email).
# Solo se guarda el evento; el envío lo concreta el superadmin (WhatsApp con
# el link wa.me, email por SMTP o abriendo su cliente de correo).
_RECORDATORIOS_DDL = """
CREATE TABLE IF NOT EXISTS recordatorios (
    id TEXT PRIMARY KEY,
    tid TEXT NOT NULL,
    canal TEXT NOT NULL,
    deuda REAL DEFAULT 0,
    fecha TEXT DEFAULT '',
    mensaje TEXT DEFAULT ''
);
"""

# Auditoría del SaaS: quién hizo qué y desde dónde. La registra el superadmin
# (logins de negocios, resets de clave, pagos, anulaciones, respaldos) y el
# panel la muestra como historial de actividad.
_EVENTOS_DDL = """
CREATE TABLE IF NOT EXISTS eventos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha TEXT NOT NULL,
    tipo TEXT NOT NULL,
    tenant TEXT DEFAULT '',
    detalle TEXT DEFAULT '',
    ip TEXT DEFAULT ''
);
"""


def modo_activo() -> bool:
    """El modo SaaS está activo si el superadmin definió su clave."""
    return bool(SUPERADMIN_CLAVE)


def verificar_superadmin(usuario: str, clave: str) -> bool:
    """Valida credenciales del superadmin (comparación de tiempo constante)."""
    if not modo_activo():
        return False
    return hmac.compare_digest((usuario or "").strip(), SUPERADMIN_USUARIO) and hmac.compare_digest(
        clave or "", SUPERADMIN_CLAVE
    )


def _conn() -> sqlite3.Connection:
    RUTA_SAAS.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(RUTA_SAAS)
    c.row_factory = sqlite3.Row
    c.execute(_TENANTS_DDL)
    c.execute(_PAGOS_DDL)
    c.execute(_RECORDATORIOS_DDL)
    c.execute(_EVENTOS_DDL)
    # Migración: columnas nuevas en bases saas.db ya creadas.
    columnas = {r["name"] for r in c.execute("PRAGMA table_info(tenants)")}
    for nombre, ddl in (
        ("precio", "REAL DEFAULT 0"),
        ("desde", "TEXT DEFAULT ''"),
        ("telefono", "TEXT DEFAULT ''"),
    ):
        if nombre not in columnas:
            c.execute(f"ALTER TABLE tenants ADD COLUMN {nombre} {ddl}")
    c.commit()
    return c


def registrar_evento(tipo: str, detalle: str = "", tenant: str = "", ip: str = "") -> None:
    """Registra una actividad en la auditoría del SaaS (login, reset de clave,
    pago, anulación, respaldo…). Sin modo SaaS activo no registra nada."""
    if not modo_activo():
        return
    c = _conn()
    try:
        c.execute(
            "INSERT INTO eventos (fecha, tipo, tenant, detalle, ip) VALUES (?, ?, ?, ?, ?)",
            (ahora(), (tipo or "").strip(), (tenant or "").strip(), (detalle or "").strip(), (ip or "").strip()),
        )
        c.commit()
    finally:
        c.close()


def ultimos_eventos(n: int = 50) -> list:
    """Últimas actividades de la auditoría, de la más reciente a la más vieja."""
    c = _conn()
    try:
        n = max(1, min(int(n or 50), 200))
        return [
            dict(r)
            for r in c.execute("SELECT id, fecha, tipo, tenant, detalle, ip FROM eventos ORDER BY id DESC LIMIT ?", (n,))
        ]
    finally:
        c.close()


# Umbral de la ventana visible: 3 o más ingresos fallidos desde la misma IP
# se consideran «repetidos» (posible fuerza bruta o prueba de claves).
_UMBRAL_FALLIDOS = 3


def eventos_con_fallidos(n: int = 50) -> dict:
    """Últimas actividades + intentos de login fallidos agrupados por IP.

    Devuelve {"eventos": [...], "fallidos_por_ip": [...]}. Cada evento de
    tipo login_fail lleva `repetido: true` cuando su IP acumula 3 o más
    intentos fallidos dentro de la misma ventana, y el listado por IP trae
    el contador, el último intento y qué negocios sufrieron el ataque.
    """
    eventos = ultimos_eventos(n)
    por_ip: dict[str, dict] = {}
    for e in eventos:
        if e["tipo"] == "login_fail" and e["ip"]:
            d = por_ip.setdefault(e["ip"], {"n": 0, "ultimo": "", "tenants": set()})
            d["n"] += 1
            if e["fecha"] > d["ultimo"]:
                d["ultimo"] = e["fecha"]
            if e["tenant"]:
                d["tenants"].add(e["tenant"])
    repetidas = {
        e["id"]
        for e in eventos
        if e["tipo"] == "login_fail" and por_ip.get(e["ip"], {}).get("n", 0) >= _UMBRAL_FALLIDOS
    }
    for e in eventos:
        e["repetido"] = e["id"] in repetidas
    fallidos = [
        {"ip": ip, "n": d["n"], "ultimo": d["ultimo"], "tenants": sorted(d["tenants"])}
        for ip, d in sorted(por_ip.items(), key=lambda kv: (-kv[1]["n"], kv[0]))
    ]
    return {"eventos": eventos, "fallidos_por_ip": fallidos}


def _deuda_tenant(c: sqlite3.Connection, t) -> float:
    """Deuda calculada del tenant (mismo criterio que listar), usando la
    conexión `c` para no abrir otra."""
    total = c.execute(
        "SELECT COALESCE(SUM(monto), 0) AS s FROM pagos WHERE tid = ?", (t["id"],)
    ).fetchone()["s"]
    return max(0.0, round(float(t["precio"]) * _meses_cobrados(t["desde"] or ""), 2) - float(total))


def _moroso(deuda: float, precio: float) -> bool:
    """Moroso: debe más de 2 mensualidades completas (sin plan, nunca)."""
    return precio > 0 and deuda > 2 * precio


def _meses_cobrados(desde: str) -> int:
    """Meses calendario completos entre «desde» (AAAA-MM-DD) y hoy."""
    try:
        anio, mes = (int(x) for x in (desde or "")[:10].split("-")[:2])
    except ValueError:
        return 0
    hoy = datetime.date.today()
    return max(0, (hoy.year - anio) * 12 + (hoy.month - mes))


def _host_sin_puerto(host: str) -> str:
    h = (host or "").strip().lower()
    if ":" in h and not h.startswith("["):
        h = h.rsplit(":", 1)[0]
    return h


def _dominio_sin_puerto() -> str:
    return _host_sin_puerto(DOMINIO)


def es_panel(host: str) -> bool:
    """True si el host es el dominio raíz (el panel del superadmin)."""
    if not modo_activo():
        return False
    h = _host_sin_puerto(host)
    d = _dominio_sin_puerto()
    return h == d or h == f"www.{d}"


def es_subdominio(host: str) -> bool:
    """True si el host termina en .<dominio> (aunque el slug no esté registrado)."""
    if not modo_activo():
        return False
    h = _host_sin_puerto(host)
    return h.endswith("." + _dominio_sin_puerto())


def resolver_tenant(host: str) -> dict | None:
    """Devuelve la fila del tenant si `host` es <slug>.<dominio>, si no None."""
    if not modo_activo():
        return None
    h = _host_sin_puerto(host)
    sufijo = f".{_dominio_sin_puerto()}"
    if not h.endswith(sufijo):
        return None
    slug = h[: -len(sufijo)]
    if not slug or not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,30}", slug):
        return None
    c = _conn()
    try:
        t = c.execute("SELECT * FROM tenants WHERE slug = ?", (slug,)).fetchone()
        return dict(t) if t else None
    finally:
        c.close()


def ruta_tenant(slug: str):
    """Ruta del archivo SQLite propio del tenant."""
    return CARPETA_TENANTS / slug / "itn.db"


def listar() -> list:
    """Tenants con su cuenta: precio mensual, pagos y deuda calculada.

    La deuda = meses desde `desde` × precio − total pagado. Es solo el total
    de cada negocio (para la estadística del superadmin); los datos internos
    de cada uno nunca salen de su propia base.
    """
    c = _conn()
    try:
        filas = [dict(r) for r in c.execute("SELECT * FROM tenants ORDER BY creado DESC, id DESC")]
        pagos = {}
        for r in c.execute("SELECT tid, SUM(monto) AS m, COUNT(*) AS n, MAX(fecha) AS f FROM pagos GROUP BY tid"):
            pagos[r["tid"]] = {"total": r["m"] or 0.0, "n": r["n"] or 0, "ultimo": r["f"] or ""}
        recordatorios = {}
        for r in c.execute("SELECT tid, COUNT(*) AS n, MAX(fecha) AS f FROM recordatorios GROUP BY tid"):
            recordatorios[r["tid"]] = {"n": r["n"] or 0, "ultimo": r["f"] or ""}
        for t in filas:
            p = pagos.get(t["id"], {"total": 0.0, "n": 0, "ultimo": ""})
            rc = recordatorios.get(t["id"], {"n": 0, "ultimo": ""})
            t["telefono"] = t.get("telefono") or ""
            t["precio"] = round(float(t.get("precio") or 0), 2)
            t["desde"] = t.get("desde") or ""
            t["pagos_total"] = round(p["total"], 2)
            t["pagos_n"] = p["n"]
            t["ultimo_pago"] = p["ultimo"]
            t["recordatorios_n"] = rc["n"]
            t["ultimo_recordatorio"] = rc["ultimo"]
            t["deuda"] = max(0.0, round(t["precio"] * _meses_cobrados(t["desde"]), 2) - t["pagos_total"])
            # Moroso: debe más de 2 mensualidades completas (sin plan configurado, nunca).
            t["meses_deuda"] = round(t["deuda"] / t["precio"], 1) if t["precio"] > 0 else 0.0
            t["moroso"] = _moroso(t["deuda"], t["precio"])
        return filas
    finally:
        c.close()


def guardar_precio(tid: str, precio=None, desde=None) -> dict | None:
    """Actualiza el precio mensual y/o la fecha desde la que se cobra."""
    c = _conn()
    try:
        t = c.execute("SELECT * FROM tenants WHERE id = ?", (tid,)).fetchone()
        if not t:
            return None
        cambios = []
        if precio is not None:
            try:
                p = float(precio or 0)
            except (TypeError, ValueError):
                raise ValueError("Precio mensual inválido.")
            if p < 0:
                raise ValueError("El precio mensual no puede ser negativo.")
            cambios.append(("precio", p))
        if desde is not None:
            d = (desde or "").strip()
            try:
                datetime.date.fromisoformat(d)
            except ValueError:
                raise ValueError("Fecha de inicio inválida (formato AAAA-MM-DD).")
            cambios.append(("desde", d))
        if cambios:
            sets = ", ".join(f"{k} = ?" for k, _ in cambios)
            c.execute(f"UPDATE tenants SET {sets} WHERE id = ?", [v for _, v in cambios] + [tid])
            c.commit()
        return dict(c.execute("SELECT * FROM tenants WHERE id = ?", (tid,)).fetchone())
    finally:
        c.close()


def registrar_pago(tid: str, monto: float, nota: str = "") -> dict | None:
    """Registra un pago del negocio. Devuelve el pago creado, o None si el
    negocio no existe."""
    c = _conn()
    try:
        if not c.execute("SELECT 1 FROM tenants WHERE id = ?", (tid,)).fetchone():
            return None
        m = float(monto or 0)
        if m <= 0:
            raise ValueError("El monto del pago debe ser mayor a cero.")
        fila = c.execute("SELECT MAX(id) AS m FROM pagos").fetchone()
        n = 0
        if fila and fila["m"]:
            try:
                n = int(str(fila["m"]).split("-")[-1])
            except ValueError:
                n = 0
        pid = f"P-{n + 1:04d}"
        c.execute(
            "INSERT INTO pagos (id, tid, monto, fecha, nota) VALUES (?, ?, ?, ?, ?)",
            (pid, tid, round(m, 2), ahora(), (nota or "").strip()),
        )
        c.commit()
        return {"id": pid, "tid": tid, "monto": round(m, 2), "fecha": ahora(), "nota": (nota or "").strip()}
    finally:
        c.close()


def pagos_de(tid: str) -> list | None:
    """Pagos del negocio, del más reciente al más viejo. None si no existe."""
    c = _conn()
    try:
        if not c.execute("SELECT 1 FROM tenants WHERE id = ?", (tid,)).fetchone():
            return None
        return [
            dict(r)
            for r in c.execute(
                "SELECT id, monto, fecha, nota FROM pagos WHERE tid = ? ORDER BY fecha DESC, id DESC",
                (tid,),
            )
        ]
    finally:
        c.close()


def recordatorios_de(tid: str) -> list | None:
    """Avisos de deuda del negocio, del más reciente al más viejo. None si no existe."""
    c = _conn()
    try:
        if not c.execute("SELECT 1 FROM tenants WHERE id = ?", (tid,)).fetchone():
            return None
        return [
            dict(r)
            for r in c.execute(
                "SELECT id, canal, deuda, fecha, mensaje FROM recordatorios "
                "WHERE tid = ? ORDER BY fecha DESC, id DESC",
                (tid,),
            )
        ]
    finally:
        c.close()


def anular_pago(tid: str, pid: str) -> dict | None:
    """Borra un pago registrado por error (solo si es de ese negocio).
    Devuelve {"pago": ..., "recordatorio": ...} o None si no existe.

    Si la anulación deja al negocio moroso (deja de estarlo), se registra
    automáticamente un aviso (canal 'auto') para que el superadmin lo revise.
    Es un borrado real: no queda auditoría de la anulación en sí.
    """
    c = _conn()
    try:
        fila = c.execute(
            "SELECT id, monto, fecha, nota FROM pagos WHERE id = ? AND tid = ?", (pid, tid)
        ).fetchone()
        if not fila:
            return None
        t = c.execute("SELECT * FROM tenants WHERE id = ?", (tid,)).fetchone()
        precio = float(t["precio"])
        moroso_antes = _moroso(_deuda_tenant(c, t), precio)
        c.execute("DELETE FROM pagos WHERE id = ? AND tid = ?", (pid, tid))
        deuda = _deuda_tenant(c, t)
        reg = None
        if not moroso_antes and _moroso(deuda, precio):
            # La anulación volvió moroso al negocio: dejar un aviso automático.
            meses = f"{round(deuda / precio, 1):g}".replace(".", ",")
            monto_txt = f"${deuda:,.0f}".replace(",", ".")
            mensaje = (
                f"Aviso automático: la anulación de un pago dejó a {t['nombre']} con más de 2 meses "
                f"de deuda ({monto_txt} — {meses} meses). Revisá el cobro."
            )
            fila_r = c.execute("SELECT MAX(id) AS m FROM recordatorios").fetchone()
            n = 0
            if fila_r and fila_r["m"]:
                try:
                    n = int(str(fila_r["m"]).split("-")[-1])
                except ValueError:
                    n = 0
            rid = f"R-{n + 1:04d}"
            c.execute(
                "INSERT INTO recordatorios (id, tid, canal, deuda, fecha, mensaje) "
                "VALUES (?, ?, 'auto', ?, ?, ?)",
                (rid, tid, round(deuda, 2), ahora(), mensaje),
            )
            reg = {"id": rid, "canal": "auto", "deuda": round(deuda, 2), "fecha": ahora()}
        c.commit()
        return {"pago": dict(fila), "recordatorio": reg}
    finally:
        c.close()


def registrar_recordatorio(tid: str, canal: str, deuda: float = 0.0, mensaje: str = "") -> dict | None:
    """Registra un recordatorio de deuda del negocio. Devuelve el registro, o
    None si el negocio no existe.

    Nota: cuenta el aviso *generado* (link wa.me abierto o correo preparado
    por el superadmin), no una entrega confirmada del canal.
    """
    c = _conn()
    try:
        if not c.execute("SELECT 1 FROM tenants WHERE id = ?", (tid,)).fetchone():
            return None
        fila = c.execute("SELECT MAX(id) AS m FROM recordatorios").fetchone()
        n = 0
        if fila and fila["m"]:
            try:
                n = int(str(fila["m"]).split("-")[-1])
            except ValueError:
                n = 0
        rid = f"R-{n + 1:04d}"
        c.execute(
            "INSERT INTO recordatorios (id, tid, canal, deuda, fecha, mensaje) VALUES (?, ?, ?, ?, ?, ?)",
            (rid, tid, (canal or "").strip(), round(float(deuda or 0), 2), ahora(), (mensaje or "").strip()),
        )
        c.commit()
        return {"id": rid, "tid": tid, "canal": canal, "deuda": round(float(deuda or 0), 2), "fecha": ahora()}
    finally:
        c.close()


def _proximo_id(c: sqlite3.Connection) -> str:
    fila = c.execute("SELECT MAX(id) AS m FROM tenants").fetchone()
    n = 0
    if fila and fila["m"]:
        try:
            n = int(str(fila["m"]).split("-")[-1])
        except ValueError:
            n = 0
    return f"T-{n + 1:04d}"


def crear_tenant(
    slug: str, nombre: str, email: str = "", clave: str = "", precio: float = 0.0, telefono: str = ""
) -> dict:
    """Crea el negocio: carpeta + base SQLite propia con branding y clave admin.

    La base se arma sola (DB() crea el esquema) y se configura con el nombre
    del negocio y la clave del admin (login directo: admin + clave). El cobro
    arranca hoy (`desde`), con el precio mensual que defina el superadmin.
    """
    import config as config_mod

    slug = (slug or "").strip().lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,30}", slug):
        raise ValueError("La URL debe tener entre 2 y 31 caracteres: minúsculas, números y guiones.")
    if not (nombre or "").strip():
        raise ValueError("El nombre del negocio es obligatorio.")
    if len(clave or "") < 4:
        raise ValueError("La clave debe tener al menos 4 caracteres.")
    try:
        precio = float(precio or 0)
    except (TypeError, ValueError):
        raise ValueError("Precio mensual inválido.")
    if precio < 0:
        raise ValueError("El precio mensual no puede ser negativo.")

    c = _conn()
    try:
        if c.execute("SELECT 1 FROM tenants WHERE slug = ?", (slug,)).fetchone():
            raise ValueError("Ya existe un negocio con esa URL.")
        tid = _proximo_id(c)
        ruta = ruta_tenant(slug)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        db = DB(ruta)  # crea el esquema (tablas + config)
        config_mod.guardar_setup(db, nombre.strip(), "", "", clave)  # branding + clave admin
        db.cerrar()
        c.execute(
            "INSERT INTO tenants (id, slug, nombre, email, usuario, activo, creado, precio, desde, telefono) "
            "VALUES (?, ?, ?, ?, 'admin', 1, ?, ?, ?, ?)",
            (
                tid,
                slug,
                nombre.strip(),
                (email or "").strip(),
                ahora(),
                precio,
                datetime.date.today().isoformat(),
                (telefono or "").strip(),
            ),
        )
        c.commit()
        return dict(c.execute("SELECT * FROM tenants WHERE id = ?", (tid,)).fetchone())
    finally:
        c.close()


def estadisticas(slug: str) -> dict:
    """Métricas livianas de un negocio: clientes, órdenes y tamaño de la base.

    Abre la base propia del tenant unos milisegundos (una conexión por tenant
    por listado — deliberado: con decenas de negocios es instantáneo). El kb
    es el tamaño del archivo SQLite, que ya incluye datos, índices e historial.
    """
    ruta = ruta_tenant(slug)
    out = {"clientes": 0, "ordenes": 0, "presupuestos": 0, "kb": 0}
    if not ruta.is_file():
        return out
    out["kb"] = ruta.stat().st_size // 1024
    try:
        db = DB(ruta)
        try:
            for tabla in ("clientes", "ordenes", "presupuestos"):
                out[tabla] = db.uno(f"SELECT COUNT(*) AS n FROM {tabla}")["n"]
        finally:
            db.cerrar()
    except Exception:
        # Una base problemática (corrupta, en uso por un respaldo, schema
        # viejo) no debe tumbar el listado completo del panel: esa fila
        # muestra ceros y el resto de los negocios sigue cargando.
        pass
    return out


# Candidatos de clave trivial para el checklist: la clave del admin de un
# negocio no se puede leer (va hasheada), pero el backend puede probar una
# lista corta y cerrada contra el hash. Nunca es fuerza bruta: son fijos,
# incluyen la identidad del negocio (nombre/slug) y los clásicos.
_CLAVES_DEBILES = ("admin", "1234", "123456", "password", "clave", "demo", "clave123", "12345678")


def _seguridad_tenant(slug: str, nombre: str) -> dict:
    """Checklist de seguridad de un negocio, abriendo su base una sola vez:
    clave por defecto (setup pendiente), clave trivial (contra lista cerrada)
    y antigüedad del último respaldo.
    """
    out = {"clave_defecto": False, "clave_debil": None, "respaldo_dias": None, "respaldo_color": "verde"}
    ruta = ruta_tenant(slug)
    if not ruta.is_file():
        out["respaldo_color"] = "rojo"
        return out
    import config as config_mod

    db = None
    try:
        db = DB(ruta)
        out["clave_defecto"] = config_mod.setup_pendiente(db)
        if not out["clave_defecto"]:
            for c in (nombre, slug) + _CLAVES_DEBILES:
                if config_mod.verificar_login(db, "admin", c):
                    out["clave_debil"] = "rojo" if c in (nombre, slug) else "ambar"
                    break
        backups = db.listar_backups()
        if not backups:
            out["respaldo_dias"] = None
            out["respaldo_color"] = "rojo"
        else:
            dias = max(0, int((time.time() - backups[0].stat().st_mtime) // 86400))
            out["respaldo_dias"] = dias
            out["respaldo_color"] = "verde" if dias <= 7 else "ambar"
    except Exception:
        # Base problemática (corrupta, en uso por un respaldo…): no tumba el
        # checklist, esa fila queda marcada en rojo y el resto sigue cargando.
        out["respaldo_color"] = "rojo"
        return out
    finally:
        if db is not None:
            try:
                db.cerrar()
            except Exception:
                pass
    return out


def seguridad_tenants() -> list:
    """Checklist de seguridad por negocio (clave y respaldos)."""
    return [
        {**t, **_seguridad_tenant(t["slug"], t["nombre"])}
        for t in listar()
    ]


def actualizar_tenant(tid: str, activo=None, nombre=None, email=None, clave=None, telefono=None) -> dict | None:
    """Actualiza nombre/email, activa/desactiva o resetea la clave del admin.

    `clave` (si viene) reemplaza la clave del admin del tenant: sirve para
    recuperar un negocio cuyo dueño la perdió (el usuario siempre es 'admin').
    """
    import config as config_mod

    c = _conn()
    try:
        t = c.execute("SELECT * FROM tenants WHERE id = ?", (tid,)).fetchone()
        if not t:
            return None
        cambios = {}
        if activo is not None:
            cambios["activo"] = 1 if activo else 0
        if nombre is not None:
            cambios["nombre"] = (nombre or "").strip()
        if email is not None:
            cambios["email"] = (email or "").strip()
        if telefono is not None:
            cambios["telefono"] = (telefono or "").strip()
        if clave is not None:
            if len(clave or "") < 4:
                raise ValueError("La clave debe tener al menos 4 caracteres.")
            ruta = ruta_tenant(t["slug"])
            ruta.parent.mkdir(parents=True, exist_ok=True)
            db = DB(ruta)
            config_mod.cambiar_clave(db, clave)
            db.cerrar()
        if cambios:
            sets = ", ".join(f"{k} = ?" for k in cambios)
            c.execute(f"UPDATE tenants SET {sets} WHERE id = ?", list(cambios.values()) + [tid])
            c.commit()
        return dict(c.execute("SELECT * FROM tenants WHERE id = ?", (tid,)).fetchone())
    finally:
        c.close()
