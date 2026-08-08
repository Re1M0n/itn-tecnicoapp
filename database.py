"""database.py — Conexión, esquema y operaciones de ITN Tecnicoapp.

Un solo motor por defecto, otros opcionales según lo que tenga el usuario:

  · SQLite (por defecto)   → cero dependencias, un archivo que se copia
    y respalda solo. Ideal para la mayoría de los talleres.
  · PostgreSQL             → ITN_DB=postgres://...  (o DATABASE_URL)
  · MySQL / MariaDB        → ITN_DB=mysql://... o mariadb://...

Si no se define nada, se usa SQLite (data/itn.db). El resto de la app
(servicios.py, servidor.py, web) usa la clase DB y trata las filas como
dicts: no necesita saber qué motor corre detrás.
"""

from __future__ import annotations

import csv
import datetime
import os
import shutil
import sqlite3
import zipfile
from pathlib import Path

# Carpeta de datos: se puede mover con ITN_DATOS (ej. en tests o en Docker
# con un volumen dedicado). Todo lo demás (itn.db, saas.db, tenants/) cuelga de acá.
CARPETA_DATOS = Path(os.environ.get("ITN_DATOS", "") or Path(__file__).resolve().parent / "data")
# La base se elige con ITN_DB (ruta de archivo o URL de conexión) o con
# DATABASE_URL (convención estándar en Docker / Portainer).
_ITN_DB = os.environ.get("ITN_DB") or os.environ.get("DATABASE_URL") or ""
RUTA_DB = _ITN_DB if "://" in _ITN_DB else Path(_ITN_DB or (CARPETA_DATOS / "itn.db"))

TABLAS = ["clientes", "equipos", "ordenes", "orden_items", "tickets", "retiros", "precios", "presupuestos", "presupuesto_items", "proveedores", "config"]


# ----------------------------------------------------------- motores -------
def _motor_de(url) -> str:
    """Devuelve 'sqlite', 'postgres' o 'mysql' según la URL/ruta de ITN_DB."""
    s = str(url)
    if s.startswith(("postgres://", "postgresql://")):
        return "postgres"
    if s.startswith(("mysql://", "mariadb://")):
        return "mysql"
    return "sqlite"


def motor_actual() -> str:
    return _motor_de(RUTA_DB)


ESQUEMA_BASE = """
CREATE TABLE IF NOT EXISTS clientes (
    id {IDPK} PRIMARY KEY,
    nombre TEXT NOT NULL,
    telefono TEXT DEFAULT '',
    email TEXT DEFAULT '',
    direccion TEXT DEFAULT '',
    tipo TEXT DEFAULT 'Particular',
    notas TEXT DEFAULT '',
    creado TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS equipos (
    id {IDPK} PRIMARY KEY,
    cliente_id TEXT NOT NULL,
    tipo TEXT DEFAULT 'PC de escritorio',
    marca TEXT DEFAULT '',
    modelo TEXT DEFAULT '',
    serial TEXT DEFAULT '',
    estado TEXT DEFAULT 'En uso',
    notas TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS ordenes (
    id {IDPK} PRIMARY KEY,
    cliente_id TEXT NOT NULL,
    equipo_id TEXT DEFAULT '',
    modalidad TEXT DEFAULT 'En taller',
    estado TEXT DEFAULT 'Recibido',
    problema TEXT DEFAULT '',
    diagnostico TEXT DEFAULT '',
    adelanto REAL DEFAULT 0,
    descuento REAL DEFAULT 0,
    descuento_pct REAL DEFAULT 0,
    recargo REAL DEFAULT 0,
    recargo_pct REAL DEFAULT 0,
    fecha_prometida TEXT DEFAULT '',
    entregado_fecha TEXT DEFAULT '',
    historial TEXT DEFAULT '[]',
    creado TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS orden_items (
    id {IDENTIDAD},
    orden_id TEXT NOT NULL,
    descripcion TEXT NOT NULL,
    cantidad INTEGER DEFAULT 1,
    precio_unitario REAL DEFAULT 0,
    tipo TEXT DEFAULT 'servicio',
    codigo TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS tickets (
    id {IDPK} PRIMARY KEY,
    cliente_id TEXT NOT NULL,
    asunto TEXT NOT NULL,
    modo TEXT DEFAULT 'Remoto',
    prioridad TEXT DEFAULT 'Media',
    estado TEXT DEFAULT 'Abierto',
    descripcion TEXT DEFAULT '',
    sesion_remota TEXT DEFAULT '',
    historial TEXT DEFAULT '[]',
    creado TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS retiros (
    id {IDPK} PRIMARY KEY,
    cliente_id TEXT NOT NULL,
    orden_id TEXT DEFAULT '',
    tipo TEXT DEFAULT 'Retiro',
    estado TEXT DEFAULT 'Pendiente',
    fecha TEXT DEFAULT '',
    direccion TEXT DEFAULT '',
    descripcion TEXT DEFAULT '',
    creado TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS presupuestos (
    id {IDPK} PRIMARY KEY,
    cliente_id TEXT NOT NULL,
    equipo_id TEXT DEFAULT '',
    modalidad TEXT DEFAULT 'En taller',
    estado TEXT DEFAULT 'Pendiente',
    problema TEXT DEFAULT '',
    validez_dias INTEGER DEFAULT 30,
    descuento REAL DEFAULT 0,
    descuento_pct REAL DEFAULT 0,
    recargo REAL DEFAULT 0,
    recargo_pct REAL DEFAULT 0,
    notas TEXT DEFAULT '',
    orden_id TEXT DEFAULT '',
    historial TEXT DEFAULT '[]',
    creado TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS presupuesto_items (
    id {IDENTIDAD},
    presupuesto_id TEXT NOT NULL,
    descripcion TEXT NOT NULL,
    cantidad INTEGER DEFAULT 1,
    precio_unitario REAL DEFAULT 0,
    tipo TEXT DEFAULT 'servicio',
    codigo TEXT DEFAULT '',
    origen TEXT DEFAULT '',
    proveedor TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS precios (
    id {IDPK} PRIMARY KEY,
    codigo TEXT DEFAULT '',
    descripcion TEXT NOT NULL,
    categoria TEXT DEFAULT 'General',
    precio REAL DEFAULT 0,
    unidad TEXT DEFAULT 'servicio',
    stock INTEGER DEFAULT -1,
    proveedor TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS proveedores (
    id {IDPK} PRIMARY KEY,
    nombre VARCHAR(120) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS config (
    clave {IDPK} PRIMARY KEY,
    valor TEXT DEFAULT ''
);
"""


def _esquema(motor: str) -> str:
    # MySQL/MariaDB exige un tipo indexable para PRIMARY KEY: TEXT no sirve
    # (error 1170: BLOB/TEXT en key sin key length). Con VARCHAR(64) alcanza.
    identidad = {
        "sqlite": "INTEGER PRIMARY KEY AUTOINCREMENT",
        "postgres": "BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY",
        "mysql": "BIGINT AUTO_INCREMENT PRIMARY KEY",
    }[motor]
    idpk = "VARCHAR(64)" if motor == "mysql" else "TEXT"
    return ESQUEMA_BASE.format(IDENTIDAD=identidad, IDPK=idpk)


# ------------------------------------------------------------- filas ------
class _Fila:
    """Envuelve una fila para que se comporte como un dict (API única)."""

    __slots__ = ("_d",)

    def __init__(self, fila):
        self._d = fila

    def __getitem__(self, k):
        return self._d[k]

    def keys(self):
        return self._d.keys()

    def get(self, k, default=None):
        return self._d.get(k, default)


def _filas_dict(filas) -> list:
    return [_Fila(dict(f)) for f in filas]


def _fila_dict(fila):
    return _Fila(dict(fila)) if fila else None


# ------------------------------------------------------------- motor ------
class DB:
    """Capa de acceso a datos. Una instancia = una conexión.

    El motor se elige con ITN_DB / DATABASE_URL:
        (vacío o ruta)  → SQLite (archivo)
        postgres://…    → PostgreSQL
        mysql://…       → MySQL / MariaDB
    """

    def __init__(self, ruta=None):
        if ruta is not None:
            self.ruta = ruta
        else:
            self.ruta = RUTA_DB
        self.motor = _motor_de(self.ruta)
        self._ph = "%s" if self.motor != "sqlite" else "?"
        self.dirty = False  # se marca en cada escritura para el respaldo automático

        if self.motor == "sqlite":
            self._ruta_archivo = Path(self.ruta)
            self._ruta_archivo.parent.mkdir(parents=True, exist_ok=True)
            # FastAPI (uvicorn) atiende cada petición en un hilo del pool y la
            # dependencia get_db puede correr en un hilo distinto al endpoint.
            # La conexión es por-request (se cierra al terminar), así que
            # compartirla entre hilos no tiene riesgo de concurrencia real.
            self.conn = sqlite3.connect(self._ruta_archivo, check_same_thread=False)
            self.conn.row_factory = sqlite3.Row
            self.conn.execute("PRAGMA foreign_keys = ON")
            self.conn.executescript(_esquema("sqlite"))
        else:
            if self.motor == "postgres":
                import psycopg

                self.conn = psycopg.connect(self.ruta)
                self.conn.execute(_esquema("postgres"))
            else:  # mysql / mariadb
                import pymysql

                self.conn = pymysql.connect(
                    host=self._url_host(self.ruta),
                    port=self._url_port(self.ruta),
                    user=self._url_user(self.ruta),
                    password=self._url_pass(self.ruta),
                    database=self._url_db(self.ruta),
                    charset="utf8mb4",
                    autocommit=True,
                    cursorclass=pymysql.cursors.DictCursor,
                )
                for stmt in _esquema("mysql").split(";"):
                    if stmt.strip():
                        self.conn.execute(stmt.strip())
        self._migrar()
        self.conn.commit()

    # ------------------------------ helpers de URL de conexión ------------
    @staticmethod
    def _url_partes(url):
        from urllib.parse import urlparse

        return urlparse(str(url))

    def _url_host(self, url):
        return self._url_partes(url).hostname or "localhost"

    def _url_port(self, url):
        return self._url_partes(url).port or 3306

    def _url_user(self, url):
        return self._url_partes(url).username or "root"

    def _url_pass(self, url):
        return self._url_partes(url).password or ""

    def _url_db(self, url):
        return (self._url_partes(url).path or "/").lstrip("/") or "tecnicoapp"

    # ------------------------------ migración de columnas ----------------
    def _migrar(self) -> None:
        """Agrega columnas que faltan en bases creadas antes de la versión."""
        if self.motor == "sqlite":
            cols = {r["name"] for r in self.conn.execute("PRAGMA table_info(precios)")}
        else:
            cols = {
                r["column_name"]
                for r in self.q(
                    "SELECT column_name FROM information_schema.columns WHERE table_name = 'precios'"
                )
            }
        if "stock" not in cols:
            self.conn.execute(
                "ALTER TABLE precios ADD COLUMN IF NOT EXISTS stock INTEGER DEFAULT -1"
                if self.motor == "postgres" else
                "ALTER TABLE precios ADD COLUMN stock INTEGER DEFAULT -1"
            )
        if "proveedor" not in cols:
            self.conn.execute(
                "ALTER TABLE precios ADD COLUMN IF NOT EXISTS proveedor TEXT DEFAULT ''"
                if self.motor == "postgres" else
                "ALTER TABLE precios ADD COLUMN proveedor TEXT DEFAULT ''"
            )
        if self.motor == "sqlite":
            cols_items = {r["name"] for r in self.conn.execute("PRAGMA table_info(orden_items)")}
        else:
            cols_items = {
                r["column_name"]
                for r in self.q(
                    "SELECT column_name FROM information_schema.columns WHERE table_name = 'orden_items'"
                )
            }
        if "codigo" not in cols_items:
            self.conn.execute(
                "ALTER TABLE orden_items ADD COLUMN IF NOT EXISTS codigo TEXT DEFAULT ''"
                if self.motor == "postgres" else
                "ALTER TABLE orden_items ADD COLUMN codigo TEXT DEFAULT ''"
            )
        # Origen del ítem ('' | 'taller' | 'proveedor') y proveedor elegido.
        if "origen" not in cols_items:
            self.conn.execute(
                "ALTER TABLE orden_items ADD COLUMN IF NOT EXISTS origen TEXT DEFAULT ''"
                if self.motor == "postgres" else
                "ALTER TABLE orden_items ADD COLUMN origen TEXT DEFAULT ''"
            )
        if "proveedor" not in cols_items:
            self.conn.execute(
                "ALTER TABLE orden_items ADD COLUMN IF NOT EXISTS proveedor TEXT DEFAULT ''"
                if self.motor == "postgres" else
                "ALTER TABLE orden_items ADD COLUMN proveedor TEXT DEFAULT ''"
            )
        # Ítems de presupuesto: mismos campos extra que las órdenes.
        if self.motor == "sqlite":
            cols_pi = {r["name"] for r in self.conn.execute("PRAGMA table_info(presupuesto_items)")}
        else:
            cols_pi = {
                r["column_name"]
                for r in self.q(
                    "SELECT column_name FROM information_schema.columns WHERE table_name = 'presupuesto_items'"
                )
            }
        if "codigo" not in cols_pi:
            self.conn.execute(
                "ALTER TABLE presupuesto_items ADD COLUMN IF NOT EXISTS codigo TEXT DEFAULT ''"
                if self.motor == "postgres" else
                "ALTER TABLE presupuesto_items ADD COLUMN codigo TEXT DEFAULT ''"
            )
        if "origen" not in cols_pi:
            self.conn.execute(
                "ALTER TABLE presupuesto_items ADD COLUMN IF NOT EXISTS origen TEXT DEFAULT ''"
                if self.motor == "postgres" else
                "ALTER TABLE presupuesto_items ADD COLUMN origen TEXT DEFAULT ''"
            )
        if "proveedor" not in cols_pi:
            self.conn.execute(
                "ALTER TABLE presupuesto_items ADD COLUMN IF NOT EXISTS proveedor TEXT DEFAULT ''"
                if self.motor == "postgres" else
                "ALTER TABLE presupuesto_items ADD COLUMN proveedor TEXT DEFAULT ''"
            )
        # Ajustes de total (descuento / costo adicional) en órdenes y presupuestos.
        for tabla in ("ordenes", "presupuestos"):
            if self.motor == "sqlite":
                cols_t = {r["name"] for r in self.conn.execute(f"PRAGMA table_info({tabla})")}
            else:
                cols_t = {
                    r["column_name"]
                    for r in self.q(
                        "SELECT column_name FROM information_schema.columns "
                        f"WHERE table_name = '{tabla}'"
                    )
                }
            if "descuento" not in cols_t:
                self.conn.execute(
                    f"ALTER TABLE {tabla} ADD COLUMN IF NOT EXISTS descuento REAL DEFAULT 0"
                    if self.motor == "postgres" else
                    f"ALTER TABLE {tabla} ADD COLUMN descuento REAL DEFAULT 0"
                )
            if "descuento_pct" not in cols_t:
                self.conn.execute(
                    f"ALTER TABLE {tabla} ADD COLUMN IF NOT EXISTS descuento_pct REAL DEFAULT 0"
                    if self.motor == "postgres" else
                    f"ALTER TABLE {tabla} ADD COLUMN descuento_pct REAL DEFAULT 0"
                )
            if "recargo" not in cols_t:
                self.conn.execute(
                    f"ALTER TABLE {tabla} ADD COLUMN IF NOT EXISTS recargo REAL DEFAULT 0"
                    if self.motor == "postgres" else
                    f"ALTER TABLE {tabla} ADD COLUMN recargo REAL DEFAULT 0"
                )
            if "recargo_pct" not in cols_t:
                self.conn.execute(
                    f"ALTER TABLE {tabla} ADD COLUMN IF NOT EXISTS recargo_pct REAL DEFAULT 0"
                    if self.motor == "postgres" else
                    f"ALTER TABLE {tabla} ADD COLUMN recargo_pct REAL DEFAULT 0"
                )
        # Lista de proveedores: la primera vez se crea con Mercadolibre.
        if not self.config_get("seed_proveedores"):
            if not self.uno("SELECT COUNT(*) AS n FROM proveedores")["n"]:
                self.insertar("proveedores", {
                    "id": self.proximo_id("proveedores", "PRV"), "nombre": "Mercadolibre",
                })
            self.config_set("seed_proveedores", "1")

    def cerrar(self) -> None:
        self.conn.close()

    # ------------------------------------------------------- genéricos ----
    def q(self, sql: str, *params):
        """Consulta SELECT que devuelve filas (se comportan como dicts)."""
        if self.motor == "sqlite":
            return self.conn.execute(sql, params).fetchall()
        with self.conn.cursor() as cur:
            cur.execute(sql, params)
            filas = cur.fetchall()
        return _filas_dict(filas)

    def uno(self, sql: str, *params):
        if self.motor == "sqlite":
            return self.conn.execute(sql, params).fetchone()
        with self.conn.cursor() as cur:
            cur.execute(sql, params)
            fila = cur.fetchone()
        return _fila_dict(fila)

    def ejecutar(self, sql: str, *params) -> None:
        self.conn.execute(sql, params)
        self.conn.commit()
        self.dirty = True

    def listar(self, tabla: str, donde: str = "", params=(), orden: str = "id"):
        sql = f"SELECT * FROM {tabla}"
        if donde:
            sql += " WHERE " + donde
        sql += f" ORDER BY {orden}"
        return self.q(sql, *params)

    def buscar(self, tabla: str, id_col: str, id_val):
        return self.uno(f"SELECT * FROM {tabla} WHERE {id_col} = {self._ph}", id_val)

    def insertar(self, tabla: str, fila: dict) -> None:
        cols = ", ".join(fila.keys())
        ph = ", ".join([self._ph] * len(fila))
        self.conn.execute(f"INSERT INTO {tabla} ({cols}) VALUES ({ph})", list(fila.values()))
        self.conn.commit()
        self.dirty = True

    def actualizar(self, tabla: str, id_col: str, id_val, cambios: dict) -> None:
        if not cambios:
            return
        sets = ", ".join(f"{c} = {self._ph}" for c in cambios)
        self.conn.execute(
            f"UPDATE {tabla} SET {sets} WHERE {id_col} = {self._ph}",
            list(cambios.values()) + [id_val],
        )
        self.conn.commit()
        self.dirty = True

    def borrar(self, tabla: str, id_col: str, id_val) -> None:
        self.conn.execute(f"DELETE FROM {tabla} WHERE {id_col} = {self._ph}", (id_val,))
        self.conn.commit()
        self.dirty = True

    # ----------------------------------------------------------- config ----
    def config_get(self, clave: str, default="") -> str:
        f = self.uno(f"SELECT valor FROM config WHERE clave = {self._ph}", clave)
        return f["valor"] if f and f["valor"] is not None else default

    def config_set(self, clave: str, valor: str) -> None:
        if self.motor == "mysql":
            sql = (
                "INSERT INTO config (clave, valor) VALUES (%s, %s) "
                "ON DUPLICATE KEY UPDATE valor = VALUES(valor)"
            )
        else:
            sql = (
                "INSERT INTO config (clave, valor) VALUES (?, ?) "
                "ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor"
            )
        self.ejecutar(sql, clave, valor)

    def proximo_id(self, tabla: str, prefijo: str, ancho: int = 4) -> str:
        """Genera IDs tipo C-0001, ORD-0012, PR-003 según el máximo existente."""
        fila = self.uno(f"SELECT MAX(id) AS m FROM {tabla}")
        max_n = 0
        if fila and fila["m"]:
            try:
                max_n = int(str(fila["m"]).split("-")[-1])
            except ValueError:
                max_n = 0
        return f"{prefijo}-{max_n + 1:0{ancho}d}"

    # --------------------------------------------------------- clientes ----
    def clientes_buscar(self, texto: str = ""):
        if texto:
            t = f"%{texto}%"
            if self.motor == "postgres":
                return self.q(
                    "SELECT * FROM clientes WHERE nombre ILIKE %s OR telefono ILIKE %s "
                    "OR email ILIKE %s OR id ILIKE %s ORDER BY nombre",
                    t, t, t, t,
                )
            if self.motor == "mysql":
                return self.q(
                    "SELECT * FROM clientes WHERE nombre LIKE %s OR telefono LIKE %s "
                    "OR email LIKE %s OR id LIKE %s ORDER BY nombre",
                    t, t, t, t,
                )
            return self.q(
                "SELECT * FROM clientes WHERE nombre LIKE ? OR telefono LIKE ? "
                "OR email LIKE ? OR id LIKE ? ORDER BY nombre COLLATE NOCASE",
                t, t, t, t,
            )
        if self.motor == "sqlite":
            return self.q("SELECT * FROM clientes ORDER BY nombre COLLATE NOCASE")
        return self.q("SELECT * FROM clientes ORDER BY nombre")

    def cliente(self, cid):
        return self.buscar("clientes", "id", cid)

    def nombre_cliente(self, cid) -> str:
        c = self.cliente(cid)
        return c["nombre"] if c else "—"

    # ----------------------------------------------------------- equipos ----
    def equipos_de(self, cid):
        return self.q(f"SELECT * FROM equipos WHERE cliente_id = {self._ph} ORDER BY id", cid)

    def equipo(self, eid):
        return self.buscar("equipos", "id", eid)

    def descripcion_equipo(self, eid) -> str:
        e = self.equipo(eid)
        if not e:
            return "—"
        return f"{e['tipo']} {e['marca']} {e['modelo']}".strip() or e["tipo"]

    # ----------------------------------------------------------- órdenes ----
    def orden(self, oid):
        return self.buscar("ordenes", "id", oid)

    def ordenes_de(self, cid):
        return self.q(
            f"SELECT * FROM ordenes WHERE cliente_id = {self._ph} ORDER BY creado DESC, id DESC", cid
        )

    def ordenes_activas(self):
        return self.q(
            "SELECT * FROM ordenes WHERE estado NOT IN ('Entregado','Cancelado') "
            "ORDER BY creado DESC, id DESC"
        )

    def ordenes_todas(self):
        return self.q("SELECT * FROM ordenes ORDER BY creado DESC, id DESC")

    def orden_items(self, oid):
        return self.q(f"SELECT * FROM orden_items WHERE orden_id = {self._ph} ORDER BY id", oid)

    def guardar_items(self, oid, items) -> None:
        """Reemplaza los ítems de una orden. items: lista de dicts."""
        self.conn.execute(
            f"DELETE FROM orden_items WHERE orden_id = {self._ph}", (oid,)
        )
        for it in items:
            ph = ", ".join([self._ph] * 8)
            self.conn.execute(
                f"INSERT INTO orden_items (orden_id, descripcion, cantidad, precio_unitario, tipo, codigo, origen, proveedor) "
                f"VALUES ({ph})",
                (oid, it["descripcion"], it["cantidad"], it["precio_unitario"], it["tipo"],
                 it.get("codigo", "") or "", it.get("origen", "") or "", it.get("proveedor", "") or ""),
            )
        self.conn.commit()
        self.dirty = True

    def subtotal_orden(self, oid) -> float:
        """Suma de los ítems de la orden, sin aplicar ajustes."""
        fila = self.uno(
            f"SELECT SUM(cantidad * precio_unitario) AS t FROM orden_items WHERE orden_id = {self._ph}",
            oid,
        )
        return float(fila["t"] or 0)

    def total_orden(self, oid) -> float:
        """Total a cobrar: subtotal − descuento + aumento, cada uno como monto
        fijo y/o porcentaje del subtotal (mínimo 0)."""
        subtotal = self.subtotal_orden(oid)
        o = self.orden(oid)
        if o:
            desc = subtotal * float(o["descuento_pct"] or 0) / 100.0 + float(o["descuento"] or 0)
            rec = subtotal * float(o["recargo_pct"] or 0) / 100.0 + float(o["recargo"] or 0)
            subtotal = subtotal - desc + rec
        return max(0.0, subtotal)

    # ------------------------------------------------------ proveedores ----
    def proveedores_listar(self):
        return self.q("SELECT * FROM proveedores ORDER BY nombre")

    def proveedor(self, pid):
        return self.buscar("proveedores", "id", pid)

    def proveedor_por_nombre(self, nombre):
        return self.uno(f"SELECT * FROM proveedores WHERE nombre = {self._ph}", nombre)

    def proveedor_crear(self, nombre):
        pid = self.proximo_id("proveedores", "PRV")
        self.insertar("proveedores", {"id": pid, "nombre": nombre})
        return pid

    # ----------------------------------------------------------- tickets ----
    def ticket(self, tid):
        return self.buscar("tickets", "id", tid)

    def tickets_de(self, cid):
        return self.q(
            f"SELECT * FROM tickets WHERE cliente_id = {self._ph} ORDER BY creado DESC, id DESC", cid
        )

    def tickets_abiertos(self):
        return self.q(
            "SELECT * FROM tickets WHERE estado IN ('Abierto','En progreso') "
            "ORDER BY creado DESC, id DESC"
        )

    def tickets_todos(self):
        return self.q("SELECT * FROM tickets ORDER BY creado DESC, id DESC")

    # ------------------------------------------------------ retiro/entrega ----
    def retiro(self, rid):
        return self.buscar("retiros", "id", rid)

    def retiros_de(self, cid):
        return self.q(
            f"SELECT * FROM retiros WHERE cliente_id = {self._ph} ORDER BY fecha DESC, id DESC", cid
        )

    def retiros_pendientes(self):
        return self.q(
            "SELECT * FROM retiros WHERE estado IN ('Pendiente','En camino') ORDER BY fecha, id"
        )

    def retiros_todos(self):
        return self.q("SELECT * FROM retiros ORDER BY fecha DESC, id DESC")

    # ------------------------------------------------------------ precios ----
    def precio(self, pid):
        return self.buscar("precios", "id", pid)

    def precio_por_codigo(self, cod):
        return self.uno(f"SELECT * FROM precios WHERE codigo = {self._ph}", cod)

    def precios_todos(self):
        if self.motor == "sqlite":
            return self.q("SELECT * FROM precios ORDER BY categoria, descripcion COLLATE NOCASE")
        return self.q("SELECT * FROM precios ORDER BY categoria, descripcion")

    def precios_por_categoria(self):
        return self.q(
            "SELECT categoria, COUNT(*) AS n FROM precios GROUP BY categoria ORDER BY categoria"
        )

    def categorias_precio(self):
        return [r["categoria"] for r in self.q("SELECT DISTINCT categoria FROM precios ORDER BY categoria")]

    def precios_con_stock(self):
        """Repuestos con control de inventario (stock >= 0)."""
        if self.motor == "sqlite":
            return self.q(
                "SELECT * FROM precios WHERE stock >= 0 AND unidad IN ('unidad','mes') "
                "ORDER BY categoria, descripcion COLLATE NOCASE"
            )
        return self.q(
            "SELECT * FROM precios WHERE stock >= 0 AND unidad IN ('unidad','mes') "
            "ORDER BY categoria, descripcion"
        )

    # --------------------------------------------------- presupuestos ----
    def presupuesto(self, pid):
        return self.buscar("presupuestos", "id", pid)

    def presupuestos_de(self, cid):
        return self.q(
            f"SELECT * FROM presupuestos WHERE cliente_id = {self._ph} ORDER BY creado DESC, id DESC",
            cid,
        )

    def presupuestos_abiertos(self):
        return self.q(
            "SELECT * FROM presupuestos WHERE estado IN ('Pendiente','Aprobado') "
            "ORDER BY creado DESC, id DESC"
        )

    def presupuestos_todos(self):
        return self.q("SELECT * FROM presupuestos ORDER BY creado DESC, id DESC")

    def presupuesto_items(self, pid):
        return self.q(
            f"SELECT * FROM presupuesto_items WHERE presupuesto_id = {self._ph} ORDER BY id", pid
        )

    def guardar_items_presupuesto(self, pid, items) -> None:
        """Reemplaza los ítems de un presupuesto. items: lista de dicts."""
        self.conn.execute(
            f"DELETE FROM presupuesto_items WHERE presupuesto_id = {self._ph}", (pid,)
        )
        for it in items:
            ph = ", ".join([self._ph] * 8)
            self.conn.execute(
                f"INSERT INTO presupuesto_items (presupuesto_id, descripcion, cantidad, precio_unitario, tipo, codigo, origen, proveedor) "
                f"VALUES ({ph})",
                (pid, it["descripcion"], it["cantidad"], it["precio_unitario"],
                 it.get("tipo", "servicio") or "servicio", it.get("codigo", "") or "",
                 it.get("origen", "") or "", it.get("proveedor", "") or ""),
            )
        self.conn.commit()
        self.dirty = True

    def subtotal_presupuesto(self, pid) -> float:
        """Suma de los ítems del presupuesto, sin aplicar ajustes."""
        fila = self.uno(
            f"SELECT SUM(cantidad * precio_unitario) AS t FROM presupuesto_items WHERE presupuesto_id = {self._ph}",
            pid,
        )
        return float(fila["t"] or 0)

    def total_presupuesto(self, pid) -> float:
        """Total del presupuesto: subtotal − descuento + aumento, cada uno como
        monto fijo y/o porcentaje del subtotal (mínimo 0)."""
        subtotal = self.subtotal_presupuesto(pid)
        p = self.presupuesto(pid)
        if p:
            desc = subtotal * float(p["descuento_pct"] or 0) / 100.0 + float(p["descuento"] or 0)
            rec = subtotal * float(p["recargo_pct"] or 0) / 100.0 + float(p["recargo"] or 0)
            subtotal = subtotal - desc + rec
        return max(0.0, subtotal)

    # ----------------------------------------------------------- respaldo ----
    def hacer_backup(self) -> Path:
        if self.motor == "postgres":
            return self._backup_sql("pg_dump", "itn_dump.sql")
        if self.motor == "mysql":
            return self._backup_sql("mysqldump", "itn_dump.sql")
        # SQLite: el archivo se copia tal cual.
        carpeta = self._ruta_archivo.parent / "backups"
        carpeta.mkdir(parents=True, exist_ok=True)
        nombre = datetime.datetime.now().strftime("itn_backup_%Y%m%d_%H%M%S.zip")
        destino = carpeta / nombre
        self.conn.commit()
        with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(self._ruta_archivo, arcname="itn.db")
            logo = self._ruta_archivo.parent / "logo.png"
            if logo.is_file():
                z.write(logo, arcname="logo.png")
        return destino

    # ---- helpers de línea de comandos para pg_dump / mysqldump ---------
    def _cli_dump(self, herramienta: str, dump: Path):
        """Arma el comando de dump con args por motor y la clave por env.

        Devuelve (env, comando). La clave va por variable de entorno
        (PGPASSWORD / MYSQL_PWD): los clientes oficiales no aceptan la URL
        entera y exponer la clave en la línea de comandos es inseguro.
        """
        p = self._url_partes(self.ruta)
        db = (p.path or "/tecnicoapp").lstrip("/") or "tecnicoapp"
        if self.motor == "postgres":
            env = dict(os.environ, PGPASSWORD=p.password or "")
            cmd = [
                "pg_dump", "-h", p.hostname or "localhost",
                "-p", str(p.port or 5432), "-U", p.username or "postgres",
                "-f", str(dump), db,
            ]
        else:
            env = dict(os.environ, MYSQL_PWD=p.password or "")
            cmd = [
                "mysqldump", "-h", p.hostname or "localhost",
                "-P", str(p.port or 3306), "-u", p.username or "root",
                "--default-character-set=utf8mb4", "-r", str(dump), db,
            ]
        return env, cmd

    def _backup_sql(self, herramienta: str, arcname: str) -> Path:
        """Respaldo de Postgres/MySQL: dump SQL comprimido."""
        import subprocess

        carpeta = CARPETA_DATOS / "backups"
        carpeta.mkdir(parents=True, exist_ok=True)
        nombre = datetime.datetime.now().strftime("itn_backup_%Y%m%d_%H%M%S.zip")
        destino = carpeta / nombre
        dump = carpeta / nombre.replace(".zip", ".sql")
        env, cmd = self._cli_dump(herramienta, dump)
        try:
            subprocess.run(cmd, check=True, env=env)
        except FileNotFoundError:
            raise RuntimeError(
                f"No se encontró «{herramienta}»: instalalo o hacé el respaldo "
                "desde la herramienta del motor (pgAdmin / phpMyAdmin / Docker)."
            )
        with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(dump, arcname=arcname)
            logo = CARPETA_DATOS / "logo.png"
            if logo.is_file():
                z.write(logo, arcname="logo.png")
        dump.unlink(missing_ok=True)
        return destino

    def listar_backups(self):
        # SQLite: cada base respalda en su propia carpeta (al lado del archivo),
        # así los backups de cada tenant del SaaS no se mezclan con los de la
        # instalación raíz ni con los de otros negocios. Los motores externos
        # (Postgres/MySQL) usan la carpeta global de datos.
        if self.motor == "sqlite":
            carpeta = self._ruta_archivo.parent / "backups"
        else:
            carpeta = CARPETA_DATOS / "backups"
        return sorted(carpeta.glob("*.zip"), reverse=True) if carpeta.exists() else []

    def restaurar_backup(self, archivo: Path) -> None:
        if self.motor != "sqlite":
            self._restaurar_sql(archivo)
            return
        self.conn.close()
        tmp = self._ruta_archivo.with_suffix(".db.tmp")
        with zipfile.ZipFile(archivo) as z:
            tmp.write_bytes(z.read("itn.db"))
            if "logo.png" in z.namelist():
                (self._ruta_archivo.parent / "logo.png").write_bytes(z.read("logo.png"))
        shutil.move(str(tmp), str(self._ruta_archivo))
        self.__init__(self._ruta_archivo)
        self.dirty = False

    def _restaurar_sql(self, archivo: Path) -> None:
        """Restaura un dump SQL (psql / mysql) sobre la base actual."""
        import subprocess
        import tempfile

        with zipfile.ZipFile(archivo) as z:
            sql = z.read("itn_dump.sql")
            if "logo.png" in z.namelist():
                (CARPETA_DATOS / "logo.png").write_bytes(z.read("logo.png"))
        with tempfile.NamedTemporaryFile("w", suffix=".sql", encoding="utf-8", delete=False) as f:
            f.write(sql.decode("utf-8"))
            tmp_ruta = f.name
        p = self._url_partes(self.ruta)
        db = (p.path or "/tecnicoapp").lstrip("/") or "tecnicoapp"
        herramienta = "psql" if self.motor == "postgres" else "mysql"
        try:
            if self.motor == "postgres":
                env = dict(os.environ, PGPASSWORD=p.password or "")
                cmd = [
                    "psql", "-h", p.hostname or "localhost",
                    "-p", str(p.port or 5432), "-U", p.username or "postgres",
                    "-d", db, "-f", tmp_ruta,
                ]
            else:
                env = dict(os.environ, MYSQL_PWD=p.password or "")
                cmd = [
                    "mysql", "-h", p.hostname or "localhost",
                    "-P", str(p.port or 3306), "-u", p.username or "root",
                    "--default-character-set=utf8mb4", db,
                ]
            subprocess.run(cmd, check=True, env=env, input=sql)
        except FileNotFoundError:
            raise RuntimeError(
                f"No se encontró «{herramienta}»: instalalo o restaurá desde la herramienta del motor."
            )
        finally:
            os.unlink(tmp_ruta)
        self.conn.commit()
        self.dirty = False

    def limpiar_backups(self, conservar: int = 10) -> None:
        """Borra copias viejas dejando las últimas `conservar`."""
        viejos = self.listar_backups()[conservar:]
        for v in viejos:
            v.unlink(missing_ok=True)

    # ------------------------------------------------------------ exportar ----
    def exportar_todo_csv(self, carpeta: str) -> int:
        """Exporta todas las tablas a CSV (para respaldo o Excel)."""
        carpeta = Path(carpeta)
        carpeta.mkdir(parents=True, exist_ok=True)
        escritos = 0
        for t in TABLAS:
            filas = self.listar(t)
            if not filas:
                continue
            ruta = carpeta / f"{t}.csv"
            columnas = filas[0].keys()
            with open(ruta, "w", encoding="utf-8-sig", newline="") as f:
                w = csv.writer(f)
                w.writerow(columnas)
                for r in filas:
                    w.writerow([r[k] for k in columnas])
            escritos += 1
        return escritos
