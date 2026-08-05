"""precios.py — Lista de precios: importar, exportar y actualizar.

El objetivo es que actualizar precios sea extremadamente fácil: agarrás tu
planilla (Excel, Google Sheets, CSV), la importás y listo.
"""

from __future__ import annotations

import csv
import unicodedata
from pathlib import Path

from database import CARPETA_DATOS
from ui import parse_monto

CABECERAS = ["categoria", "codigo", "descripcion", "precio", "unidad"]

# Sinónimos aceptados para cada columna (mayúsculas/minúsculas/tildes no importan)
_ALIASES = {
    "categoria": ["categoria", "categoría", "cat", "grupo", "rubro", "tipo", "área", "area"],
    "codigo": ["codigo", "código", "id", "ref", "referencia", "sku", "item"],
    "descripcion": [
        "descripcion", "descripción", "nombre", "detalle", "servicio",
        "concepto", "producto", "tarea",
    ],
    "precio": ["precio", "precio unitario", "importe", "valor", "costo", "tarifa"],
    "unidad": ["unidad", "unidades", "medida", "unit"],
}


def _norm(t: str) -> str:
    t = t.lower().strip()
    t = "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")
    return "".join(c for c in t if c.isalnum())


def _mapa_columnas(header: list) -> dict:
    """Detecta qué columna es cada campo según los alias. {} si no hay encabezado."""
    inverso = {}
    for campo, aliases in _ALIASES.items():
        for a in aliases:
            inverso[_norm(a)] = campo
    mapa = {}
    for i, h in enumerate(header):
        campo = inverso.get(_norm(h))
        if campo and campo not in mapa:
            mapa[campo] = i
    return mapa


def _celda(fila: list, mapa: dict, tiene_header: bool, campo: str, pos: int) -> str:
    if tiene_header:
        i = mapa.get(campo)
        return fila[i].strip() if (i is not None and i < len(fila)) else ""
    return fila[pos].strip() if pos < len(fila) else ""


def _filas_a_precios(filas: list, errores: list) -> list:
    """Convierte filas de texto a ítems de precio. Sin encabezado asume el orden:
    categoria, codigo, descripcion, precio, unidad."""
    if not filas:
        raise ValueError("El archivo está vacío.")
    mapa = _mapa_columnas(filas[0])
    tiene_header = bool(mapa)
    inicio = 1 if tiene_header else 0
    items = []
    for nfila, fila in enumerate(filas[inicio:], start=inicio + 1):
        desc = _celda(fila, mapa, tiene_header, "descripcion", 2)
        precio_s = _celda(fila, mapa, tiene_header, "precio", 3)
        if not desc:
            errores.append(f"Fila {nfila}: falta la descripción.")
            continue
        try:
            precio = parse_monto(precio_s) if precio_s else 0.0
        except ValueError:
            errores.append(f"Fila {nfila}: precio inválido «{precio_s}».")
            continue
        items.append({
            "codigo": _celda(fila, mapa, tiene_header, "codigo", 1),
            "descripcion": desc,
            "categoria": _celda(fila, mapa, tiene_header, "categoria", 0) or "General",
            "precio": round(precio, 2),
            "unidad": _celda(fila, mapa, tiene_header, "unidad", 4) or "servicio",
        })
    return items, errores


def _leer_csv(ruta: Path) -> list:
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        muestra = f.read(4096)
        f.seek(0)
        delimitador = ","
        if muestra.strip():
            try:
                delimitador = csv.Sniffer().sniff(muestra, delimiters=",;\t|").delimiter
            except csv.Error:
                pass
        filas = [r for r in csv.reader(f, delimiter=delimitador) if any(c.strip() for c in r)]
    return filas


def _leer_xlsx(ruta: Path, errores: list) -> list:
    try:
        import openpyxl  # noqa: F401
    except ImportError:
        raise ValueError(
            "Para importar .xlsx necesitás la librería openpyxl. "
            "Instalala con:  pip install openpyxl\n"
            "(Alternativa: guardá la planilla como CSV y volvé a intentar.)"
        )
    wb = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    ws = wb.active
    filas = []
    for fila in ws.iter_rows(values_only=True):
        if any(c is not None and str(c).strip() for c in fila):
            filas.append(["" if c is None else str(c).strip() for c in fila])
    wb.close()
    return filas


def parsear_archivo(ruta):
    """Lee un archivo y devuelve (items, errores). Soporta .csv, .txt y .xlsx.

    Lanza ValueError si el archivo no existe o el formato no se puede leer.
    """
    ruta = Path(ruta)
    if not ruta.exists():
        raise FileNotFoundError(f"No existe el archivo: {ruta}")
    ext = ruta.suffix.lower()
    errores: list = []
    if ext == ".xls":
        raise ValueError(
            "Los .xls viejos (Excel 97-2003) no se leen directo. "
            "Abrilo en Excel y guardalo como .xlsx o .csv, después volvé a intentar."
        )
    if ext in (".csv", ".txt"):
        filas = _leer_csv(ruta)
    elif ext in (".xlsx", ".xlsm"):
        filas = _leer_xlsx(ruta, errores)
    else:
        raise ValueError(f"Extensión no soportada: {ext}. Usá .csv, .xlsx o .txt")
    pct, filas = _detectar_ajuste_xlsx(filas)
    items, errores = _filas_a_precios(filas, errores)
    if pct and items:
        for it in items:
            it["precio"] = round(max(0.0, it["precio"] * (1 + pct / 100)), 2)
    return items, errores, pct


def aplicar(db, items: list, reemplazar: bool = False) -> None:
    """Vuelca los ítems a la base. Con reemplazar=True limpia la lista primero.
    Los códigos repetidos se actualizan en lugar de duplicarse."""
    if reemplazar:
        db.ejecutar("DELETE FROM precios")
    for it in items:
        codigo = it["codigo"] or ""
        existente = db.precio_por_codigo(codigo) if codigo else None
        if existente:
            cambios = {k: v for k, v in it.items() if k != "codigo"}
            db.actualizar("precios", "id", existente["id"], cambios)
        else:
            nid = db.proximo_id("precios", "PR", 3)
            if not codigo:
                it["codigo"] = nid
            db.insertar("precios", {"id": nid, **it})


_ITEMS_DEMO = [
    ["Diagnóstico", "DIA-01", "Diagnóstico y presupuesto", "15000", "servicio"],
    ["Diagnóstico", "DIA-02", "Diagnóstico sin reparación", "0", "servicio"],
    ["Limpieza", "LIM-01", "Limpieza interna + cambio de pasta térmica", "20000", "servicio"],
    ["Software", "SW-01", "Formateo e instalación de Windows", "25000", "servicio"],
    ["Software", "SW-02", "Instalación de programas (por hora)", "8000", "hora"],
    ["Soporte remoto", "REM-01", "Soporte remoto (por hora)", "8000", "hora"],
    ["Servicio a domicilio", "DOM-01", "Servicio a domicilio (visita)", "15000", "visita"],
    ["Hardware / Repuestos", "HRD-01", "Fuente 500W 80+", "45000", "unidad"],
    ["Hardware / Repuestos", "HRD-02", "Disco SSD 240GB", "55000", "unidad"],
    ["Hardware / Repuestos", "HRD-03", "Memoria RAM 8GB DDR4", "32000", "unidad"],
    ["Mantenimiento", "MNT-01", "Mantenimiento preventivo PC", "18000", "servicio"],
    ["Mantenimiento", "MNT-02", "Plan mensual Pyme (10 equipos)", "120000", "mes"],
]


def generar_plantilla(db=None) -> Path:
    """Crea (o actualiza) data/plantilla_precios.csv con la lista actual.

    La plantilla siempre refleja los ítems de la base: si agregás o sacás
    precios, la próxima descarga los incluye. Si la lista está vacía, escribe
    los ítems de ejemplo para que el primer arranque tenga de dónde partir.
    Devuelve la ruta del archivo.
    """
    ruta = CARPETA_DATOS / "plantilla_precios.csv"
    CARPETA_DATOS.mkdir(parents=True, exist_ok=True)

    if db is None:
        precios_actuales = []
    else:
        precios_actuales = list(db.precios_todos())

    if precios_actuales:
        filas = [CABECERAS] + [
            [p["categoria"], p["codigo"] or "", p["descripcion"],
             f"{p['precio']:.2f}", p["unidad"] or "servicio"]
            for p in precios_actuales
        ]
    else:
        # Sin datos: plantilla inicial con ejemplos.
        filas = [CABECERAS] + list(_ITEMS_DEMO)

    with open(ruta, "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows(filas)
    return ruta


def generar_plantilla_xlsx(db=None) -> Path:
    """Crea (o actualiza) data/plantilla_precios.xlsx con ajuste global por %.

    El xlsx incluye una celda «Ajuste global % (ej: IPC)»: escribís el
    porcentaje y al importar se aplica a todos los precios. La planilla se
    regenera con la lista actual en cada descarga.
    """
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    ruta = CARPETA_DATOS / "plantilla_precios.xlsx"
    CARPETA_DATOS.mkdir(parents=True, exist_ok=True)

    if db is not None:
        precios_actuales = list(db.precios_todos())
    else:
        precios_actuales = []

    wb = Workbook()
    ws = wb.active
    ws.title = "Precios"

    ws["A1"] = "Ajuste global de precios %  (ej: 4 para IPC)"
    ws["B1"] = 0
    ws["A1"].font = Font(bold=True, color="155E75")
    ws["B1"].fill = PatternFill("solid", fgColor="E0F2FE")
    ws["B1"].border = _borde_xlsx()

    ws["A2"] = ("Si ponés un número en la celda B1, al importar se aplica ese % a "
                 "todos los precios. Dejalo en 0 para importar tal cual.")
    ws["A2"].font = Font(italic=True, color="666666", size=9)

    cabeceras = ["categoria", "codigo", "descripcion", "precio", "unidad"]
    for j, h in enumerate(cabeceras, 1):
        c = ws.cell(row=3, column=j, value=h)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="155E75")
        c.border = _borde_xlsx()

    if precios_actuales:
        filas = [
            [p["categoria"], p["codigo"] or "", p["descripcion"],
             float(p["precio"]), p["unidad"] or "servicio"]
            for p in precios_actuales
        ]
    else:
        filas = [list(f) for f in _ITEMS_DEMO]
        for f in filas:
            f[3] = float(f[3])

    for i, fila in enumerate(filas, 4):
        for j, valor in enumerate(fila, 1):
            c = ws.cell(row=i, column=j, value=valor)
            c.border = _borde_xlsx()
            if j == 4:
                c.number_format = "#,##0.00"

    ws.column_dimensions["A"].width = 24
    ws.column_dimensions["B"].width = 12
    ws.column_dimensions["C"].width = 48
    ws.column_dimensions["D"].width = 12
    ws.column_dimensions["E"].width = 12
    wb.save(ruta)
    return ruta


def _borde_xlsx():
    from openpyxl.styles import Border, Side

    fino = Side(style="thin", color="C9D6E0")
    return Border(left=fino, right=fino, top=fino, bottom=fino)


def _detectar_ajuste_xlsx(filas: list) -> tuple:
    """Busca la fila «Ajuste global %» en la primera hoja. Devuelve (pct, filas_sin_marca).

    El xlsx que generamos tiene en la fila 1 el rótulo y el porcentaje en B1
    (segunda columna). Si aparece, se extrae y la fila se descarta.
    """
    pct = 0.0
    sin_marca = []
    for fila in filas:
        primera = str(fila[0]).strip().lower() if fila and fila[0] is not None else ""
        if "ajuste" in primera and "%" in primera:
            try:
                pct = float(str(fila[1]).replace("%", "").replace(",", "."))
            except (TypeError, ValueError):
                pct = 0.0
            continue
        if primera.startswith("si ponés") or primera.startswith("si pones"):
            continue  # fila de ayuda del xlsx
        sin_marca.append(fila)
    return pct, sin_marca


def exportar_csv(ruta, precios) -> int:
    """Exporta la lista a CSV. Devuelve cantidad de ítems."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(CABECERAS)
        for p in precios:
            w.writerow([p["categoria"], p["codigo"], p["descripcion"], f"{p['precio']:.2f}", p["unidad"]])
    return len(precios)


def actualizar_porcentaje(db, categoria: str, pct: float) -> int:
    """Aplica un porcentaje a una categoría (o a todas con '__todas__').
    Devuelve cuántos precios se actualizaron."""
    if categoria == "__todas__":
        filas = db.precios_todos()
    else:
        filas = db.q("SELECT * FROM precios WHERE categoria = ?", categoria)
    for p in filas:
        nuevo = round(max(0.0, p["precio"] * (1 + pct / 100)), 2)
        db.actualizar("precios", "id", p["id"], {"precio": nuevo})
    return len(filas)
