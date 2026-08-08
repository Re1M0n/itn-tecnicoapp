"""servidor.py — Capa web de ITN Tecnicoapp.

Expone el motor (servicios.py + database.py) como API REST/JSON y sirve la
interfaz web compilada (web/dist) en el mismo proceso. Un solo comando:

    python main.py --web

Acceso:
    local   → http://localhost:8080
    LAN     → http://IP-DE-ESTA-PC:8080   (desde cualquier equipo de la red)
    externo → túnel (Cloudflare Tunnel) documentado en el README

Seguridad: si se define ITN_TOKEN (o se pasa --token), todas las rutas
(excepto la app y /api/auth) exigen el token en el header X-ITN-Token o como
parámetro ?token=. Recomendado al exponerla por internet.
"""

from __future__ import annotations

import html
import json
import os
import re
import secrets
import smtplib
import tempfile
import threading
import time
from contextlib import asynccontextmanager
from datetime import date
from email.message import EmailMessage
from pathlib import Path
from urllib.parse import quote

import config as config_mod
import kb
import precios
import servicios
from database import CARPETA_DATOS, RUTA_DB, DB
from model import ESTADOS_ORDEN, ahora, hoy_iso
from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from pydantic import BaseModel

# ---------------------------------------------------------------- rutas ----
CARPETA_APP = CARPETA_DATOS.parent
DIST = CARPETA_APP / "web" / "dist"

TOKEN = os.environ.get("ITN_TOKEN", "").strip()
_hubo_cambios = False

# Sesiones de login: token de sesión -> {exp, rol}. En memoria, alcanza para
# una app de taller (al reiniciar el servidor se vuelve a entrar).
# rol: 'admin' (un negocio, standalone o tenant del SaaS) | 'superadmin' (SaaS).
SESIONES: dict[str, dict] = {}
_SESION_TTL = 30 * 24 * 3600  # 30 días


def _crear_sesion(rol: str = "admin", tenant: str = "standalone") -> str:
    """Crea una sesión atada a su contexto: el slug del tenant, 'panel' para
    el superadmin o 'standalone' para una instalación única. El contexto se
    valida contra el Host en cada request — así una sesión no sirve en otro
    negocio, ni entre panel y tenants."""
    t = secrets.token_urlsafe(32)
    ahora = time.time()
    SESIONES[t] = {"creada": ahora, "exp": ahora + _SESION_TTL, "rol": rol, "tenant": tenant}
    return t


def _sesion_data(request: Request) -> dict | None:
    t = request.headers.get("x-itn-sesion") or request.query_params.get("sesion")
    if not t:
        return None
    s = SESIONES.get(t)
    if not s:
        return None
    if s["exp"] < time.time():
        SESIONES.pop(t, None)
        return None
    return s


def _sesion_valida(request: Request) -> bool:
    return _sesion_data(request) is not None


def _contexto_esperado(request: Request) -> str:
    """Contexto que debe tener la sesión para este Host: slug del tenant,
    'panel' (dominio raíz del SaaS) o 'standalone'."""
    import saas

    host = request.headers.get("host", "")
    if saas.modo_activo() and saas.es_panel(host):
        return "panel"
    if saas.modo_activo():
        t = saas.resolver_tenant(host)
        if t:
            return t["slug"]
    return "standalone"


def _superadmin_ok(request: Request) -> bool:
    """True solo con una sesión válida de superadmin en el panel (SaaS)."""
    s = _sesion_data(request)
    return bool(s and s.get("rol") == "superadmin" and _contexto_esperado(request) == "panel")


def _ip(request: Request) -> str:
    """IP del cliente, respetando proxies (X-Forwarded-For)."""
    xff = request.headers.get("x-forwarded-for", "")
    if xff:
        return xff.split(",")[0].strip()
    return (request.client.host if request.client else "") or ""


def _purgar_sesiones_tenant(slug: str) -> None:
    """Invalida las sesiones abiertas de un negocio (se usa al resetear la
    clave del admin: las sesiones viejas dejan de valer de inmediato)."""
    for k, s in list(SESIONES.items()):
        if s.get("tenant") == slug:
            SESIONES.pop(k, None)


# ------------------------------------------------------------- modelos -----
class ClienteIn(BaseModel):
    nombre: str
    telefono: str = ""
    email: str = ""
    direccion: str = ""
    tipo: str = "Particular"
    notas: str = ""


class EquipoIn(BaseModel):
    cliente_id: str = ""
    tipo: str = "PC de escritorio"
    marca: str = ""
    modelo: str = ""
    serial: str = ""
    notas: str = ""


class ItemIn(BaseModel):
    descripcion: str
    cantidad: int = 1
    precio_unitario: float = 0.0
    tipo: str = "servicio"  # servicio | repuesto | insumo
    codigo: str = ""
    origen: str = ""  # '' | 'taller' | 'proveedor'
    proveedor: str = ""  # nombre del proveedor si origen == 'proveedor'


class ProveedorIn(BaseModel):
    nombre: str


class OrdenIn(BaseModel):
    cliente_id: str
    equipo_id: str = ""
    modalidad: str = "En taller"
    problema: str = ""
    diagnostico: str = ""
    fecha_prometida: str = ""
    descuento: float = 0.0
    descuento_pct: float = 0.0
    recargo: float = 0.0
    recargo_pct: float = 0.0
    items: list[ItemIn] = []


class OrdenEditarIn(BaseModel):
    """Datos editables de una orden existente (el cliente y el equipo incluidos)."""
    cliente_id: str = ""
    equipo_id: str = ""
    modalidad: str = "En taller"
    problema: str = ""
    diagnostico: str = ""
    fecha_prometida: str = ""


class OrdenCompletaIn(BaseModel):
    """La orden entera en un solo PUT: cabecera, ítems, adelanto y ajuste."""
    cliente_id: str = ""
    equipo_id: str = ""
    modalidad: str = "En taller"
    problema: str = ""
    diagnostico: str = ""
    fecha_prometida: str = ""
    adelanto: float = 0.0
    descuento: float = 0.0
    descuento_pct: float = 0.0
    recargo: float = 0.0
    recargo_pct: float = 0.0
    items: list[ItemIn] = []


class PresupuestoIn(BaseModel):
    cliente_id: str
    equipo_id: str = ""
    modalidad: str = "En taller"
    problema: str = ""
    validez_dias: int = 30
    descuento: float = 0.0
    descuento_pct: float = 0.0
    recargo: float = 0.0
    recargo_pct: float = 0.0
    items: list[ItemIn] = []


class PresupuestoEditarIn(BaseModel):
    """Datos de cabecera editables de un presupuesto existente."""
    cliente_id: str = ""
    equipo_id: str = ""
    modalidad: str = "En taller"
    problema: str = ""
    validez_dias: int = 30


class PresupuestoCompletaIn(BaseModel):
    """El presupuesto entero en un solo PUT: cabecera, ítems y ajuste."""
    cliente_id: str = ""
    equipo_id: str = ""
    modalidad: str = "En taller"
    problema: str = ""
    validez_dias: int = 30
    descuento: float = 0.0
    descuento_pct: float = 0.0
    recargo: float = 0.0
    recargo_pct: float = 0.0
    items: list[ItemIn] = []


class AjusteIn(BaseModel):
    descuento: float = 0.0
    descuento_pct: float = 0.0
    recargo: float = 0.0
    recargo_pct: float = 0.0


class TicketIn(BaseModel):
    cliente_id: str
    asunto: str
    modo: str = "Remoto"
    prioridad: str = "Media"
    descripcion: str = ""
    sesion_remota: str = ""


class TicketCompletaIn(BaseModel):
    """El ticket entero en un solo PUT: cabecera y un avance opcional."""
    cliente_id: str = ""
    asunto: str = ""
    modo: str = "Remoto"
    prioridad: str = "Media"
    descripcion: str = ""
    sesion_remota: str = ""
    avance: str = ""


class RetiroIn(BaseModel):
    cliente_id: str
    orden_id: str = ""
    tipo: str = "Retiro"
    fecha: str = ""
    direccion: str = ""
    descripcion: str = ""


class PrecioIn(BaseModel):
    codigo: str = ""
    descripcion: str
    categoria: str = "General"
    precio: float = 0.0
    unidad: str = "servicio"
    stock: int = -1  # -1 = sin control de inventario; >= 0 = cantidad disponible
    proveedor: str = ""


# ----------------------------------------------------------- auth y db -----
def _token_valido(request: Request) -> bool:
    if request.headers.get("x-itn-token") == TOKEN:
        return True
    return request.query_params.get("token") == TOKEN


def _acceso_ok(request: Request) -> bool:
    """Entra si hay sesión de login válida PARA ESTE HOST (rol admin y contexto
    coincidente: el slug del tenant o 'standalone'; una sesión de superadmin o
    de otro negocio no pasa), o el token maestro de instalación (--token)."""
    s = _sesion_data(request)
    if s and s.get("rol") == "admin" and s.get("tenant") == _contexto_esperado(request):
        return True
    if TOKEN and _token_valido(request):
        return True
    return False


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    # Al apagar el servidor: respaldo automático si hubo escrituras.
    global _hubo_cambios
    if _hubo_cambios and RUTA_DB.exists():
        try:
            db = DB()
            db.hacer_backup()
            db.limpiar_backups(10)
            db.cerrar()
        except Exception:
            pass


app = FastAPI(title="ITN Tecnicoapp API", lifespan=lifespan)


@app.middleware("http")
async def _auth_http(request: Request, call_next):
    p = request.url.path
    abiertas = (
        p == "/"
        or p == "/favicon.ico"
        or p.startswith("/assets/")
        or p.startswith("/api/auth")
        or p.startswith("/api/login")
        or p.startswith("/api/logout")
        # Superadmin (SaaS): los endpoints se protegen por rol de sesión, no
        # por el token maestro (si el server tuviera ITN_TOKEN, el panel no
        # podría operar). auth/login son públicos para poder entrar.
        or p.startswith("/api/superadmin/")
        # Registro público del SaaS: crea un negocio con prueba de 14 días.
        or p.startswith("/api/registro")
        # Negocio cerrado por fin de prueba: ve su pantalla de pago sin sesión.
        or p.startswith("/api/cuenta/bloqueada")
        # Webhook de MercadoPago: MercadoPago lo llama sin sesión; el endpoint
        # valida que haya token y consulta el pago real antes de registrar.
        or p.startswith("/api/pagos/mercadopago/notificacion")
        # De /api/config solo el GET es público (branding del login);
        # cualquier escritura (ej. el acento) exige sesión vía _acceso_ok.
        or (p.startswith("/api/config") and request.method == "GET")
    )
    # El logo es branding público (se muestra en el login), así que el GET
    # queda abierto; el POST exige sesión (lo controla _acceso_ok abajo).
    if p == "/api/logo" and request.method == "GET":
        return await call_next(request)
    if not abiertas and not _acceso_ok(request):
        return JSONResponse(
            {"detalle": "Acceso restringido. Ingresá con tu usuario y clave."},
            status_code=401,
        )
    return await call_next(request)


def get_db(request: Request):
    """Abre la base correcta según el host (SaaS): la del tenant o la local.

    Un tenant desactivado queda bloqueado en TODA la app (login incluido), y
    un subdominio no registrado responde 404 (no cae en la base del panel).
    """
    global _hubo_cambios
    import saas

    host = request.headers.get("host", "")
    t = saas.resolver_tenant(host) if saas.modo_activo() else None
    if t and not t["activo"]:
        raise HTTPException(403, "Este negocio está desactivado. Contactá al administrador.")
    # Fin de prueba sin pagar: el negocio queda cerrado (sin borrar) hasta
    # registrar el pago. /api/auth queda libre para que la app muestre la
    # pantalla de activación de suscripción en vez de un error genérico.
    if t and saas.suspendido(t) and request.url.path != "/api/auth":
        raise HTTPException(403, "Tu período de prueba terminó. Activá tu suscripción para seguir usando la app.")
    if t is None and saas.modo_activo():
        # Subdominio del dominio SaaS sin negocio registrado → 404 (no cae en
        # la base del panel). Hosts ajenos (IP directa, dominio que apunta al
        # server) también 404, salvo loopback para testing/preview local.
        if saas.es_subdominio(host) and not saas.es_panel(host):
            raise HTTPException(404, "No existe un negocio con esa dirección.")
        h = (host or "").strip().lower()
        h = h.split("]")[0].lstrip("[") if h.startswith("[") else h.split(":")[0]
        if not saas.es_panel(host) and h not in ("localhost", "127.0.0.1", "::1"):
            raise HTTPException(404, "Host no reconocido.")
    db = DB(saas.ruta_tenant(t["slug"])) if t else DB()
    if t:
        db.tenant_slug = t["slug"]  # para logos y carpeta de datos del tenant
    try:
        yield db
    finally:
        if db.dirty:
            _hubo_cambios = True
        db.cerrar()


D = Depends(get_db)


# --------------------------------------------------------- serialización ----
def _d(fila) -> dict:
    return dict(fila) if fila else None


def _orden_resumen(db: DB, o):
    d = _d(o)
    d["cliente_nombre"] = db.nombre_cliente(o["cliente_id"])
    d["equipo_txt"] = db.descripcion_equipo(o["equipo_id"]) if o["equipo_id"] else ""
    d["subtotal"] = round(db.subtotal_orden(o["id"]), 2)
    d["total"] = round(db.total_orden(o["id"]), 2)
    d["saldo"] = round(d["total"] - (o["adelanto"] or 0), 2)
    return d


def _presupuesto_resumen(db: DB, p):
    d = _d(p)
    d["cliente_nombre"] = db.nombre_cliente(p["cliente_id"])
    d["equipo_txt"] = db.descripcion_equipo(p["equipo_id"]) if p["equipo_id"] else ""
    d["subtotal"] = round(db.subtotal_presupuesto(p["id"]), 2)
    d["total"] = round(db.total_presupuesto(p["id"]), 2)
    return d


# ---------------------------------------------------------------- rutas ----
class LoginIn(BaseModel):
    usuario: str
    clave: str


class SetupIn(BaseModel):
    nombre: str = ""
    tagline: str | None = None
    telefono: str | None = None
    clave: str = ""  # nueva clave (obligatoria en la primera configuración)


@app.get("/api/logo")
def api_logo(db: DB = D):
    """Sirve el logo del negocio (PNG) si existe (el del tenant en el SaaS)."""
    ruta = config_mod._logo_ruta(db)
    if ruta.is_file():
        return FileResponse(ruta, media_type="image/png", headers={"Cache-Control": "no-cache"})
    return JSONResponse({"detalle": "No hay logo"}, status_code=404)


@app.post("/api/logo")
def api_subir_logo(request: Request, archivo: UploadFile = File(...), db: DB = D):
    """Sube el logo del negocio. Espera un PNG ya reescalado (256x256)."""
    if not _acceso_ok(request):
        raise HTTPException(401, "Ingresá primero.")
    datos = archivo.file.read()
    if not datos:
        raise HTTPException(400, "El archivo está vacío.")
    if len(datos) > config_mod.LOGO_MAX_BYTES:
        raise HTTPException(400, f"El logo supera los {config_mod.LOGO_MAX_BYTES // (1024 * 1024)} MB.")
    # Validación liviana de PNG (firma 89 50 4E 47): el frontend ya reescaló.
    if datos[:8] != b"\x89PNG\r\n\x1a\n":
        raise HTTPException(400, "El logo debe ser un PNG (la app lo convierte al subirlo).")
    config_mod.guardar_logo(datos, db)
    return {"ok": True, "logo": True}


@app.delete("/api/logo")
def api_borrar_logo(request: Request, db: DB = D):
    if not _acceso_ok(request):
        raise HTTPException(401, "Ingresá primero.")
    config_mod.borrar_logo(db)
    return {"ok": True, "logo": False}


@app.get("/api/auth")
def api_auth(request: Request, db: DB = D):
    """Estado de acceso según el host (SaaS): superadmin, tenant o standalone."""
    import saas

    host = request.headers.get("host", "")
    if saas.modo_activo() and saas.es_panel(host):
        return {
            "autenticado": _superadmin_ok(request),
            "modo": "superadmin",
            "requiere_token": False,
            "setup_pendiente": False,
            "config": config_mod.negocio(db),
            "dominio": saas.DOMINIO,
            "servicio": "Tecnicoapp SaaS",
        }
    if saas.modo_activo():
        t_tenant = saas.resolver_tenant(host)
        if t_tenant and saas.verif_pendiente(t_tenant):
            # Auto-registro sin confirmar: la app muestra «verificá tu email»
            # en vez del login (todavía no puede entrar ni facturar).
            return {
                "autenticado": False,
                "modo": "tenant",
                "verif_pendiente": True,
                "requiere_token": False,
                "setup_pendiente": False,
                "config": config_mod.negocio(db),
                "tenant": {"slug": getattr(db, "tenant_slug", "")},
                "servicio": "Tecnicoapp",
            }
        if t_tenant and saas.suspendido(t_tenant):
            # Prueba vencida sin pagar: el negocio está cerrado. La app muestra
            # la pantalla de activación de suscripción (pago) en vez del login.
            return {
                "autenticado": False,
                "modo": "tenant",
                "cuenta_bloqueada": True,
                "verif_pendiente": False,
                "requiere_token": False,
                "setup_pendiente": False,
                "config": config_mod.negocio(db),
                "tenant": {"slug": getattr(db, "tenant_slug", "")},
                "servicio": "Tecnicoapp",
            }
        if t_tenant:
            return {
                "autenticado": _acceso_ok(request),
                "modo": "tenant",
                "requiere_token": bool(TOKEN),
                "setup_pendiente": config_mod.setup_pendiente(db),
                "config": config_mod.negocio(db),
                "tenant": {"slug": getattr(db, "tenant_slug", "")},
                "servicio": "Tecnicoapp",
            }
    return {
        "autenticado": _acceso_ok(request),
        "modo": "standalone",
        "requiere_token": bool(TOKEN),
        "setup_pendiente": config_mod.setup_pendiente(db),
        "config": config_mod.negocio(db),
        "servicio": "Tecnicoapp",
    }


@app.get("/api/config")
def api_config(db: DB = D):
    """Público: nombre/tagline del negocio para la pantalla de login."""
    return config_mod.negocio(db)


class AcentoIn(BaseModel):
    acento: str = ""


class TemaIn(BaseModel):
    tema: str = ""


@app.put("/api/config/acento")
def api_config_acento(entrada: AcentoIn, request: Request, db: DB = D):
    """Guarda el color de acento de la interfaz (preferencia de instalación)."""
    if not _acceso_ok(request):
        raise HTTPException(401, "Ingresá primero.")
    try:
        config_mod.guardar_acento(db, entrada.acento)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"ok": True, "config": config_mod.negocio(db)}


@app.put("/api/config/tema")
def api_config_tema(entrada: TemaIn, request: Request, db: DB = D):
    """Guarda el modo día/noche de la interfaz (preferencia de instalación)."""
    if not _acceso_ok(request):
        raise HTTPException(401, "Ingresá primero.")
    try:
        config_mod.guardar_tema(db, entrada.tema)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"ok": True, "config": config_mod.negocio(db)}


@app.post("/api/login")
def api_login(entrada: LoginIn, request: Request, db: DB = D):
    import saas

    t = saas.resolver_tenant(request.headers.get("host", "")) if saas.modo_activo() else None
    if t and saas.verif_pendiente(t):
        raise HTTPException(403, "Verificá tu email para activar tu negocio: revisá tu casilla o pedí reenviar el link.")
    if not config_mod.verificar_login(db, entrada.usuario, entrada.clave):
        saas.registrar_evento(
            "login_fail",
            f"Intento fallido con «{entrada.usuario}».",
            tenant=t["nombre"] if t else "",
            ip=_ip(request),
        )
        raise HTTPException(401, "Usuario o clave incorrectos.")
    saas.registrar_evento(
        "login_ok",
        f"Ingresó «{entrada.usuario}».",
        tenant=t["nombre"] if t else "panel",
        ip=_ip(request),
    )
    return {
        "ok": True,
        "sesion": _crear_sesion(rol="admin", tenant=t["slug"] if t else "standalone"),
        "setup_pendiente": config_mod.setup_pendiente(db),
        "config": config_mod.negocio(db),
    }


@app.post("/api/logout")
def api_logout(request: Request):
    t = request.headers.get("x-itn-sesion") or request.query_params.get("sesion")
    if t:
        SESIONES.pop(t, None)
    return {"ok": True}


# Anti-abuso del registro público: máximo de auto-registros (y reenvíos de
# link) por IP en una ventana deslizante de una hora. Es en memoria: alcanza
# para frenar bots en un solo proceso, y se puede ajustar con la variable
# ITN_REGISTRO_MAX_POR_HORA (por defecto 5). El panel del superadmin crea
# negocios por otro endpoint y no está afectado.
_REGISTRO_LIMITE_HORA = int(os.environ.get("ITN_REGISTRO_MAX_POR_HORA", "5") or 5)
_REGISTRO_INTENTOS: dict[str, list[float]] = {}
_REGISTRO_LOCK = threading.Lock()


def _registro_bloqueado(ip: str) -> bool:
    """True si la IP ya llegó al límite de registros en la última hora."""
    ahora = time.time()
    with _REGISTRO_LOCK:
        ventana = [t for t in _REGISTRO_INTENTOS.get(ip, []) if ahora - t < 3600]
        _REGISTRO_INTENTOS[ip] = ventana
        return len(ventana) >= _REGISTRO_LIMITE_HORA


def _registro_contar(ip: str) -> None:
    """Registra una acción exitosa de la IP (ventana deslizante de 1 hora)."""
    ahora = time.time()
    with _REGISTRO_LOCK:
        ventana = [t for t in _REGISTRO_INTENTOS.get(ip, []) if ahora - t < 3600]
        ventana.append(ahora)
        _REGISTRO_INTENTOS[ip] = ventana


class RegistroIn(BaseModel):
    slug: str
    nombre: str
    email: str  # obligatorio: a esa casilla va el link de confirmación
    telefono: str = ""
    clave: str


class VerificarIn(BaseModel):
    slug: str
    token: str


class ReenviarIn(BaseModel):
    slug: str


def _link_verificacion(slug: str, token: str) -> str:
    import saas

    return f"https://{slug}.{saas.DOMINIO}/#/verificar?token={token}"


def _enviar_verificacion(slug: str, nombre: str, email: str, token: str) -> bool:
    """Manda el correo con el link de confirmación. False si no hay SMTP."""
    link = _link_verificacion(slug, token)
    asunto = f"Confirmá tu email — {nombre} · Tecnicoapp"
    cuerpo = (
        f"Hola {nombre}:\n\n"
        f"Para activar tu negocio y empezar la prueba gratis de 14 días, "
        f"confirmá tu email entrando a este link:\n\n{link}\n\n"
        "El link vence en 48 horas. Si no lo pediste, ignorá este correo.\n\n"
        "— Tecnicoapp SaaS"
    )
    return _enviar_email(email, asunto, cuerpo)


@app.post("/api/registro")
def api_registro(entrada: RegistroIn, request: Request):
    """Auto-registro público del SaaS: crea el negocio en estado «pendiente».

    El negocio recién se activa (y arranca su prueba de 14 días) cuando el
    dueño confirma el email con el link que se le manda a `entrada.email`.
    Sin SMTP configurado el correo no sale (`enviado` = False) y el
    superadmin puede verificar a mano desde el panel. No usa la base del
    tenant ni crea sesión (todavía no está activo).
    """
    import saas

    if not saas.modo_activo():
        raise HTTPException(404, "El registro no está disponible en esta instalación.")
    if _registro_bloqueado(_ip(request)):
        raise HTTPException(429, "Demasiados registros desde esta IP en la última hora. Esperá un rato e intentá de nuevo.")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", (entrada.email or "").strip()):
        raise HTTPException(400, "El email es obligatorio para registrarte: ahí llega el link de confirmación.")
    try:
        t = saas.crear_tenant(
            entrada.slug, entrada.nombre, entrada.email, entrada.clave, 0.0, entrada.telefono
        )
        v = saas.pedir_verificacion(t["id"])
    except ValueError as e:
        raise HTTPException(400, str(e))
    if not v:
        raise HTTPException(500, "No se pudo registrar el negocio.")
    _registro_contar(_ip(request))
    enviado = _enviar_verificacion(t["slug"], t["nombre"], (entrada.email or "").strip(), v["token"])
    saas.registrar_evento(
        "registro",
        f"Se registró solo «{t['nombre']}» ({t['slug']}) — falta confirmar el email.",
        tenant=t["nombre"],
        ip=_ip(request),
    )
    return {
        "ok": True,
        "pendiente": True,
        "enviado": enviado,
        "slug": t["slug"],
        "url": f"https://{t['slug']}.{saas.DOMINIO}",
    }


@app.post("/api/registro/verificar")
def api_registro_verificar(entrada: VerificarIn, request: Request):
    """Confirma el email con el token del link: activa el negocio y su prueba."""
    import saas

    if not saas.modo_activo():
        raise HTTPException(404, "El registro no está disponible en esta instalación.")
    try:
        t = saas.verificar_email(entrada.slug, entrada.token)
    except ValueError as e:
        raise HTTPException(400, str(e))
    if not t:
        raise HTTPException(400, "El link no es válido o venció. Pedí que te lo reenvíen.")
    saas.registrar_evento(
        "registro_verificado",
        f"«{t['nombre']}» confirmó su email — arrancó la prueba de 14 días.",
        tenant=t["nombre"],
        ip=_ip(request),
    )
    return {
        "ok": True,
        "tenant": {k: t.get(k) for k in ("id", "slug", "nombre", "trial_hasta")},
        "sesion": _crear_sesion(rol="admin", tenant=t["slug"]),
        "url": f"https://{t['slug']}.{saas.DOMINIO}",
    }


@app.post("/api/registro/reenviar")
def api_registro_reenviar(entrada: ReenviarIn, request: Request):
    """Reenvía el link de confirmación a un negocio pendiente (nuevo token)."""
    import saas

    if not saas.modo_activo():
        raise HTTPException(404, "El registro no está disponible en esta instalación.")
    if _registro_bloqueado(_ip(request)):
        raise HTTPException(429, "Demasiadas acciones de registro desde esta IP en la última hora. Esperá un rato e intentá de nuevo.")
    t = saas.por_slug(entrada.slug)
    if not t:
        raise HTTPException(404, "No existe un negocio con esa dirección.")
    if not saas.verif_pendiente(t):
        raise HTTPException(400, "Este negocio ya está verificado.")
    v = saas.pedir_verificacion(t["id"])  # regenera el token (invalida el anterior)
    _registro_contar(_ip(request))
    enviado = _enviar_verificacion(t["slug"], t["nombre"], t["email"], v["token"])
    return {"ok": True, "enviado": enviado}


# ----------------------------------------------------------- superadmin ----
class SuperadminLoginIn(BaseModel):
    usuario: str
    clave: str


class TenantIn(BaseModel):
    slug: str
    nombre: str
    email: str = ""
    clave: str
    precio: float = 0.0  # mensualidad en ARS que cobra el superadmin
    telefono: str = ""  # WhatsApp del dueño (para recordatorios)


class TenantEditarIn(BaseModel):
    activo: bool | None = None
    nombre: str | None = None
    email: str | None = None
    clave: str | None = None  # si viene, resetea la clave del admin del tenant
    precio: float | None = None  # mensualidad en ARS
    desde: str | None = None  # desde cuándo se cobra (AAAA-MM-DD)
    telefono: str | None = None  # WhatsApp del dueño (para recordatorios)


class CerrarSesionesIn(BaseModel):
    todo: bool = False  # True = cerrar todas las sesiones de los negocios
    slug: str | None = None  # si viene, cierra solo las de ese negocio


class PagoIn(BaseModel):
    monto: float
    nota: str = ""


class RecordatorioIn(BaseModel):
    canal: str  # 'whatsapp' | 'email'
    mensaje: str = ""


class TrialIn(BaseModel):
    dias: int  # 14 días de prueba (única duración del SaaS)


class PagosConfigIn(BaseModel):
    tipo: str = ""  # 'mercadopago' | 'transferencia' | ''
    mp_token: str = ""  # token de acceso de MercadoPago (solo se actualiza si viene)
    banco: str = ""
    cbu: str = ""
    alias: str = ""
    titular: str = ""


@app.get("/api/superadmin/auth")
def api_superadmin_auth(request: Request):
    """Estado del panel: si hay sesión de superadmin y el dominio base."""
    import saas

    return {
        "autenticado": _superadmin_ok(request),
        "modo": "superadmin",
        "dominio": saas.DOMINIO,
        "tenant_count": len(saas.listar()) if saas.modo_activo() else 0,
    }


@app.post("/api/superadmin/login")
def api_superadmin_login(entrada: SuperadminLoginIn, request: Request):
    """Entra como superadmin (credenciales por env: ITN_SUPERADMIN*)."""
    import saas

    if not saas.verificar_superadmin(entrada.usuario, entrada.clave):
        saas.registrar_evento(
            "login_fail",
            f"Intento fallido de superadmin con «{entrada.usuario}».",
            tenant="panel",
            ip=_ip(request),
        )
        raise HTTPException(401, "Usuario o clave incorrectos.")
    saas.registrar_evento(
        "login_ok",
        f"Ingresó «{entrada.usuario}» al panel.",
        tenant="panel",
        ip=_ip(request),
    )
    return {"ok": True, "sesion": _crear_sesion(rol="superadmin", tenant="panel")}


@app.post("/api/superadmin/logout")
def api_superadmin_logout(request: Request):
    t = request.headers.get("x-itn-sesion") or request.query_params.get("sesion")
    if t:
        SESIONES.pop(t, None)
    return {"ok": True}


@app.get("/api/superadmin/sesiones")
def api_superadmin_sesiones(request: Request):
    """Sesiones activas de los negocios: cuántas por negocio y desde cuándo."""
    if not _superadmin_ok(request):
        raise HTTPException(401, "Ingresá como superadmin.")
    import saas

    nombres = {t["slug"]: t["nombre"] for t in saas.listar()} if saas.modo_activo() else {}
    ahora = time.time()
    por_negocio: dict[str, dict] = {}
    panel = 0
    for s in SESIONES.values():
        if s.get("rol") == "superadmin":
            panel += 1
            continue
        slug = s.get("tenant") or "standalone"
        d = por_negocio.setdefault(slug, {"n": 0, "creada_min": ahora})
        d["n"] += 1
        creada = s.get("creada") or s.get("exp", ahora) - _SESION_TTL
        d["creada_min"] = min(d["creada_min"], creada)
    negocios = [
        {
            "slug": slug,
            "nombre": nombres.get(slug, slug),
            "n": d["n"],
            "mas_vieja": max(0, int(ahora - d["creada_min"])),  # segundos desde la sesión más vieja
        }
        for slug, d in por_negocio.items()
    ]
    negocios.sort(key=lambda x: -x["mas_vieja"])
    return {"total": sum(d["n"] for d in por_negocio.values()), "negocios": negocios, "panel": panel}


@app.post("/api/superadmin/sesiones/cerrar")
def api_superadmin_cerrar_sesiones(entrada: CerrarSesionesIn, request: Request):
    """Cierra las sesiones de un negocio, o todas (menos la tuya de superadmin)."""
    if not _superadmin_ok(request):
        raise HTTPException(401, "Ingresá como superadmin.")
    actual = request.headers.get("x-itn-sesion") or request.query_params.get("sesion")
    cerradas = 0
    for k, s in list(SESIONES.items()):
        if k == actual:
            continue  # no te cerrás tu propia sesión del panel
        if entrada.slug:
            if s.get("tenant") == entrada.slug:
                SESIONES.pop(k, None)
                cerradas += 1
        elif entrada.todo:
            SESIONES.pop(k, None)
            cerradas += 1
    return {"ok": True, "cerradas": cerradas}


@app.get("/api/superadmin/eventos")
def api_superadmin_eventos(request: Request, n: int = 50):
    """Últimas actividades registradas, con intentos fallidos agrupados por IP
    (para marcar en el panel los reintentos desde una misma dirección)."""
    if not _superadmin_ok(request):
        raise HTTPException(401, "Ingresá como superadmin.")
    import saas

    return saas.eventos_con_fallidos(n)


# Claves de ejemplo o triviales que el panel marca como riesgo si el
# superadmin las dejó configuradas en ITN_SUPERADMIN_CLAVE.
_CLAVES_SUPERADMIN_DEBILES = (
    "admin", "1234", "123456", "clave", "superadmin", "password", "demo", "clave-preview-123",
)


@app.get("/api/superadmin/seguridad")
def api_superadmin_seguridad(request: Request):
    """Checklist de seguridad del SaaS: clave del superadmin, HTTPS, claves y
    respaldos de cada negocio. El semáforo general es el peor estado."""
    if not _superadmin_ok(request):
        raise HTTPException(401, "Ingresá como superadmin.")
    import saas

    tenants = saas.seguridad_tenants()

    clave = saas.SUPERADMIN_CLAVE
    superadmin = {"color": "verde", "detalle": "Clave de entorno configurada."}
    if len(clave) < 8 or clave in _CLAVES_SUPERADMIN_DEBILES:
        superadmin = {
            "color": "rojo",
            "detalle": "Clave de ejemplo o muy corta: cambiá ITN_SUPERADMIN_CLAVE.",
        }

    proto = (request.headers.get("x-forwarded-proto") or request.url.scheme or "").lower()
    https = (
        {"color": "verde", "detalle": "Tráfico cifrado (HTTPS)."}
        if proto == "https"
        else {"color": "ambar", "detalle": "No se detectó HTTPS en el tráfico entrante."}
    )

    # MercadoPago: el cobro automático depende de que haya token configurado
    # y de que el webhook sea accesible. Se autochequea con un POST de prueba
    # a la misma URL (el endpoint responde 200 aunque no sea una notificación).
    import urllib.request as _urlreq

    token_mp = saas.mp_token()
    # Autochequeo local: el Host puede resolver a IPv6 (y el server escucha
    # IPv4), así que se testea contra 127.0.0.1 con el puerto real del socket
    # (scope['server']; request.server no existe en Starlette 1.x y
    # request.url.port es None si el Host no trae puerto).
    srv = (request.scope or {}).get("server")
    puerto_local = (srv[1] if srv else None) or request.url.port
    webhook_url = f"http://127.0.0.1:{puerto_local}/api/pagos/mercadopago/notificacion"
    if not token_mp:
        mercadopago = {"color": "rojo", "detalle": "No hay token de MercadoPago: configuralo en Cobranza para que los pagos se registren solos."}
    else:
        try:
            _req = _urlreq.Request(webhook_url, method="POST", data=b'{"type":"ping"}')
            _req.add_header("Content-Type", "application/json")
            with _urlreq.urlopen(_req, timeout=5) as _r:
                ok_webhook = _r.status == 200
        except Exception:
            ok_webhook = False
        mercadopago = (
            {"color": "verde", "detalle": "Token configurado y webhook accesible."}
            if ok_webhook
            else {"color": "rojo", "detalle": "Token configurado pero el webhook no responde: revisá proxy/DNS o la URL del panel de MercadoPago."}
        )

    # Semáforo general: el peor estado define el color.
    colores = [superadmin["color"], https["color"], mercadopago["color"]]
    verdes = sum(1 for c in colores if c == "verde")
    for t in tenants:
        colores.append("rojo" if t["clave_defecto"] else "verde")
        colores.append(t["clave_debil"] or "verde")
        colores.append(t["respaldo_color"])
    verdes += sum(1 for c in colores[2:] if c == "verde")
    general = "rojo" if "rojo" in colores else ("ambar" if "ambar" in colores else "verde")

    return {
        "general": {"color": general, "verdes": verdes, "total": len(colores)},
        "superadmin": superadmin,
        "https": https,
        "mercadopago": mercadopago,
        "tenants": tenants,
    }


# ------------------------------------------------ cobranza (MercadoPago) ----
def _mp_api(token: str, metodo: str, url: str, cuerpo=None) -> dict:
    """Llama a la API de MercadoPago. Lanza ValueError con el motivo si falla."""
    import urllib.error
    import urllib.request

    req = urllib.request.Request(url, method=metodo)
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Content-Type", "application/json")
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    try:
        with urllib.request.urlopen(req, data=datos, timeout=12) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            detalle = e.read().decode("utf-8")[:200]
        except Exception:
            detalle = str(e)
        raise ValueError(f"MercadoPago respondió {e.code}: {detalle}")
    except Exception as e:
        raise ValueError(f"No se pudo contactar a MercadoPago: {e}")


def _pdf_comprobante(pago: dict, t: dict) -> bytes:
    """Comprobante PDF de un pago (reportlab, en memoria). `t` es el tenant
    enriquecido de saas.listar() (con deuda actual); la deuda restante tras
    este cobro es deuda actual + monto del pago."""
    import saas

    from io import BytesIO

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    monto_txt = f"${pago['monto']:,.0f}".replace(",", ".")
    saldo_txt = f"${t['deuda'] + pago['monto']:,.0f}".replace(",", ".")
    precio_txt = f"${t['precio']:,.0f}".replace(",", ".")
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"Comprobante {pago['id']}",
        author="Tecnicoapp SaaS",
    )
    est = getSampleStyleSheet()
    titulo = ParagraphStyle("Titulo", parent=est["Title"], fontSize=20, spaceAfter=2)
    sub = ParagraphStyle("Sub", parent=est["Normal"], fontSize=10, textColor=colors.HexColor("#666666"), spaceAfter=14)
    etiqueta = ParagraphStyle("Etiqueta", parent=est["Normal"], fontSize=10, textColor=colors.HexColor("#888888"))
    valor = ParagraphStyle("Valor", parent=est["Normal"], fontSize=12)
    valor_fuerte = ParagraphStyle("ValorFuerte", parent=est["Normal"], fontSize=14, fontName="Helvetica-Bold")
    pie = ParagraphStyle("Pie", parent=est["Normal"], fontSize=9, textColor=colors.HexColor("#999999"), spaceBefore=18)

    filas = [
        [Paragraph("Comprobante", etiqueta), Paragraph(f"<b>{pago['id']}</b>", valor_fuerte)],
        [Paragraph("Negocio", etiqueta), Paragraph(t["nombre"], valor)],
        [Paragraph("Email", etiqueta), Paragraph((t.get("email") or "—"), valor)],
        [Paragraph("Mensualidad", etiqueta), Paragraph(precio_txt, valor)],
        [Paragraph("Monto pagado", etiqueta), Paragraph(f"<b>{monto_txt}</b>", valor_fuerte)],
        [Paragraph("Fecha", etiqueta), Paragraph(pago["fecha"], valor)],
        [Paragraph("Concepto", etiqueta), Paragraph((pago.get("nota") or "Mensualidad"), valor)],
        [Paragraph("Deuda restante", etiqueta), Paragraph(saldo_txt, valor)],
    ]
    tabla = Table(filas, colWidths=[42 * mm, None])
    tabla.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F7F7F7")),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#DDDDDD")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#DDDDDD")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    doc.build(
        [
            Paragraph("Comprobante de pago", titulo),
            Paragraph(f"Tecnicoapp SaaS — {saas.DOMINIO}", sub),
            tabla,
            Spacer(1, 4),
            Paragraph(
                "Gracias por tu pago. Este comprobante se generó automáticamente "
                "al registrar el cobro; cualquier duda, escribile a tu proveedor.",
                pie,
            ),
        ]
    )
    return buf.getvalue()


def _mp_preferencia(token: str, titulo: str, monto: float, external_ref: str, notification_url: str) -> dict:
    """Crea una preferencia de pago (link de checkout) en MercadoPago."""
    return _mp_api(
        token,
        "POST",
        "https://api.mercadopago.com/checkout/preferences",
        {
            "items": [{"title": titulo, "quantity": 1, "unit_price": round(float(monto), 2)}],
            "external_reference": external_ref,
            "notification_url": notification_url,
            "auto_return": "approved",
        },
    )


def _mp_pago(token: str, payment_id: str) -> dict:
    """Consulta el estado de un pago en MercadoPago."""
    return _mp_api(token, "GET", f"https://api.mercadopago.com/v1/payments/{payment_id}")


def _registrar_pago_mp(tid: str, payment_id: str, monto: float) -> dict:
    """Registra el pago de MercadoPago si no está ya registrado (idempotente)."""
    import saas

    nota = f"MercadoPago #{payment_id}"
    for p in saas.pagos_de(tid) or []:
        if p["nota"] == nota:
            return {"ya_registrado": True}
    return {"pago": saas.registrar_pago(tid, monto, nota)}


def _procesar_pago_mp(payment_id: str) -> dict:
    """Consulta el pago en MercadoPago y, si está aprobado, lo registra solo."""
    import saas

    token = saas.mp_token()
    if not token:
        return {"ok": False, "motivo": "MercadoPago no configurado"}
    try:
        p = _mp_pago(token, payment_id)
    except ValueError as e:
        return {"ok": False, "motivo": str(e)}
    if p.get("status") != "approved":
        return {"ok": True, "estado": p.get("status", "desconocido")}
    tid = p.get("external_reference") or ""
    t = next((x for x in saas.listar() if x["id"] == tid), None)
    if not t:
        return {"ok": False, "motivo": "el pago no referencia un negocio válido"}
    r = _registrar_pago_mp(tid, str(payment_id), float(p.get("transaction_amount") or 0))
    if r.get("ya_registrado"):
        return {"ok": True, "estado": "ya registrado"}
    pago = r.get("pago")
    saas.registrar_evento(
        "pago",
        f"Pago de MercadoPago #{payment_id} registrado automáticamente.",
        tenant=t["nombre"],
        ip="",
    )
    # El cobro automático también deja su aviso en el historial del negocio
    # (canal 'auto'), con la deuda restante tras el pago.
    if pago:
        try:
            t2 = next((x for x in saas.listar() if x["id"] == tid), None)
            deuda_restante = float(t2["deuda"]) if t2 else 0.0
            monto_txt = f"${pago['monto']:,.0f}".replace(",", ".")
            deuda_txt = f"${deuda_restante:,.0f}".replace(",", ".")
            saas.registrar_recordatorio(
                tid,
                "auto",
                deuda_restante,
                f"Pago recibido por MercadoPago: {monto_txt} registrado automáticamente "
                f"(comprobante {pago['id']}, MercadoPago #{payment_id}). Deuda restante: {deuda_txt}.",
            )
        except Exception:
            pass  # el pago ya quedó registrado; el aviso es secundario
    # Comprobante: se genera y, si el negocio tiene email y SMTP, se envía
    # solo — el negocio queda activo y con su recibo, sin intermediación.
    if pago:
        try:
            pdf = _pdf_comprobante(pago, t)
            email = (t.get("email") or "").strip()
            if pdf and email:
                _enviar_email(
                    email,
                    f"Comprobante de pago {pago['id']} — {t['nombre']}",
                    f"¡Hola {t['nombre']}! Adjuntamos el comprobante de tu pago de "
                    f"${pago['monto']:,.0f}".replace(",", ".")
                    + f" registrado el {pago['fecha']} (comprobante {pago['id']}). ¡Gracias!",
                    adjunto=pdf,
                    nombre_adjunto=f"comprobante-{pago['id']}.pdf",
                )
        except Exception:
            pass  # sin SMTP o error de PDF: el pago igual queda registrado
    return {"ok": True, "estado": "aprobado", "pago": pago}


@app.post("/api/superadmin/tenants/{tid}/trial")
def api_superadmin_activar_trial(tid: str, entrada: TrialIn, request: Request):
    """Activa el período de prueba de 14 días para el negocio."""
    if not _superadmin_ok(request):
        raise HTTPException(401, "Ingresá como superadmin.")
    import saas

    try:
        t = saas.activar_trial(tid, entrada.dias)
    except ValueError as e:
        raise HTTPException(400, str(e))
    if not t:
        raise HTTPException(404, "Negocio no encontrado.")
    saas.registrar_evento(
        "trial",
        f"Activó una prueba de {entrada.dias} días (hasta {t['trial_hasta']}).",
        tenant=t["nombre"],
        ip=_ip(request),
    )
    return {"tenant": t}


@app.post("/api/superadmin/tenants/{tid}/verificar")
def api_superadmin_verificar_tenant(tid: str, request: Request):
    """El superadmin confirma el email de un negocio pendiente (fallback)."""
    if not _superadmin_ok(request):
        raise HTTPException(401, "Ingresá como superadmin.")
    import saas

    try:
        t = saas.verificar_manual(tid)
    except ValueError as e:
        raise HTTPException(400, str(e))
    if not t:
        raise HTTPException(404, "Negocio no encontrado.")
    saas.registrar_evento(
        "registro_verificado",
        f"El superadmin verificó el email de «{t['nombre']}» — arrancó la prueba de 14 días.",
        tenant=t["nombre"],
        ip=_ip(request),
    )
    return {"tenant": {k: t.get(k) for k in ("id", "slug", "nombre", "trial_hasta", "en_trial")}}


@app.get("/api/superadmin/pagos-config")
def api_superadmin_pagos_config(request: Request):
    """Configuración de cobranza (el token de MP nunca sale en claro)."""
    if not _superadmin_ok(request):
        raise HTTPException(401, "Ingresá como superadmin.")
    import saas

    cfg = saas.pagos_config()
    # URL que hay que pegar en el panel de MercadoPago (Webhooks) para que
    # avise al servidor cuando un pago se aprueba y reactive solo al negocio.
    cfg["notificacion_url"] = f"https://{saas.DOMINIO}/api/pagos/mercadopago/notificacion"
    return cfg


@app.put("/api/superadmin/pagos-config")
def api_superadmin_guardar_pagos_config(entrada: PagosConfigIn, request: Request):
    """Guarda cómo cobra el superadmin: MercadoPago y/o transferencia."""
    if not _superadmin_ok(request):
        raise HTTPException(401, "Ingresá como superadmin.")
    import saas

    cfg = saas.guardar_pagos_config(
        tipo=entrada.tipo,
        mp_token=entrada.mp_token,
        banco=entrada.banco,
        cbu=entrada.cbu,
        alias=entrada.alias,
        titular=entrada.titular,
    )
    saas.registrar_evento("pagos_config", "Actualizó la configuración de cobros.", tenant="panel", ip=_ip(request))
    return cfg


@app.post("/api/superadmin/tenants/{tid}/link-pago")
def api_superadmin_link_pago(tid: str, request: Request):
    """Genera un link de pago de MercadoPago por la deuda del negocio."""
    if not _superadmin_ok(request):
        raise HTTPException(401, "Ingresá como superadmin.")
    import saas

    t = next((x for x in saas.listar() if x["id"] == tid), None)
    if not t:
        raise HTTPException(404, "Negocio no encontrado.")
    token = saas.mp_token()
    if not token:
        raise HTTPException(400, "Configurá el token de MercadoPago primero (botón Cobranza).")
    if t["deuda"] <= 0:
        raise HTTPException(400, "El negocio no tiene deuda para cobrar.")
    try:
        pref = _mp_preferencia(
            token,
            f"Mensualidad de {t['nombre']}",
            t["deuda"],
            t["id"],
            f"https://{saas.DOMINIO}/api/pagos/mercadopago/notificacion",
        )
    except ValueError as e:
        raise HTTPException(502, str(e))
    url = pref.get("init_point") or ""
    if not url:
        raise HTTPException(502, "MercadoPago no devolvió un link de pago.")
    saas.registrar_evento(
        "link_pago",
        f"Generó un link de pago de ${t['deuda']:,.0f}".replace(",", "."),
        tenant=t["nombre"],
        ip=_ip(request),
    )
    return {"url": url, "id": pref.get("id", ""), "monto": t["deuda"]}


@app.get("/api/superadmin/mercadopago/pagos/{payment_id}")
def api_superadmin_verificar_pago(payment_id: str, request: Request):
    """Consulta un pago de MercadoPago y lo registra si está aprobado."""
    if not _superadmin_ok(request):
        raise HTTPException(401, "Ingresá como superadmin.")
    import saas

    if not saas.mp_token():
        raise HTTPException(400, "Configurá el token de MercadoPago primero.")
    r = _procesar_pago_mp(str(payment_id))
    if not r.get("ok"):
        raise HTTPException(502, r.get("motivo", "No se pudo verificar el pago."))
    return r


@app.post("/api/pagos/mercadopago/notificacion")
def api_mercadopago_notificacion(body: dict):
    """Webhook de MercadoPago: confirma pagos aprobados y los registra solos."""
    import saas

    if not saas.mp_token():
        return {"ok": False, "motivo": "MercadoPago no configurado"}
    data = (body or {}).get("data") or {}
    payment_id = data.get("id") or (body or {}).get("id")
    tipo = (body or {}).get("type") or (body or {}).get("action") or ""
    if tipo != "payment" or not payment_id:
        return {"ok": False, "motivo": "no es una notificación de pago"}
    r = _procesar_pago_mp(str(payment_id))
    return {"ok": bool(r.get("ok")), **({"estado": r["estado"]} if r.get("estado") else {"motivo": r.get("motivo", "")})}


def _sesion_tenant_ok(request: Request) -> str | None:
    """Slug del negocio autenticado (sesión admin cuyo contexto coincide con
    el Host), o None si no hay sesión válida de tenant."""
    import saas

    if not saas.modo_activo():
        return None
    s = _sesion_data(request)
    if not s or s.get("rol") != "admin":
        return None
    slug = s.get("tenant") or ""
    if not slug or _contexto_esperado(request) != slug:
        return None
    return slug


@app.get("/api/cuenta")
def api_cuenta(request: Request):
    """Estado de cuenta que ve el propio negocio: mensualidad, deuda, trial,
    pagos recientes y cómo pagarle al proveedor (MP o transferencia)."""
    import saas

    slug = _sesion_tenant_ok(request)
    if not slug:
        raise HTTPException(401, "Ingresá primero.")
    t = saas.estado_cuenta(slug)
    if not t:
        raise HTTPException(404, "Negocio no encontrado.")
    cfg = saas.pagos_config()
    tipo = cfg.get("tipo", "")
    mp = cfg.get("mercadopago") or {}
    tr = cfg.get("transferencia") or {}
    resp = {
        "nombre": t["nombre"],
        "slug": t["slug"],
        "email": t.get("email") or "",
        "precio": t["precio"],
        "desde": t["desde"],
        "deuda": t["deuda"],
        "meses_deuda": t["meses_deuda"],
        "pagos_total": t["pagos_total"],
        "en_trial": t["en_trial"],
        "trial_hasta": t["trial_hasta"],
        "trial_dias_restantes": t["trial_dias_restantes"],
        "pagos": t["pagos"],
        "avisos": t.get("avisos") or [],
        "cobranza": {"tipo": tipo},
    }
    if tipo == "mercadopago":
        resp["cobranza"]["mp_configurado"] = bool(mp.get("configurado"))
    else:
        resp["cobranza"].update(
            {
                "banco": tr.get("banco", ""),
                "cbu": tr.get("cbu", ""),
                "alias": tr.get("alias", ""),
                "titular": tr.get("titular", ""),
            }
        )
    return resp


@app.post("/api/cuenta/link-pago")
def api_cuenta_link_pago(request: Request):
    """Genera el link de pago de MercadoPago para que el negocio pague su
    deuda directamente, sin que el superadmin tenga que intermediar."""
    import saas

    slug = _sesion_tenant_ok(request)
    if not slug:
        raise HTTPException(401, "Ingresá primero.")
    t = saas.estado_cuenta(slug)
    if not t:
        raise HTTPException(404, "Negocio no encontrado.")
    token = saas.mp_token()
    if not token:
        raise HTTPException(
            400, "El pago online no está disponible todavía: usá la transferencia o consultá con tu proveedor."
        )
    if t["deuda"] <= 0:
        raise HTTPException(400, "No tenés deuda pendiente.")
    try:
        pref = _mp_preferencia(
            token,
            f"Mensualidad de {t['nombre']}",
            t["deuda"],
            t["id"],
            f"https://{saas.DOMINIO}/api/pagos/mercadopago/notificacion",
        )
    except ValueError as e:
        raise HTTPException(502, str(e))
    url = pref.get("init_point") or ""
    if not url:
        raise HTTPException(502, "MercadoPago no devolvió un link de pago.")
    saas.registrar_evento(
        "link_pago",
        f"El negocio generó su propio link de pago de ${t['deuda']:,.0f}".replace(",", "."),
        tenant=t["nombre"],
        ip=_ip(request),
    )
    return {"url": url, "id": pref.get("id", ""), "monto": t["deuda"]}


class CuentaBloqueadaIn(BaseModel):
    slug: str


@app.post("/api/cuenta/bloqueada")
def api_cuenta_bloqueada(entrada: CuentaBloqueadaIn, request: Request):
    """Estado y forma de pago de un negocio cerrado por fin de prueba (público,
    sin sesión: el dueño no puede entrar hasta activar la suscripción)."""
    import saas

    if not saas.modo_activo():
        raise HTTPException(404, "No disponible en esta instalación.")
    t = saas.estado_cuenta((entrada.slug or "").strip().lower())
    if not t or not t.get("suspendido"):
        raise HTTPException(404, "Este negocio no está suspendido.")
    cfg = saas.pagos_config()
    tipo = cfg.get("tipo", "")
    mp = cfg.get("mercadopago") or {}
    tr = cfg.get("transferencia") or {}
    resp = {
        "nombre": t["nombre"],
        "slug": t["slug"],
        "trial_hasta": t["trial_hasta"],
        "precio": t["precio"],
        "desde": t["desde"],
        "deuda": t["deuda"],
        "cobranza": {"tipo": tipo},
    }
    if tipo == "mercadopago":
        resp["cobranza"]["mp_configurado"] = bool(mp.get("configurado"))
    else:
        resp["cobranza"].update(
            {
                "banco": tr.get("banco", ""),
                "cbu": tr.get("cbu", ""),
                "alias": tr.get("alias", ""),
                "titular": tr.get("titular", ""),
            }
        )
    return resp


@app.post("/api/cuenta/bloqueada/link-pago")
def api_cuenta_bloqueada_link_pago(entrada: CuentaBloqueadaIn, request: Request):
    """Genera el link de MercadoPago para reactivar un negocio cerrado por fin
    de prueba (público, con límite por IP como el registro)."""
    import saas

    if not saas.modo_activo():
        raise HTTPException(404, "No disponible en esta instalación.")
    if _registro_bloqueado(_ip(request)):
        raise HTTPException(429, "Demasiadas acciones desde esta IP en la última hora. Esperá un rato e intentá de nuevo.")
    t = saas.estado_cuenta((entrada.slug or "").strip().lower())
    if not t or not t.get("suspendido"):
        raise HTTPException(404, "Este negocio no está suspendido.")
    token = saas.mp_token()
    if not token:
        raise HTTPException(400, "El pago online no está disponible todavía: usá la transferencia o consultá con tu proveedor.")
    if t["deuda"] <= 0:
        raise HTTPException(400, "No tenés deuda pendiente.")
    try:
        pref = _mp_preferencia(
            token,
            f"Mensualidad de {t['nombre']} (reactivación)",
            t["deuda"],
            t["id"],
            f"https://{saas.DOMINIO}/api/pagos/mercadopago/notificacion",
        )
    except ValueError as e:
        raise HTTPException(502, str(e))
    url = pref.get("init_point") or ""
    if not url:
        raise HTTPException(502, "MercadoPago no devolvió un link de pago.")
    _registro_contar(_ip(request))
    saas.registrar_evento(
        "link_pago",
        f"El negocio generó su link de pago para reactivar (${t['deuda']:,.0f})".replace(",", "."),
        tenant=t["nombre"],
        ip=_ip(request),
    )
    return {"url": url, "id": pref.get("id", ""), "monto": t["deuda"]}


@app.get("/api/superadmin/tenants")
def api_superadmin_tenants(request: Request):
    """Lista los negocios (tenants) del SaaS, con métricas por negocio."""
    if not _superadmin_ok(request):
        raise HTTPException(401, "Ingresá como superadmin.")
    import saas

    tenants = saas.listar()
    for t in tenants:
        t["estadisticas"] = saas.estadisticas(t["slug"])
    return {"tenants": tenants, "dominio": saas.DOMINIO}


@app.post("/api/superadmin/tenants")
def api_superadmin_crear_tenant(request: Request, entrada: TenantIn):
    """Crea un negocio: base SQLite propia + URL única + clave admin."""
    if not _superadmin_ok(request):
        raise HTTPException(401, "Ingresá como superadmin.")
    import saas

    # Primer arranque: no se pueden crear negocios hasta configurar la
    # cobranza (MercadoPago con token, o transferencia con algún dato).
    cfg = saas.pagos_config()
    mp_ok = bool((cfg.get("mercadopago") or {}).get("configurado"))
    tr = cfg.get("transferencia") or {}
    tr_ok = any(bool(v) for v in (tr.get("banco"), tr.get("cbu"), tr.get("alias"), tr.get("titular")))
    if not mp_ok and not tr_ok:
        raise HTTPException(
            400,
            "Configurá la cobranza primero (MercadoPago o transferencia) para poder crear negocios.",
        )

    try:
        t = saas.crear_tenant(
            entrada.slug, entrada.nombre, entrada.email, entrada.clave, entrada.precio, entrada.telefono
        )
    except ValueError as e:
        raise HTTPException(400, str(e))
    saas.registrar_evento(
        "alta_tenant",
        f"Creó el negocio «{t['nombre']}» ({t['slug']}).",
        tenant=t["nombre"],
        ip=_ip(request),
    )
    return {"tenant": t, "url": f"https://{t['slug']}.{saas.DOMINIO}"}


@app.put("/api/superadmin/tenants/{tid}")
def api_superadmin_editar_tenant(tid: str, entrada: TenantEditarIn, request: Request):
    """Actualiza nombre/email o activa/desactiva un negocio."""
    if not _superadmin_ok(request):
        raise HTTPException(401, "Ingresá como superadmin.")
    import saas

    try:
        t = saas.actualizar_tenant(
            tid,
            activo=entrada.activo,
            nombre=entrada.nombre,
            email=entrada.email,
            clave=entrada.clave,
            telefono=entrada.telefono,
        )
        if entrada.precio is not None or entrada.desde is not None:
            t = saas.guardar_precio(tid, precio=entrada.precio, desde=entrada.desde)
    except ValueError as e:
        raise HTTPException(400, str(e))
    if not t:
        raise HTTPException(404, "Negocio no encontrado.")
    # Al resetear la clave, las sesiones viejas del negocio dejan de valer.
    if entrada.clave is not None:
        _purgar_sesiones_tenant(t["slug"])
        saas.registrar_evento(
            "reset_clave",
            "El superadmin reseteó la clave del admin.",
            tenant=t["nombre"],
            ip=_ip(request),
        )
    return {"tenant": t}


@app.post("/api/superadmin/tenants/{tid}/pagos")
def api_superadmin_registrar_pago(tid: str, entrada: PagoIn, request: Request):
    """Registra un pago del negocio (baja la deuda calculada)."""
    if not _superadmin_ok(request):
        raise HTTPException(401, "Ingresá como superadmin.")
    import saas

    try:
        pago = saas.registrar_pago(tid, entrada.monto, entrada.nota)
    except ValueError as e:
        raise HTTPException(400, str(e))
    if not pago:
        raise HTTPException(404, "Negocio no encontrado.")
    t = next((x for x in saas.listar() if x["id"] == tid), None)
    nombre = t["nombre"] if t else ""
    # Comprobante: se genera y, si el negocio tiene email y hay SMTP, se envía solo.
    enviado = False
    try:
        pdf = _pdf_comprobante(pago, t) if t else None
    except Exception:
        pdf = None
    if pdf and t and (t.get("email") or "").strip():
        try:
            cuerpo = (
                f"¡Hola {t['nombre']}! Adjuntamos el comprobante de tu pago de "
                f"${pago['monto']:,.0f}".replace(",", ".")
                + f" registrado el {pago['fecha']} (comprobante {pago['id']}). "
                + "¡Gracias!"
            )
            enviado = _enviar_email(
                t["email"],
                f"Comprobante de pago {pago['id']} — {t['nombre']}",
                cuerpo,
                adjunto=pdf,
                nombre_adjunto=f"comprobante-{pago['id']}.pdf",
            )
        except Exception:
            enviado = False
    saas.registrar_evento(
        "pago",
        f"Registró un cobro de ${pago['monto']:,.0f}".replace(",", "."),
        tenant=nombre,
        ip=_ip(request),
    )
    return {"pago": pago, "comprobante": {"enviado": enviado}}


@app.get("/api/superadmin/tenants/{tid}/pagos")
def api_superadmin_pagos(tid: str, request: Request):
    """Historial de pagos del negocio, del más reciente al más viejo."""
    if not _superadmin_ok(request):
        raise HTTPException(401, "Ingresá como superadmin.")
    import saas

    pagos = saas.pagos_de(tid)
    if pagos is None:
        raise HTTPException(404, "Negocio no encontrado.")
    return {"pagos": pagos}


@app.delete("/api/superadmin/tenants/{tid}/pagos/{pid}")
def api_superadmin_anular_pago(tid: str, pid: str, request: Request):
    """Anula un pago registrado por error: se borra y la deuda se recalcula."""
    if not _superadmin_ok(request):
        raise HTTPException(401, "Ingresá como superadmin.")
    import saas

    r = saas.anular_pago(tid, pid)
    if not r:
        raise HTTPException(404, "Pago no encontrado.")
    nombre = next((x["nombre"] for x in saas.listar() if x["id"] == tid), "")
    saas.registrar_evento(
        "anular_pago",
        f"Anuló el cobro {r['pago']['id']} de ${r['pago']['monto']:,.0f}".replace(",", "."),
        tenant=nombre,
        ip=_ip(request),
    )
    return {"ok": True, "pago": r["pago"], "recordatorio": r["recordatorio"]}


def _pago_con_tenant(tid: str, pid: str) -> tuple | None:
    """(pago, tenant_enriquecido) si existen, o None. Comparte la lógica de
    descarga del comprobante entre el panel y la app del negocio."""
    import saas

    pago = next((p for p in (saas.pagos_de(tid) or []) if p["id"] == pid), None)
    if not pago:
        return None
    t = next((x for x in saas.listar() if x["id"] == tid), None)
    if not t:
        return None
    return (pago, t)


@app.get("/api/superadmin/tenants/{tid}/pagos/{pid}/comprobante")
def api_superadmin_comprobante(tid: str, pid: str, request: Request):
    """Descarga el comprobante PDF de un pago (para reenviarlo al negocio)."""
    if not _superadmin_ok(request):
        raise HTTPException(401, "Ingresá como superadmin.")
    par = _pago_con_tenant(tid, pid)
    if not par:
        raise HTTPException(404, "Pago no encontrado.")
    pago, t = par
    pdf = _pdf_comprobante(pago, t)
    return Response(
        pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="comprobante-{pago["id"]}.pdf"'},
    )


@app.get("/api/cuenta/pagos/{pid}/comprobante")
def api_cuenta_comprobante(pid: str, request: Request):
    """El propio negocio descarga el comprobante de uno de sus pagos."""
    import saas

    slug = _sesion_tenant_ok(request)
    if not slug:
        raise HTTPException(401, "Ingresá primero.")
    t = saas.estado_cuenta(slug)
    if not t:
        raise HTTPException(404, "Negocio no encontrado.")
    pago = next((p for p in t["pagos"] if p["id"] == pid), None)
    if not pago:
        raise HTTPException(404, "Pago no encontrado.")
    pdf = _pdf_comprobante(pago, t)
    return Response(
        pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="comprobante-{pid}.pdf"'},
    )


@app.get("/api/superadmin/tenants/{tid}/recordatorios")
def api_superadmin_recordatorios(tid: str, request: Request):
    """Historial de avisos de deuda del negocio, del más reciente al más viejo."""
    if not _superadmin_ok(request):
        raise HTTPException(401, "Ingresá como superadmin.")
    import saas

    regs = saas.recordatorios_de(tid)
    if regs is None:
        raise HTTPException(404, "Negocio no encontrado.")
    return {"recordatorios": regs}


def _enviar_email(destino: str, asunto: str, cuerpo: str, adjunto: bytes | None = None, nombre_adjunto: str = "") -> bool:
    """Envía por SMTP (configurado con ITN_SMTP_*). False si no hay SMTP.
    `adjunto` (opcional) se agrega como archivo (p. ej. el comprobante PDF)."""
    host = os.environ.get("ITN_SMTP_HOST", "").strip()
    if not host:
        return False
    puerto = int(os.environ.get("ITN_SMTP_PUERTO", "587") or 587)
    usuario = os.environ.get("ITN_SMTP_USUARIO", "").strip()
    clave = os.environ.get("ITN_SMTP_CLAVE", "").strip()
    desde = os.environ.get("ITN_SMTP_DESDE", usuario).strip() or usuario
    msg = EmailMessage()
    msg["Subject"] = asunto
    msg["From"] = desde
    msg["To"] = destino
    msg.set_content(cuerpo)
    if adjunto:
        msg.add_attachment(
            adjunto,
            maintype="application",
            subtype="pdf",
            filename=nombre_adjunto or "comprobante.pdf",
        )
    if puerto == 465:
        # TLS implícito (Gmail/Outlook con SSL): no hay STARTTLS.
        with smtplib.SMTP_SSL(host, puerto, timeout=10) as s:
            if usuario:
                s.login(usuario, clave)
            s.send_message(msg)
    else:
        with smtplib.SMTP(host, puerto, timeout=10) as s:
            s.starttls()
            if usuario:
                s.login(usuario, clave)
            s.send_message(msg)
    return True


def _email_suspension(t: dict, deuda: float = 0.0) -> dict:
    """Email al negocio suspendido con cómo reactivar (link de pago).

    Devuelve {"enviado": bool, "motivo": str}. Solo envía si el negocio
    tiene email y hay SMTP (ITN_SMTP_HOST); si no, `motivo` dice qué falta.
    Es el hook que saas llama una sola vez al detectar la suspensión, y
    también lo usa el botón «Reenviar email» del panel."""
    import saas

    email = (t.get("email") or "").strip()
    if not email:
        return {"enviado": False, "motivo": "El negocio no tiene email cargado."}
    if not os.environ.get("ITN_SMTP_HOST", "").strip():
        return {"enviado": False, "motivo": "No hay SMTP configurado (ITN_SMTP_HOST)."}
    url = f"https://{t['slug']}.{saas.DOMINIO}/"
    cfg = saas.pagos_config()
    tran = cfg.get("transferencia") or {}
    lineas = [
        f"Hola {t['nombre']}!",
        "",
        "Tu período de prueba de 14 días terminó y, como no se registró ningún pago, "
        "tu negocio quedó suspendido. Tus datos están intactos: al pagar, se reactiva solo.",
        "",
        "Para activar la suscripción, entrá a:",
        f"  {url}",
        "",
    ]
    if deuda > 0:
        lineas += [f"Deuda actual: ${deuda:,.0f}".replace(",", "."), ""]
    datos = [(k, v) for k, v in (
        ("Banco", tran.get("banco")),
        ("CBU", tran.get("cbu")),
        ("Alias", tran.get("alias")),
        ("Titular", tran.get("titular")),
    ) if (v or "").strip()]
    if datos:
        lineas += ["Podés pagar por transferencia a:", ""]
        lineas += [f"  {k}: {v}" for k, v in datos]
        lineas += [""]
    lineas += [
        "En cuanto se registre tu pago, el negocio queda activo de nuevo.",
        "",
        "Cualquier duda, respondé este correo o contactá a tu proveedor.",
    ]
    cuerpo = "\n".join(lineas)
    try:
        enviado = _enviar_email(
            email,
            f"Tu negocio quedó suspendido — reactivá tu suscripción · {t['nombre']}",
            cuerpo,
        )
    except Exception:
        enviado = False
    return {"enviado": bool(enviado), "motivo": "ok" if enviado else "Falló el envío por SMTP."}


# Hook del aviso automático de suspensión: al detectarla, saas manda el email
# con el link de pago (si hay email y SMTP). saas no importa servidor: esto
# es lo único que los conecta, y se setea al cargar este módulo.
import saas as _saas_mod

_saas_mod.ENVIAR_EMAIL_SUSPENSION = _email_suspension


@app.post("/api/superadmin/tenants/{tid}/reenviar-suspension")
def api_superadmin_reenviar_suspension(tid: str, request: Request):
    """Reenvía el email con el link de pago al negocio suspendido."""
    if not _superadmin_ok(request):
        raise HTTPException(401, "Ingresá como superadmin.")
    import saas

    t = next((x for x in saas.listar() if x["id"] == tid), None)
    if not t:
        raise HTTPException(404, "Negocio no encontrado.")
    if not t.get("suspendido"):
        raise HTTPException(400, "El negocio no está suspendido.")
    deuda = float(t.get("deuda") or 0)
    r = _email_suspension(t, deuda)
    if not r["enviado"]:
        raise HTTPException(400, r["motivo"])
    email = (t.get("email") or "").strip()
    monto_txt = f"${deuda:,.0f}".replace(",", ".")
    saas.registrar_recordatorio(
        tid,
        "email",
        deuda,
        f"Aviso por email: se envió el link de pago a {email} para reactivar "
        f"la suscripción (deuda actual: {monto_txt}).",
    )
    saas.registrar_evento(
        "suspension_reenvio",
        f"Reenvió el link de pago por email a {email}.",
        tenant=t["nombre"],
        ip=_ip(request),
    )
    return {"ok": True, "enviado": True, "email": email, "deuda": deuda}


@app.post("/api/superadmin/tenants/{tid}/recordatorio")
def api_superadmin_recordatorio(tid: str, entrada: RecordatorioIn, request: Request):
    """Genera un recordatorio de deuda al dueño del negocio.

    whatsapp: devuelve el link wa.me con el mensaje ya escrito (lo abre el
    superadmin en su WhatsApp). email: envía por SMTP si ITN_SMTP_HOST está
    configurado; si no, devuelve un link mailto con asunto y cuerpo listos.
    """
    if not _superadmin_ok(request):
        raise HTTPException(401, "Ingresá como superadmin.")
    import saas

    t = next((x for x in saas.listar() if x["id"] == tid), None)
    if not t:
        raise HTTPException(404, "Negocio no encontrado.")
    canal = (entrada.canal or "").strip().lower()
    if canal not in ("whatsapp", "email"):
        raise HTTPException(400, "Canal inválido: usá 'whatsapp' o 'email'.")

    mensaje = (entrada.mensaje or "").strip()
    if not mensaje:
        meses = round(t["meses_deuda"], 1)
        mensaje = (
            f"¡Hola! Te recordamos que {t['nombre']} tiene una deuda pendiente de "
            f"${t['deuda']:,.0f}".replace(",", ".")
            + f" ({meses} meses). Si ya la regularizaste, ignorá este mensaje. ¡Gracias!"
        )

    salida = {"canal": canal}
    if canal == "whatsapp":
        telefono = "".join(ch for ch in t["telefono"] if ch.isdigit())
        if not telefono:
            raise HTTPException(400, "Cargá el teléfono del negocio (con código de país) para enviar por WhatsApp.")
        salida["url"] = f"https://wa.me/{telefono}?text={quote(mensaje)}"
        salida["destino"] = t["telefono"]
    else:
        email = (t["email"] or "").strip()
        if "@" not in email:
            raise HTTPException(400, "Cargá el email del negocio para enviar el recordatorio.")
        asunto = f"Recordatorio de deuda — {t['nombre']}"
        try:
            if _enviar_email(email, asunto, mensaje):
                salida["enviado"] = True
                salida["destino"] = email
            else:
                salida["mailto"] = f"mailto:{email}?subject={quote(asunto)}&body={quote(mensaje)}"
                salida["destino"] = email
        except Exception:
            # Sin SMTP configurado o caído: que el superadmin lo mande por su cliente.
            salida["mailto"] = f"mailto:{email}?subject={quote(asunto)}&body={quote(mensaje)}"
            salida["destino"] = email

    reg = saas.registrar_recordatorio(tid, canal, t["deuda"], mensaje)
    salida["recordatorio"] = reg
    salida["ok"] = True
    return salida


@app.post("/api/setup")
def api_setup(entrada: SetupIn, request: Request, db: DB = D):
    """Primera configuración: requiere login previo (clave por defecto)."""
    if not _sesion_valida(request):
        raise HTTPException(401, "Ingresá primero.")
    pendiente = config_mod.setup_pendiente(db)
    if not entrada.nombre.strip():
        raise HTTPException(400, "El nombre del negocio es obligatorio.")
    if entrada.clave:
        import saas

        err = saas.validar_clave_compleja(entrada.clave, entrada.nombre)
        if err:
            raise HTTPException(400, err)
    elif pendiente:
        raise HTTPException(400, "Cambiá la clave por defecto por una propia: mínimo 8 caracteres con mayúscula, número y símbolo.")
    config_mod.guardar_setup(db, entrada.nombre, entrada.tagline, entrada.telefono, entrada.clave)
    return {"ok": True, "config": config_mod.negocio(db)}


@app.get("/api/resumen")
def api_resumen(db: DB = D):
    entregadas = db.q("SELECT * FROM ordenes WHERE estado = 'Entregado'")
    mes = date.today().strftime("%Y-%m")
    facturado_mes = sum(db.total_orden(o["id"]) for o in entregadas if o["entregado_fecha"].startswith(mes))
    facturado_total = sum(db.total_orden(o["id"]) for o in entregadas)
    activas = db.ordenes_activas()
    # Saldo por cobrar por orden, nunca negativo. Se calcula una sola vez y se
    # reutiliza para el total y para el desglose por cliente: así la tarjeta
    # del panel y su tooltip siempre coinciden.
    saldos_orden = [
        (o["cliente_id"], max(0.0, db.total_orden(o["id"]) - (o["adelanto"] or 0)))
        for o in activas
    ]
    saldo_pendiente = sum(s for _, s in saldos_orden)
    saldo_por_cliente = {}
    for cid, saldo in saldos_orden:
        if saldo > 0.001:
            if cid not in saldo_por_cliente:
                saldo_por_cliente[cid] = {
                    "id": cid,
                    "cliente": db.nombre_cliente(cid),
                    "saldo": 0.0,
                }
            saldo_por_cliente[cid]["saldo"] += saldo
    saldo_por_cliente = [
        {"id": c["id"], "cliente": c["cliente"], "saldo": round(c["saldo"], 2)}
        for c in sorted(saldo_por_cliente.values(), key=lambda x: -x["saldo"])
    ]
    conteo = {}
    for e in ESTADOS_ORDEN:
        conteo[e] = 0
    for o in db.ordenes_todas():
        conteo[o["estado"]] = conteo.get(o["estado"], 0) + 1
    sin_stock = db.q("SELECT * FROM precios WHERE stock = 0")
    return {
        "clientes": len(db.clientes_buscar()),
        "equipos": len(db.q("SELECT * FROM equipos")),
        "en_taller": len(db.q("SELECT * FROM equipos WHERE estado IN ('En taller','Listo para retirar')")),
        "listas": len(db.q("SELECT * FROM ordenes WHERE estado = 'Listo'")),
        "ordenes_activas": len(activas),
        "tickets_abiertos": len(db.tickets_abiertos()),
        "retiros_pendientes": len(db.retiros_pendientes()),
        "precios": len(db.precios_todos()),
        "sin_stock": len(sin_stock),
        "sin_stock_items": [
            {"id": p["id"], "descripcion": p["descripcion"], "proveedor": p["proveedor"] or ""}
            for p in sin_stock
        ],
        "facturado_mes": round(facturado_mes, 2),
        "facturado_total": round(facturado_total, 2),
        "saldo_pendiente": round(max(0, saldo_pendiente), 2),
        "saldo_por_cliente": saldo_por_cliente,
        "ordenes_por_estado": conteo,
        "ultimas_ordenes": [_orden_resumen(db, o) for o in activas[:5]],
    }


# ------------------------------------------------------------- clientes ----
@app.get("/api/clientes")
def api_clientes(q: str = "", db: DB = D):
    return [_d(r) for r in db.clientes_buscar(q)]


@app.post("/api/clientes")
def api_crear_cliente(entrada: ClienteIn, db: DB = D):
    if not entrada.nombre.strip():
        raise HTTPException(400, "El nombre es obligatorio.")
    cid = db.proximo_id("clientes", "C")
    db.insertar("clientes", {
        "id": cid, "nombre": entrada.nombre.strip(), "telefono": entrada.telefono.strip(),
        "email": entrada.email.strip(), "direccion": entrada.direccion.strip(),
        "tipo": entrada.tipo or "Particular", "notas": entrada.notas, "creado": ahora(),
    })
    # Cada cliente tiene su carpeta en la Knowledge base (data/knowledge/).
    try:
        _, estado = kb.carpeta_cliente(db, cid)
        if estado == "error":
            print(f"[kb] aviso: no se pudo crear la carpeta de {cid}", flush=True)
    except Exception as e:
        print(f"[kb] aviso: carpeta de {cid}: {e}", flush=True)
    return _d(db.cliente(cid))


@app.get("/api/clientes/{cid}")
def api_cliente(cid: str, db: DB = D):
    c = db.cliente(cid)
    if not c:
        raise HTTPException(404, "Cliente no encontrado.")
    return {
        "cliente": _d(c),
        "equipos": [_d(r) for r in db.equipos_de(cid)],
        "ordenes": [_orden_resumen(db, o) for o in db.ordenes_de(cid)],
        "tickets": [_d(r) for r in db.tickets_de(cid)],
        "retiros": [_d(r) for r in db.retiros_de(cid)],
    }


@app.put("/api/clientes/{cid}")
def api_editar_cliente(cid: str, entrada: ClienteIn, db: DB = D):
    if not db.cliente(cid):
        raise HTTPException(404, "Cliente no encontrado.")
    db.actualizar("clientes", "id", cid, {
        "nombre": entrada.nombre.strip(), "telefono": entrada.telefono.strip(),
        "email": entrada.email.strip(), "direccion": entrada.direccion.strip(),
        "tipo": entrada.tipo or "Particular", "notas": entrada.notas,
    })
    # Si cambió el nombre, la carpeta de la Knowledge base se renombra sola.
    try:
        _, estado = kb.carpeta_cliente(db, cid)
        if estado == "error":
            print(f"[kb] aviso: no se pudo renombrar la carpeta de {cid}", flush=True)
    except Exception as e:
        print(f"[kb] aviso: carpeta de {cid}: {e}", flush=True)
    return _d(db.cliente(cid))


@app.delete("/api/clientes/{cid}")
def api_borrar_cliente(cid: str, db: DB = D):
    if db.ordenes_de(cid):
        raise HTTPException(400, "El cliente tiene órdenes; no se puede borrar.")
    for e in db.equipos_de(cid):
        db.borrar("equipos", "id", e["id"])
    for t in db.tickets_de(cid):
        db.borrar("tickets", "id", t["id"])
    for r in db.retiros_de(cid):
        db.borrar("retiros", "id", r["id"])
    db.borrar("clientes", "id", cid)
    # Se va también su carpeta de la Knowledge base.
    try:
        kb.borrar_carpeta_cliente(db, cid)
    except Exception:
        pass
    return {"ok": True}


# -------------------------------------------------------------- equipos ----
@app.post("/api/clientes/{cid}/equipos")
def api_crear_equipo(cid: str, entrada: EquipoIn, db: DB = D):
    if not db.cliente(cid):
        raise HTTPException(404, "Cliente no encontrado.")
    eid = db.proximo_id("equipos", "E")
    db.insertar("equipos", {
        "id": eid, "cliente_id": cid, "tipo": entrada.tipo,
        "marca": entrada.marca.strip(), "modelo": entrada.modelo.strip(),
        "serial": entrada.serial.strip(), "estado": "En uso", "notas": entrada.notas,
    })
    return _d(db.equipo(eid))


@app.put("/api/equipos/{eid}")
def api_editar_equipo(eid: str, entrada: EquipoIn, db: DB = D):
    if not db.equipo(eid):
        raise HTTPException(404, "Equipo no encontrado.")
    db.actualizar("equipos", "id", eid, {
        "tipo": entrada.tipo, "marca": entrada.marca.strip(),
        "modelo": entrada.modelo.strip(), "serial": entrada.serial.strip(),
        "notas": entrada.notas,
    })
    return _d(db.equipo(eid))


@app.delete("/api/equipos/{eid}")
def api_borrar_equipo(eid: str, db: DB = D):
    db.borrar("equipos", "id", eid)
    return {"ok": True}


# --------------------------------------------------------------- órdenes ----
@app.get("/api/ordenes")
def api_ordenes(estado: str = "activas", db: DB = D):
    if estado == "todas":
        filas = db.ordenes_todas()
    else:
        filas = db.ordenes_activas()
    return [_orden_resumen(db, o) for o in filas]


@app.post("/api/ordenes")
def api_crear_orden(entrada: OrdenIn, db: DB = D):
    if not db.cliente(entrada.cliente_id):
        raise HTTPException(400, "Elegí un cliente válido.")
    items = [
        {"descripcion": i.descripcion, "cantidad": max(1, i.cantidad),
         "precio_unitario": max(0.0, i.precio_unitario), "tipo": i.tipo,
         "codigo": getattr(i, "codigo", "") or "",
         "origen": getattr(i, "origen", "") or "",
         "proveedor": getattr(i, "proveedor", "") or ""}
        for i in entrada.items
    ]
    if not items:
        raise HTTPException(400, "La orden necesita al menos un ítem.")
    faltan = servicios.chequear_stock(db, items)
    if faltan:
        raise HTTPException(409, "Sin stock: " + "; ".join(faltan) + ". Reponé o marcá pendiente de proveedor.")
    oid = servicios.crear_orden(
        db, entrada.cliente_id, entrada.equipo_id, entrada.modalidad,
        entrada.problema, entrada.diagnostico, entrada.fecha_prometida, items,
        descuento=entrada.descuento, recargo=entrada.recargo,
        descuento_pct=entrada.descuento_pct, recargo_pct=entrada.recargo_pct,
    )
    return _orden_resumen(db, db.orden(oid))


@app.get("/api/ordenes/{oid}")
def api_orden(oid: str, db: DB = D):
    o = db.orden(oid)
    if not o:
        raise HTTPException(404, "Orden no encontrada.")
    d = _orden_resumen(db, o)
    d["historial"] = json.loads(o["historial"] or "[]")
    d["estados_posibles"] = servicios.estados_posibles_orden(db, oid)
    equipo = db.equipo(o["equipo_id"]) if o["equipo_id"] else None
    return {
        "orden": d,
        "cliente": _d(db.cliente(o["cliente_id"])),
        "equipo": _d(equipo),
        "items": [_d(r) for r in db.orden_items(oid)],
    }


@app.post("/api/ordenes/{oid}/estado")
def api_estado_orden(oid: str, body: dict, db: DB = D):
    nuevo = (body or {}).get("nuevo", "")
    if not servicios.cambiar_estado_orden(db, oid, nuevo):
        raise HTTPException(400, f"No se puede pasar a «{nuevo}» desde el estado actual.")
    return _orden_resumen(db, db.orden(oid))


@app.post("/api/ordenes/{oid}/items")
def api_agregar_item(oid: str, item: ItemIn, db: DB = D):
    if not db.orden(oid):
        raise HTTPException(404, "Orden no encontrada.")
    nuevo = {
        "descripcion": item.descripcion, "cantidad": max(1, item.cantidad),
        "precio_unitario": max(0.0, item.precio_unitario), "tipo": item.tipo,
        "codigo": item.codigo, "origen": item.origen or "", "proveedor": item.proveedor or "",
    }
    # En órdenes cerradas el stock ya se devolvió: se agrega sin consumir.
    cerrada = servicios._orden_cerrada(db, oid)
    if not cerrada:
        faltan = servicios.chequear_stock(db, [nuevo])
        if faltan:
            raise HTTPException(409, "Sin stock: " + "; ".join(faltan) + ". Reponé, marcá origen proveedor o elegí otro repuesto.")
    servicios.agregar_item(db, oid, nuevo["descripcion"], nuevo["cantidad"], nuevo["precio_unitario"], nuevo["tipo"], nuevo["codigo"], nuevo["origen"], nuevo["proveedor"])
    if not cerrada:
        servicios._ajustar_stock(db, [nuevo], -1)
    return {"items": [_d(r) for r in db.orden_items(oid)], "total": db.total_orden(oid)}


@app.delete("/api/ordenes/{oid}/items/{idx}")
def api_quitar_item(oid: str, idx: int, db: DB = D):
    if not servicios.quitar_item(db, oid, idx):
        raise HTTPException(400, "Ítem no válido.")
    return {"items": [_d(r) for r in db.orden_items(oid)], "total": db.total_orden(oid)}


@app.put("/api/ordenes/{oid}/completa")
def api_editar_orden_completa(oid: str, entrada: OrdenCompletaIn, db: DB = D):
    """Guarda la orden completa de una vez (cabecera, ítems, adelanto, ajuste).

    Si falta stock para los ítems, responde 409 y no cambia nada.
    """
    o = db.orden(oid)
    if not o:
        raise HTTPException(404, "Orden no encontrada.")
    cliente_id = entrada.cliente_id or o["cliente_id"]  # no pisar con vacío
    if not db.cliente(cliente_id):
        raise HTTPException(400, "Elegí un cliente válido.")
    if not entrada.items:
        raise HTTPException(400, "La orden necesita al menos un ítem.")
    items = [i.dict() for i in entrada.items]
    ok, faltan = servicios.actualizar_orden_completa(
        db, oid, cliente_id, entrada.equipo_id, entrada.modalidad,
        entrada.problema, entrada.diagnostico, entrada.fecha_prometida, items,
        adelanto=entrada.adelanto, descuento=entrada.descuento,
        recargo=entrada.recargo, descuento_pct=entrada.descuento_pct,
        recargo_pct=entrada.recargo_pct,
    )
    if not ok:
        if faltan:
            raise HTTPException(
                409,
                "Sin stock: " + "; ".join(faltan) + ". Reponé, marcá origen proveedor o elegí otro repuesto.",
            )
        raise HTTPException(404, "Orden no encontrada.")
    return _orden_resumen(db, db.orden(oid))


@app.put("/api/ordenes/{oid}")
def api_editar_orden(oid: str, entrada: OrdenEditarIn, db: DB = D):
    """Actualiza los datos de la reparación (cliente, equipo, modalidad, problema…)."""
    if entrada.cliente_id and not db.cliente(entrada.cliente_id):
        raise HTTPException(400, "Elegí un cliente válido.")
    if not servicios.actualizar_orden(
        db, oid, entrada.cliente_id, entrada.equipo_id, entrada.modalidad,
        entrada.problema, entrada.diagnostico, entrada.fecha_prometida,
    ):
        raise HTTPException(404, "Orden no encontrada.")
    return _orden_resumen(db, db.orden(oid))


@app.put("/api/ordenes/{oid}/items/{idx}")
def api_editar_item_orden(oid: str, idx: int, item: ItemIn, db: DB = D):
    """Actualiza un ítem existente: descripción, cantidad, precio, tipo, origen…"""
    if not db.orden(oid):
        raise HTTPException(404, "Orden no encontrada.")
    nuevo = {
        "descripcion": item.descripcion, "cantidad": max(1, item.cantidad),
        "precio_unitario": max(0.0, item.precio_unitario), "tipo": item.tipo or "servicio",
        "codigo": item.codigo or "", "origen": item.origen or "", "proveedor": item.proveedor or "",
    }
    # El ítem viejo devolverá su stock al reemplazarse: si es el mismo repuesto
    # de taller, solo el aumento neto de cantidad tiene que entrar en stock.
    # En órdenes cerradas el stock ya se devolvió: se edita sin reconciliar.
    cerrada = servicios._orden_cerrada(db, oid)
    if not cerrada:
        actuales = [dict(i) for i in db.orden_items(oid)]
        viejo = actuales[idx] if 0 <= idx < len(actuales) else None
        mismo_repuesto = (
            viejo is not None
            and nuevo["codigo"] and nuevo["codigo"] == viejo.get("codigo")
            and nuevo["tipo"] in ("repuesto", "insumo") and viejo.get("tipo") in ("repuesto", "insumo")
            and nuevo["origen"] != "proveedor" and viejo.get("origen") != "proveedor"
        )
        if mismo_repuesto:
            delta = nuevo["cantidad"] - max(1, viejo.get("cantidad", 1))
            check = [{**nuevo, "cantidad": delta}] if delta > 0 else []
        else:
            check = [nuevo]
        faltan = servicios.chequear_stock(db, check) if check else []
        if faltan:
            raise HTTPException(409, "Sin stock: " + "; ".join(faltan) + ". Reponé, marcá origen proveedor o elegí otro repuesto.")
    if not servicios.editar_item_orden(
        db, oid, idx, nuevo["descripcion"], nuevo["cantidad"], nuevo["precio_unitario"],
        nuevo["tipo"], nuevo["codigo"], nuevo["origen"], nuevo["proveedor"],
    ):
        raise HTTPException(404, "Ítem no válido.")
    return {"items": [_d(r) for r in db.orden_items(oid)], "total": db.total_orden(oid)}


@app.post("/api/ordenes/{oid}/ajuste")
def api_ajuste_orden(oid: str, entrada: AjusteIn, db: DB = D):
    """Aplica un descuento y/o un aumento (monto fijo y/o porcentaje) al total."""
    if not servicios.ajustar_orden(
        db, oid, entrada.descuento, entrada.recargo,
        entrada.descuento_pct, entrada.recargo_pct,
    ):
        raise HTTPException(404, "Orden no encontrada.")
    return _orden_resumen(db, db.orden(oid))


@app.post("/api/ordenes/{oid}/adelanto")
def api_adelanto(oid: str, body: dict, db: DB = D):
    if not db.orden(oid):
        raise HTTPException(404, "Orden no encontrada.")
    try:
        valor = max(0.0, float((body or {}).get("adelanto", 0)))
    except (TypeError, ValueError):
        raise HTTPException(400, "Adelanto inválido.")
    db.actualizar("ordenes", "id", oid, {"adelanto": valor})
    return _orden_resumen(db, db.orden(oid))


@app.get("/api/ordenes/{oid}/whatsapp")
def api_whatsapp(oid: str, db: DB = D):
    o = db.orden(oid)
    if not o:
        raise HTTPException(404, "Orden no encontrada.")
    c = db.cliente(o["cliente_id"])
    if not c or not c["telefono"]:
        raise HTTPException(400, "El cliente no tiene teléfono cargado.")
    texto = servicios.mensaje_orden_listo(
        c["nombre"], oid, db.descripcion_equipo(o["equipo_id"]), config_mod.negocio(db)["nombre"]
    )
    return {"url": servicios.whatsapp_url(c["telefono"], texto), "mensaje": texto}


@app.get("/api/ordenes/{oid}/recibo", response_class=HTMLResponse)
def api_recibo(oid: str, db: DB = D):
    if not db.orden(oid):
        raise HTTPException(404, "Orden no encontrada.")
    return servicios.recibo_html(db, oid)


@app.get("/api/ordenes/{oid}/ticket", response_class=HTMLResponse)
def api_ticket_termico(oid: str, ancho: str = "80", db: DB = D):
    """Ticket térmico de la orden. `?ancho=58` para mini impresoras."""
    if ancho not in ("80", "58"):
        raise HTTPException(400, "Ancho no soportado: usá 80 o 58.")
    if not db.orden(oid):
        raise HTTPException(404, "Orden no encontrada.")
    return _ticket_orden_html(db, oid, ancho)


# ----------------------------------------------------------- presupuestos ----
@app.get("/api/presupuestos")
def api_presupuestos(estado: str = "abiertos", db: DB = D):
    if estado == "todos":
        filas = db.presupuestos_todos()
    else:
        filas = db.presupuestos_abiertos()
    return [_presupuesto_resumen(db, p) for p in filas]


@app.post("/api/presupuestos")
def api_crear_presupuesto(entrada: PresupuestoIn, db: DB = D):
    if not db.cliente(entrada.cliente_id):
        raise HTTPException(400, "Elegí un cliente válido.")
    items = [
        {"descripcion": i.descripcion, "cantidad": max(1, i.cantidad),
         "precio_unitario": max(0.0, i.precio_unitario), "tipo": i.tipo or "servicio",
         "codigo": i.codigo or "", "origen": i.origen or "", "proveedor": i.proveedor or ""}
        for i in entrada.items
    ]
    if not items:
        raise HTTPException(400, "El presupuesto necesita al menos un ítem.")
    pid = servicios.crear_presupuesto(
        db, entrada.cliente_id, entrada.equipo_id, entrada.modalidad,
        entrada.problema, entrada.validez_dias, items,
        descuento=entrada.descuento, recargo=entrada.recargo,
        descuento_pct=entrada.descuento_pct, recargo_pct=entrada.recargo_pct,
    )
    return _presupuesto_resumen(db, db.presupuesto(pid))


@app.put("/api/presupuestos/{pid}")
def api_editar_presupuesto(pid: str, entrada: PresupuestoEditarIn, db: DB = D):
    """Actualiza la cabecera del presupuesto (cliente, equipo, modalidad…)."""
    p = db.presupuesto(pid)
    if not p:
        raise HTTPException(404, "Presupuesto no encontrado.")
    cliente_id = entrada.cliente_id or p["cliente_id"]  # no pisar con vacío
    if not db.cliente(cliente_id):
        raise HTTPException(400, "Elegí un cliente válido.")
    if not servicios.actualizar_presupuesto(
        db, pid, cliente_id, entrada.equipo_id, entrada.modalidad,
        entrada.problema, entrada.validez_dias,
    ):
        raise HTTPException(404, "Presupuesto no encontrado.")
    return _presupuesto_resumen(db, db.presupuesto(pid))


@app.put("/api/presupuestos/{pid}/completa")
def api_editar_presupuesto_completa(pid: str, entrada: PresupuestoCompletaIn, db: DB = D):
    """Guarda el presupuesto completo de una vez (cabecera, ítems y ajuste)."""
    p = db.presupuesto(pid)
    if not p:
        raise HTTPException(404, "Presupuesto no encontrado.")
    cliente_id = entrada.cliente_id or p["cliente_id"]  # no pisar con vacío
    if not db.cliente(cliente_id):
        raise HTTPException(400, "Elegí un cliente válido.")
    if not entrada.items:
        raise HTTPException(400, "El presupuesto necesita al menos un ítem.")
    items = [i.dict() for i in entrada.items]
    ok = servicios.actualizar_presupuesto_completa(
        db, pid, cliente_id, entrada.equipo_id, entrada.modalidad,
        entrada.problema, entrada.validez_dias, items,
        descuento=entrada.descuento, recargo=entrada.recargo,
        descuento_pct=entrada.descuento_pct, recargo_pct=entrada.recargo_pct,
    )
    if not ok:
        raise HTTPException(404, "Presupuesto no encontrado.")
    return _presupuesto_resumen(db, db.presupuesto(pid))


@app.get("/api/presupuestos/{pid}")
def api_presupuesto(pid: str, db: DB = D):
    p = db.presupuesto(pid)
    if not p:
        raise HTTPException(404, "Presupuesto no encontrado.")
    d = _presupuesto_resumen(db, p)
    d["historial"] = json.loads(p["historial"] or "[]")
    d["estados_posibles"] = servicios.estados_posibles_presupuesto(db, pid)
    equipo = db.equipo(p["equipo_id"]) if p["equipo_id"] else None
    return {
        "presupuesto": d,
        "cliente": _d(db.cliente(p["cliente_id"])),
        "equipo": _d(equipo),
        "items": [_d(r) for r in db.presupuesto_items(pid)],
    }


@app.post("/api/presupuestos/{pid}/estado")
def api_estado_presupuesto(pid: str, body: dict, db: DB = D):
    nuevo = (body or {}).get("nuevo", "")
    if not servicios.cambiar_estado_presupuesto(db, pid, nuevo):
        raise HTTPException(400, f"No se puede pasar a «{nuevo}» desde el estado actual.")
    return _presupuesto_resumen(db, db.presupuesto(pid))


@app.post("/api/presupuestos/{pid}/items")
def api_agregar_item_presupuesto(pid: str, item: ItemIn, db: DB = D):
    if not db.presupuesto(pid):
        raise HTTPException(404, "Presupuesto no encontrado.")
    servicios.agregar_item_presupuesto(
        db, pid, item.descripcion, max(1, item.cantidad), max(0.0, item.precio_unitario),
        item.tipo or "servicio", item.codigo or "", item.origen or "", item.proveedor or "",
    )
    return {"items": [_d(r) for r in db.presupuesto_items(pid)], "total": db.total_presupuesto(pid)}


@app.delete("/api/presupuestos/{pid}/items/{idx}")
def api_quitar_item_presupuesto(pid: str, idx: int, db: DB = D):
    if not servicios.quitar_item_presupuesto(db, pid, idx):
        raise HTTPException(400, "Ítem no válido.")
    return {"items": [_d(r) for r in db.presupuesto_items(pid)], "total": db.total_presupuesto(pid)}


@app.post("/api/presupuestos/{pid}/ajuste")
def api_ajuste_presupuesto(pid: str, entrada: AjusteIn, db: DB = D):
    """Aplica un descuento y/o un aumento (monto fijo y/o porcentaje) al total."""
    if not servicios.ajustar_presupuesto(
        db, pid, entrada.descuento, entrada.recargo,
        entrada.descuento_pct, entrada.recargo_pct,
    ):
        raise HTTPException(404, "Presupuesto no encontrado.")
    return _presupuesto_resumen(db, db.presupuesto(pid))


@app.post("/api/presupuestos/{pid}/convertir")
def api_convertir_presupuesto(pid: str, db: DB = D):
    oid = servicios.convertir_presupuesto_en_orden(db, pid)
    if not oid:
        raise HTTPException(400, "El presupuesto debe estar «Aprobado» para convertirse en orden.")
    return {"orden_id": oid}


@app.get("/api/presupuestos/{pid}/whatsapp")
def api_whatsapp_presupuesto(pid: str, db: DB = D):
    p = db.presupuesto(pid)
    if not p:
        raise HTTPException(404, "Presupuesto no encontrado.")
    c = db.cliente(p["cliente_id"])
    if not c or not c["telefono"]:
        raise HTTPException(400, "El cliente no tiene teléfono cargado.")
    total = db.total_presupuesto(pid)
    texto = servicios.mensaje_presupuesto_aprobado(
        c["nombre"], pid, total, db.descripcion_equipo(p["equipo_id"]), config_mod.negocio(db)["nombre"]
    )
    return {"url": servicios.whatsapp_url(c["telefono"], texto), "mensaje": texto}


@app.get("/api/presupuestos/{pid}/imprimir", response_class=HTMLResponse)
def api_imprimir_presupuesto(pid: str, db: DB = D):
    if not db.presupuesto(pid):
        raise HTTPException(404, "Presupuesto no encontrado.")
    return servicios.presupuesto_html(db, pid)


# ---------------------------------------------------------------- tickets ----
@app.get("/api/tickets")
def api_tickets(estado: str = "abiertos", db: DB = D):
    filas = db.tickets_abiertos() if estado != "todos" else db.tickets_todos()
    salida = []
    for t in filas:
        d = _d(t)
        d["cliente_nombre"] = db.nombre_cliente(t["cliente_id"])
        d["historial"] = json.loads(t["historial"] or "[]")
        salida.append(d)
    return salida


@app.post("/api/tickets")
def api_crear_ticket(entrada: TicketIn, db: DB = D):
    if not entrada.asunto.strip():
        raise HTTPException(400, "El asunto es obligatorio.")
    tid = db.proximo_id("tickets", "TKT")
    db.insertar("tickets", {
        "id": tid, "cliente_id": entrada.cliente_id, "asunto": entrada.asunto.strip(),
        "modo": entrada.modo, "prioridad": entrada.prioridad, "estado": "Abierto",
        "descripcion": entrada.descripcion, "sesion_remota": entrada.sesion_remota.strip(),
        "historial": json.dumps([f"{ahora()} · Ticket creado — {entrada.modo}"], ensure_ascii=False),
        "creado": ahora(),
    })
    return _d(db.ticket(tid))


@app.get("/api/tickets/{tid}")
def api_ticket(tid: str, db: DB = D):
    t = db.ticket(tid)
    if not t:
        raise HTTPException(404, "Ticket no encontrado.")
    d = _d(t)
    d["historial"] = json.loads(t["historial"] or "[]")
    d["estados_posibles"] = servicios.estados_posibles_ticket(db, tid)
    d["cliente_nombre"] = db.nombre_cliente(t["cliente_id"])
    return d


@app.put("/api/tickets/{tid}")
def api_editar_ticket(tid: str, entrada: TicketIn, db: DB = D):
    """Actualiza asunto, modo, prioridad, descripción y sesión de un ticket."""
    t = db.ticket(tid)
    if not t:
        raise HTTPException(404, "Ticket no encontrado.")
    if not entrada.asunto.strip():
        raise HTTPException(400, "El asunto es obligatorio.")
    if entrada.cliente_id and not db.cliente(entrada.cliente_id):
        raise HTTPException(400, "Elegí un cliente válido.")
    db.actualizar("tickets", "id", tid, {
        "cliente_id": entrada.cliente_id or t["cliente_id"],
        "asunto": entrada.asunto.strip(),
        "modo": entrada.modo,
        "prioridad": entrada.prioridad,
        "descripcion": entrada.descripcion,
        "sesion_remota": entrada.sesion_remota.strip(),
    })
    return _d(db.ticket(tid))


@app.put("/api/tickets/{tid}/completa")
def api_editar_ticket_completa(tid: str, entrada: TicketCompletaIn, db: DB = D):
    """Guarda el ticket completo de una vez (cabecera y un avance opcional)."""
    t = db.ticket(tid)
    if not t:
        raise HTTPException(404, "Ticket no encontrado.")
    if not entrada.asunto.strip():
        raise HTTPException(400, "El asunto es obligatorio.")
    cliente_id = entrada.cliente_id or t["cliente_id"]  # no pisar con vacío
    if not db.cliente(cliente_id):
        raise HTTPException(400, "Elegí un cliente válido.")
    if not servicios.actualizar_ticket_completa(
        db, tid, cliente_id, entrada.asunto, entrada.modo, entrada.prioridad,
        entrada.descripcion, entrada.sesion_remota, entrada.avance,
    ):
        raise HTTPException(404, "Ticket no encontrado.")
    return _d(db.ticket(tid))


@app.post("/api/tickets/{tid}/estado")
def api_estado_ticket(tid: str, body: dict, db: DB = D):
    nuevo = (body or {}).get("nuevo", "")
    if not servicios.cambiar_estado_ticket(db, tid, nuevo):
        raise HTTPException(400, f"No se puede pasar a «{nuevo}» desde el estado actual.")
    return _d(db.ticket(tid))


@app.post("/api/tickets/{tid}/avance")
def api_avance_ticket(tid: str, body: dict, db: DB = D):
    texto = (body or {}).get("texto", "").strip()
    if not texto:
        raise HTTPException(400, "Escribí un avance.")
    servicios.agregar_avance_ticket(db, tid, texto)
    return _d(db.ticket(tid))


@app.delete("/api/tickets/{tid}")
def api_borrar_ticket(tid: str, db: DB = D):
    db.borrar("tickets", "id", tid)
    return {"ok": True}


# -------------------------------------------------------------- retiros ----
@app.get("/api/retiros")
def api_retiros(estado: str = "pendientes", db: DB = D):
    filas = db.retiros_pendientes() if estado != "todos" else db.retiros_todos()
    salida = []
    for r in filas:
        d = _d(r)
        d["cliente_nombre"] = db.nombre_cliente(r["cliente_id"])
        cliente = db.cliente(r["cliente_id"])
        d["telefono"] = (cliente["telefono"] if cliente else "") or ""
        salida.append(d)
    return salida


@app.post("/api/retiros")
def api_crear_retiro(entrada: RetiroIn, db: DB = D):
    if not db.cliente(entrada.cliente_id):
        raise HTTPException(400, "Elegí un cliente válido.")
    rid = db.proximo_id("retiros", "RE")
    db.insertar("retiros", {
        "id": rid, "cliente_id": entrada.cliente_id, "orden_id": entrada.orden_id,
        "tipo": entrada.tipo, "estado": "Pendiente",
        "fecha": entrada.fecha or hoy_iso(), "direccion": entrada.direccion.strip(),
        "descripcion": entrada.descripcion.strip(), "creado": ahora(),
    })
    return _d(db.retiro(rid))


@app.put("/api/retiros/{rid}")
def api_editar_retiro(rid: str, entrada: RetiroIn, db: DB = D):
    """Actualiza tipo, fecha, dirección y detalle de un retiro/entrega."""
    r = db.retiro(rid)
    if not r:
        raise HTTPException(404, "Retiro no encontrado.")
    if entrada.cliente_id and not db.cliente(entrada.cliente_id):
        raise HTTPException(400, "Elegí un cliente válido.")
    db.actualizar("retiros", "id", rid, {
        "cliente_id": entrada.cliente_id or r["cliente_id"],
        # El retiro puede estar vinculado a una orden: si el editor no manda
        # orden_id (la pantalla de edición no lo expone), se conserva el vínculo.
        "orden_id": entrada.orden_id or r["orden_id"],
        "tipo": entrada.tipo,
        "fecha": entrada.fecha or r["fecha"],
        "direccion": entrada.direccion.strip(),
        "descripcion": entrada.descripcion.strip(),
    })
    return _d(db.retiro(rid))


@app.post("/api/retiros/{rid}/estado")
def api_estado_retiro(rid: str, body: dict, db: DB = D):
    nuevo = (body or {}).get("nuevo", "")
    if not servicios.cambiar_estado_retiro(db, rid, nuevo):
        raise HTTPException(400, f"No se puede pasar a «{nuevo}» desde el estado actual.")
    return _d(db.retiro(rid))


@app.delete("/api/retiros/{rid}")
def api_borrar_retiro(rid: str, db: DB = D):
    db.borrar("retiros", "id", rid)
    return {"ok": True}


@app.get("/api/retiros/{rid}/ticket", response_class=HTMLResponse)
def api_ticket_retiro(rid: str, ancho: str = "80", db: DB = D):
    """Ticket térmico de retiro/entrega. `?ancho=58` para mini impresoras."""
    if ancho not in ("80", "58"):
        raise HTTPException(400, "Ancho no soportado: usá 80 o 58.")
    if not db.retiro(rid):
        raise HTTPException(404, "Retiro no encontrado.")
    return _ticket_retiro_html(db, rid, ancho)


# ------------------------------------------------------------ proveedores ----
@app.get("/api/proveedores")
def api_proveedores(db: DB = D):
    return [_d(r) for r in db.proveedores_listar()]


@app.post("/api/proveedores")
def api_crear_proveedor(entrada: ProveedorIn, db: DB = D):
    nombre = entrada.nombre.strip()
    if not nombre:
        raise HTTPException(400, "El nombre del proveedor es obligatorio.")
    existente = db.proveedor_por_nombre(nombre)
    if existente:
        return {"ok": True, "proveedor": _d(existente), "ya_existia": True}
    pid = db.proveedor_crear(nombre)
    return {"ok": True, "proveedor": _d(db.proveedor(pid))}


@app.put("/api/proveedores/{pid}")
def api_editar_proveedor(pid: str, entrada: ProveedorIn, db: DB = D):
    """Renombra un proveedor existente."""
    if not db.proveedor(pid):
        raise HTTPException(404, "Proveedor no encontrado.")
    nombre = entrada.nombre.strip()
    if not nombre:
        raise HTTPException(400, "El nombre del proveedor es obligatorio.")
    viejo = db.proveedor(pid)
    db.actualizar("proveedores", "id", pid, {"nombre": nombre})
    # Renombrar es renombrar: los ítems de precios que apuntaban al nombre
    # viejo se actualizan, así los badges «Pend. proveedor · X» quedan al día.
    if viejo and viejo["nombre"] != nombre:
        db.actualizar("precios", "proveedor", viejo["nombre"], {"proveedor": nombre})
    return _d(db.proveedor(pid))


@app.delete("/api/proveedores/{pid}")
def api_borrar_proveedor(pid: str, db: DB = D):
    db.borrar("proveedores", "id", pid)
    return {"ok": True}


# --------------------------------------------------------------- precios ----
@app.get("/api/precios")
def api_precios(q: str = "", categoria: str = "", db: DB = D):
    filas = db.precios_todos()
    if categoria:
        filas = [p for p in filas if p["categoria"] == categoria]
    if q:
        t = q.lower()
        filas = [p for p in filas if t in p["descripcion"].lower() or t in (p["codigo"] or "").lower()]
    return [_d(p) for p in filas]


@app.get("/api/precios/categorias")
def api_categorias(db: DB = D):
    return db.categorias_precio()


@app.post("/api/precios")
def api_crear_precio(entrada: PrecioIn, db: DB = D):
    if not entrada.descripcion.strip():
        raise HTTPException(400, "La descripción es obligatoria.")
    precios.aplicar(db, [{
        "codigo": entrada.codigo.strip(), "descripcion": entrada.descripcion.strip(),
        "categoria": entrada.categoria or "General", "precio": max(0.0, entrada.precio),
        "unidad": entrada.unidad or "servicio",
        "stock": max(-1, entrada.stock), "proveedor": entrada.proveedor.strip(),
    }], reemplazar=False)
    return {"ok": True}


@app.put("/api/precios/{pid}")
def api_editar_precio(pid: str, entrada: PrecioIn, db: DB = D):
    if not db.precio(pid):
        raise HTTPException(404, "Precio no encontrado.")
    db.actualizar("precios", "id", pid, {
        "codigo": entrada.codigo.strip(), "descripcion": entrada.descripcion.strip(),
        "categoria": entrada.categoria or "General", "precio": max(0.0, entrada.precio),
        "unidad": entrada.unidad or "servicio",
        "stock": max(-1, entrada.stock), "proveedor": entrada.proveedor.strip(),
    })
    return _d(db.precio(pid))


@app.delete("/api/precios/{pid}")
def api_borrar_precio(pid: str, db: DB = D):
    db.borrar("precios", "id", pid)
    return {"ok": True}


@app.post("/api/precios/{pid}/stock")
def api_stock_precio(pid: str, body: dict, db: DB = D):
    """Ajusta el stock de un ítem (por ejemplo al recibir mercadería)."""
    if not db.precio(pid):
        raise HTTPException(404, "Precio no encontrado.")
    try:
        stock = max(-1, int((body or {}).get("stock", -1)))
    except (TypeError, ValueError):
        raise HTTPException(400, "Stock inválido.")
    db.actualizar("precios", "id", pid, {"stock": stock})
    return _d(db.precio(pid))


@app.post("/api/precios/importar")
def api_importar_precios(archivo: UploadFile = File(...), reemplazar: bool = False, db: DB = D):
    if not archivo.filename:
        raise HTTPException(400, "Elegí un archivo.")
    nombre = Path(archivo.filename or "archivo").name
    ext = Path(nombre).suffix.lower()
    if ext not in (".csv", ".txt", ".xlsx", ".xlsm"):
        raise HTTPException(400, f"Extensión no soportada: {ext}. Usá .csv, .xlsx o .txt")
    with tempfile.TemporaryDirectory() as tmp:
        ruta = Path(tmp) / nombre
        ruta.write_bytes(archivo.file.read())
        try:
            items, errores, pct = precios.parsear_archivo(ruta)
        except ValueError as e:
            raise HTTPException(400, str(e))
        if not items and not errores:
            raise HTTPException(400, "El archivo está vacío.")
        # La plantilla es para AJUSTAR precios de ítems existentes: los ítems
        # nuevos se agregan desde la web (o la CLI), no importando una planilla.
        nuevos = [
            it["descripcion"]
            for it in items
            if it.get("codigo") and not db.precio_por_codigo(it["codigo"])
        ]
        if nuevos:
            raise HTTPException(
                400,
                "La plantilla actualiza precios de ítems existentes. Los ítems "
                "nuevos se agregan desde la web: " + "; ".join(nuevos[:5]) + (
                    "…" if len(nuevos) > 5 else ""
                ),
            )
        precios.aplicar(db, items, reemplazar=reemplazar)
    return {"importados": len(items), "errores": errores, "ajuste_pct": pct if pct else 0}


@app.get("/api/precios/plantilla")
def api_plantilla(db: DB = D):
    """Exporta la plantilla xlsx (Excel) con la lista actual y celda de ajuste %.

    La celda B1 lleva el ajuste global (ej: 4 para IPC): al importar el
    archivo, ese porcentaje se aplica a todos los precios.
    """
    ruta = precios.generar_plantilla_xlsx(db)
    return FileResponse(ruta, filename="plantilla_precios.xlsx", media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@app.post("/api/precios/porcentaje")
def api_porcentaje(body: dict, db: DB = D):
    categoria = (body or {}).get("categoria", "__todas__")
    try:
        pct = float((body or {}).get("pct", 0))
    except (TypeError, ValueError):
        raise HTTPException(400, "Porcentaje inválido.")
    if categoria not in db.categorias_precio() and categoria != "__todas__":
        raise HTTPException(400, "Categoría no válida.")
    n = precios.actualizar_porcentaje(db, categoria, pct)
    return {"actualizados": n}


# -------------------------------------------------------------- respaldos ----
@app.get("/api/respaldos")
def api_respaldos(request: Request, db: DB = D):
    """Lista los respaldos de la base actual (la del tenant en el SaaS)."""
    if not _acceso_ok(request):
        raise HTTPException(401, "Ingresá primero.")
    lista = []
    for p in db.listar_backups():
        st = p.stat()
        lista.append({"nombre": p.name, "fecha": st.st_mtime, "kb": st.st_size // 1024})
    return lista


@app.post("/api/respaldos")
def api_crear_respaldo(request: Request, db: DB = D):
    """Respalda la base actual (la del tenant en el SaaS)."""
    if not _acceso_ok(request):
        raise HTTPException(401, "Ingresá primero.")
    import saas

    destino = db.hacer_backup()
    db.limpiar_backups(10)
    slug = getattr(db, "tenant_slug", "")
    nombre = next((x["nombre"] for x in saas.listar() if x["slug"] == slug), slug) if saas.modo_activo() else ""
    saas.registrar_evento(
        "respaldo",
        f"El negocio creó un respaldo de su base ({destino.name}).",
        tenant=nombre,
        ip=_ip(request),
    )
    return {"ok": True, "nombre": destino.name}


@app.post("/api/respaldos/restaurar")
def api_restaurar(request: Request, body: dict, db: DB = D):
    """Restaura un respaldo de la base actual (solo los de su propia carpeta)."""
    if not _acceso_ok(request):
        raise HTTPException(401, "Ingresá primero.")
    nombre = Path((body or {}).get("archivo", "")).name
    archivo = next((p for p in db.listar_backups() if p.name == nombre), None)
    if not archivo:
        raise HTTPException(404, "Respaldo no encontrado.")
    db.restaurar_backup(archivo)
    return {"ok": True}


# --------------------------------------------------- knowledge base ----
# Rutas, listado y carpetas de cliente viven en kb.py (compartido con la CLI).


def _kb_enriquecer(listado: dict, db: DB) -> dict:
    """Agrega el nombre del cliente a las carpetas vinculadas, si aún existe."""
    por_id = {c["id"]: c["nombre"] for c in db.clientes_buscar()}
    for c in listado["carpetas"]:
        cid = c.get("cliente_id")
        c["cliente_nombre"] = por_id.get(cid, "") if cid else ""
    return listado


@app.get("/api/knowledge")
def api_kb_listar(ruta: str = "", db: DB = D):
    # Backfill: cualquier cliente que ya existía (antes de esta función)
    # recibe su carpeta la primera vez que se abre la Knowledge base.
    try:
        _, errores = kb.sincronizar_carpetas_cliente(db)
        if errores:
            print(f"[kb] aviso backfill: {'; '.join(errores)}", flush=True)
        listado = kb.listar(ruta)
    except FileNotFoundError:
        raise HTTPException(404, "Carpeta no encontrada.")
    except ValueError as e:
        raise HTTPException(400, str(e))
    return _kb_enriquecer(listado, db)


@app.post("/api/knowledge/carpeta")
def api_kb_carpeta(body: dict, db: DB = D):
    nombre = (body or {}).get("nombre", "").strip()
    ruta = (body or {}).get("ruta", "") or ""
    if not nombre or "/" in nombre or "\\" in nombre or nombre in (".", ".."):
        raise HTTPException(400, "Nombre de carpeta inválido.")
    # La raíz debe existir; las carpetas de cliente se crean solas al
    # cargar un cliente, no a mano (para no pisar una carpeta vinculada).
    try:
        destino = kb.ruta_kb(ruta)
    except ValueError as e:
        raise HTTPException(400, str(e))
    if not destino.is_dir():
        if not ruta:
            destino.mkdir(parents=True, exist_ok=True)
        else:
            raise HTTPException(400, "Carpeta destino no válida.")
    if (destino / nombre).exists():
        raise HTTPException(400, "Ya existe una carpeta con ese nombre.")
    (destino / nombre).mkdir(parents=True, exist_ok=True)
    return _kb_enriquecer(kb.listar(ruta), db)


@app.post("/api/knowledge/archivo")
def api_kb_archivo(ruta: str = "", archivos: list[UploadFile] = File(...), db: DB = D):
    try:
        destino = kb.ruta_kb(ruta)
    except ValueError as e:
        raise HTTPException(400, str(e))
    # La raíz se crea sola en la primera subida (igual que en el listado);
    # una subcarpeta inexistente es un error real.
    if not destino.exists():
        if not ruta:
            destino.mkdir(parents=True, exist_ok=True)
        else:
            raise HTTPException(400, "Carpeta destino no válida.")
    elif not destino.is_dir():
        raise HTTPException(400, "Carpeta destino no válida.")
    subidos = 0
    rechazados = []
    for a in archivos:
        nombre = Path(a.filename or "archivo").name
        if not nombre or nombre in (".", ".."):
            rechazados.append(f"{nombre or '(sin nombre)'} (nombre no válido)")
            continue
        if nombre.startswith("."):
            rechazados.append(f"{nombre} (archivos ocultos no se admiten)")
            continue
        if (destino / nombre).exists():
            rechazados.append(f"{nombre} (ya existe; borralo primero para reemplazarlo)")
            continue
        datos = a.file.read()
        if not datos:
            rechazados.append(f"{nombre} (vacío)")
            continue
        if len(datos) > kb.KB_MAX_ARCHIVO:
            rechazados.append(f"{nombre} (supera los 50 MB)")
            continue
        (destino / nombre).write_bytes(datos)
        subidos += 1
    if rechazados:
        return {"subidos": subidos, "rechazados": rechazados}
    if not subidos:
        raise HTTPException(400, "No se subió ningún archivo.")
    return _kb_enriquecer(kb.listar(ruta), db)


@app.get("/api/knowledge/archivo")
def api_kb_ver(ruta: str = "", db: DB = D):
    try:
        archivo = kb.ruta_kb(ruta)
    except ValueError as e:
        raise HTTPException(400, str(e))
    if not archivo.is_file():
        raise HTTPException(404, "Archivo no encontrado.")
    return FileResponse(archivo, filename=archivo.name)


@app.post("/api/knowledge/renombrar")
def api_kb_renombrar(body: dict, db: DB = D):
    try:
        origen = kb.ruta_kb((body or {}).get("ruta", ""))
    except ValueError as e:
        raise HTTPException(400, str(e))
    nuevo = (body or {}).get("nuevo_nombre", "").strip()
    if not origen.exists():
        raise HTTPException(404, "No encontrado.")
    if not nuevo or "/" in nuevo or "\\" in nuevo or nuevo in (".", ".."):
        raise HTTPException(400, "Nombre inválido.")
    # Las carpetas de cliente se renombran solas cuando se edita el cliente.
    if origen.is_dir() and origen.joinpath(kb._MARCADOR).is_file():
        raise HTTPException(400, "Esta carpeta pertenece a un cliente; su nombre se actualiza al editar el cliente.")
    destino = origen.parent / nuevo
    if destino.exists():
        raise HTTPException(400, "Ya existe algo con ese nombre.")
    origen.rename(destino)
    return _kb_enriquecer(kb.listar(str(origen.parent.relative_to(kb.CARPETA_KB))), db)


@app.delete("/api/knowledge")
def api_kb_borrar(ruta: str = "", db: DB = D):
    try:
        p = kb.ruta_kb(ruta)
    except ValueError as e:
        raise HTTPException(400, str(e))
    if not p.exists():
        raise HTTPException(404, "No encontrado.")
    if p == kb.CARPETA_KB.resolve():
        raise HTTPException(400, "No se puede borrar la raíz.")
    if p.is_dir() and p.joinpath(kb._MARCADOR).is_file():
        raise HTTPException(400, "Esta carpeta pertenece a un cliente; se borra al eliminar el cliente.")
    if p.is_dir():
        shutil.rmtree(p)
    else:
        p.unlink()
    return _kb_enriquecer(kb.listar(str(p.parent.relative_to(kb.CARPETA_KB))), db)


# ------------------------------------------------------- tickets térmicos ----
def _esc(t) -> str:
    """Escapa HTML para los tickets (los datos vienen de lo que carga el usuario)."""
    return html.escape(str(t), quote=True)


def _ticket_orden_html(db: DB, oid: str, ancho: str = "80") -> str:
    o = db.orden(oid)
    c = db.cliente(o["cliente_id"])
    items = db.orden_items(oid)
    total = db.total_orden(oid)
    equipo = _esc(db.descripcion_equipo(o["equipo_id"])) if o["equipo_id"] else ""
    neg = config_mod.negocio(db)
    # Ancho del papel: 80 mm (térmicas de escritorio) o 58 mm (posnet y
    # mini impresoras portátiles). En 58 mm todo va más compacto y las
    # descripciones se recortan antes.
    if ancho == "58":
        mm, w, fs, tfs, sfs, recorte = "58", "50mm", "9.5px", "12px", "12px", 17
    else:
        mm, w, fs, tfs, sfs, recorte = "80", "72mm", "11px", "14px", "14px", 25
    # `origen` puede faltar en bases viejas: chequear con keys() (funciona
    # tanto con sqlite3.Row como con los wrappers de postgres/mysql).
    filas = "".join(
        f"<tr><td class='n'>{i}</td><td class='d'>{_esc(it['descripcion'][:recorte])}"
        f"{_esc('  → pedir' if ('origen' in it.keys() and it['origen'] == 'proveedor') else '')}</td>"
        f"<td>{it['cantidad']}x</td>"
        f"<td class='r'>${it['precio_unitario']:.2f}</td></tr>"
        for i, it in enumerate(items, 1)
    )
    ajustes = ""
    for txt, monto, pct in (
        ("DESCUENTO", o["descuento"], o["descuento_pct"]),
        ("AUMENTO", o["recargo"], o["recargo_pct"]),
    ):
        if (monto or 0) > 0 or (pct or 0) > 0:
            comps = []
            if (pct or 0) > 0:
                comps.append(f"{pct:g}%")
            if (monto or 0) > 0:
                comps.append(f"${monto:.2f}")
            signo = "-" if txt == "DESCUENTO" else "+"
            ajustes += f"<tr><td>{txt}</td><td class='r'>{signo}{' + '.join(comps)}</td></tr>"
    cliente = f"{_esc(c['nombre'])} — {_esc(c['telefono'])}" if c else "—"
    return f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><title>Ticket {oid} · {_esc(neg['nombre'])}</title>
<style>
  @page {{ size: {mm}mm auto; margin: 0; }}
  * {{ margin: 0; padding: 0; box-sizing: border-box;
     -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
  body {{ width: {w}; margin: 0 auto; padding: 4mm 2mm;
         font-family: 'Consolas','Courier New',monospace; font-size: {fs};
         font-weight: 600; color: #000; background: #fff;
         -webkit-text-stroke: 0.25px #000; }}
  .c {{ text-align: center; }}
  .t {{
      text-align: center; font-size: {tfs}; font-weight: 800; letter-spacing: 2px;
      border: 3px solid #000; border-radius: 4px; padding: 2px 0; margin-bottom: 2px;
  }}
  .sep {{ border-top: 2px dashed #000; margin: 3px 0; }}
  table {{ width: 100%; border-collapse: collapse; }}
  td {{ padding: 1px 0; vertical-align: top; }}
  td.n {{ padding-right: 4px; }}
  td.d {{ white-space: nowrap; overflow: hidden; }}
  .r {{ text-align: right; white-space: nowrap; }}
  .tot {{ font-weight: 700; }}
  .saldo {{ font-weight: 800; font-size: {sfs}; }}
  .btn {{ display: block; width: 100%; margin: 4px 0; padding: 8px 0;
         font-family: inherit; font-size: 13px; font-weight: bold;
         border: 2px solid #000; background: #000; color: #fff; }}
  @media print {{ .btn {{ display: none; }} }}
</style></head><body>
  <div class="t">{_esc(neg['nombre'])}</div>
  <div class="c">{_esc(neg['tagline'])}<br>Tel/WhatsApp: {_esc(neg['telefono'])}</div>
  <div class="sep"></div>
  <table>
    <tr><td><b>{o['id']}</b></td><td class="r">{o['creado']}</td></tr>
    <tr><td colspan="2">Cliente: {cliente}</td></tr>
    {f"<tr><td colspan='2'>Equipo: {equipo}</td></tr>" if equipo else ""}
    <tr><td colspan="2">Problema: {_esc(o['problema'] or '—')}</td></tr>
    <tr><td colspan="2">Modalidad: {o['modalidad']}</td></tr>
    <tr><td colspan="2" class="r">Estado: {o['estado']}</td></tr>
  </table>
  <div class="sep"></div>
  <table>
    {filas or "<tr><td>(sin ítems)</td></tr>"}
  </table>
  <div class="sep"></div>
  <table>
    {ajustes}
    <tr><td>TOTAL</td><td class="r">${total:.2f}</td></tr>
    <tr><td>ADELANTO</td><td class="r">${o['adelanto']:.2f}</td></tr>
    <tr class="saldo"><td>SALDO A ABONAR</td><td class="r">${max(0.0, total - o['adelanto']):.2f}</td></tr>
  </table>
  <div class="sep"></div>
  <div class="c">Gracias por confiar en {_esc(neg['nombre'])}.</div>
  <button class="btn" onclick="window.print()">IMPRIMIR TICKET</button>
  <script>setTimeout(function(){{ window.print(); }}, 450);</script>
</body></html>"""


def _ticket_retiro_html(db: DB, rid: str, ancho: str = "80") -> str:
    r = db.retiro(rid)
    c = db.cliente(r["cliente_id"])
    cliente = f"{_esc(c['nombre'])} — {_esc(c['telefono'])}" if c else "—"
    dir_txt = _esc(r["direccion"] or "—")
    detalle = _esc(r["descripcion"])
    neg = config_mod.negocio(db)
    if ancho == "58":
        mm, w, fs, tfs, big = "58", "50mm", "9.5px", "14px", "13px"
    else:
        mm, w, fs, tfs, big = "80", "72mm", "11.5px", "17px", "15px"
    return f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><title>{r['tipo']} {rid} · {_esc(neg['nombre'])}</title>
<style>
  @page {{ size: {mm}mm auto; margin: 0; }}
  * {{ margin: 0; padding: 0; box-sizing: border-box;
     -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
  body {{ width: {w}; margin: 0 auto; padding: 4mm 2mm;
         font-family: 'Consolas','Courier New',monospace; font-size: {fs};
         font-weight: 600; color: #000; background: #fff;
         -webkit-text-stroke: 0.25px #000; }}
  .c {{ text-align: center; }}
  .t {{
      text-align: center; font-size: 13px; font-weight: 800; letter-spacing: 2px;
      border: 3px solid #000; border-radius: 4px; padding: 2px 0; margin-bottom: 2px;
  }}
  .tipo {{ text-align: center; font-size: {tfs}; font-weight: 800; margin: 4px 0; }}
  .sep {{ border-top: 2px dashed #000; margin: 3px 0; }}
  .big {{ font-size: {big}; font-weight: 800; }}
  .btn {{ display: block; width: 100%; margin: 4px 0; padding: 8px 0;
         font-family: inherit; font-size: 13px; font-weight: bold;
         border: 2px solid #000; background: #000; color: #fff; }}
  @media print {{ .btn {{ display: none; }} }}
</style></head><body>
  <div class="t">{_esc(neg['nombre'])}</div>
  <div class="c">{_esc(neg['tagline'])}<br>Tel/WhatsApp: {_esc(neg['telefono'])}</div>
  <div class="sep"></div>
  <div class="c">
    <span class="tipo">{r['tipo'].upper()} DE EQUIPO</span><br>
    {r['fecha'] or '—'}
  </div>
  <div class="sep"></div>
  <div class="big">CLIENTE</div>
  <div>{cliente}</div>
  <div class="big">DIRECCIÓN</div>
  <div>{dir_txt}</div>
  {f"<div class='big'>DETALLE</div><div>{detalle}</div>" if r["descripcion"] else ""}
  {f"<div>Orden: {r['orden_id']}</div>" if r["orden_id"] else ""}
  <div class="sep"></div>
  <div class="c">Gracias por confiar en {_esc(neg['nombre'])}.</div>
  <button class="btn" onclick="window.print()">IMPRIMIR TICKET</button>
  <script>setTimeout(function(){{ window.print(); }}, 450);</script>
</body></html>"""


# ------------------------------------------------------ archivos estáticos ----
def _ruta_segura(base: Path, ruta: str) -> Path | None:
    """Resuelve ruta dentro de base, rechazando escapes (..) hacia afuera.

    Sin esto, un request /assets/../../data/itn.db podría descargar la base
    de datos con los datos de los clientes.
    """
    if ".." in ruta:
        return None
    candidato = (base / ruta).resolve()
    if not candidato.is_relative_to(base.resolve()):
        return None
    return candidato if candidato.is_file() else None


@app.get("/assets/{ruta:path}", include_in_schema=False)
def _assets(ruta: str):
    archivo = _ruta_segura(DIST / "assets", ruta)
    if archivo:
        return FileResponse(archivo)
    return JSONResponse({"detalle": "No encontrado"}, status_code=404)


@app.get("/{ruta:path}", include_in_schema=False)
def _spa(ruta: str):
    candidato = _ruta_segura(DIST, ruta) if ruta else None
    if candidato:
        return FileResponse(candidato)
    indice = DIST / "index.html"
    if indice.is_file():
        return FileResponse(indice)
    db = DB()
    neg = config_mod.negocio(db)
    db.cerrar()
    return HTMLResponse(
        f"""<body style="font-family:Consolas,monospace;background:#0a0e13;color:#d7e2ee;padding:40px">
        <h2>{html.escape(neg['nombre'])} Tecnicoapp — capa web</h2>
        <p>La interfaz web no está compilada en <code>web/dist/</code>.</p>
        <p>Si tenés Node instalado: <code>cd web &amp;&amp; npm install &amp;&amp; npm run build</code></p>
        <p>Después volvé a entrar a esta página. La API está disponible en <code>/api</code>.</p>
        </body>""",
        status_code=200,
    )


# ------------------------------------------------------------ entrada -------
def iniciar(host: str = "0.0.0.0", puerto: int = 8080) -> None:
    """Levanta el servidor. Es lo que ejecuta `python main.py --web`."""
    import uvicorn

    db = DB()
    neg = config_mod.negocio(db)
    pendiente = config_mod.setup_pendiente(db)
    db.cerrar()
    print()
    print(f"  {neg['nombre']} Tecnicoapp — modo web")
    print(f"  Local : http://localhost:{puerto}")
    print(f"  LAN   : http://<ip-de-esta-pc>:{puerto}")
    if TOKEN:
        print("  Token : activado (seguridad de acceso)")
    if pendiente:
        print("  Login : admin / $1234$  →  al entrar se pide cambiar la clave y el nombre")
    print("  Para salir: Ctrl+C")
    print()
    uvicorn.run(app, host=host, port=puerto, log_level="warning")
