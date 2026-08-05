"""database.py — Conexión SQLite, esquema y operaciones básicas de ITN Tecnicoapp.

Sigue la misma idea que tu proyecto python_sales_gui, pero con SQLite puro de
Python (cero dependencias). Los datos viven en la carpeta data/ de la app.
"""

from __future__ import annotations

import csv
import datetime
import os
import shutil
import sqlite3
import zipfile
from pathlib import Path

CARPETA_DATOS = Path(__file__).resolve().parent / "data"
# La ruta de la base se puede cambiar con la variable de entorno ITN_DB
# (útil para tests y para instalaciones que guarden datos en otro lado).
RUTA_DB = Path(os.environ.get("ITN_DB", str(CARPETA_DATOS / "itn.db")))

TABLAS = ["clientes", "equipos", "ordenes", "orden_items", "tickets", "retiros", "precios", "presupuestos", "presupuesto_items", "config"]

ESQUEMA = """
CREATE TABLE IF NOT EXISTS clientes (
    id TEXT PRIMARY KEY,
    nombre TEXT NOT NULL,
    telefono TEXT DEFAULT '',
    email TEXT DEFAULT '',
    direccion TEXT DEFAULT '',
    tipo TEXT DEFAULT 'Particular',
    notas TEXT DEFAULT '',
    creado TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS equipos (
    id TEXT PRIMARY KEY,
    cliente_id TEXT NOT NULL,
    tipo TEXT DEFAULT 'PC de escritorio',
    marca TEXT DEFAULT '',
    modelo TEXT DEFAULT '',
    serial TEXT DEFAULT '',
    estado TEXT DEFAULT 'En uso',
    notas TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS ordenes (
    id TEXT PRIMARY KEY,
    cliente_id TEXT NOT NULL,
    equipo_id TEXT DEFAULT '',
    modalidad TEXT DEFAULT 'En taller',
    estado TEXT DEFAULT 'Recibido',
    problema TEXT DEFAULT '',
    diagnostico TEXT DEFAULT '',
    adelanto REAL DEFAULT 0,
    fecha_prometida TEXT DEFAULT '',
    entregado_fecha TEXT DEFAULT '',
    historial TEXT DEFAULT '[]',
    creado TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS orden_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    orden_id TEXT NOT NULL,
    descripcion TEXT NOT NULL,
    cantidad INTEGER DEFAULT 1,
    precio_unitario REAL DEFAULT 0,
    tipo TEXT DEFAULT 'servicio',
    codigo TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS tickets (
    id TEXT PRIMARY KEY,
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
    id TEXT PRIMARY KEY,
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
    id TEXT PRIMARY KEY,
    cliente_id TEXT NOT NULL,
    equipo_id TEXT DEFAULT '',
    modalidad TEXT DEFAULT 'En taller',
    estado TEXT DEFAULT 'Pendiente',
    problema TEXT DEFAULT '',
    validez_dias INTEGER DEFAULT 30,
    notas TEXT DEFAULT '',
    orden_id TEXT DEFAULT '',
    historial TEXT DEFAULT '[]',
    creado TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS presupuesto_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    presupuesto_id TEXT NOT NULL,
    descripcion TEXT NOT NULL,
    cantidad INTEGER DEFAULT 1,
    precio_unitario REAL DEFAULT 0,
    tipo TEXT DEFAULT 'servicio'
);

CREATE TABLE IF NOT EXISTS precios (
    id TEXT PRIMARY KEY,
    codigo TEXT DEFAULT '',
    descripcion TEXT NOT NULL,
    categoria TEXT DEFAULT 'General',
    precio REAL DEFAULT 0,
    unidad TEXT DEFAULT 'servicio',
    stock INTEGER DEFAULT -1,
    proveedor TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS config (
    clave TEXT PRIMARY KEY,
    valor TEXT DEFAULT ''
);
"""


class DB:
    """Capa de acceso a datos. Una instancia = una conexión a la base."""

    def __init__(self, ruta: Path | None = None):
        self.ruta = Path(ruta) if ruta else RUTA_DB
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        self.dirty = False  # se marca en cada escritura para el respaldo automático
        self.conn = sqlite3.connect(self.ruta)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(ESQUEMA)
        self._migrar()
        self.conn.commit()

    def _migrar(self) -> None:
        """Agrega columnas que faltan en bases creadas antes de la versión.

        stock: -1 = no se controla stock; >= 0 = cantidad disponible.
        proveedor: texto libre para repuestos pendientes de consulta.
        """
        cols = {r["name"] for r in self.conn.execute("PRAGMA table_info(precios)")}
        if "stock" not in cols:
            self.conn.execute("ALTER TABLE precios ADD COLUMN stock INTEGER DEFAULT -1")
        if "proveedor" not in cols:
            self.conn.execute("ALTER TABLE precios ADD COLUMN proveedor TEXT DEFAULT ''")
        cols_items = {r["name"] for r in self.conn.execute("PRAGMA table_info(orden_items)")}
        if "codigo" not in cols_items:
            self.conn.execute("ALTER TABLE orden_items ADD COLUMN codigo TEXT DEFAULT ''")

    def cerrar(self) -> None:
        self.conn.close()

    # ------------------------------------------------------- genéricos ----
    def q(self, sql: str, *params):
        return self.conn.execute(sql, params).fetchall()

    def uno(self, sql: str, *params):
        return self.conn.execute(sql, params).fetchone()

    def ejecutar(self, sql: str, *params) -> None:
        self.conn.execute(sql, params)
        self.conn.commit()
        self.dirty = True

    def listar(self, tabla: str, donde: str = "", params=(), orden: str = "id"):
        sql = f"SELECT * FROM {tabla}"
        if donde:
            sql += " WHERE " + donde
        sql += f" ORDER BY {orden}"
        return self.conn.execute(sql, params).fetchall()

    def buscar(self, tabla: str, id_col: str, id_val):
        return self.uno(f"SELECT * FROM {tabla} WHERE {id_col} = ?", id_val)

    def insertar(self, tabla: str, fila: dict) -> None:
        cols = ", ".join(fila.keys())
        ph = ", ".join("?" for _ in fila)
        self.conn.execute(f"INSERT INTO {tabla} ({cols}) VALUES ({ph})", list(fila.values()))
        self.conn.commit()
        self.dirty = True

    def actualizar(self, tabla: str, id_col: str, id_val, cambios: dict) -> None:
        if not cambios:
            return
        sets = ", ".join(f"{c} = ?" for c in cambios)
        self.conn.execute(
            f"UPDATE {tabla} SET {sets} WHERE {id_col} = ?",
            list(cambios.values()) + [id_val],
        )
        self.conn.commit()
        self.dirty = True

    def borrar(self, tabla: str, id_col: str, id_val) -> None:
        self.conn.execute(f"DELETE FROM {tabla} WHERE {id_col} = ?", (id_val,))
        self.conn.commit()
        self.dirty = True

    # ----------------------------------------------------------- config ----
    def config_get(self, clave: str, default="") -> str:
        f = self.uno("SELECT valor FROM config WHERE clave = ?", clave)
        return f["valor"] if f and f["valor"] is not None else default

    def config_set(self, clave: str, valor: str) -> None:
        self.ejecutar(
            "INSERT INTO config (clave, valor) VALUES (?, ?) "
            "ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor",
            clave, valor,
        )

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
            return self.q(
                "SELECT * FROM clientes WHERE nombre LIKE ? OR telefono LIKE ? "
                "OR email LIKE ? OR id LIKE ? ORDER BY nombre COLLATE NOCASE",
                t, t, t, t,
            )
        return self.q("SELECT * FROM clientes ORDER BY nombre COLLATE NOCASE")

    def cliente(self, cid):
        return self.buscar("clientes", "id", cid)

    def nombre_cliente(self, cid) -> str:
        c = self.cliente(cid)
        return c["nombre"] if c else "—"

    # ----------------------------------------------------------- equipos ----
    def equipos_de(self, cid):
        return self.q("SELECT * FROM equipos WHERE cliente_id = ? ORDER BY id", cid)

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
        return self.q("SELECT * FROM ordenes WHERE cliente_id = ? ORDER BY creado DESC, id DESC", cid)

    def ordenes_activas(self):
        return self.q(
            "SELECT * FROM ordenes WHERE estado NOT IN ('Entregado','Cancelado') "
            "ORDER BY creado DESC, id DESC"
        )

    def ordenes_todas(self):
        return self.q("SELECT * FROM ordenes ORDER BY creado DESC, id DESC")

    def orden_items(self, oid):
        return self.q("SELECT * FROM orden_items WHERE orden_id = ? ORDER BY id", oid)

    def guardar_items(self, oid, items) -> None:
        """Reemplaza los ítems de una orden. items: lista de dicts."""
        self.conn.execute("DELETE FROM orden_items WHERE orden_id = ?", (oid,))
        for it in items:
            self.conn.execute(
                "INSERT INTO orden_items (orden_id, descripcion, cantidad, precio_unitario, tipo, codigo) "
                "VALUES (?,?,?,?,?,?)",
                (oid, it["descripcion"], it["cantidad"], it["precio_unitario"], it["tipo"],
                 it.get("codigo", "") or ""),
            )
        self.conn.commit()
        self.dirty = True

    def total_orden(self, oid) -> float:
        fila = self.uno(
            "SELECT SUM(cantidad * precio_unitario) AS t FROM orden_items WHERE orden_id = ?", oid
        )
        return float(fila["t"] or 0)

    # ----------------------------------------------------------- tickets ----
    def ticket(self, tid):
        return self.buscar("tickets", "id", tid)

    def tickets_de(self, cid):
        return self.q("SELECT * FROM tickets WHERE cliente_id = ? ORDER BY creado DESC, id DESC", cid)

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
        return self.q("SELECT * FROM retiros WHERE cliente_id = ? ORDER BY fecha DESC, id DESC", cid)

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
        return self.uno("SELECT * FROM precios WHERE codigo = ?", cod)

    def precios_todos(self):
        return self.q("SELECT * FROM precios ORDER BY categoria, descripcion COLLATE NOCASE")

    def precios_por_categoria(self):
        return self.q(
            "SELECT categoria, COUNT(*) AS n FROM precios GROUP BY categoria ORDER BY categoria"
        )

    def categorias_precio(self):
        return [r["categoria"] for r in self.q("SELECT DISTINCT categoria FROM precios ORDER BY categoria")]

    def precios_con_stock(self):
        """Repuestos con control de inventario (stock >= 0)."""
        return self.q(
            "SELECT * FROM precios WHERE stock >= 0 AND unidad IN ('unidad','mes') "
            "ORDER BY categoria, descripcion COLLATE NOCASE"
        )

    # --------------------------------------------------- presupuestos ----
    def presupuesto(self, pid):
        return self.buscar('presupuestos', 'id', pid)

    def presupuestos_de(self, cid):
        return self.q("SELECT * FROM presupuestos WHERE cliente_id = ? ORDER BY creado DESC, id DESC", cid)

    def presupuestos_abiertos(self):
        return self.q(
            "SELECT * FROM presupuestos WHERE estado IN ('Pendiente','Aprobado') "
            "ORDER BY creado DESC, id DESC"
        )

    def presupuestos_todos(self):
        return self.q('SELECT * FROM presupuestos ORDER BY creado DESC, id DESC')

    def presupuesto_items(self, pid):
        return self.q('SELECT * FROM presupuesto_items WHERE presupuesto_id = ? ORDER BY id', pid)

    def guardar_items_presupuesto(self, pid, items) -> None:
        """Reemplaza los ítems de un presupuesto. items: lista de dicts."""
        self.conn.execute('DELETE FROM presupuesto_items WHERE presupuesto_id = ?', (pid,))
        for it in items:
            self.conn.execute(
                'INSERT INTO presupuesto_items (presupuesto_id, descripcion, cantidad, precio_unitario, tipo) '
                'VALUES (?,?,?,?,?)',
                (pid, it['descripcion'], it['cantidad'], it['precio_unitario'], it['tipo']),
            )
        self.conn.commit()
        self.dirty = True

    def total_presupuesto(self, pid) -> float:
        fila = self.uno(
            'SELECT SUM(cantidad * precio_unitario) AS t FROM presupuesto_items WHERE presupuesto_id = ?', pid
        )
        return float(fila['t'] or 0)

    # ----------------------------------------------------------- respaldo ----
    def hacer_backup(self) -> Path:
        carpeta = self.ruta.parent / "backups"
        carpeta.mkdir(parents=True, exist_ok=True)
        nombre = datetime.datetime.now().strftime("itn_backup_%Y%m%d_%H%M%S.zip")
        destino = carpeta / nombre
        self.conn.commit()
        with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(self.ruta, arcname="itn.db")
            logo = self.ruta.parent / "logo.png"
            if logo.is_file():
                z.write(logo, arcname="logo.png")
        return destino

    def listar_backups(self):
        carpeta = self.ruta.parent / "backups"
        return sorted(carpeta.glob("*.zip"), reverse=True) if carpeta.exists() else []

    def restaurar_backup(self, archivo: Path) -> None:
        self.conn.close()
        tmp = self.ruta.with_suffix(".db.tmp")
        with zipfile.ZipFile(archivo) as z:
            tmp.write_bytes(z.read("itn.db"))
            if "logo.png" in z.namelist():
                (self.ruta.parent / "logo.png").write_bytes(z.read("logo.png"))
        shutil.move(str(tmp), str(self.ruta))
        self.__init__(self.ruta)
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
