"""reportes.py — Resúmenes y reportes de ITN Tecnicoapp.

Las funciones devuelven listas de líneas de texto (pueden llevar color ANSI);
la CLI las imprime dentro de cajas.
"""

from __future__ import annotations

import collections
import datetime

from ui import ESTILO_ORDEN, ESTILO_PRIORIDAD, ancho, fmt_money, paint, pintar_estado


def fila_stat(nombre: str, valor) -> str:
    n = paint(f"{nombre}:", "dim")
    v = paint(str(valor), "bold", "b_cyan")
    return n + " " * max(0, 22 - ancho(n)) + v


def resumen(db) -> list:
    activas = db.ordenes_activas()
    en_taller = db.q("SELECT * FROM equipos WHERE estado IN ('En taller','Listo para retirar')")
    listas = db.q("SELECT * FROM ordenes WHERE estado = 'Listo'")
    tickets_ab = db.tickets_abiertos()
    retiros_pend = db.retiros_pendientes()
    mes = datetime.date.today().strftime("%Y-%m")
    entregadas = db.q("SELECT * FROM ordenes WHERE estado = 'Entregado'")
    ing_mes = sum(db.total_orden(o["id"]) for o in entregadas if o["entregado_fecha"].startswith(mes))
    ing_total = sum(db.total_orden(o["id"]) for o in entregadas)

    celdas = [
        ("Clientes", len(db.clientes_buscar())),
        ("Equipos", len(db.q("SELECT * FROM equipos"))),
        ("Órdenes activas", len(activas)),
        ("Equipos en taller", len(en_taller)),
        ("Listas para retirar", len(listas)),
        ("Tickets abiertos", len(tickets_ab)),
        ("Retiros pendientes", len(retiros_pend)),
        ("Precios cargados", len(db.precios_todos())),
        ("Facturado este mes", fmt_money(ing_mes)),
        ("Facturado total", fmt_money(ing_total)),
    ]
    lineas = []
    for i in range(0, len(celdas), 2):
        par = celdas[i : i + 2]
        izq = "  " + fila_stat(*par[0])
        der = "  " + fila_stat(*par[1]) if len(par) == 2 else ""
        lineas.append(izq + der)
    return lineas


def ordenes_por_estado(db) -> list:
    conteo = collections.Counter(r["estado"] for r in db.ordenes_todas())
    orden = ["Recibido", "En diagnóstico", "En reparación", "Esperando repuesto",
             "Listo", "Entregado", "Cancelado"]
    lineas = []
    for estado in orden:
        n = conteo.get(estado, 0)
        etiqueta = pintar_estado(estado, ESTILO_ORDEN)
        barra = "█" * min(n, 40)
        lineas.append(f"  {etiqueta}{' ' * max(0, 24 - ancho(etiqueta))}{n:>3}  {paint(barra, 'b_cyan')}")
    return lineas


def ingresos_por_mes(db) -> list:
    meses = {}
    for o in db.q("SELECT * FROM ordenes WHERE estado = 'Entregado'"):
        mes = o["entregado_fecha"][:7]
        if mes:
            meses[mes] = meses.get(mes, 0) + db.total_orden(o["id"])
    lineas = ["  " + paint('MES', 'bold') + " " * 8 + paint('TOTAL', 'bold')]
    for mes in sorted(meses, reverse=True):
        monto = paint(fmt_money(meses[mes]), "b_green")
        lineas.append(f"  {mes:<12}" + " " * max(0, 14 - ancho(monto)) + monto)
    if not meses:
        lineas.append("  (todavía no hay entregas registradas)")
    return lineas


def trabajo_pendiente(db) -> list:
    lineas = []
    en_taller = db.q("SELECT * FROM equipos WHERE estado IN ('En taller','Listo para retirar')")
    lineas.append(paint("  Equipos en el taller:", "bold"))
    if en_taller:
        for e in en_taller:
            lineas.append(
                f"    {e['id']} · {e['tipo']} {e['marca']} {e['modelo']}".rstrip()
                + f"  —  {db.nombre_cliente(e['cliente_id'])}"
            )
    else:
        lineas.append("    (nada en el taller)")

    lineas.append(paint("  Tickets abiertos:", "bold"))
    tickets = db.tickets_abiertos()
    if tickets:
        for t in tickets:
            prio = pintar_estado(t["prioridad"], ESTILO_PRIORIDAD)
            lineas.append(f"    {t['id']} · {prio} · {t['asunto'][:40]}  —  {db.nombre_cliente(t['cliente_id'])}")
    else:
        lineas.append("    (ninguno)")

    lineas.append(paint("  Retiros / entregas pendientes:", "bold"))
    retiros = db.retiros_pendientes()
    if retiros:
        for r in retiros:
            lineas.append(f"    {r['id']} · {r['tipo']} · {r['fecha']}  —  {db.nombre_cliente(r['cliente_id'])}")
    else:
        lineas.append("    (ninguno)")
    return lineas
