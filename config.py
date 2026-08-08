"""config.py — Configuración de la instalación.

Guarda en la tabla `config` de la base:
    nombre_negocio   → reemplaza a «ITN» en la UI, recibos y tickets
    tagline          → reemplaza a «Informatizá tu negocio»
    telefono         → teléfono/WhatsApp que sale en los tickets
    clave_admin      → hash (pbkdf2) de la clave del usuario admin
    setup_completo   → '1' cuando el admin ya cambió la clave inicial

Clave por defecto en una instalación nueva: admin / $1234$. La primera vez
que se inicia la app se ofrece cambiar la clave y cargar el nombre del negocio.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets

USUARIO_ADMIN = "admin"
CLAVE_DEFECTO = "$1234$"
NOMBRE_DEFECTO = "ITN"
TAGLINE_DEFECTO = "Informatizá tu negocio"
TELEFONO_DEFECTO = "+54 11 6246-5566"
LOGO_ARCHIVO = "logo.png"  # dentro de data/ (CARPETA_DATOS)
LOGO_MAX_BYTES = 4 * 1024 * 1024  # 4 MB

# Color de acento y modo día/noche de la interfaz: preferencias de
# instalación (valen en todos los dispositivos que entren a la web).
# ACENTOS_VALIDOS debe coincidir con ACENTOS en web/src/tema.js (los id).
# El default (cian / oscuro) lo define el frontend cuando la base todavía
# no tiene preferencia guardada.
ACENTOS_VALIDOS = {"cian", "azul", "esmeralda", "violeta", "rosa", "ambar"}
TEMAS_VALIDOS = {"oscuro", "claro"}

_PBKDF2_ITER = 120_000


def _hash_clave(clave: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", clave.encode("utf-8"), bytes.fromhex(salt), _PBKDF2_ITER)
    return f"{salt}${dk.hex()}"


def _verificar(clave: str, guardada: str) -> bool:
    try:
        salt, esperado = guardada.split("$", 1)
    except ValueError:
        return False
    dk = hashlib.pbkdf2_hmac("sha256", clave.encode("utf-8"), bytes.fromhex(salt), _PBKDF2_ITER)
    return hmac.compare_digest(dk.hex(), esperado)


def clave_cambiada(db) -> bool:
    """True si el admin ya configuró una clave propia (setup completo)."""
    return db.config_get("setup_completo") == "1"


def setup_pendiente(db) -> bool:
    return not clave_cambiada(db)


def verificar_login(db, usuario: str, clave: str) -> bool:
    """Valida usuario admin + clave (hash, o la clave por defecto si aún no se cambió)."""
    if (usuario or "").strip().lower() != USUARIO_ADMIN:
        return False
    guardada = db.config_get("clave_admin")
    if guardada:
        return _verificar(clave or "", guardada)
    return hmac.compare_digest(clave or "", CLAVE_DEFECTO)


def cambiar_clave(db, nueva: str) -> None:
    db.config_set("clave_admin", _hash_clave(nueva))
    db.config_set("setup_completo", "1")


def _carpeta(db=None):
    """Carpeta de datos de la instalación: la global o la del tenant (SaaS)."""
    from database import CARPETA_DATOS

    slug = getattr(db, "tenant_slug", None) if db is not None else None
    return CARPETA_DATOS / "tenants" / slug if slug else CARPETA_DATOS


def _logo_ruta(db=None):
    return _carpeta(db) / LOGO_ARCHIVO


def logo_existe(db) -> bool:
    """True si la instalación tiene un logo cargado."""
    return _logo_ruta(db).is_file()


def guardar_logo(datos: bytes, db=None) -> None:
    """Guarda el logo (ya reescalado a 256x256 por el frontend)."""
    ruta = _logo_ruta(db)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(datos)


def borrar_logo(db=None) -> None:
    _logo_ruta(db).unlink(missing_ok=True)


def guardar_acento(db, acento: str) -> None:
    """Guarda el color de acento de la interfaz (preferencia de instalación)."""
    acento = (acento or "").strip().lower()
    if acento not in ACENTOS_VALIDOS:
        raise ValueError("Color de acento no válido.")
    db.config_set("acento", acento)


def guardar_tema(db, tema: str) -> None:
    """Guarda el modo día/noche de la interfaz (preferencia de instalación)."""
    tema = (tema or "").strip().lower()
    if tema not in TEMAS_VALIDOS:
        raise ValueError("Modo día/noche no válido.")
    db.config_set("tema", tema)


def negocio(db) -> dict:
    """Datos visibles del negocio (nombre, tagline, teléfono, logo, acento, tema).

    El tagline/teléfono vienen vacíos si el usuario no los definió (o los
    dejó vacíos a propósito); el nombre cae al default solo si no se configuró.
    `acento` y `tema` son None si nunca se eligieron en esta instalación
    (entonces cada navegador usa su propia preferencia hasta que alguien las
    fije).
    """
    nombre = db.config_get("nombre_negocio") or NOMBRE_DEFECTO
    tagline = db.config_get("tagline", default=None)
    telefono = db.config_get("telefono", default=None)
    return {
        "nombre": nombre,
        "tagline": tagline if tagline is not None else TAGLINE_DEFECTO,
        "telefono": telefono if telefono is not None else TELEFONO_DEFECTO,
        "logo": logo_existe(db),
        "acento": db.config_get("acento", default=None),
        "tema": db.config_get("tema", default=None),
    }


def guardar_setup(db, nombre: str, tagline, telefono, clave: str) -> None:
    """Primera configuración: nombre del negocio + opcional tagline/teléfono + clave admin.

    tagline/telefono: `None` = no tocar; string (incluso vacío) = guardar tal cual.
    """
    if nombre and nombre.strip():
        db.config_set("nombre_negocio", nombre.strip())
    if tagline is not None:
        db.config_set("tagline", (tagline or "").strip())
    if telefono is not None:
        db.config_set("telefono", (telefono or "").strip())
    if clave:
        cambiar_clave(db, clave)
    else:
        db.config_set("setup_completo", "1")
