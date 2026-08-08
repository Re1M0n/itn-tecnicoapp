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
import secrets
import sqlite3
import time

from database import CARPETA_DATOS, DB
from model import ahora

RUTA_SAAS = CARPETA_DATOS / "saas.db"
CARPETA_TENANTS = CARPETA_DATOS / "tenants"
DOMINIO = os.environ.get("ITN_DOMAIN", "tec-app.itn.com.ar").strip().lower()
SUPERADMIN_USUARIO = os.environ.get("ITN_SUPERADMIN", "superadmin").strip()
SUPERADMIN_CLAVE = os.environ.get("ITN_SUPERADMIN_CLAVE", "").strip()

# Hook que setea servidor al arrancar: al detectar una suspensión nueva, se
# intenta mandar el email con el link de pago (si el negocio tiene email y
# hay SMTP). Callable(t, deuda) -> dict. Acá queda en None para que saas.py
# no dependa de servidor (sin circularidad).
ENVIAR_EMAIL_SUSPENSION = None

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
    telefono TEXT DEFAULT '',
    verif_token TEXT DEFAULT '',
    verif_hasta TEXT DEFAULT ''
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

# Configuración del propio SaaS (cómo cobra el superadmin): token de
# MercadoPago y datos de transferencia bancaria. El token nunca sale del
# backend — el panel solo ve si está configurado y sus últimos 4 dígitos.
_CONFIG_SAAS_DDL = """
CREATE TABLE IF NOT EXISTS config_saas (
    clave TEXT PRIMARY KEY,
    valor TEXT DEFAULT ''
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
    c.execute(_CONFIG_SAAS_DDL)
    # Migración: columnas nuevas en bases saas.db ya creadas.
    columnas = {r["name"] for r in c.execute("PRAGMA table_info(tenants)")}
    for nombre, ddl in (
        ("precio", "REAL DEFAULT 0"),
        ("desde", "TEXT DEFAULT ''"),
        ("telefono", "TEXT DEFAULT ''"),
        ("trial_hasta", "TEXT DEFAULT ''"),
        ("trial_avisado", "INTEGER DEFAULT 0"),
        ("susp_avisado", "INTEGER DEFAULT 0"),
        ("verif_token", "TEXT DEFAULT ''"),
        ("verif_hasta", "TEXT DEFAULT ''"),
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


def _en_trial(t) -> bool:
    """True si el negocio está dentro de su período de prueba."""
    hasta = (t.get("trial_hasta") or "").strip()
    return bool(hasta) and hasta >= datetime.date.today().isoformat()


def _trial_dias_restantes(t) -> int:
    """Días que le quedan de prueba al negocio (0 si no está en trial)."""
    hasta = (t.get("trial_hasta") or "").strip()
    try:
        return max(0, (datetime.date.fromisoformat(hasta) - datetime.date.today()).days)
    except ValueError:
        return 0


def _trial_vencido(t) -> bool:
    """True si la prueba ya venció (tuvo trial y la fecha pasó)."""
    hasta = (t.get("trial_hasta") or "").strip()
    if not hasta or _en_trial(t):
        return False
    try:
        return datetime.date.fromisoformat(hasta) < datetime.date.today()
    except ValueError:
        return False


def suspendido(t) -> bool:
    """True si el negocio quedó cerrado por fin de prueba sin pagar: el trial
    venció y no registró ningún pago. No se borra nada: al registrar el
    primer pago (o al activarle otra prueba) se reactiva solo."""
    if not _trial_vencido(t):
        return False
    c = _conn()
    try:
        n = c.execute(
            "SELECT COALESCE(SUM(monto), 0) AS s FROM pagos WHERE tid = ?", (t["id"],)
        ).fetchone()["s"]
        return float(n) <= 0
    finally:
        c.close()


def _deuda_tenant(c: sqlite3.Connection, t) -> float:
    """Deuda calculada del tenant (mismo criterio que listar), usando la
    conexión `c` para no abrir otra. Durante la prueba, no debe nada."""
    if _en_trial(t):
        return 0.0
    total = c.execute(
        "SELECT COALESCE(SUM(monto), 0) AS s FROM pagos WHERE tid = ?", (t["id"],)
    ).fetchone()["s"]
    return max(0.0, round(float(t["precio"]) * _meses_cobrados(t["desde"] or ""), 2) - float(total))


def _proximo_recordatorio_id(c: sqlite3.Connection) -> str:
    """Próximo id R-XXXX para la tabla recordatorios (sobre la conexión `c`)."""
    fila = c.execute("SELECT MAX(id) AS m FROM recordatorios").fetchone()
    n = 0
    if fila and fila["m"]:
        try:
            n = int(str(fila["m"]).split("-")[-1])
        except ValueError:
            n = 0
    return f"R-{n + 1:04d}"


def _avisar_fin_trial(c: sqlite3.Connection, t) -> dict | None:
    """Bienvenida al cobro: cuando el período de prueba venció (y todavía no
    se avisó), registra un recordatorio automático (canal 'auto') avisando
    que arrancó la facturación, y lo marca como avisado. Devuelve el
    recordatorio creado o None. Usa la conexión `c` (sin abrir otra)."""
    hasta = (t.get("trial_hasta") or "").strip()
    if not hasta or _en_trial(t) or int(t.get("trial_avisado") or 0):
        return None
    deuda = _deuda_tenant(c, t)
    precio = round(float(t.get("precio") or 0), 2)
    monto_txt = f"${precio:,.0f}".replace(",", ".")
    mensaje = f"Aviso automático: terminó el período de prueba de {t['nombre']}. "
    if deuda > 0:
        deuda_txt = f"${deuda:,.0f}".replace(",", ".")
        mensaje += f"Arrancó la facturación de {monto_txt} por mes (deuda actual: {deuda_txt}). "
    else:
        mensaje += f"Arrancó la facturación de {monto_txt} por mes. "
    mensaje += "Bienvenido al cobro: registrá el pago cuando llegue."
    rid = _proximo_recordatorio_id(c)
    c.execute(
        "INSERT INTO recordatorios (id, tid, canal, deuda, fecha, mensaje) "
        "VALUES (?, ?, 'auto', ?, ?, ?)",
        (rid, t["id"], round(deuda, 2), ahora(), mensaje),
    )
    c.execute("UPDATE tenants SET trial_avisado = 1 WHERE id = ?", (t["id"],))
    # Commit antes de registrar el evento: registrar_evento abre otra conexión
    # y no puede escribir mientras esta transacción siga abierta (locked).
    c.commit()
    registrar_evento(
        "trial_fin",
        f"Terminó la prueba de {t['nombre']}: arrancó la facturación.",
        tenant=t["nombre"],
        ip="",
    )
    return {"id": rid, "canal": "auto", "deuda": round(deuda, 2), "fecha": ahora(), "mensaje": mensaje}


def _avisar_suspension(c: sqlite3.Connection, t) -> dict | None:
    """Cierre por fin de prueba: cuando el negocio quedó suspendido (trial
    vencido sin ningún pago) y todavía no se avisó, registra un recordatorio
    automático (canal 'auto') diciéndole cómo reactivar la suscripción, y lo
    marca como avisado. Devuelve el recordatorio creado o None. Usa la
    conexión `c` (sin abrir otra); commitea antes de registrar el evento
    (registrar_evento abre otra conexión y no puede escribir mientras esta
    transacción siga abierta)."""
    if not _trial_vencido(t) or int(t.get("susp_avisado") or 0):
        return None
    # Solo si está realmente suspendido: trial vencido y sin ningún pago.
    total = c.execute(
        "SELECT COALESCE(SUM(monto), 0) AS s FROM pagos WHERE tid = ?", (t["id"],)
    ).fetchone()["s"]
    if float(total or 0) > 0:
        return None
    deuda = _deuda_tenant(c, t)
    mensaje = f"Aviso automático: terminó el período de prueba de {t['nombre']} y, como no se registró ningún pago, "
    if deuda > 0:
        deuda_txt = f"${deuda:,.0f}".replace(",", ".")
        mensaje += f"el negocio quedó suspendido. Activá la suscripción pagando la deuda de {deuda_txt} "
        mensaje += "por transferencia o con el link de pago desde la pantalla de tu cuenta."
    else:
        mensaje += "el negocio quedó suspendido. Activá la suscripción desde la pantalla de tu cuenta "
        mensaje += "(transferencia o link de pago) o contactá a tu proveedor."
    rid = _proximo_recordatorio_id(c)
    c.execute(
        "INSERT INTO recordatorios (id, tid, canal, deuda, fecha, mensaje) "
        "VALUES (?, ?, 'auto', ?, ?, ?)",
        (rid, t["id"], round(deuda, 2), ahora(), mensaje),
    )
    c.execute("UPDATE tenants SET susp_avisado = 1 WHERE id = ?", (t["id"],))
    c.commit()
    registrar_evento(
        "suspension",
        f"La prueba de {t['nombre']} venció sin pagos: quedó suspendido.",
        tenant=t["nombre"],
        ip="",
    )
    # Email automático con el link de pago (una sola vez, junto al aviso).
    # El hook lo setea servidor; si falla o no hay SMTP/email, no rompe nada.
    if ENVIAR_EMAIL_SUSPENSION:
        try:
            ENVIAR_EMAIL_SUSPENSION(t, deuda)
        except Exception:
            pass
    return {"id": rid, "canal": "auto", "deuda": round(deuda, 2), "fecha": ahora(), "mensaje": mensaje}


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


def por_slug(slug: str) -> dict | None:
    """Fila del tenant por su slug (incluye el token de verificación: es un
    uso interno, para reenvío del link o chequeos del backend)."""
    c = _conn()
    try:
        t = c.execute("SELECT * FROM tenants WHERE slug = ?", ((slug or "").strip().lower(),)).fetchone()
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
            t["verif_pendiente"] = verif_pendiente(t)
            t.pop("verif_token", None)
            t.pop("verif_hasta", None)
            p = pagos.get(t["id"], {"total": 0.0, "n": 0, "ultimo": ""})
            rc = recordatorios.get(t["id"], {"n": 0, "ultimo": ""})
            t["telefono"] = t.get("telefono") or ""
            # Cerrado por fin de prueba sin pagar: el negocio no puede entrar
            # hasta registrar su primer pago (o una nueva prueba). No se borra.
            t["suspendido"] = _trial_vencido(t) and p["total"] <= 0
            t["precio"] = round(float(t.get("precio") or 0), 2)
            t["desde"] = t.get("desde") or ""
            t["pagos_total"] = round(p["total"], 2)
            t["pagos_n"] = p["n"]
            t["ultimo_pago"] = p["ultimo"]
            t["recordatorios_n"] = rc["n"]
            t["ultimo_recordatorio"] = rc["ultimo"]
            # Período de prueba: mientras dura, el negocio no debe nada y el
            # cobro arranca recién al terminar (desde = fin del trial).
            t["trial_hasta"] = t.get("trial_hasta") or ""
            t["en_trial"] = _en_trial(t)
            t["trial_dias_restantes"] = _trial_dias_restantes(t) if t["en_trial"] else 0
            t["deuda"] = (
                0.0
                if t["en_trial"]
                else max(0.0, round(t["precio"] * _meses_cobrados(t["desde"]), 2) - t["pagos_total"])
            )
            # Moroso: debe más de 2 mensualidades completas (sin plan configurado, nunca).
            t["meses_deuda"] = round(t["deuda"] / t["precio"], 1) if t["precio"] > 0 else 0.0
            t["moroso"] = False if t["en_trial"] else _moroso(t["deuda"], t["precio"])
            # Al vencer la prueba, registrar una sola vez la bienvenida al cobro
            # y, si quedó suspendido, el aviso de cómo reactivar la suscripción.
            aviso = _avisar_fin_trial(c, t)
            if aviso:
                t["recordatorios_n"] = rc["n"] + 1
                t["ultimo_recordatorio"] = aviso["fecha"]
                t["trial_avisado"] = 1
            aviso_susp = _avisar_suspension(c, t)
            if aviso_susp:
                t["recordatorios_n"] = t["recordatorios_n"] + 1
                t["ultimo_recordatorio"] = aviso_susp["fecha"]
                t["susp_avisado"] = 1
        return filas
    finally:
        c.close()


def estado_cuenta(slug: str) -> dict | None:
    """Estado de cuenta que ve el propio negocio: mensualidad, deuda, trial,
    pagos recientes. None si el slug no existe. Nunca incluye datos de otros
    negocios ni la configuración de cobranza (eso lo arma el endpoint)."""
    c = _conn()
    try:
        t = c.execute("SELECT * FROM tenants WHERE slug = ?", (slug,)).fetchone()
        if not t:
            return None
        t = dict(t)
        t["verif_pendiente"] = verif_pendiente(t)
        t.pop("verif_token", None)
        t.pop("verif_hasta", None)
        t["precio"] = round(float(t.get("precio") or 0), 2)
        t["pagos_total"] = 0.0
        for r in c.execute("SELECT SUM(monto) AS m FROM pagos WHERE tid = ?", (t["id"],)):
            t["pagos_total"] = round(r["m"] or 0.0, 2)
        # Cerrado por fin de prueba sin pagar (se reactiva con el primer pago).
        t["suspendido"] = _trial_vencido(t) and t["pagos_total"] <= 0
        t["trial_hasta"] = t.get("trial_hasta") or ""
        t["en_trial"] = _en_trial(t)
        t["trial_dias_restantes"] = _trial_dias_restantes(t) if t["en_trial"] else 0
        t["deuda"] = (
            0.0
            if t["en_trial"]
            else max(0.0, round(t["precio"] * _meses_cobrados(t["desde"]), 2) - t["pagos_total"])
        )
        t["meses_deuda"] = round(t["deuda"] / t["precio"], 1) if t["precio"] > 0 else 0.0
        t["pagos"] = [
            dict(r)
            for r in c.execute(
                "SELECT id, monto, fecha, nota FROM pagos WHERE tid = ? ORDER BY fecha DESC, id DESC LIMIT 8",
                (t["id"],),
            )
        ]
        # Bienvenida al cobro y, si quedó suspendido, aviso de reactivación:
        # ambos se registran una sola vez al vencer la prueba.
        _avisar_fin_trial(c, t)
        _avisar_suspension(c, t)
        t["avisos"] = [
            dict(r)
            for r in c.execute(
                "SELECT id, canal, deuda, fecha, mensaje FROM recordatorios "
                "WHERE tid = ? AND canal = 'auto' ORDER BY fecha DESC, id DESC LIMIT 3",
                (t["id"],),
            )
        ]
        return t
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
        # El pago reactiva al negocio: si vuelve a suspenderse en el futuro,
        # el aviso de reactivación debe poder registrarse de nuevo.
        c.execute("UPDATE tenants SET susp_avisado = 0 WHERE id = ?", (tid,))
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
        # dict: los helpers (_deuda_tenant, _en_trial…) usan .get() que un
        # sqlite3.Row no tiene (sin esto, anular un pago tiraba 500).
        t = dict(c.execute("SELECT * FROM tenants WHERE id = ?", (tid,)).fetchone())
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


def validar_clave_compleja(clave: str, contexto: str = "") -> str | None:
    """Devuelve el mensaje de error si la clave no es compleja, o None si pasa.

    Regla compartida con el frontend (api.validarClave): mínimo 8 caracteres,
    al menos una mayúscula, una minúscula, un número y un símbolo; además no
    puede contener el nombre del negocio ni la URL (`contexto`). Se aplica al
    crear un negocio, al resetear la clave y al cambiar la clave del admin.
    """
    clave = clave or ""
    if len(clave) < 8:
        return "La clave debe tener al menos 8 caracteres."
    if not re.search(r"[A-Z]", clave):
        return "La clave debe incluir una letra mayúscula."
    if not re.search(r"[a-z]", clave):
        return "La clave debe incluir una letra minúscula."
    if not re.search(r"[0-9]", clave):
        return "La clave debe incluir un número."
    if not re.search(r"[^A-Za-z0-9]", clave):
        return "La clave debe incluir un símbolo (ej. ! @ # $ %)."
    ctx = [x for x in re.split(r"\s+", (contexto or "").lower()) if len(x) >= 4]
    c = clave.lower()
    if any(x in c for x in ctx):
        return "La clave no puede contener el nombre del negocio ni la URL."
    return None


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
    err = validar_clave_compleja(clave, f"{nombre} {slug}")
    if err:
        raise ValueError(err)
    email = (email or "").strip()
    if email and "@" not in email:
        raise ValueError("El email del dueño no es válido.")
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
            err = validar_clave_compleja(clave, f"{t['nombre']} {t['slug']}")
            if err:
                raise ValueError(err)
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


_TRIALS_VALIDOS = (14,)  # la prueba del SaaS es única: 14 días


def activar_trial(tid: str, dias: int) -> dict | None:
    """Activa el período de prueba de 14 días para el negocio.

    Mientras dura la prueba el negocio no debe nada, y el cobro arranca
    recién al terminar (`desde` se corre al fin del trial). None si el
    negocio no existe; ValueError si los días no son válidos.
    """
    dias = int(dias)
    if dias not in _TRIALS_VALIDOS:
        raise ValueError("La prueba es de 14 días.")
    c = _conn()
    try:
        if not c.execute("SELECT 1 FROM tenants WHERE id = ?", (tid,)).fetchone():
            return None
        hasta = (datetime.date.today() + datetime.timedelta(days=dias)).isoformat()
        c.execute("UPDATE tenants SET trial_hasta = ?, desde = ?, susp_avisado = 0 WHERE id = ?", (hasta, hasta, tid))
        c.commit()
        fila = dict(c.execute("SELECT * FROM tenants WHERE id = ?", (tid,)).fetchone())
        # Campos calculados (igual que listar) para que el panel no recargue mal.
        fila["en_trial"] = True
        fila["trial_dias_restantes"] = dias
        fila["deuda"] = 0.0
        return _sacar_verif(fila)
    finally:
        c.close()


# ------------------------------------------------- verificación de email ----
# El auto-registro crea el negocio en estado «pendiente» (verif_token fijo):
# no puede entrar ni factura hasta confirmar el email con el link que se le
# manda. Recién al verificarse arranca la prueba de 14 días (el cobro, al
# terminar). El superadmin puede verificar a mano si el email no llega.


def verif_pendiente(t) -> bool:
    """True si el negocio está esperando confirmar su email (auto-registro)."""
    return bool((t.get("verif_token") or "").strip())


def _sacar_verif(t: dict) -> dict:
    """Quita los campos internos de verificación de una fila que se expone
    (panel, cuenta del negocio) y deja el flag `verif_pendiente`."""
    t.pop("verif_token", None)
    t.pop("verif_hasta", None)
    t["verif_pendiente"] = False
    return t


def pedir_verificacion(tid: str) -> dict | None:
    """Marca un negocio como pendiente de confirmar email y genera el token
    (vence a las 48 h). None si el negocio no existe."""
    token = secrets.token_urlsafe(24)
    hasta = (datetime.datetime.now() + datetime.timedelta(hours=48)).strftime("%Y-%m-%d %H:%M")
    c = _conn()
    try:
        if not c.execute("SELECT 1 FROM tenants WHERE id = ?", (tid,)).fetchone():
            return None
        c.execute(
            "UPDATE tenants SET verif_token = ?, verif_hasta = ? WHERE id = ?",
            (token, hasta, tid),
        )
        c.commit()
        return {"token": token, "hasta": hasta}
    finally:
        c.close()


def _activar_verificado(c: sqlite3.Connection, t: dict) -> dict:
    """Activa el negocio recién verificado: limpia el token y arranca la
    prueba de 14 días (el cobro corre al fin de la prueba)."""
    trial_hasta = (datetime.date.today() + datetime.timedelta(days=14)).isoformat()
    c.execute(
        "UPDATE tenants SET verif_token = '', verif_hasta = '', trial_hasta = ?, desde = ? WHERE id = ?",
        (trial_hasta, trial_hasta, t["id"]),
    )
    c.commit()
    fila = dict(c.execute("SELECT * FROM tenants WHERE id = ?", (t["id"],)).fetchone())
    fila["en_trial"] = True
    fila["trial_dias_restantes"] = 14
    fila["deuda"] = 0.0
    return fila


def verificar_email(slug: str, token: str) -> dict | None:
    """Confirma el email del auto-registro (link del correo). None si el slug
    no existe, el token no coincide o venció. ValueError si ya estaba
    verificado. Devuelve la fila del tenant ya activado (en trial de 14 días).
    """
    c = _conn()
    try:
        t = c.execute("SELECT * FROM tenants WHERE slug = ?", ((slug or "").strip().lower(),)).fetchone()
        if not t:
            return None
        t = dict(t)
        if not verif_pendiente(t):
            raise ValueError("Este negocio ya está verificado.")
        if not token or not hmac.compare_digest((t.get("verif_token") or ""), token):
            return None
        if (t.get("verif_hasta") or "") and t["verif_hasta"] < ahora():
            return None  # token vencido
        return _activar_verificado(c, t)
    finally:
        c.close()


def verificar_manual(tid: str) -> dict | None:
    """El superadmin confirma el email de un negocio pendiente (sin token,
    para cuando el correo no llega). None si el negocio no existe."""
    c = _conn()
    try:
        t = c.execute("SELECT * FROM tenants WHERE id = ?", (tid,)).fetchone()
        if not t:
            return None
        t = dict(t)
        if not verif_pendiente(t):
            raise ValueError("Este negocio ya está verificado.")
        return _activar_verificado(c, t)
    finally:
        c.close()


# ------------------------------------------------------------- cobranza ----
# Cómo cobra el superadmin las mensualidades: MercadoPago (link de pago con
# webhook que registra el cobro solo) o transferencia bancaria (el superadmin
# comparte los datos y registra el pago cuando llega, botón «Pago»).


def _config_get(c: sqlite3.Connection, clave: str, default: str = "") -> str:
    fila = c.execute("SELECT valor FROM config_saas WHERE clave = ?", (clave,)).fetchone()
    return fila["valor"] if fila else default


def _config_set(c: sqlite3.Connection, clave: str, valor: str) -> None:
    c.execute(
        "INSERT INTO config_saas (clave, valor) VALUES (?, ?) "
        "ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor",
        (clave, (valor or "").strip()),
    )


def guardar_pagos_config(
    tipo: str = "", mp_token: str = "", banco: str = "", cbu: str = "", alias: str = "", titular: str = ""
) -> dict:
    """Guarda la configuración de cobranza del superadmin y la devuelve
    (sin exponer el token: solo si está configurado y sus últimos 4 dígitos).
    El token solo se actualiza si viene con contenido (no se pisa en claro)."""
    c = _conn()
    try:
        _config_set(c, "pagos_tipo", tipo or "")
        if mp_token and str(mp_token).strip():
            _config_set(c, "mp_token", str(mp_token).strip())
        _config_set(c, "banco", banco or "")
        _config_set(c, "cbu", cbu or "")
        _config_set(c, "alias", alias or "")
        _config_set(c, "titular", titular or "")
        c.commit()
    finally:
        c.close()
    return pagos_config()


def pagos_config() -> dict:
    """Configuración actual de cobranza (el token nunca sale en claro)."""
    c = _conn()
    try:
        token = _config_get(c, "mp_token")
        return {
            "tipo": _config_get(c, "pagos_tipo"),
            "mercadopago": {"configurado": bool(token), "token_ultimos": token[-4:] if token else ""},
            "transferencia": {
                "banco": _config_get(c, "banco"),
                "cbu": _config_get(c, "cbu"),
                "alias": _config_get(c, "alias"),
                "titular": _config_get(c, "titular"),
            },
        }
    finally:
        c.close()


def mp_token() -> str:
    """Token de MercadoPago (solo para uso interno del backend, nunca se expone)."""
    c = _conn()
    try:
        return _config_get(c, "mp_token")
    finally:
        c.close()
