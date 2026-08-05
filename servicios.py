"""servicios.py — Lógica de negocio de ITN Tecnicoapp (sin dependencia de la terminal).

Este es el "motor" de la app: crear órdenes, cambiar estados, calcular totales,
generar recibos y enlaces de WhatsApp. No importa ui.py: la futura GUI va a
reutilizar todo esto tal cual.
"""

from __future__ import annotations

import html
import json
import urllib.parse

from database import CARPETA_DATOS, DB
from model import (
    TRANSICIONES_ORDEN,
    TRANSICIONES_PRESUPUESTO,
    TRANSICIONES_RETIRO,
    TRANSICIONES_TICKET,
    ahora,
)

# ============================================================ ÓRDENES =====


# ========================================================= INVENTARIO =====


def _codigo_referencia(descripcion: str) -> str:
    """Extrae el código de la lista de precios de una descripción de ítem.

    Los ítems que se agregan desde la lista de precios llevan el formato
    «Descripción (CÓDIGO)»; este helper lo separa.
    """
    descripcion = descripcion.strip()
    if descripcion.endswith(")") and "(" in descripcion:
        posible = descripcion.rsplit("(", 1)[1][:-1].strip()
        if posible and " " not in posible:
            return posible
    return ""


def _precio_de_item(db: DB, item) -> object | None:
    """Busca el ítem de la lista de precios vinculado a un ítem de orden."""
    if item.get("codigo"):
        return db.precio_por_codigo(item["codigo"])
    cod = _codigo_referencia(item.get("descripcion", ""))
    return db.precio_por_codigo(cod) if cod else None


def chequear_stock(db: DB, items: list) -> list:
    """Devuelve la lista de faltantes: descripciones de repuestos sin stock.

    Compara cada ítem con su precio de referencia: si el ítem tiene control
    de inventario (stock >= 0) y la cantidad pedida supera el disponible,
    suma el faltante. Los ítems con origen 'proveedor' (se piden, no están
    en el taller) se saltan. No modifica nada.
    """
    faltan = []
    usados = {}
    for item in items:
        if item.get("origen") == "proveedor":
            continue  # se pide al proveedor; no consume stock local
        if item.get("tipo") not in ("repuesto", "insumo"):
            continue
        p = _precio_de_item(db, item)
        if not p or p["stock"] < 0:
            continue  # sin control de inventario
        cant = usados.get(p["id"], 0) + max(1, item.get("cantidad", 1))
        usados[p["id"]] = cant
        if cant > p["stock"]:
            faltan.append(f"{p['descripcion']} (piden {cant}, hay {p['stock']})")
    return faltan


def _ajustar_stock(db: DB, items: list, delta: int) -> None:
    """Descuenta (delta=-1) o devuelve (delta=+1) stock de repuestos.

    Solo afecta ítems de origen 'taller' (los que salen del inventario local);
    los que se piden al proveedor no tocan el stock.
    """
    for item in items:
        if item.get("origen") == "proveedor":
            continue
        if item.get("tipo") not in ("repuesto", "insumo"):
            continue
        p = _precio_de_item(db, item)
        if not p or p["stock"] < 0:
            continue
        cant = max(1, item.get("cantidad", 1))
        nuevo = p["stock"] + delta * cant
        db.actualizar("precios", "id", p["id"], {"stock": max(0, nuevo)})


def restablecer_stock(db: DB, items: list) -> None:
    """Devuelve al inventario los repuestos de una orden (al quitarlos o cancelarla)."""
    _ajustar_stock(db, items, +1)


def crear_orden(
    db: DB,
    cliente_id: str,
    equipo_id: str = "",
    modalidad: str = "En taller",
    problema: str = "",
    diagnostico: str = "",
    fecha_prometida: str = "",
    items: list | None = None,
) -> str:
    """Crea una orden en estado 'Recibido' y devuelve su id."""
    oid = db.proximo_id("ordenes", "ORD")
    historial = [f"{ahora()} · Orden creada — {modalidad}"]
    db.insertar("ordenes", {
        "id": oid,
        "cliente_id": cliente_id,
        "equipo_id": equipo_id,
        "modalidad": modalidad,
        "estado": "Recibido",
        "problema": problema,
        "diagnostico": diagnostico,
        "adelanto": 0.0,
        "fecha_prometida": fecha_prometida,
        "entregado_fecha": "",
        "historial": json.dumps(historial, ensure_ascii=False),
        "creado": ahora(),
    })
    if items:
        db.guardar_items(oid, items)
        _ajustar_stock(db, items, -1)
    if equipo_id:
        e = db.equipo(equipo_id)
        if e and e["estado"] == "En uso":
            db.actualizar("equipos", "id", equipo_id, {"estado": "En taller"})
    return oid


def estados_posibles_orden(db: DB, oid: str) -> list:
    o = db.orden(oid)
    if not o:
        return []
    return TRANSICIONES_ORDEN.get(o["estado"], [])


def cambiar_estado_orden(db: DB, oid: str, nuevo: str) -> bool:
    """Cambia el estado validando la máquina de estados. Sincroniza el equipo."""
    o = db.orden(oid)
    if not o or nuevo not in TRANSICIONES_ORDEN.get(o["estado"], []):
        return False
    hist = json.loads(o["historial"] or "[]")
    hist.append(f"{ahora()} · Estado → {nuevo}")
    cambios = {"estado": nuevo, "historial": json.dumps(hist, ensure_ascii=False)}
    if nuevo == "Entregado":
        cambios["entregado_fecha"] = ahora()
    if nuevo == "Cancelado":
        restablecer_stock(db, [dict(i) for i in db.orden_items(oid)])
    db.actualizar("ordenes", "id", oid, cambios)

    if o["equipo_id"]:
        e = db.equipo(o["equipo_id"])
        if e:
            if nuevo == "Listo":
                nuevo_equipo = "Listo para retirar"
            elif nuevo in ("Entregado", "Cancelado"):
                nuevo_equipo = (
                    "En uso"
                    if e["estado"] in ("En taller", "Listo para retirar")
                    else e["estado"]
                )
            else:
                nuevo_equipo = "En taller"
            if nuevo_equipo != e["estado"]:
                db.actualizar("equipos", "id", e["id"], {"estado": nuevo_equipo})
    return True


def agregar_item(db: DB, oid: str, descripcion: str, cantidad: int, precio_unitario: float, tipo: str, codigo: str = "", origen: str = "", proveedor: str = "") -> None:
    items = [dict(i) for i in db.orden_items(oid)]
    items.append({
        "descripcion": descripcion,
        "cantidad": cantidad,
        "precio_unitario": precio_unitario,
        "tipo": tipo,
        "codigo": codigo or "",
        "origen": origen or "",
        "proveedor": proveedor or "",
    })
    db.guardar_items(oid, items)


def quitar_item(db: DB, oid: str, indice: int) -> bool:
    items = [dict(i) for i in db.orden_items(oid)]
    if 0 <= indice < len(items):
        quitado = items.pop(indice)
        db.guardar_items(oid, items)
        restablecer_stock(db, [quitado])
        return True
    return False


def total_orden(db: DB, oid: str) -> float:
    return db.total_orden(oid)


def saldo_orden(db: DB, oid: str) -> float:
    o = db.orden(oid)
    return total_orden(db, oid) - (o["adelanto"] if o else 0)


# ======================================================== PRESUPUESTOS ====


def crear_presupuesto(
    db: DB,
    cliente_id: str,
    equipo_id: str = "",
    modalidad: str = "En taller",
    problema: str = "",
    validez_dias: int = 30,
    items: list | None = None,
) -> str:
    """Crea un presupuesto en estado 'Pendiente' y devuelve su id."""
    pid = db.proximo_id("presupuestos", "PRE")
    historial = [f"{ahora()} · Presupuesto creado — {modalidad}"]
    db.insertar("presupuestos", {
        "id": pid,
        "cliente_id": cliente_id,
        "equipo_id": equipo_id,
        "modalidad": modalidad,
        "estado": "Pendiente",
        "problema": problema,
        "validez_dias": max(1, int(validez_dias)),
        "notas": "",
        "orden_id": "",
        "historial": json.dumps(historial, ensure_ascii=False),
        "creado": ahora(),
    })
    if items:
        db.guardar_items_presupuesto(pid, items)
    return pid


def total_presupuesto(db: DB, pid: str) -> float:
    return db.total_presupuesto(pid)


def agregar_item_presupuesto(
    db: DB, pid: str, descripcion: str, cantidad: int, precio_unitario: float,
    tipo: str = "servicio", codigo: str = "", origen: str = "", proveedor: str = "",
) -> None:
    items = [dict(i) for i in db.presupuesto_items(pid)]
    items.append({
        "descripcion": descripcion,
        "cantidad": cantidad,
        "precio_unitario": precio_unitario,
        "tipo": tipo,
        "codigo": codigo,
        "origen": origen,
        "proveedor": proveedor,
    })
    db.guardar_items_presupuesto(pid, items)


def quitar_item_presupuesto(db: DB, pid: str, indice: int) -> bool:
    items = [dict(i) for i in db.presupuesto_items(pid)]
    if 0 <= indice < len(items):
        items.pop(indice)
        db.guardar_items_presupuesto(pid, items)
        return True
    return False


def estados_posibles_presupuesto(db: DB, pid: str) -> list:
    p = db.presupuesto(pid)
    if not p:
        return []
    return TRANSICIONES_PRESUPUESTO.get(p["estado"], [])


def cambiar_estado_presupuesto(db: DB, pid: str, nuevo: str) -> bool:
    """Cambia el estado validando la máquina de estados del presupuesto."""
    p = db.presupuesto(pid)
    if not p or nuevo not in TRANSICIONES_PRESUPUESTO.get(p["estado"], []):
        return False
    hist = json.loads(p["historial"] or "[]")
    hist.append(f"{ahora()} · Estado → {nuevo}")
    db.actualizar("presupuestos", "id", pid, {
        "estado": nuevo,
        "historial": json.dumps(hist, ensure_ascii=False),
    })
    return True


def convertir_presupuesto_en_orden(db: DB, pid: str) -> str | None:
    """Convierte un presupuesto aprobado en una orden de reparación.

    La orden hereda cliente, equipo, modalidad, problema e ítems del
    presupuesto. Devuelve el id de la orden, o None si no se puede.
    """
    p = db.presupuesto(pid)
    if not p or p["estado"] != "Aprobado":
        return None
    if p["orden_id"]:
        return p["orden_id"]  # ya convertido antes
    items = [
        {"descripcion": i["descripcion"], "cantidad": i["cantidad"],
         "precio_unitario": i["precio_unitario"], "tipo": i.get("tipo", "servicio") or "servicio",
         "codigo": i.get("codigo", "") or "", "origen": i.get("origen", "") or "",
         "proveedor": i.get("proveedor", "") or ""}
        for i in (dict(x) for x in db.presupuesto_items(pid))
    ]
    if not items:
        return None  # no se convierte un presupuesto vacío
    oid = crear_orden(
        db, p["cliente_id"], p["equipo_id"], p["modalidad"],
        p["problema"], "", "", items,
    )
    # Deja constancia en el historial del presupuesto
    hist = json.loads(p["historial"] or "[]")
    hist.append(f"{ahora()} · Convertido en orden {oid}")
    db.actualizar("presupuestos", "id", pid, {
        "orden_id": oid,
        "historial": json.dumps(hist, ensure_ascii=False),
    })
    return oid


def mensaje_presupuesto_aprobado(cliente_nombre: str, presupuesto_id: str, total: float, equipo_txt: str = "", negocio_nombre: str = "ITN") -> str:
    equipo = f" ({equipo_txt})" if equipo_txt and equipo_txt != "—" else ""
    return (
        f"Hola {cliente_nombre}, le escribimos de {negocio_nombre}. Quedó aprobado el "
        f"presupuesto {presupuesto_id}{equipo} por ${total:,.2f}. "
        "Ya podemos arrancar con el trabajo. ¡Gracias! 🔧"
    )


def _lineas_presupuesto(db: DB, pid: str) -> list:
    import config as config_mod

    p = db.presupuesto(pid)
    c = db.cliente(p["cliente_id"])
    items = [dict(i) for i in db.presupuesto_items(pid)]
    total = db.total_presupuesto(pid)
    equipo = db.descripcion_equipo(p["equipo_id"]) if p["equipo_id"] else ""
    neg = config_mod.negocio(db)
    lineas = [
        f"   {neg['nombre'].upper()} · {neg['tagline'].upper()}",
        "   Reparación y servicios IT",
        f"   Tel/WhatsApp: {neg['telefono']}",
        "",
        f"   {p['id']}   ·   {p['creado']}",
        f"   Cliente: {c['nombre'] if c else '—'}    Tel: {c['telefono'] or '—'}",
    ]
    if equipo:
        lineas.append(f"   Equipo: {equipo}")
    lineas.append(f"   Problema: {p['problema']}")
    lineas.append(f"   Modalidad: {p['modalidad']}    Estado: {p['estado']}")
    lineas.append("")
    for i, it in enumerate(items, 1):
        pedir = "  → pedir" if it.get("origen") == "proveedor" else ""
        lineas.append(
            f"   {i:>2}. {it['descripcion'][:44]:<44} x{it['cantidad']}  ${it['precio_unitario']:.2f}{pedir}"
        )
    lineas.append("")
    lineas.append(f"   {'TOTAL DEL PRESUPUESTO':<22}${total:.2f}")
    lineas.append("")
    lineas.append(f"   Presupuesto válido por {p['validez_dias']} días.")
    lineas.append(f"   Gracias por confiar en {neg['nombre']}.")
    return lineas


def presupuesto_html(db: DB, pid: str) -> str:
    """Genera el presupuesto como HTML imprimible (se abre en el navegador)."""
    import config as config_mod

    p = db.presupuesto(pid)
    c = db.cliente(p["cliente_id"])
    items = db.presupuesto_items(pid)
    total = db.total_presupuesto(pid)
    equipo = _esc_html(db.descripcion_equipo(p["equipo_id"])) if p["equipo_id"] else ""
    neg = config_mod.negocio(db)
    filas = "".join(
        f"<tr><td>{i}</td><td>{_esc_html(it['descripcion'])}"
        f"{' <em style=\"color:#c0392b\">→ pedir</em>' if it['origen'] == 'proveedor' else ''}</td>"
        f"<td>{it['cantidad']}</td><td>${it['precio_unitario']:.2f}</td>"
        f"<td>${it['cantidad'] * it['precio_unitario']:.2f}</td></tr>"
        for i, it in enumerate(items, 1)
    )
    return f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><title>Presupuesto {p['id']} · {html.escape(neg['nombre'])}</title>
<style>
  body {{ font-family: 'Segoe UI', Arial, sans-serif; margin: 40px; color: #1a1a1a; }}
  h1 {{ color: #0077cc; margin-bottom: 0; }}
  .muted {{ color: #666; }}
  table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
  th, td {{ border: 1px solid #ccc; padding: 8px 10px; text-align: left; }}
  th {{ background: #eef6fc; }}
  .tot {{ text-align: right; font-weight: bold; }}
  .estado {{ display: inline-block; padding: 2px 10px; border-radius: 10px; color: #fff;
             background: #0077cc; font-size: 0.85em; }}
  @media print {{ body {{ margin: 10mm; }} }}
</style></head><body>
  <h1>{html.escape(neg['nombre'])} · {html.escape(neg['tagline'])}</h1>
  <p class="muted">Reparación y servicios IT — Tel/WhatsApp: {html.escape(neg['telefono'])}</p>
  <hr>
  <p><strong>{p['id']}</strong> &nbsp;·&nbsp; {p['creado']} &nbsp; <span class="estado">{_esc_html(p['estado'])}</span></p>
  <p><strong>Cliente:</strong> {_esc_html(c['nombre']) if c else '—'} &nbsp; <strong>Tel:</strong> {_esc_html(c['telefono'] or '—')}</p>
  {f"<p><strong>Equipo:</strong> {equipo}</p>" if equipo else ""}
  <p><strong>Problema:</strong> {_esc_html(p['problema'])}</p>
  <p><strong>Modalidad:</strong> {_esc_html(p['modalidad'])} &nbsp; <strong>Válido por:</strong> {p['validez_dias']} días</p>
  <table>
    <tr><th>#</th><th>Descripción</th><th>Cant</th><th>P. Unit</th><th>Subtotal</th></tr>
    {filas}
  </table>
  <p class="tot">TOTAL DEL PRESUPUESTO: ${total:.2f}</p>
  <p class="muted">Presupuesto válido por {p['validez_dias']} días. Gracias por confiar en {html.escape(neg['nombre'])}.</p>
</body></html>"""


def guardar_presupuesto_html(db: DB, pid: str) -> str:
    """Guarda el presupuesto como HTML imprimible. Devuelve la ruta."""
    html = presupuesto_html(db, pid)
    carpeta = CARPETA_DATOS / "presupuestos"
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / f"{pid}.html"
    destino.write_text(html, encoding="utf-8")
    return str(destino)


# ============================================================ TICKETS =====



def estados_posibles_ticket(db: DB, tid: str) -> list:
    t = db.ticket(tid)
    if not t:
        return []
    return TRANSICIONES_TICKET.get(t["estado"], [])


def cambiar_estado_ticket(db: DB, tid: str, nuevo: str) -> bool:
    t = db.ticket(tid)
    if not t or nuevo not in TRANSICIONES_TICKET.get(t["estado"], []):
        return False
    hist = json.loads(t["historial"] or "[]")
    hist.append(f"{ahora()} · Estado → {nuevo}")
    db.actualizar("tickets", "id", tid, {
        "estado": nuevo,
        "historial": json.dumps(hist, ensure_ascii=False),
    })
    return True


def agregar_avance_ticket(db: DB, tid: str, texto: str) -> None:
    t = db.ticket(tid)
    if not t:
        return
    hist = json.loads(t["historial"] or "[]")
    hist.append(f"{ahora()} · {texto}")
    db.actualizar("tickets", "id", tid, {"historial": json.dumps(hist, ensure_ascii=False)})


# ===================================================== RETIRO / ENTREGA ===


def estados_posibles_retiro(db: DB, rid: str) -> list:
    r = db.retiro(rid)
    if not r:
        return []
    return TRANSICIONES_RETIRO.get(r["estado"], [])


def cambiar_estado_retiro(db: DB, rid: str, nuevo: str) -> bool:
    r = db.retiro(rid)
    if not r or nuevo not in TRANSICIONES_RETIRO.get(r["estado"], []):
        return False
    db.actualizar("retiros", "id", rid, {"estado": nuevo})
    return True


# ========================================================== WHATSAPP ======


def _normalizar_tel_arg(telefono) -> str:
    """Normaliza un teléfono argentino a formato wa.me: 54911xxxxxxx.

    Acepta '011 2233-4455', '11 2233-4455', '15 5544-3322' o ya
    internacional '54911...'.
    """
    tel = "".join(c for c in str(telefono) if c.isdigit())
    if not tel:
        return ""
    if tel.startswith("54"):
        tel = tel[2:]  # ya internacional: 54911… o 5411…
    tel = tel.lstrip("0")
    if tel.startswith("15") and len(tel) >= 8:
        tel = "11" + tel[2:]  # '15 xxxx-xxxx' → '11 xxxx-xxxx'
    if not tel.startswith("9"):
        tel = "9" + tel
    return "54" + tel


def whatsapp_url(telefono: str, texto: str) -> str:
    """Link wa.me con mensaje precargado (números argentinos)."""
    tel = _normalizar_tel_arg(telefono)
    return f"https://wa.me/{tel}?text={urllib.parse.quote(texto)}"


def mensaje_orden_listo(cliente_nombre: str, orden_id: str, equipo_txt: str = "", negocio_nombre: str = "ITN") -> str:
    equipo = f" ({equipo_txt})" if equipo_txt and equipo_txt != "—" else ""
    return (
        f"Hola {cliente_nombre}, le escribimos de {negocio_nombre}. Su equipo{equipo} "
        f"correspondiente a la orden {orden_id} ya está listo para retirar. "
        "¡Lo esperamos! 💻🔧"
    )


def mensaje_retiro(cliente_nombre: str, tipo: str, direccion: str, descripcion: str = "", negocio_nombre: str = "ITN") -> str:
    base = (
        f"Hola {cliente_nombre}, le escribimos de {negocio_nombre}. "
        f"Pasamos a {tipo.lower()} el equipo mañana"
        + (f" en {direccion}." if direccion else ".")
    )
    if descripcion:
        base += f" Detalle: {descripcion}."
    return base


# ============================================================ RECIBOS =====


def _lineas_recibo(db: DB, oid: str) -> list:
    import config as config_mod

    o = db.orden(oid)
    c = db.cliente(o["cliente_id"])
    items = db.orden_items(oid)
    total = total_orden(db, oid)
    equipo = db.descripcion_equipo(o["equipo_id"]) if o["equipo_id"] else ""
    neg = config_mod.negocio(db)
    lineas = [
        f"   {neg['nombre'].upper()} · {neg['tagline'].upper()}",
        "   Reparación y servicios IT",
        f"   Tel/WhatsApp: {neg['telefono']}",
        "",
        f"   {o['id']}   ·   {o['creado']}",
        f"   Cliente: {c['nombre'] if c else '—'}    Tel: {c['telefono'] or '—'}",
    ]
    if equipo:
        lineas.append(f"   Equipo: {equipo}")
    lineas.append(f"   Problema: {o['problema']}")
    lineas.append(f"   Modalidad: {o['modalidad']}    Estado: {o['estado']}")
    lineas.append("")
    for i, it in enumerate(items, 1):
        lineas.append(
            f"   {i:>2}. {it['descripcion'][:44]:<44} x{it['cantidad']}  ${it['precio_unitario']:.2f}"
        )
    lineas.append("")
    lineas.append(f"   {'SUBTOTAL':<18}${total:.2f}")
    lineas.append(f"   {'ADELANTO':<18}${o['adelanto']:.2f}")
    lineas.append(f"   {'SALDO A ABONAR':<18}${max(0.0, total - o['adelanto']):.2f}")
    lineas.append("")
    lineas.append(f"   Gracias por confiar en {neg['nombre']}.")
    return lineas


def guardar_recibo_txt(db: DB, oid: str) -> str:
    """Guarda el recibo como .txt en data/recibos/. Devuelve la ruta."""
    carpeta = CARPETA_DATOS / "recibos"
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / f"{oid}.txt"
    destino.write_text("\n".join(_lineas_recibo(db, oid)) + "\n", encoding="utf-8")
    return str(destino)


def _esc_html(t) -> str:
    return html.escape(str(t), quote=True)


def recibo_html(db: DB, oid: str) -> str:
    """Genera el recibo como HTML imprimible (se abre en el navegador)."""
    import html as html_mod
    import config as config_mod

    o = db.orden(oid)
    c = db.cliente(o["cliente_id"])
    items = db.orden_items(oid)
    total = total_orden(db, oid)
    equipo = _esc_html(db.descripcion_equipo(o["equipo_id"])) if o["equipo_id"] else ""
    neg = config_mod.negocio(db)
    filas = "".join(
        f"<tr><td>{i}</td><td>{_esc_html(it['descripcion'])}</td><td>{it['cantidad']}</td>"
        f"<td>${it['precio_unitario']:.2f}</td><td>${it['cantidad'] * it['precio_unitario']:.2f}</td></tr>"
        for i, it in enumerate(items, 1)
    )
    html = f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><title>Recibo {oid} · {html_mod.escape(neg['nombre'])}</title>
<style>
  body {{ font-family: 'Segoe UI', Arial, sans-serif; margin: 40px; color: #1a1a1a; }}
  h1 {{ color: #0077cc; margin-bottom: 0; }}
  .muted {{ color: #666; }}
  table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
  th, td {{ border: 1px solid #ccc; padding: 8px 10px; text-align: left; }}
  th {{ background: #eef6fc; }}
  .tot {{ text-align: right; font-weight: bold; }}
  .saldo {{ color: #b8860b; font-size: 1.2em; }}
  @media print {{ body {{ margin: 10mm; }} }}
</style></head><body>
  <h1>{html_mod.escape(neg['nombre'])} · {html_mod.escape(neg['tagline'])}</h1>
  <p class="muted">Reparación y servicios IT — Tel/WhatsApp: {html_mod.escape(neg['telefono'])}</p>
  <hr>
  <p><strong>{o['id']}</strong> &nbsp;·&nbsp; {o['creado']}</p>
  <p><strong>Cliente:</strong> {_esc_html(c['nombre']) if c else '—'} &nbsp; <strong>Tel:</strong> {_esc_html(c['telefono'] or '—')}</p>
  {f"<p><strong>Equipo:</strong> {equipo}</p>" if equipo else ""}
  <p><strong>Problema:</strong> {_esc_html(o['problema'])}</p>
  <p><strong>Modalidad:</strong> {_esc_html(o['modalidad'])} &nbsp; <strong>Estado:</strong> {_esc_html(o['estado'])}</p>
  <table>
    <tr><th>#</th><th>Descripción</th><th>Cant</th><th>P. Unit</th><th>Subtotal</th></tr>
    {filas}
  </table>
  <p class="tot">SUBTOTAL: ${total:.2f}</p>
  <p class="tot">ADELANTO: ${o['adelanto']:.2f}</p>
  <p class="tot saldo">SALDO A ABONAR: ${max(0.0, total - o['adelanto']):.2f}</p>
  <p class="muted">Gracias por confiar en {html_mod.escape(neg['nombre'])}.</p>
</body></html>"""
    return html


def guardar_recibo_html(db: DB, oid: str) -> str:
    """Guarda el recibo como HTML imprimible (se abre en el navegador)."""
    html = recibo_html(db, oid)
    carpeta = CARPETA_DATOS / "recibos"
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / f"{oid}.html"
    destino.write_text(html, encoding="utf-8")
    return str(destino)
