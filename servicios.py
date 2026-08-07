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


def _orden_cerrada(db: DB, oid: str) -> bool:
    """True si la orden está entregada o cancelada: su stock ya se devolvió.

    En esas órdenes, editar/agregar/quitar ítems NO debe volver a tocar el
    inventario (sería un doble conteo: ya se reincorporó al cerrar).
    """
    o = db.orden(oid)
    return bool(o and o["estado"] in ("Entregado", "Cancelado"))


def crear_orden(
    db: DB,
    cliente_id: str,
    equipo_id: str = "",
    modalidad: str = "En taller",
    problema: str = "",
    diagnostico: str = "",
    fecha_prometida: str = "",
    items: list | None = None,
    descuento: float = 0.0,
    recargo: float = 0.0,
    descuento_pct: float = 0.0,
    recargo_pct: float = 0.0,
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
        "descuento": max(0.0, float(descuento)),
        "descuento_pct": max(0.0, min(100.0, float(descuento_pct))),
        "recargo": max(0.0, float(recargo)),
        "recargo_pct": max(0.0, min(100.0, float(recargo_pct))),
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
        if not _orden_cerrada(db, oid):
            restablecer_stock(db, [quitado])  # ya devuelto al cerrar la orden
        return True
    return False


def editar_item_orden(db: DB, oid: str, indice: int, descripcion: str, cantidad: int, precio_unitario: float, tipo: str, codigo: str = "", origen: str = "", proveedor: str = "") -> bool:
    """Actualiza un ítem de la orden en su lugar (descripción, cantidad, precio…).

    El stock se reconcilia: lo que consumía el ítem viejo vuelve al
    inventario y lo que consume el nuevo se descuenta (si el ítem viejo y el
    nuevo son el mismo repuesto, el efecto neto es la diferencia de cantidad).
    Devuelve False si el índice no existe.
    """
    items = [dict(i) for i in db.orden_items(oid)]
    if not (0 <= indice < len(items)):
        return False
    viejo = items[indice]
    nuevo = {
        "descripcion": descripcion,
        "cantidad": max(1, int(cantidad)),
        "precio_unitario": max(0.0, float(precio_unitario)),
        "tipo": tipo,
        "codigo": codigo or "",
        "origen": origen or "",
        "proveedor": proveedor or "",
    }
    if not _orden_cerrada(db, oid):
        restablecer_stock(db, [viejo])
        _ajustar_stock(db, [nuevo], -1)
    items[indice] = nuevo
    db.guardar_items(oid, items)
    return True


def actualizar_orden(db: DB, oid: str, cliente_id: str, equipo_id: str, modalidad: str, problema: str, diagnostico: str, fecha_prometida: str) -> bool:
    """Actualiza los datos de la reparación de una orden existente.

    Sincroniza los equipos: el anterior vuelve a «En uso» (si estaba en el
    taller) y el nuevo pasa a «En taller». En órdenes entregadas o
    canceladas no se toca el estado de los equipos.
    """
    o = db.orden(oid)
    if not o:
        return False
    cambios = {
        "cliente_id": cliente_id,
        "equipo_id": equipo_id,
        "modalidad": modalidad,
        "problema": problema,
        "diagnostico": diagnostico,
        "fecha_prometida": fecha_prometida,
    }
    # Solo se registra en el historial si algo cambió de verdad.
    if any(o[k] != v for k, v in cambios.items()):
        hist = json.loads(o["historial"] or "[]")
        hist.append(f"{ahora()} · Datos de la reparación editados")
        cambios["historial"] = json.dumps(hist, ensure_ascii=False)
    db.actualizar("ordenes", "id", oid, cambios)
    if equipo_id != o["equipo_id"] and o["estado"] not in ("Entregado", "Cancelado"):
        viejo = db.equipo(o["equipo_id"]) if o["equipo_id"] else None
        if viejo and viejo["estado"] in ("En taller", "Listo para retirar"):
            db.actualizar("equipos", "id", viejo["id"], {"estado": "En uso"})
        nuevo = db.equipo(equipo_id) if equipo_id else None
        if nuevo and nuevo["estado"] == "En uso":
            # El equipo acompaña el estado de la orden: si está lista para
            # retirar, el equipo queda «Listo para retirar».
            estado_equipo = "Listo para retirar" if o["estado"] == "Listo" else "En taller"
            db.actualizar("equipos", "id", equipo_id, {"estado": estado_equipo})
    return True


def _items_difieren(viejos: list, nuevos: list) -> bool:
    """True si dos listas de ítems no son idénticas (para el historial)."""
    if len(viejos) != len(nuevos):
        return True
    claves = ("descripcion", "cantidad", "precio_unitario", "tipo", "codigo", "origen", "proveedor")
    for a, b in zip(viejos, nuevos):
        if any(a.get(k) != b.get(k) for k in claves):
            return True
    return False


def actualizar_orden_completa(
    db: DB,
    oid: str,
    cliente_id: str,
    equipo_id: str,
    modalidad: str,
    problema: str,
    diagnostico: str,
    fecha_prometida: str,
    items: list,
    adelanto: float = 0.0,
    descuento: float = 0.0,
    recargo: float = 0.0,
    descuento_pct: float = 0.0,
    recargo_pct: float = 0.0,
) -> tuple[bool, list]:
    """Guarda la orden completa de una vez: cabecera, ítems, adelanto y ajuste.

    Es la edición «todo en uno» de una orden: el editor de la web manda el
    estado entero y acá se persiste con reconciliación de stock atómica. Si
    falta stock para los ítems nuevos, no se cambia NADA (se revierte) y se
    devuelve (False, faltantes). El historial registra solo lo que cambió.
    """
    o = db.orden(oid)
    if not o:
        return False, []
    if not items:
        return False, []  # una orden siempre tiene al menos un ítem

    # ---- cabecera ----
    cambios = {
        "cliente_id": cliente_id,
        "equipo_id": equipo_id,
        "modalidad": modalidad,
        "problema": problema,
        "diagnostico": diagnostico,
        "fecha_prometida": fecha_prometida,
    }
    entradas = []
    if any(o[k] != v for k, v in cambios.items()):
        entradas.append("Datos de la reparación editados")

    # ---- ítems: devolver stock del viejo, validar el nuevo, consumir ----
    viejos = [dict(i) for i in db.orden_items(oid)]
    limpios = [
        {
            "descripcion": i["descripcion"],
            "cantidad": max(1, int(i["cantidad"])),
            "precio_unitario": max(0.0, float(i["precio_unitario"])),
            "tipo": (i.get("tipo") or "servicio"),
            "codigo": i.get("codigo", "") or "",
            "origen": i.get("origen", "") or "",
            "proveedor": i.get("proveedor", "") or "",
        }
        for i in items
    ]
    if _items_difieren(viejos, limpios):
        if _orden_cerrada(db, oid):
            # Entregada/cancelada: el stock ya se devolvió al cerrar; se
            # guardan los ítems sin volver a tocar el inventario.
            db.guardar_items(oid, limpios)
        else:
            restablecer_stock(db, viejos)  # devuelve lo que consumían los viejos
            faltan = chequear_stock(db, limpios)
            if faltan:
                _ajustar_stock(db, viejos, -1)  # revertir: vuelven a consumir
                return False, faltan
            db.guardar_items(oid, limpios)
            _ajustar_stock(db, limpios, -1)
        entradas.append("Ítems de la orden editados")

    # ---- adelanto y ajuste ----
    adel = max(0.0, float(adelanto))
    desc = max(0.0, float(descuento))
    desc_pct = max(0.0, min(100.0, float(descuento_pct)))
    rec = max(0.0, float(recargo))
    rec_pct = max(0.0, min(100.0, float(recargo_pct)))
    cambios["adelanto"] = adel
    cambios["descuento"] = desc
    cambios["descuento_pct"] = desc_pct
    cambios["recargo"] = rec
    cambios["recargo_pct"] = rec_pct
    if abs(float(o["adelanto"] or 0) - adel) > 0.001:
        entradas.append(f"Adelanto → ${adel:,.2f}")
    habia_ajuste = (
        float(o["descuento"] or 0), float(o["descuento_pct"] or 0),
        float(o["recargo"] or 0), float(o["recargo_pct"] or 0),
    )
    nuevo_ajuste = (desc, desc_pct, rec, rec_pct)
    if not _ajuste_igual(habia_ajuste, nuevo_ajuste):
        partes = _partes_ajuste(desc, desc_pct, rec, rec_pct)
        if partes:
            entradas.append(f"Ajuste de total: {' + '.join(partes)}")
        elif habia_ajuste != (0.0, 0.0, 0.0, 0.0):
            entradas.append("Ajuste de total quitado")

    if entradas:
        hist = json.loads(o["historial"] or "[]")
        for e in entradas:
            hist.append(f"{ahora()} · {e}")
        cambios["historial"] = json.dumps(hist, ensure_ascii=False)
    db.actualizar("ordenes", "id", oid, cambios)

    # ---- sincronizar el equipo si cambió (misma lógica que actualizar_orden) ----
    if equipo_id != o["equipo_id"] and o["estado"] not in ("Entregado", "Cancelado"):
        viejo = db.equipo(o["equipo_id"]) if o["equipo_id"] else None
        if viejo and viejo["estado"] in ("En taller", "Listo para retirar"):
            db.actualizar("equipos", "id", viejo["id"], {"estado": "En uso"})
        nuevo = db.equipo(equipo_id) if equipo_id else None
        if nuevo and nuevo["estado"] == "En uso":
            estado_equipo = "Listo para retirar" if o["estado"] == "Listo" else "En taller"
            db.actualizar("equipos", "id", equipo_id, {"estado": estado_equipo})
    return True, []


def total_orden(db: DB, oid: str) -> float:
    return db.total_orden(oid)


def _ajuste_igual(a, b) -> bool:
    """True si dos ajustes (monto fijo + porcentaje, descuento/aumento) son iguales."""
    return all(abs(x - y) < 0.001 for x, y in zip(a, b))


def _partes_ajuste(descuento: float, descuento_pct: float, recargo: float, recargo_pct: float) -> list:
    """Arma la descripción legible de un ajuste para el historial: ej.
    «descuento $2.000 (10%)» o «aumento 5%»."""
    partes = []
    if descuento > 0 or descuento_pct > 0:
        txt = "descuento"
        comps = []
        if descuento > 0:
            comps.append(f"${descuento:,.2f}")
        if descuento_pct > 0:
            comps.append(f"{descuento_pct:g}%")
        partes.append(f"{txt} {' + '.join(comps)}")
    if recargo > 0 or recargo_pct > 0:
        txt = "aumento"
        comps = []
        if recargo > 0:
            comps.append(f"${recargo:,.2f}")
        if recargo_pct > 0:
            comps.append(f"{recargo_pct:g}%")
        partes.append(f"{txt} {' + '.join(comps)}")
    return partes


def ajustar_orden(
    db: DB, oid: str, descuento: float, recargo: float,
    descuento_pct: float = 0.0, recargo_pct: float = 0.0,
) -> bool:
    """Aplica un descuento y/o un aumento (monto fijo y/o porcentaje) al total."""
    o = db.orden(oid)
    if not o:
        return False
    desc = max(0.0, float(descuento))
    desc_pct = max(0.0, min(100.0, float(descuento_pct)))
    rec = max(0.0, float(recargo))
    rec_pct = max(0.0, min(100.0, float(recargo_pct)))
    habia = (
        float(o["descuento"] or 0), float(o["descuento_pct"] or 0),
        float(o["recargo"] or 0), float(o["recargo_pct"] or 0),
    )
    cambios = {"descuento": desc, "descuento_pct": desc_pct, "recargo": rec, "recargo_pct": rec_pct}
    partes = _partes_ajuste(desc, desc_pct, rec, rec_pct)
    hist = json.loads(o["historial"] or "[]")
    if partes:
        hist.append(f"{ahora()} · Ajuste de total: {' + '.join(partes)}")
        cambios["historial"] = json.dumps(hist, ensure_ascii=False)
    elif habia != (0.0, 0.0, 0.0, 0.0):
        # Quitar el ajuste también deja constancia
        hist.append(f"{ahora()} · Ajuste de total quitado")
        cambios["historial"] = json.dumps(hist, ensure_ascii=False)
    db.actualizar("ordenes", "id", oid, cambios)
    return True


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
    descuento: float = 0.0,
    recargo: float = 0.0,
    descuento_pct: float = 0.0,
    recargo_pct: float = 0.0,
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
        "descuento": max(0.0, float(descuento)),
        "descuento_pct": max(0.0, min(100.0, float(descuento_pct))),
        "recargo": max(0.0, float(recargo)),
        "recargo_pct": max(0.0, min(100.0, float(recargo_pct))),
        "notas": "",
        "orden_id": "",
        "historial": json.dumps(historial, ensure_ascii=False),
        "creado": ahora(),
    })
    if items:
        db.guardar_items_presupuesto(pid, items)
    return pid


def actualizar_presupuesto(db: DB, pid: str, cliente_id: str, equipo_id: str, modalidad: str, problema: str, validez_dias: int) -> bool:
    """Actualiza los datos de cabecera de un presupuesto existente.

    No toca el estado de los equipos (un presupuesto no pone nada en el
    taller) ni los ítems. Solo registra el cambio en el historial si algo
    cambió de verdad.
    """
    p = db.presupuesto(pid)
    if not p:
        return False
    cambios = {
        "cliente_id": cliente_id,
        "equipo_id": equipo_id,
        "modalidad": modalidad,
        "problema": problema,
        "validez_dias": max(1, int(validez_dias)),
    }
    if any(p[k] != v for k, v in cambios.items()):
        hist = json.loads(p["historial"] or "[]")
        hist.append(f"{ahora()} · Datos del presupuesto editados")
        cambios["historial"] = json.dumps(hist, ensure_ascii=False)
    db.actualizar("presupuestos", "id", pid, cambios)
    return True


def actualizar_presupuesto_completa(
    db: DB,
    pid: str,
    cliente_id: str,
    equipo_id: str,
    modalidad: str,
    problema: str,
    validez_dias: int = 30,
    items: list | None = None,
    descuento: float = 0.0,
    recargo: float = 0.0,
    descuento_pct: float = 0.0,
    recargo_pct: float = 0.0,
) -> bool:
    """Guarda el presupuesto completo de una vez: cabecera, ítems y ajuste.

    Es la edición «todo en uno» de un presupuesto: el editor de la web manda
    el estado entero y acá se persiste con una sola escritura. A diferencia de
    las órdenes, un presupuesto no consume stock ni mueve equipos al taller,
    así que no hay reconciliación de inventario. El historial registra solo lo
    que cambió de verdad.
    """
    p = db.presupuesto(pid)
    if not p:
        return False
    if not items:
        return False  # un presupuesto siempre tiene al menos un ítem

    # ---- cabecera ----
    cambios = {
        "cliente_id": cliente_id,
        "equipo_id": equipo_id,
        "modalidad": modalidad,
        "problema": problema,
        "validez_dias": max(1, int(validez_dias)),
    }
    entradas = []
    if any(p[k] != v for k, v in cambios.items()):
        entradas.append("Datos del presupuesto editados")

    # ---- ítems ----
    viejos = [dict(i) for i in db.presupuesto_items(pid)]
    limpios = [
        {
            "descripcion": i["descripcion"],
            "cantidad": max(1, int(i["cantidad"])),
            "precio_unitario": max(0.0, float(i["precio_unitario"])),
            "tipo": (i.get("tipo") or "servicio"),
            "codigo": i.get("codigo", "") or "",
            "origen": i.get("origen", "") or "",
            "proveedor": i.get("proveedor", "") or "",
        }
        for i in items
    ]
    if _items_difieren(viejos, limpios):
        db.guardar_items_presupuesto(pid, limpios)
        entradas.append("Ítems del presupuesto editados")

    # ---- ajuste ----
    desc = max(0.0, float(descuento))
    desc_pct = max(0.0, min(100.0, float(descuento_pct)))
    rec = max(0.0, float(recargo))
    rec_pct = max(0.0, min(100.0, float(recargo_pct)))
    cambios["descuento"] = desc
    cambios["descuento_pct"] = desc_pct
    cambios["recargo"] = rec
    cambios["recargo_pct"] = rec_pct
    habia_ajuste = (
        float(p["descuento"] or 0), float(p["descuento_pct"] or 0),
        float(p["recargo"] or 0), float(p["recargo_pct"] or 0),
    )
    nuevo_ajuste = (desc, desc_pct, rec, rec_pct)
    if not _ajuste_igual(habia_ajuste, nuevo_ajuste):
        partes = _partes_ajuste(desc, desc_pct, rec, rec_pct)
        if partes:
            entradas.append(f"Ajuste de total: {' + '.join(partes)}")
        elif habia_ajuste != (0.0, 0.0, 0.0, 0.0):
            entradas.append("Ajuste de total quitado")

    if entradas:
        hist = json.loads(p["historial"] or "[]")
        for e in entradas:
            hist.append(f"{ahora()} · {e}")
        cambios["historial"] = json.dumps(hist, ensure_ascii=False)
    db.actualizar("presupuestos", "id", pid, cambios)
    return True


def total_presupuesto(db: DB, pid: str) -> float:
    return db.total_presupuesto(pid)


def ajustar_presupuesto(
    db: DB, pid: str, descuento: float, recargo: float,
    descuento_pct: float = 0.0, recargo_pct: float = 0.0,
) -> bool:
    """Aplica un descuento y/o un aumento (monto fijo y/o porcentaje) al total."""
    p = db.presupuesto(pid)
    if not p:
        return False
    desc = max(0.0, float(descuento))
    desc_pct = max(0.0, min(100.0, float(descuento_pct)))
    rec = max(0.0, float(recargo))
    rec_pct = max(0.0, min(100.0, float(recargo_pct)))
    habia = (
        float(p["descuento"] or 0), float(p["descuento_pct"] or 0),
        float(p["recargo"] or 0), float(p["recargo_pct"] or 0),
    )
    cambios = {"descuento": desc, "descuento_pct": desc_pct, "recargo": rec, "recargo_pct": rec_pct}
    partes = _partes_ajuste(desc, desc_pct, rec, rec_pct)
    hist = json.loads(p["historial"] or "[]")
    if partes:
        hist.append(f"{ahora()} · Ajuste de total: {' + '.join(partes)}")
        cambios["historial"] = json.dumps(hist, ensure_ascii=False)
    elif habia != (0.0, 0.0, 0.0, 0.0):
        # Quitar el ajuste también deja constancia
        hist.append(f"{ahora()} · Ajuste de total quitado")
        cambios["historial"] = json.dumps(hist, ensure_ascii=False)
    db.actualizar("presupuestos", "id", pid, cambios)
    return True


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
        descuento=float(p["descuento"] or 0),
        recargo=float(p["recargo"] or 0),
        descuento_pct=float(p["descuento_pct"] or 0),
        recargo_pct=float(p["recargo_pct"] or 0),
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
    subtotal = db.subtotal_presupuesto(pid)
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
    lineas.append(f"   {'SUBTOTAL':<22}${subtotal:.2f}")
    for txt, monto, pct in (
        ("DESCUENTO", p["descuento"], p["descuento_pct"]),
        ("AUMENTO", p["recargo"], p["recargo_pct"]),
    ):
        if (monto or 0) > 0 or (pct or 0) > 0:
            comps = []
            if (pct or 0) > 0:
                comps.append(f"{pct:g}%")
            if (monto or 0) > 0:
                comps.append(f"${monto:.2f}")
            signo = "-" if txt == "DESCUENTO" else "+"
            lineas.append(f"   {txt:<22}{signo}{' + '.join(comps)}")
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
    subtotal = db.subtotal_presupuesto(pid)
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
    detalle_tot = f"<p class='tot'>SUBTOTAL: ${subtotal:.2f}</p>"
    for txt, monto, pct, color in (
        ("DESCUENTO", p["descuento"], p["descuento_pct"], "#c0392b"),
        ("AUMENTO", p["recargo"], p["recargo_pct"], "#e67e22"),
    ):
        if (monto or 0) > 0 or (pct or 0) > 0:
            comps = []
            if (pct or 0) > 0:
                comps.append(f"{pct:g}%")
            if (monto or 0) > 0:
                comps.append(f"${monto:.2f}")
            signo = "-" if txt == "DESCUENTO" else "+"
            detalle_tot += f"<p class='tot' style='color:{color}'>{txt}: {signo}{' + '.join(comps)}</p>"
    detalle_tot += f"<p class='tot'>TOTAL DEL PRESUPUESTO: ${total:.2f}</p>"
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
  .btn-print {{ position: fixed; right: 24px; bottom: 24px; padding: 12px 24px;
               font-family: inherit; font-size: 15px; font-weight: 700; color: #fff;
               background: #0077cc; border: none; border-radius: 8px; cursor: pointer;
               box-shadow: 0 4px 14px rgba(0,0,0,.25); }}
  .btn-print:hover {{ background: #005fa8; }}
  @media print {{ body {{ margin: 10mm; }} .btn-print {{ display: none; }} }}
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
  {detalle_tot}
  <p class="muted">Presupuesto válido por {p['validez_dias']} días. Gracias por confiar en {html.escape(neg['nombre'])}.</p>
  <button class="btn-print" onclick="window.print()">🖨 Imprimir / PDF</button>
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


def actualizar_ticket_completa(
    db: DB, tid: str, cliente_id: str, asunto: str, modo: str, prioridad: str,
    descripcion: str = "", sesion_remota: str = "", avance: str = "",
) -> bool:
    """Guarda el ticket completo de una vez: cabecera y avance opcional.

    Es la edición «todo en uno» de un ticket: el editor de la web manda asunto,
    modo, prioridad, descripción, sesión remota y (opcionalmente) un nuevo
    avance. El historial registra solo lo que cambió de verdad: si se tocó la
    cabecera queda «Datos del ticket editados», y si se escribió un avance
    queda registrado con su hora.
    """
    t = db.ticket(tid)
    if not t:
        return False
    cambios = {
        "cliente_id": cliente_id,
        "asunto": (asunto or "").strip(),
        "modo": modo,
        "prioridad": prioridad,
        "descripcion": (descripcion or "").strip(),
        "sesion_remota": (sesion_remota or "").strip(),
    }
    entradas = []
    if any(t[k] != v for k, v in cambios.items()):
        entradas.append("Datos del ticket editados")
    av = (avance or "").strip()
    if av:
        entradas.append(av)
    if entradas:
        hist = json.loads(t["historial"] or "[]")
        for e in entradas:
            hist.append(f"{ahora()} · {e}")
        cambios["historial"] = json.dumps(hist, ensure_ascii=False)
    db.actualizar("tickets", "id", tid, cambios)
    return True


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
    subtotal = db.subtotal_orden(oid)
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
    lineas.append(f"   {'SUBTOTAL':<18}${subtotal:.2f}")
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
            lineas.append(f"   {txt:<18}{signo}{' + '.join(comps)}")
    lineas.append(f"   {'TOTAL':<18}${total:.2f}")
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
    subtotal = db.subtotal_orden(oid)
    total = total_orden(db, oid)
    equipo = _esc_html(db.descripcion_equipo(o["equipo_id"])) if o["equipo_id"] else ""
    neg = config_mod.negocio(db)
    filas = "".join(
        f"<tr><td>{i}</td><td>{_esc_html(it['descripcion'])}</td><td>{it['cantidad']}</td>"
        f"<td>${it['precio_unitario']:.2f}</td><td>${it['cantidad'] * it['precio_unitario']:.2f}</td></tr>"
        for i, it in enumerate(items, 1)
    )
    detalle_tot = f"<p class='tot'>SUBTOTAL: ${subtotal:.2f}</p>"
    for txt, monto, pct, color in (
        ("DESCUENTO", o["descuento"], o["descuento_pct"], "#c0392b"),
        ("AUMENTO", o["recargo"], o["recargo_pct"], "#b45309"),
    ):
        if (monto or 0) > 0 or (pct or 0) > 0:
            comps = []
            if (pct or 0) > 0:
                comps.append(f"{pct:g}%")
            if (monto or 0) > 0:
                comps.append(f"${monto:.2f}")
            signo = "-" if txt == "DESCUENTO" else "+"
            detalle_tot += f"<p class='tot' style='color:{color}'>{txt}: {signo}{' + '.join(comps)}</p>"
    detalle_tot += f"<p class='tot'>TOTAL: ${total:.2f}</p>"
    detalle_tot += f"<p class='tot'>ADELANTO: ${o['adelanto']:.2f}</p>"
    detalle_tot += f"<p class='tot saldo'>SALDO A ABONAR: ${max(0.0, total - o['adelanto']):.2f}</p>"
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
  .btn-print {{ position: fixed; right: 24px; bottom: 24px; padding: 12px 24px;
               font-family: inherit; font-size: 15px; font-weight: 700; color: #fff;
               background: #0077cc; border: none; border-radius: 8px; cursor: pointer;
               box-shadow: 0 4px 14px rgba(0,0,0,.25); }}
  .btn-print:hover {{ background: #005fa8; }}
  @media print {{ body {{ margin: 10mm; }} .btn-print {{ display: none; }} }}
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
  {detalle_tot}
  <p class="muted">Gracias por confiar en {html_mod.escape(neg['nombre'])}.</p>
  <button class="btn-print" onclick="window.print()">🖨 Imprimir / PDF</button>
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
