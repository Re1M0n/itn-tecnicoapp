"""app.py — Pantallas de ITN Tecnicoapp (interfaz de consola).

Esta es la capa de presentación: lee datos de database.py, usa la lógica de
servicios.py y dibuja todo con ui.py. La futura GUI va a reemplazar este
archivo, no el resto.
"""

from __future__ import annotations

import json
import webbrowser
from pathlib import Path

import kb
import precios as precios_mod
import reportes
import seed
import servicios
from database import CARPETA_DATOS, DB, RUTA_DB
from model import (
    CATEGORIAS_PRECIO,
    ESTADOS_EQUIPO,
    MODALIDADES,
    MODOS_TICKET,
    PRIORIDADES,
    TIPOS_CLIENTE,
    TIPOS_EQUIPO,
    TRANSICIONES_PRESUPUESTO,
    ahora,
    fecha_linda,
    hoy_iso,
)
from ui import (
    ESTILO_EQUIPO,
    ESTILO_ORDEN,
    ESTILO_PRESUPUESTO,
    ESTILO_PRIORIDAD,
    ESTILO_RETIRO,
    ESTILO_TICKET,
    banner,
    box,
    confirmar,
    elegir,
    error,
    fila_campo,
    fmt_money,
    limpiar,
    ok,
    paint,
    pausa,
    pedir,
    pedir_monto,
    pedir_num,
    pintar_estado,
    table,
    ver_lista,
)


def _validar_fecha_opcional(r: str) -> str:
    import datetime

    if not r.strip():
        return ""
    try:
        datetime.date.fromisoformat(r.strip())
    except ValueError:
        raise ValueError("Fecha inválida. Usá el formato AAAA-MM-DD, ej: 2026-08-10.")
    return r.strip()


def _abrir_whatsapp(url: str) -> None:
    ok("Abriendo WhatsApp… (si no abre, copiá el mensaje y usalo manualmente)")
    try:
        webbrowser.open(url)
    except Exception:
        pass


class App:
    def __init__(self, db: DB):
        self.db = db

    def _negocio(self) -> dict:
        import config as config_mod

        return config_mod.negocio(self.db)

    # ------------------------------------------------------------ util -----
    def _titulo(self, t: str, sub=None) -> None:
        print(paint("▬" * 64, "dim"))
        extra = paint(f"   · {sub}", "dim") if sub else ""
        print(paint(f"  {t}", "bold", "b_cyan") + extra)
        print(paint("▬" * 64, "dim"))

    def _historial(self, fila) -> list:
        if not fila or not fila["historial"]:
            return []
        try:
            return json.loads(fila["historial"])
        except (json.JSONDecodeError, TypeError):
            return []

    def _elegir_cliente(self, texto="Elegí el cliente"):
        filas = [
            [c["id"], c["nombre"], c["telefono"] or "—", c["tipo"]]
            for c in self.db.clientes_buscar()
        ]
        sel = ver_lista(["ID", "NOMBRE", "TELÉFONO", "TIPO"], filas, titulo=texto)
        return self.db.cliente(sel) if sel else None

    # ====================================================== PRINCIPAL ======
    def run(self) -> None:
        neg = self._negocio()
        while True:
            limpiar()
            banner(neg["nombre"], neg["tagline"])
            box("Resumen del taller", reportes.resumen(self.db))
            print(paint(f"  {fecha_linda().upper()}", "dim"))
            op = elegir("Menú principal", [
                ("Clientes", "clientes"),
                ("Equipos", "equipos"),
                ("Órdenes de reparación", "ordenes"),
                ("Retiros / Entregas", "retiros"),
                ("Tickets · domicilio · remoto", "tickets"),
                ("Presupuestos", "presupuestos"),
                ("Lista de precios", "precios"),
                ("Reportes", "reportes"),
                ("Datos · respaldos · ayuda", "datos"),
            ], etiqueta_volver="Salir")
            if op is None:
                print()
                neg = self._negocio()
                tag = f" · {neg['tagline']}" if neg["tagline"] else ""
                ok(f"¡Hasta la próxima! {neg['nombre']}{tag}")
                return
            limpiar()
            pantallas = {
                "clientes": self.pantalla_clientes,
                "equipos": self.pantalla_equipos,
                "ordenes": self.pantalla_ordenes,
                "retiros": self.pantalla_retiros,
                "tickets": self.pantalla_tickets,
                "presupuestos": self.pantalla_presupuestos,
                "precios": self.pantalla_precios,
                "reportes": self.pantalla_reportes,
                "datos": self.pantalla_datos,
            }
            pantallas[op]()

    # ======================================================= CLIENTES ======
    def pantalla_clientes(self) -> None:
        while True:
            limpiar()
            self._titulo("CLIENTES")
            op = elegir("Gestión de clientes", [
                ("Listar / buscar clientes", "listar"),
                ("Cargar cliente nuevo", "nuevo"),
            ])
            if op is None:
                return
            if op == "nuevo":
                self._form_cliente()
            else:
                filas = [
                    [c["id"], c["nombre"], c["telefono"] or "—", c["tipo"],
                     str(len(self.db.equipos_de(c["id"]))),
                     str(len(self.db.ordenes_de(c["id"])))]
                    for c in self.db.clientes_buscar()
                ]
                sel = ver_lista(["ID", "NOMBRE", "TELÉFONO", "TIPO", "EQ", "ÓRD"],
                                filas, titulo="Listado de clientes")
                if sel:
                    self._detalle_cliente(sel)

    def _detalle_cliente(self, cid: str) -> None:
        while True:
            c = self.db.cliente(cid)
            if not c:
                return
            limpiar()
            self._titulo(f"CLIENTE {c['id']}", c["nombre"])
            box("Datos", [
                fila_campo("Nombre", paint(c["nombre"], "bold")),
                fila_campo("Tipo", c["tipo"]),
                fila_campo("Teléfono", c["telefono"] or "—"),
                fila_campo("E-mail", c["email"] or "—"),
                fila_campo("Dirección", c["direccion"] or "—"),
                fila_campo("Notas", c["notas"] or "—"),
                fila_campo("Alta", c["creado"] or "—"),
            ])
            op = elegir("Acciones", [
                ("Equipos de este cliente", "equipos"),
                ("Órdenes de este cliente", "ordenes"),
                ("Tickets de este cliente", "tickets"),
                ("Retiros / entregas", "retiros"),
                ("Nueva orden de reparación", "nueva_orden"),
                ("Nuevo ticket", "nuevo_ticket"),
                ("Nuevo retiro / entrega", "nuevo_retiro"),
                ("Editar cliente", "editar"),
                ("Eliminar cliente", "eliminar"),
            ], columnas=2)
            if op is None:
                return
            if op == "equipos":
                self._equipos_de(c["id"])
            elif op == "ordenes":
                self._ordenes_de(c["id"])
            elif op == "tickets":
                self._tickets_de(c["id"])
            elif op == "retiros":
                self._retiros_de(c["id"])
            elif op == "nueva_orden":
                self._nueva_orden(cliente_id=c["id"], mostrar_detalle=False)
            elif op == "nuevo_ticket":
                self._form_ticket(cliente_id=c["id"])
            elif op == "nuevo_retiro":
                self._form_retiro(cliente_id=c["id"])
            elif op == "editar":
                self._form_cliente(c)
            elif op == "eliminar":
                self._eliminar_cliente(c["id"])
                return

    def _eliminar_cliente(self, cid: str) -> None:
        c = self.db.cliente(cid)
        if not c:
            return
        n_equipos = len(self.db.equipos_de(cid))
        n_ordenes = len(self.db.ordenes_de(cid))
        n_tickets = len(self.db.tickets_de(cid))
        n_retiros = len(self.db.retiros_de(cid))
        total = n_equipos + n_ordenes + n_tickets + n_retiros
        if total:
            aviso = f"Este cliente tiene {total} registro(s) vinculados."
            print(paint("  ⚠ " + aviso, "b_yellow"))
            if not confirmar("¿Eliminar igual? Se borran también sus equipos; órdenes y tickets quedan sin cliente."):
                return
        else:
            if not confirmar(f"¿Eliminar al cliente {c['nombre']}?"):
                return
        for e in self.db.equipos_de(cid):
            self.db.borrar("equipos", "id", e["id"])
        self.db.borrar("clientes", "id", cid)
        # Se va también su carpeta de la Knowledge base (data/knowledge/).
        try:
            kb.borrar_carpeta_cliente(self.db, cid)
        except Exception:
            pass
        ok("Cliente eliminado.")
        pausa()

    def _form_cliente(self, c=None) -> None:
        limpiar()
        self._titulo("EDITAR CLIENTE" if c else "NUEVO CLIENTE")
        nombre = pedir("Nombre / razón social", default=c["nombre"] if c else None, required=True)
        if not nombre:
            aviso_cancelado()
            return
        t = elegir("Tipo de cliente", [(x, x) for x in TIPOS_CLIENTE])
        if t is None:
            return
        telefono = pedir("Teléfono", default=c["telefono"] if c else None)
        email = pedir("E-mail", default=c["email"] if c else None)
        direccion = pedir("Dirección", default=c["direccion"] if c else None)
        notas = pedir("Notas", default=c["notas"] if c else None)
        if c:
            self.db.actualizar("clientes", "id", c["id"], {
                "nombre": nombre, "tipo": t, "telefono": telefono,
                "email": email, "direccion": direccion, "notas": notas,
            })
            # Si cambió el nombre, la carpeta de la Knowledge base se renombra.
            try:
                _, estado = kb.carpeta_cliente(self.db, c["id"])
                if estado == "error":
                    print(paint("  ⚠ No se pudo actualizar la carpeta del cliente en la Knowledge base.", "b_yellow"))
            except Exception:
                print(paint("  ⚠ No se pudo actualizar la carpeta del cliente en la Knowledge base.", "b_yellow"))
            ok("Cliente actualizado.")
        else:
            nid = self.db.proximo_id("clientes", "C")
            self.db.insertar("clientes", {
                "id": nid, "nombre": nombre,
                "tipo": t, "telefono": telefono, "email": email,
                "direccion": direccion, "notas": notas, "creado": ahora(),
            })
            # Cada cliente tiene su carpeta en la Knowledge base.
            try:
                _, estado = kb.carpeta_cliente(self.db, nid)
                if estado == "error":
                    print(paint("  ⚠ No se pudo crear la carpeta del cliente en la Knowledge base.", "b_yellow"))
            except Exception:
                print(paint("  ⚠ No se pudo crear la carpeta del cliente en la Knowledge base.", "b_yellow"))
            ok("Cliente cargado.")
        pausa()

    # -------------------------------------------------- sublistas cliente --
    def _equipos_de(self, cid: str) -> None:
        filas = [
            [e["id"], e["tipo"], f"{e['marca']} {e['modelo']}".strip() or "—",
             pintar_estado(e["estado"], ESTILO_EQUIPO)]
            for e in self.db.equipos_de(cid)
        ]
        sel = ver_lista(["ID", "TIPO", "MODELO", "ESTADO"], filas,
                        titulo=f"Equipos de {self.db.nombre_cliente(cid)}")
        if sel:
            self._detalle_equipo(sel)

    def _ordenes_de(self, cid: str) -> None:
        self._listar_ordenes(self.db.ordenes_de(cid),
                             titulo=f"Órdenes de {self.db.nombre_cliente(cid)}")

    def _tickets_de(self, cid: str) -> None:
        filas = [
            [t["id"], t["asunto"][:34], t["modo"],
             pintar_estado(t["prioridad"], ESTILO_PRIORIDAD),
             pintar_estado(t["estado"], ESTILO_TICKET)]
            for t in self.db.tickets_de(cid)
        ]
        sel = ver_lista(["ID", "ASUNTO", "MODO", "PRIORIDAD", "ESTADO"], filas,
                        titulo=f"Tickets de {self.db.nombre_cliente(cid)}")
        if sel:
            self._detalle_ticket(sel)

    def _retiros_de(self, cid: str) -> None:
        filas = [
            [r["id"], r["tipo"], r["fecha"], r["direccion"][:24],
             pintar_estado(r["estado"], ESTILO_RETIRO)]
            for r in self.db.retiros_de(cid)
        ]
        sel = ver_lista(["ID", "TIPO", "FECHA", "DIRECCIÓN", "ESTADO"], filas,
                        titulo=f"Retiros / entregas de {self.db.nombre_cliente(cid)}")
        if sel:
            self._detalle_retiro(sel)

    # ======================================================== EQUIPOS ======
    def pantalla_equipos(self) -> None:
        while True:
            limpiar()
            self._titulo("EQUIPOS")
            op = elegir("Gestión de equipos", [
                ("Listar / buscar equipos", "listar"),
                ("Cargar equipo nuevo", "nuevo"),
            ])
            if op is None:
                return
            if op == "nuevo":
                self._form_equipo()
            else:
                filas = [
                    [e["id"], self.db.nombre_cliente(e["cliente_id"]), e["tipo"],
                     f"{e['marca']} {e['modelo']}".strip() or "—",
                     pintar_estado(e["estado"], ESTILO_EQUIPO)]
                    for e in self.db.q("SELECT * FROM equipos ORDER BY id")
                ]
                sel = ver_lista(["ID", "CLIENTE", "TIPO", "MODELO", "ESTADO"], filas,
                                titulo="Listado de equipos")
                if sel:
                    self._detalle_equipo(sel)

    def _detalle_equipo(self, eid: str) -> None:
        while True:
            e = self.db.equipo(eid)
            if not e:
                return
            limpiar()
            self._titulo(f"EQUIPO {e['id']}")
            box("Datos", [
                fila_campo("Cliente", paint(self.db.nombre_cliente(e["cliente_id"]), "bold")),
                fila_campo("Tipo", e["tipo"]),
                fila_campo("Marca / modelo", f"{e['marca']} {e['modelo']}".strip() or "—"),
                fila_campo("N° de serie", e["serial"] or "—"),
                fila_campo("Estado", pintar_estado(e["estado"], ESTILO_EQUIPO)),
                fila_campo("Notas", e["notas"] or "—"),
            ])
            op = elegir("Acciones", [
                ("Cambiar estado", "estado"),
                ("Editar datos", "editar"),
                ("Nueva orden de reparación", "orden"),
                ("Eliminar equipo", "eliminar"),
            ])
            if op is None:
                return
            if op == "estado":
                nuevo = elegir("Nuevo estado", [(x, x) for x in ESTADOS_EQUIPO])
                if nuevo and nuevo != e["estado"]:
                    self.db.actualizar("equipos", "id", e["id"], {"estado": nuevo})
                    ok(f"Estado actualizado: {nuevo}")
                    pausa()
            elif op == "editar":
                self._form_equipo(e)
            elif op == "orden":
                self._nueva_orden(cliente_id=e["cliente_id"], equipo_id=e["id"],
                                  mostrar_detalle=False)
            elif op == "eliminar":
                activas = [o for o in self.db.ordenes_de(e["cliente_id"])
                           if o["equipo_id"] == e["id"] and o["estado"] not in ("Entregado", "Cancelado")]
                if activas:
                    aviso_registros(f"El equipo tiene {len(activas)} orden(es) activa(s).")
                    pausa()
                elif confirmar(f"¿Eliminar el equipo {e['id']}?"):
                    self.db.borrar("equipos", "id", e["id"])
                    ok("Equipo eliminado.")
                    pausa()
                    return

    def _form_equipo(self, e=None, cliente_id: str = "") -> None:
        limpiar()
        self._titulo("EDITAR EQUIPO" if e else "NUEVO EQUIPO")
        cliente = None
        if e:
            cliente = self.db.cliente(e["cliente_id"])
        elif cliente_id:
            cliente = self.db.cliente(cliente_id)
        if not cliente:
            cliente = self._elegir_cliente("Elegí el dueño del equipo")
            if not cliente:
                return
        t = elegir("Tipo de equipo", [(x, x) for x in TIPOS_EQUIPO])
        if t is None:
            return
        marca = pedir("Marca", default=e["marca"] if e else None)
        modelo = pedir("Modelo", default=e["modelo"] if e else None)
        serial = pedir("N° de serie", default=e["serial"] if e else None)
        est = elegir("Estado", [(x, x) for x in ESTADOS_EQUIPO])
        if est is None:
            return
        notas = pedir("Notas", default=e["notas"] if e else None)
        if e:
            self.db.actualizar("equipos", "id", e["id"], {
                "cliente_id": cliente["id"], "tipo": t, "marca": marca,
                "modelo": modelo, "serial": serial, "estado": est, "notas": notas,
            })
            ok("Equipo actualizado.")
        else:
            self.db.insertar("equipos", {
                "id": self.db.proximo_id("equipos", "E"), "cliente_id": cliente["id"],
                "tipo": t, "marca": marca, "modelo": modelo, "serial": serial,
                "estado": est, "notas": notas,
            })
            ok("Equipo cargado.")
        pausa()

    # ======================================================== ÓRDENES ======
    def pantalla_ordenes(self) -> None:
        while True:
            limpiar()
            self._titulo("ÓRDENES DE REPARACIÓN")
            op = elegir("Gestión de órdenes", [
                ("Órdenes activas", "activas"),
                ("Todas las órdenes", "todas"),
                ("Nueva orden", "nueva"),
            ])
            if op is None:
                return
            if op == "nueva":
                self._nueva_orden()
            elif op == "activas":
                self._listar_ordenes(self.db.ordenes_activas(), titulo="Órdenes activas")
            else:
                self._listar_ordenes(self.db.ordenes_todas(), titulo="Todas las órdenes")

    def _listar_ordenes(self, lista, titulo="Órdenes") -> None:
        filas = [
            [o["id"], self.db.nombre_cliente(o["cliente_id"]), o["modalidad"],
             pintar_estado(o["estado"], ESTILO_ORDEN),
             fmt_money(self.db.total_orden(o["id"])), o["creado"][5:16]]
            for o in lista
        ]
        sel = ver_lista(["ID", "CLIENTE", "MODALIDAD", "ESTADO", "TOTAL", "FECHA"],
                        filas, titulo=titulo)
        if sel:
            self._detalle_orden(sel)

    def _detalle_orden(self, oid: str) -> None:
        while True:
            o = self.db.orden(oid)
            if not o:
                return
            limpiar()
            self._titulo(f"ORDEN {o['id']}",
                         f"{pintar_estado(o['estado'], ESTILO_ORDEN)} · {o['modalidad']}")
            equipo_txt = self.db.descripcion_equipo(o["equipo_id"]) if o["equipo_id"] else "—"
            box("Datos", [
                fila_campo("Cliente", paint(self.db.nombre_cliente(o["cliente_id"]), "bold")),
                fila_campo("Equipo", equipo_txt),
                fila_campo("Estado", pintar_estado(o["estado"], ESTILO_ORDEN)),
                fila_campo("Modalidad", o["modalidad"]),
                fila_campo("Problema", o["problema"]),
                fila_campo("Diagnóstico", o["diagnostico"] or "—"),
                fila_campo("Creada", o["creado"]),
                fila_campo("Prometida", o["fecha_prometida"] or "—"),
            ])
            self._mostrar_items(oid)
            hist = self._historial(o)
            if hist:
                box("Historial", [paint("  " + h, "dim") for h in hist[-6:]])
            op = elegir("Acciones", [
                ("Cambiar estado", "estado"),
                ("Agregar / quitar ítem", "items"),
                ("Registrar adelanto / señas", "adelanto"),
                ("Ver / guardar recibo", "recibo"),
                ("Avisar por WhatsApp", "whatsapp"),
                ("Editar datos", "editar"),
                ("Agregar nota", "nota"),
                ("Eliminar orden", "eliminar"),
            ], columnas=2)
            if op is None:
                return
            if op == "estado":
                self._cambiar_estado_orden(oid)
            elif op == "items":
                sub = elegir("Ítems", [("Agregar ítem", "a"), ("Quitar ítem", "q")])
                if sub == "a":
                    self._agregar_items(oid)
                elif sub == "q":
                    self._quitar_item(oid)
            elif op == "adelanto":
                self._adelanto(oid)
            elif op == "recibo":
                self._recibo(oid)
            elif op == "whatsapp":
                self._whatsapp_orden(oid)
            elif op == "editar":
                self._editar_orden(oid)
            elif op == "nota":
                nota = pedir("Nota")
                if nota:
                    hist = self._historial(o) + [f"{ahora()} · {nota}"]
                    self.db.actualizar("ordenes", "id", oid,
                                       {"historial": json.dumps(hist, ensure_ascii=False)})
                    ok("Nota agregada.")
            elif op == "eliminar":
                if confirmar(f"¿Eliminar la orden {o['id']} definitivamente?"):
                    self.db.borrar("orden_items", "orden_id", oid)
                    self.db.borrar("ordenes", "id", oid)
                    ok("Orden eliminada.")
                    pausa()
                    return

    def _cambiar_estado_orden(self, oid: str) -> None:
        o = self.db.orden(oid)
        if not o:
            return
        posibles = servicios.estados_posibles_orden(self.db, oid)
        if not posibles:
            aviso_final(f"El estado «{o['estado']}» es final.")
            pausa()
            return
        nuevo = elegir(f"Estado actual: {pintar_estado(o['estado'], ESTILO_ORDEN)}. ¿A cuál pasás?",
                       [(x, x) for x in posibles])
        if nuevo and servicios.cambiar_estado_orden(self.db, oid, nuevo):
            ok(f"Estado actualizado: {nuevo}")
            if nuevo == "Entregado":
                aviso_registros("Orden marcada como entregada. ¡No olvides el recibo!")
            pausa()

    def _nueva_orden(self, cliente_id: str = "", equipo_id: str = "",
                     mostrar_detalle: bool = True) -> None:
        limpiar()
        self._titulo("NUEVA ORDEN DE REPARACIÓN")
        cliente = self.db.cliente(cliente_id) if cliente_id else None
        if not cliente:
            cliente = self._elegir_cliente()
            if not cliente:
                return
        equipo = self.db.equipo(equipo_id) if equipo_id else None
        if not equipo:
            equipo = self._elegir_equipo_del_cliente(cliente["id"])

        modalidad = elegir("Modalidad del servicio", [(m, m) for m in MODALIDADES])
        if modalidad is None:
            modalidad = "En taller"
        problema = pedir("Problema que presenta", required=True)
        if not problema:
            aviso_cancelado()
            return
        diagnostico = pedir("Diagnóstico inicial (opcional)")
        prometida = pedir("Fecha prometida (AAAA-MM-DD, opcional)", validar=_validar_fecha_opcional)

        oid = servicios.crear_orden(
            self.db, cliente["id"], equipo["id"] if equipo else "", modalidad,
            problema, diagnostico, prometida,
        )
        ok(f"Orden {oid} creada.")
        pausa()
        self._agregar_items(oid)
        if mostrar_detalle:
            self._detalle_orden(oid)

    def _elegir_equipo_del_cliente(self, cid: str):
        equipos = self.db.equipos_de(cid)
        if not equipos:
            if confirmar("El cliente no tiene equipos cargados. ¿Cargar uno ahora?"):
                self._form_equipo(cliente_id=cid)
                equipos = self.db.equipos_de(cid)
            if not equipos:
                return None
        filas = [
            [e["id"], e["tipo"], f"{e['marca']} {e['modelo']}".strip() or "—",
             pintar_estado(e["estado"], ESTILO_EQUIPO)]
            for e in equipos
        ]
        sel = ver_lista(["ID", "TIPO", "MODELO", "ESTADO"], filas,
                        titulo=f"Equipos de {self.db.nombre_cliente(cid)}",
                        mensaje="Nº para elegir · 0 si la orden no lleva equipo")
        return self.db.equipo(sel) if sel else None

    def _agregar_items(self, oid: str) -> None:
        while True:
            limpiar()
            self._titulo(f"ÍTEMS DE {oid}", "sumá los servicios o repuestos del presupuesto")
            self._mostrar_items(oid)
            op = elegir("Agregar", [
                ("Elegir de la lista de precios", "precio"),
                ("Cargar repuesto / ítem manual", "manual"),
            ], etiqueta_volver="Terminar presupuesto")
            if op is None:
                return
            if op == "precio":
                if not self.db.precios_todos():
                    aviso_registros("La lista de precios está vacía. Cargala en el menú Lista de precios.")
                    pausa()
                    continue
                filas = [
                    [p["id"], p["codigo"], p["descripcion"], p["categoria"],
                     self._celda_stock(p), fmt_money(p["precio"])]
                    for p in self.db.precios_todos()
                ]
                sel = ver_lista(["ID", "CÓD", "DESCRIPCIÓN", "CATEGORÍA", "STOCK", "PRECIO"],
                                filas, titulo="Lista de precios", pagina_tam=10)
                if not sel:
                    continue
                p = self.db.precio(sel)
                cant = pedir_num("Cantidad", default=1, minimo=1)
                if not cant:
                    continue
                tipo = "repuesto" if p["unidad"] in ("unidad", "mes") else "servicio"
                if tipo == "repuesto" and p["stock"] >= 0 and p["stock"] < cant:
                    aviso_final(
                        f"Sin stock suficiente: hay {p['stock']} y pedís {cant}. "
                        "Reponé o marcá el ítem como pendiente de proveedor."
                    )
                    pausa()
                    continue
                servicios.agregar_item(self.db, oid, f"{p['descripcion']} ({p['codigo']})",
                                       cant, p["precio"], tipo, p["codigo"])
                ok("Ítem agregado.")
            else:
                desc = pedir("Descripción del ítem", required=True)
                if not desc:
                    continue
                tipo = elegir("Tipo", [("Servicio", "servicio"), ("Repuesto / material", "repuesto")])
                if tipo is None:
                    tipo = "servicio"
                precio = pedir_monto("Precio unitario")
                cant = pedir_num("Cantidad", default=1, minimo=1)
                if not cant:
                    continue
                servicios.agregar_item(self.db, oid, desc, cant, precio, tipo)
                ok("Ítem agregado.")

    def _celda_stock(self, p) -> str:
        if p["stock"] < 0:
            return paint("—", "dim")
        if p["stock"] == 0:
            return paint("AGOTADO", "b_red")
        return paint(str(p["stock"]), "b_green")

    def _mostrar_items(self, oid: str) -> None:
        items = self.db.orden_items(oid)
        if items:
            filas = [
                [str(i), it["descripcion"], str(it["cantidad"]),
                 fmt_money(it["precio_unitario"]),
                 fmt_money(it["cantidad"] * it["precio_unitario"]), it["tipo"]]
                for i, it in enumerate(items, 1)
            ]
            table(["#", "DESCRIPCIÓN", "CANT", "P.UNIT", "SUBTOTAL", "TIPO"], filas,
                  alineacion=["r", "l", "r", "r", "r", "l"])
        else:
            print(paint("  (presupuesto vacío)", "dim"))
        total = servicios.total_orden(self.db, oid)
        o = self.db.orden(oid)
        adelanto = o["adelanto"] if o else 0
        box("Totales", [
            f"  {paint('SUBTOTAL', 'dim'):<26}{fmt_money(total)}",
            f"  {paint('ADELANTO / SEÑA', 'dim'):<26}{fmt_money(adelanto)}",
            f"  {paint('SALDO A ABONAR', 'bold', 'b_yellow'):<26}"
            f"{paint(fmt_money(max(0.0, total - adelanto)), 'bold', 'b_yellow')}",
        ])

    def _quitar_item(self, oid: str) -> None:
        items = self.db.orden_items(oid)
        if not items:
            aviso_registros("No hay ítems en esta orden.")
            pausa()
            return
        filas = [
            [str(i + 1), it["descripcion"], str(it["cantidad"]), fmt_money(it["precio_unitario"])]
            for i, it in enumerate(items)
        ]
        table(["#", "DESCRIPCIÓN", "CANT", "P.UNIT"], filas)
        n = pedir_num("Nº del ítem a quitar (0 = cancelar)", minimo=0, maximo=len(items))
        if n:
            if servicios.quitar_item(self.db, oid, n - 1):
                ok("Ítem quitado.")
                pausa()

    def _adelanto(self, oid: str) -> None:
        o = self.db.orden(oid)
        if not o:
            return
        total = servicios.total_orden(self.db, oid)
        print(paint(f"  Total actual: {fmt_money(total)} · Adelanto registrado: {fmt_money(o['adelanto'])}", "dim"))
        nuevo = pedir_monto("Nuevo adelanto / señas (0 para dejar en cero)")
        self.db.actualizar("ordenes", "id", oid, {"adelanto": nuevo})
        ok(f"Adelanto: {fmt_money(nuevo)} · Saldo: {fmt_money(max(0.0, total - nuevo))}")
        pausa()

    def _recibo(self, oid: str) -> None:
        limpiar()
        self._titulo("RECIBO / PRESUPUESTO", oid)
        o = self.db.orden(oid)
        if not o:
            return
        c = self.db.cliente(o["cliente_id"])
        items = self.db.orden_items(oid)
        total = servicios.total_orden(self.db, oid)
        equipo_txt = self.db.descripcion_equipo(o["equipo_id"]) if o["equipo_id"] else ""
        neg = self._negocio()
        lineas = [
            paint(f"   {neg['nombre'].upper()} · {neg['tagline'].upper()}", "bold", "b_cyan"),
            paint("   Reparación y servicios IT", "dim"),
            paint(f"   Tel/WhatsApp: {neg['telefono']}", "dim"),
            "",
            f"   {o['id']}   ·   {o['creado']}",
            f"   Cliente: {c['nombre'] if c else '—'}    Tel: {c['telefono'] or '—'}",
        ]
        if equipo_txt:
            lineas.append(f"   Equipo: {equipo_txt}")
        lineas.append(f"   Problema: {o['problema']}")
        lineas.append(f"   Modalidad: {o['modalidad']}    Estado: {o['estado']}")
        lineas.append("")
        for i, it in enumerate(items, 1):
            lineas.append(f"   {i:>2}. {it['descripcion'][:44]:<44} x{it['cantidad']}  {fmt_money(it['precio_unitario'])}")
        lineas.append("")
        lineas.append(f"   {'SUBTOTAL':<18}{fmt_money(total):>14}")
        lineas.append(f"   {'ADELANTO':<18}{fmt_money(o['adelanto']):>14}")
        lineas.append(paint(f"   {'SALDO A ABONAR':<18}{fmt_money(max(0.0, total - o['adelanto'])):>14}", "bold", "b_yellow"))
        lineas.append("")
        lineas.append(paint(f"   Gracias por confiar en {neg['nombre']}.", "dim"))
        box(None, lineas, ancho_min=64)
        op = elegir("Recibo", [
            ("Guardar como .txt", "txt"),
            ("Guardar como HTML imprimible y abrir en el navegador", "html"),
        ], etiqueta_volver="No guardar")
        if op == "txt":
            ruta = servicios.guardar_recibo_txt(self.db, oid)
            ok(f"Recibo guardado: {ruta}")
        elif op == "html":
            ruta = servicios.guardar_recibo_html(self.db, oid)
            ok(f"Recibo HTML guardado: {ruta}")
            try:
                webbrowser.open(Path(ruta).as_uri())
            except Exception:
                pass
        pausa()

    def _whatsapp_orden(self, oid: str) -> None:
        o = self.db.orden(oid)
        if not o:
            return
        c = self.db.cliente(o["cliente_id"])
        if not c or not c["telefono"]:
            aviso_registros("Este cliente no tiene teléfono cargado.")
            pausa()
            return
        equipo_txt = self.db.descripcion_equipo(o["equipo_id"]) if o["equipo_id"] else ""
        if o["estado"] == "Listo":
            msg = servicios.mensaje_orden_listo(c["nombre"], o["id"], equipo_txt, self._negocio()["nombre"])
        else:
            msg = f"Hola {c['nombre']}, le escribimos de {self._negocio()['nombre']} por su orden {o['id']} ({o['problema'][:60]})."
        print()
        box("Mensaje a enviar", [paint(m, "b_cyan") for m in [msg]])
        if confirmar("¿Abrir WhatsApp con este mensaje?"):
            _abrir_whatsapp(servicios.whatsapp_url(c["telefono"], msg))
        pausa()

    def _editar_orden(self, oid: str) -> None:
        o = self.db.orden(oid)
        if not o:
            return
        problema = pedir("Problema", default=o["problema"])
        diagnostico = pedir("Diagnóstico", default=o["diagnostico"])
        modalidad = elegir("Modalidad", [(m, m) for m in MODALIDADES])
        if modalidad is None:
            modalidad = o["modalidad"]
        prometida = pedir("Fecha prometida (AAAA-MM-DD)", default=o["fecha_prometida"],
                          validar=_validar_fecha_opcional)
        self.db.actualizar("ordenes", "id", oid, {
            "problema": problema, "diagnostico": diagnostico,
            "modalidad": modalidad, "fecha_prometida": prometida,
        })
        ok("Orden actualizada.")
        pausa()

    # ======================================================== TICKETS ======
    def pantalla_tickets(self) -> None:
        while True:
            limpiar()
            self._titulo("TICKETS · DOMICILIO · REMOTO")
            op = elegir("Gestión de tickets", [
                ("Tickets abiertos", "abiertos"),
                ("Todos los tickets", "todos"),
                ("Nuevo ticket", "nuevo"),
            ])
            if op is None:
                return
            if op == "nuevo":
                self._form_ticket()
            else:
                lista = self.db.tickets_abiertos() if op == "abiertos" else self.db.tickets_todos()
                filas = [
                    [t["id"], self.db.nombre_cliente(t["cliente_id"]), t["asunto"][:30],
                     t["modo"], pintar_estado(t["prioridad"], ESTILO_PRIORIDAD),
                     pintar_estado(t["estado"], ESTILO_TICKET)]
                    for t in lista
                ]
                sel = ver_lista(["ID", "CLIENTE", "ASUNTO", "MODO", "PRIORIDAD", "ESTADO"],
                                filas, titulo="Tickets")
                if sel:
                    self._detalle_ticket(sel)

    def _detalle_ticket(self, tid: str) -> None:
        while True:
            t = self.db.ticket(tid)
            if not t:
                return
            limpiar()
            self._titulo(f"TICKET {t['id']}", t["asunto"])
            box("Datos", [
                fila_campo("Cliente", paint(self.db.nombre_cliente(t["cliente_id"]), "bold")),
                fila_campo("Asunto", t["asunto"]),
                fila_campo("Modo", t["modo"]),
                fila_campo("Prioridad", pintar_estado(t["prioridad"], ESTILO_PRIORIDAD)),
                fila_campo("Estado", pintar_estado(t["estado"], ESTILO_TICKET)),
                fila_campo("Sesión remota", t["sesion_remota"] or "—"),
                fila_campo("Descripción", t["descripcion"] or "—"),
                fila_campo("Creado", t["creado"]),
            ])
            hist = self._historial(t)
            if hist:
                box("Historial", [paint("  " + h, "dim") for h in hist[-8:]])
            op = elegir("Acciones", [
                ("Cambiar estado", "estado"),
                ("Cambiar prioridad", "prioridad"),
                ("Registrar avance / sesión remota", "avance"),
                ("Editar ticket", "editar"),
                ("Eliminar ticket", "eliminar"),
            ])
            if op is None:
                return
            if op == "estado":
                posibles = servicios.estados_posibles_ticket(self.db, tid)
                if not posibles:
                    aviso_final("Estado final.")
                    pausa()
                    continue
                nuevo = elegir("Nuevo estado", [(x, x) for x in posibles])
                if nuevo and servicios.cambiar_estado_ticket(self.db, tid, nuevo):
                    ok(f"Estado actualizado: {nuevo}")
                    pausa()
            elif op == "prioridad":
                nueva = elegir("Nueva prioridad", [(x, x) for x in PRIORIDADES])
                if nueva:
                    self.db.actualizar("tickets", "id", tid, {"prioridad": nueva})
                    ok("Prioridad actualizada.")
                    pausa()
            elif op == "avance":
                texto = pedir("Avance / novedad (ej: 'Sesión AnyDesk 123 456 — conectado')")
                if texto:
                    servicios.agregar_avance_ticket(self.db, tid, texto)
                    ok("Avance registrado.")
                    pausa()
            elif op == "editar":
                self._form_ticket(t)
            elif op == "eliminar":
                if confirmar(f"¿Eliminar el ticket {t['id']}?"):
                    self.db.borrar("tickets", "id", tid)
                    ok("Ticket eliminado.")
                    pausa()
                    return

    def _form_ticket(self, t=None, cliente_id: str = "") -> None:
        limpiar()
        self._titulo("EDITAR TICKET" if t else "NUEVO TICKET")
        cliente = self.db.cliente(t["cliente_id"]) if t else None
        if not cliente and cliente_id:
            cliente = self.db.cliente(cliente_id)
        if not cliente:
            cliente = self._elegir_cliente("Elegí el cliente")
            if not cliente:
                return
        modo = t["modo"] if t else "Remoto"
        m = elegir("Modo del soporte", [(x, x) for x in MODOS_TICKET])
        if m is None:
            return
        prioridad = t["prioridad"] if t else "Media"
        p = elegir("Prioridad", [(x, x) for x in PRIORIDADES])
        if p is None:
            return
        asunto = pedir("Asunto", default=t["asunto"] if t else None, required=True)
        if not asunto:
            aviso_cancelado()
            return
        desc = pedir("Descripción", default=t["descripcion"] if t else None)
        sesion = pedir("ID de sesión remota (AnyDesk / TeamViewer)", default=t["sesion_remota"] if t else None)
        if t:
            self.db.actualizar("tickets", "id", t["id"], {
                "cliente_id": cliente["id"], "modo": m, "prioridad": p,
                "asunto": asunto, "descripcion": desc, "sesion_remota": sesion,
            })
            ok("Ticket actualizado.")
        else:
            self.db.insertar("tickets", {
                "id": self.db.proximo_id("tickets", "TKT"), "cliente_id": cliente["id"],
                "asunto": asunto, "modo": m, "prioridad": p, "estado": "Abierto",
                "descripcion": desc, "sesion_remota": sesion,
                "historial": json.dumps([f"{ahora()} · Ticket abierto"], ensure_ascii=False),
                "creado": ahora(),
            })
            ok("Ticket cargado.")
        pausa()

    # ================================================== RETIRO / ENTREGA ===
    def pantalla_retiros(self) -> None:
        while True:
            limpiar()
            self._titulo("RETIROS / ENTREGAS")
            op = elegir("Gestión", [
                ("Pendientes", "pendientes"),
                ("Todos", "todos"),
                ("Nuevo retiro / entrega", "nuevo"),
            ])
            if op is None:
                return
            if op == "nuevo":
                self._form_retiro()
            else:
                lista = self.db.retiros_pendientes() if op == "pendientes" else self.db.retiros_todos()
                filas = [
                    [r["id"], r["tipo"], self.db.nombre_cliente(r["cliente_id"]),
                     r["fecha"], r["direccion"][:22],
                     pintar_estado(r["estado"], ESTILO_RETIRO)]
                    for r in lista
                ]
                sel = ver_lista(["ID", "TIPO", "CLIENTE", "FECHA", "DIRECCIÓN", "ESTADO"],
                                filas, titulo="Retiros / entregas")
                if sel:
                    self._detalle_retiro(sel)

    def _detalle_retiro(self, rid: str) -> None:
        while True:
            r = self.db.retiro(rid)
            if not r:
                return
            limpiar()
            self._titulo(f"{r['tipo'].upper()} {r['id']}")
            lineas = [
                fila_campo("Cliente", paint(self.db.nombre_cliente(r["cliente_id"]), "bold")),
                fila_campo("Tipo", r["tipo"]),
                fila_campo("Estado", pintar_estado(r["estado"], ESTILO_RETIRO)),
                fila_campo("Fecha", r["fecha"]),
                fila_campo("Dirección", r["direccion"] or "—"),
                fila_campo("Descripción", r["descripcion"] or "—"),
            ]
            if r["orden_id"]:
                lineas.append(fila_campo("Orden vinculada", r["orden_id"]))
            box("Datos", lineas)
            op = elegir("Acciones", [
                ("Cambiar estado", "estado"),
                ("Avisar por WhatsApp", "whatsapp"),
                ("Editar", "editar"),
                ("Eliminar", "eliminar"),
            ])
            if op is None:
                return
            if op == "estado":
                posibles = servicios.estados_posibles_retiro(self.db, rid)
                if not posibles:
                    aviso_final("Estado final.")
                    pausa()
                    continue
                nuevo = elegir("Nuevo estado", [(x, x) for x in posibles])
                if nuevo and servicios.cambiar_estado_retiro(self.db, rid, nuevo):
                    ok(f"Estado actualizado: {nuevo}")
                    pausa()
            elif op == "whatsapp":
                c = self.db.cliente(r["cliente_id"])
                if c and c["telefono"]:
                    msg = servicios.mensaje_retiro(c["nombre"], r["tipo"], r["direccion"], r["descripcion"])
                    print()
                    box("Mensaje a enviar", [paint(msg, "b_cyan")])
                    if confirmar("¿Abrir WhatsApp con este mensaje?"):
                        _abrir_whatsapp(servicios.whatsapp_url(c["telefono"], msg))
                    pausa()
                else:
                    aviso_registros("El cliente no tiene teléfono.")
                    pausa()
            elif op == "editar":
                self._form_retiro(r)
            elif op == "eliminar":
                if confirmar(f"¿Eliminar el {r['tipo'].lower()} {r['id']}?"):
                    self.db.borrar("retiros", "id", rid)
                    ok("Registro eliminado.")
                    pausa()
                    return

    def _form_retiro(self, r=None, cliente_id: str = "") -> None:
        limpiar()
        self._titulo("EDITAR RETIRO/ENTREGA" if r else "NUEVO RETIRO / ENTREGA")
        tipo = r["tipo"] if r else None
        if not tipo:
            t = elegir("Tipo", [
                ("Retiro — ir a buscar el equipo", "Retiro"),
                ("Entrega — llevar el equipo", "Entrega"),
            ])
            if t is None:
                return
            tipo = t
        cliente = self.db.cliente(r["cliente_id"]) if r else None
        if not cliente and cliente_id:
            cliente = self.db.cliente(cliente_id)
        if not cliente:
            cliente = self._elegir_cliente()
            if not cliente:
                return
        direccion = pedir("Dirección",
                          default=r["direccion"] if r else (cliente["direccion"] or None))
        fecha = pedir("Fecha (AAAA-MM-DD)", default=r["fecha"] if r else hoy_iso(),
                      validar=_validar_fecha_opcional)
        descripcion = pedir("Descripción", default=r["descripcion"] if r else f"{tipo} de equipo")
        orden_link = ""
        if not r:
            orden_link = pedir("Orden vinculada (opcional, ej: ORD-0001)")
            if orden_link and not self.db.orden(orden_link):
                aviso_registros("Esa orden no existe. Se guarda sin vincular.")
                orden_link = ""
        if r:
            self.db.actualizar("retiros", "id", r["id"], {
                "tipo": tipo, "direccion": direccion, "fecha": fecha,
                "descripcion": descripcion,
            })
            ok("Registro actualizado.")
        else:
            self.db.insertar("retiros", {
                "id": self.db.proximo_id("retiros", "RE"), "cliente_id": cliente["id"],
                "orden_id": orden_link, "tipo": tipo, "estado": "Pendiente",
                "fecha": fecha, "direccion": direccion, "descripcion": descripcion,
                "creado": ahora(),
            })
            ok("Retiro / entrega cargado.")
        pausa()

    # ======================================================= PRECIOS =======
    def pantalla_precios(self) -> None:
        while True:
            limpiar()
            self._titulo("LISTA DE PRECIOS")
            lineas = [f"  Total: {paint(str(len(self.db.precios_todos())), 'bold', 'b_cyan')} ítem(s) cargados"]
            for fila in self.db.precios_por_categoria():
                lineas.append(f"    · {fila['categoria']:<26}{fila['n']:>3}")
            box("Precios", lineas)
            op = elegir("Opciones", [
                ("Listar precios", "listar"),
                ("Agregar precio", "agregar"),
                ("Editar precio", "editar"),
                ("Eliminar precio", "eliminar"),
                ("IMPORTAR desde archivo (CSV / XLSX / TXT)", "importar"),
                ("Exportar a CSV", "exportar"),
                ("Actualizar precios por porcentaje", "pct"),
                ("Generar / ver plantilla de importación", "plantilla"),
            ], columnas=2)
            if op is None:
                return
            if op == "listar":
                self._listar_precios()
            elif op == "agregar":
                self._agregar_precio()
            elif op == "editar":
                sel = self._seleccionar_precio()
                if sel:
                    self._editar_precio(sel)
            elif op == "eliminar":
                sel = self._seleccionar_precio()
                if sel:
                    p = self.db.precio(sel)
                    if p and confirmar(f"¿Eliminar {p['descripcion']} ({fmt_money(p['precio'])})?"):
                        self.db.borrar("precios", "id", sel)
                        ok("Precio eliminado.")
                        pausa()
            elif op == "importar":
                self._importar_precios()
            elif op == "exportar":
                ruta = pedir("Guardar como (.csv)", default=str(CARPETA_DATOS / "precios_export.csv"))
                n = precios_mod.exportar_csv(ruta, self.db.precios_todos())
                ok(f"Exportados {n} precios a {ruta}.")
                pausa()
            elif op == "pct":
                self._actualizar_porcentaje()
            elif op == "plantilla":
                ruta = precios_mod.generar_plantilla(self.db)
                n = len(self.db.precios_todos())
                ok(f"Plantilla actualizada con {n} ítem(s): {ruta}")
                limpiar()
                self._titulo("PLANTILLA DE IMPORTACIÓN", str(ruta))
                if ruta.exists():
                    print(paint("  Contenido actual (podés agregar filas y volver a importar):", "dim"))
                    for linea in ruta.read_text(encoding="utf-8-sig").splitlines()[:12]:
                        print("    " + linea)
                    print(paint("    …", "dim"))
                print()
                print(paint("  Abrí el CSV con Excel, cambiá los precios, guardalo y después:"))
                print(paint("  Lista de precios → IMPORTAR desde archivo → tu archivo.", "b_cyan"))
                pausa()

    def _seleccionar_precio(self):
        filas = [
            [p["id"], p["codigo"], p["descripcion"], p["categoria"], fmt_money(p["precio"])]
            for p in self.db.precios_todos()
        ]
        return ver_lista(["ID", "CÓD", "DESCRIPCIÓN", "CATEGORÍA", "PRECIO"],
                         filas, titulo="Lista de precios", pagina_tam=10)

    def _mostrar_stock(self, p) -> str:
        """Texto legible del stock de un precio para la CLI."""
        if p["stock"] < 0:
            return paint("— (sin control)", "dim")
        if p["stock"] == 0:
            prov = f" · {p['proveedor']}" if p["proveedor"] else ""
            return paint(f"AGOTADO · pendiente de proveedor{prov}", "b_red", "bold")
        return paint(f"{p['stock']} unidad(es)", "b_green")

    def _listar_precios(self) -> None:
        sel = self._seleccionar_precio()
        if sel:
            p = self.db.precio(sel)
            if p:
                limpiar()
                self._titulo("PRECIO " + p["id"], p["descripcion"])
                box("Datos", [
                    fila_campo("Código", p["codigo"] or "—"),
                    fila_campo("Descripción", p["descripcion"]),
                    fila_campo("Categoría", p["categoria"]),
                    fila_campo("Precio", paint(fmt_money(p["precio"]), "bold", "b_green")),
                    fila_campo("Unidad", p["unidad"]),
                    fila_campo("Stock", self._mostrar_stock(p)),
                    fila_campo("Proveedor", p["proveedor"] or "—"),
                ])
                op = elegir("Acciones", [
                    ("Editar", "editar"),
                    ("Ajustar stock", "stock"),
                    ("Eliminar", "eliminar"),
                ])
                if op == "editar":
                    self._editar_precio(sel)
                elif op == "stock":
                    self._ajustar_stock_cli(sel)
                elif op == "eliminar" and confirmar("¿Eliminar este precio?"):
                    self.db.borrar("precios", "id", sel)
                    ok("Precio eliminado.")
                    pausa()

    def _ajustar_stock_cli(self, pid: str) -> None:
        p = self.db.precio(pid)
        if not p:
            return
        print(paint(f"  Stock actual: {self._mostrar_stock(p)}", "dim"))
        nuevo = pedir("Nuevo stock (número; vacío o -1 = sin control; 0 = agotado / pendiente proveedor)")
        try:
            stock = -1 if nuevo.strip() == "" else int(nuevo)
        except ValueError:
            aviso_final("Stock inválido: usá un número entero.")
            pausa()
            return
        cambios = {"stock": max(-1, stock)}
        if stock == 0:
            prov = pedir("Proveedor / estado (ej: a consultar)", default=p["proveedor"])
            cambios["proveedor"] = prov
        self.db.actualizar("precios", "id", pid, cambios)
        ok("Stock actualizado.")
        pausa()

    def _agregar_precio(self) -> None:
        limpiar()
        self._titulo("NUEVO PRECIO")
        desc = pedir("Descripción", required=True)
        if not desc:
            aviso_cancelado()
            return
        cat = elegir("Categoría", [(x, x) for x in CATEGORIAS_PRECIO] + [("General", "General")])
        if cat is None:
            return
        codigo = pedir("Código (opcional)", default="")
        precio = pedir_monto("Precio")
        unidad = pedir("Unidad (servicio / hora / visita / unidad / mes)", default="servicio")
        stock = -1
        if unidad in ("unidad", "mes"):
            stock_s = pedir("Stock inicial (número; vacío = sin control)", default="")
            try:
                stock = -1 if not stock_s.strip() else max(-1, int(stock_s))
            except ValueError:
                aviso_final("Stock inválido: se deja sin control.")
                pausa()
                return
        self.db.insertar("precios", {
            "id": self.db.proximo_id("precios", "PR", 3),
            "codigo": codigo or self.db.proximo_id("precios", "PR", 3),
            "descripcion": desc, "categoria": cat, "precio": precio, "unidad": unidad,
            "stock": stock, "proveedor": "",
        })
        ok("Precio cargado.")
        pausa()

    def _editar_precio(self, pid: str) -> None:
        p = self.db.precio(pid)
        if not p:
            return
        limpiar()
        self._titulo("EDITAR PRECIO", p["id"])
        desc = pedir("Descripción", default=p["descripcion"], required=True)
        if not desc:
            aviso_cancelado()
            return
        cat = pedir("Categoría", default=p["categoria"])
        codigo = pedir("Código", default=p["codigo"])
        precio = pedir_monto("Precio", default=p["precio"])
        unidad = pedir("Unidad", default=p["unidad"])
        proveedor = pedir("Proveedor (si falta, para marcar pendiente)", default=p["proveedor"])
        self.db.actualizar("precios", "id", pid, {
            "descripcion": desc, "categoria": cat, "codigo": codigo,
            "precio": precio, "unidad": unidad, "proveedor": proveedor,
        })
        ok("Precio actualizado.")
        pausa()

    def _importar_precios(self) -> None:
        limpiar()
        self._titulo("IMPORTAR PRECIOS")
        print(paint("  Formatos: .csv, .xlsx (Excel), .txt", "dim"))
        print(paint("  Columnas: categoria, codigo, descripcion, precio, unidad (cualquier orden)", "dim"))
        ruta = pedir("Ruta del archivo", required=True)
        if not ruta:
            return
        try:
            items, errores, pct = precios_mod.parsear_archivo(ruta)
        except (ValueError, FileNotFoundError) as ex:
            error(str(ex))
            pausa()
            return
        limpiar()
        self._titulo("IMPORTAR PRECIOS", f"archivo: {Path(ruta).name}")
        if pct:
            ok(f"Ajuste global detectado: {pct:+.1f}% sobre {len(items)} ítem(s).")
        if errores:
            aviso_registros(f"{len(errores)} fila(s) con problemas:")
            for e in errores[:10]:
                print(paint("    · " + e, "b_red"))
            if len(errores) > 10:
                print(paint(f"    … y {len(errores) - 10} más", "dim"))
        if not items:
            error("No se encontraron ítems válidos en el archivo.")
            pausa()
            return
        # La plantilla actualiza precios de ítems existentes: los ítems nuevos
        # se agregan desde la web (o el menú), no importando una planilla.
        nuevos = [
            i["descripcion"]
            for i in items
            if i.get("codigo") and not self.db.precio_por_codigo(i["codigo"])
        ]
        if nuevos:
            aviso_final(
                "La planilla actualiza precios de ítems existentes. Los ítems "
                "nuevos se agregan desde la web: " + "; ".join(nuevos[:5])
            )
            pausa()
            return
        filas = [
            [i["codigo"] or "auto", i["descripcion"], i["categoria"],
             fmt_money(i["precio"]), i["unidad"]]
            for i in items[:12]
        ]
        table(["CÓDIGO", "DESCRIPCIÓN", "CATEGORÍA", "PRECIO", "UNIDAD"], filas)
        print(paint(f"  … {len(items)} ítem(s) listos para actualizar.", "dim"))
        modo = elegir("¿Cómo importar?", [
            ("Actualizar precios de los ítems existentes", "agregar"),
            ("Reemplazar TODA la lista (con estos ítems)", "reemplazar"),
        ])
        if modo is None:
            return
        precios_mod.aplicar(self.db, items, reemplazar=(modo == "reemplazar"))
        ok(f"Lista de precios actualizada: {len(self.db.precios_todos())} ítems.")
        pausa()

    def _actualizar_porcentaje(self) -> None:
        cats = self.db.categorias_precio()
        if not cats:
            aviso_registros("No hay precios cargados.")
            pausa()
            return
        opciones = [(c, c) for c in cats] + [("TODAS las categorías", "__todas__")]
        cat = elegir("Categoría a actualizar", opciones)
        if cat is None:
            return
        pct = pedir("Porcentaje (10 = +10% · -5 = -5%)", required=True, validar=float)
        n = precios_mod.actualizar_porcentaje(self.db, cat, pct)
        if n:
            ok(f"Actualizados {n} precio(s) con {pct:+.2f}%.")
        else:
            aviso_registros("Ningún precio en esa categoría.")
        pausa()

    # ======================================================= REPORTES ======
    def pantalla_reportes(self) -> None:
        while True:
            limpiar()
            self._titulo("REPORTES")
            op = elegir("Reportes", [
                ("Resumen del taller", "resumen"),
                ("Órdenes por estado", "estados"),
                ("Ingresos por mes", "ingresos"),
                ("Trabajo pendiente", "pendiente"),
                ("Exportar todo a CSV", "exportar"),
            ])
            if op is None:
                return
            limpiar()
            if op == "resumen":
                self._titulo("RESUMEN DEL TALLER")
                box("Resumen", reportes.resumen(self.db))
            elif op == "estados":
                self._titulo("ÓRDENES POR ESTADO")
                box("Estados", reportes.ordenes_por_estado(self.db))
            elif op == "ingresos":
                self._titulo("INGRESOS POR MES")
                box("Ingresos", reportes.ingresos_por_mes(self.db))
            elif op == "pendiente":
                self._titulo("TRABAJO PENDIENTE")
                box("Pendiente", reportes.trabajo_pendiente(self.db))
            else:
                ruta = pedir("Carpeta de exportación", default=str(CARPETA_DATOS / "export"))
                n = self.db.exportar_todo_csv(ruta)
                ok(f"Exportados {n} archivo(s) CSV a {ruta}.")
            pausa()

    # ========================================================== DATOS ======
    def pantalla_datos(self) -> None:
        while True:
            limpiar()
            self._titulo("DATOS · RESPALDOS · AYUDA")
            op = elegir("Opciones", [
                ("Hacer copia de seguridad (.zip)", "backup"),
                ("Restaurar copia de seguridad", "restaurar"),
                ("Cargar datos de ejemplo", "demo"),
                ("Ayuda y comandos", "ayuda"),
            ])
            if op is None:
                return
            if op == "backup":
                destino = self.db.hacer_backup()
                self.db.limpiar_backups(10)
                ok(f"Copia guardada: {destino}")
                pausa()
            elif op == "restaurar":
                self._restaurar()
            elif op == "demo":
                if self.db.clientes_buscar():
                    aviso_registros("Ya hay datos cargados. La demo no se aplica para no pisar nada.")
                    pausa()
                else:
                    if confirmar("¿Cargar datos de ejemplo (clientes, equipos, órdenes, tickets, precios)?"):
                        seed.crear_demo(self.db)
                        ok("Datos de ejemplo cargados.")
                        pausa()
            elif op == "ayuda":
                self._ayuda()

    def _restaurar(self) -> None:
        backups = self.db.listar_backups()
        if not backups:
            aviso_registros("No hay copias de seguridad todavía.")
            pausa()
            return
        filas = [[str(b), b.name, f"{b.stat().st_size / 1024:.0f} KB"] for b in backups]
        sel = ver_lista(["RUTA", "ARCHIVO", "TAMAÑO"], filas, titulo="Copias de seguridad",
                        mensaje="Nº para restaurar · 0 volver")
        if not sel:
            return
        if confirmar("¿Restaurar esta copia? Se pierden los cambios posteriores."):
            try:
                self.db.restaurar_backup(Path(sel))
                ok("Copia restaurada.")
            except Exception as ex:
                error(f"No se pudo restaurar: {ex}")
            pausa()

    def _ayuda(self) -> None:
        limpiar()
        self._titulo(f"AYUDA · {self._negocio()['nombre'].upper()} TECNICOAPP")
        box("Comandos", [
            "  python main.py            → iniciar la app",
            "  python main.py --demo     → cargar datos de ejemplo",
            "  python main.py --check    → autocontrol del sistema",
            "  python main.py --no-color → sin colores (terminales viejas)",
            "",
            "  En Windows: doble clic en iniciar.bat",
        ])
        box("Datos", [
            f"  Base de datos: {RUTA_DB}",
            "  Recibos: data/recibos/ · Respaldos: data/backups/ · Export: data/export/",
            "  La app hace un respaldo automático al salir si hubo cambios.",
        ])
        box("Importar precios", [
            "  1. Lista de precios → Plantilla: genera plantilla_precios.xlsx",
            "     con la lista actual. Para ajustar todos: poné el % en la",
            "     celda B1 (ej: 4 si el IPC subió 4%).",
            "  2. Lista de precios → IMPORTAR desde archivo → tu .csv/.xlsx.",
            "",
            "  Los ítems NUEVOS se agregan desde la web; la planilla solo",
            "  actualiza precios de ítems existentes.",
        ])
        box("Para el futuro", [
            "  La lógica (servicios.py) ya está separada de la terminal:",
            "  la GUI va a reutilizarla sin tocar la base.",
        ])
        pausa()


    # ====================================================== PRESUPUESTOS ====
    def pantalla_presupuestos(self) -> None:
        while True:
            limpiar()
            self._titulo("PRESUPUESTOS")
            op = elegir("Gestión de presupuestos", [
                ("Presupuestos pendientes / aprobados", "abiertos"),
                ("Todos los presupuestos", "todos"),
                ("Nuevo presupuesto", "nuevo"),
            ])
            if op is None:
                return
            if op == "nuevo":
                self._nuevo_presupuesto()
            elif op == "abiertos":
                self._listar_presupuestos(self.db.presupuestos_abiertos(),
                                          titulo="Presupuestos abiertos")
            else:
                self._listar_presupuestos(self.db.presupuestos_todos(),
                                          titulo="Todos los presupuestos")

    def _listar_presupuestos(self, lista, titulo="Presupuestos") -> None:
        filas = [
            [p["id"], self.db.nombre_cliente(p["cliente_id"]), p["modalidad"],
             pintar_estado(p["estado"], ESTILO_PRESUPUESTO),
             fmt_money(self.db.total_presupuesto(p["id"])), p["creado"][5:16]]
            for p in lista
        ]
        sel = ver_lista(["ID", "CLIENTE", "MODALIDAD", "ESTADO", "TOTAL", "FECHA"],
                        filas, titulo=titulo)
        if sel:
            self._detalle_presupuesto(sel)

    def _detalle_presupuesto(self, pid: str) -> None:
        while True:
            p = self.db.presupuesto(pid)
            if not p:
                return
            limpiar()
            self._titulo(f"PRESUPUESTO {p['id']}",
                         f"{pintar_estado(p['estado'], ESTILO_PRESUPUESTO)} · {p['modalidad']}")
            equipo_txt = self.db.descripcion_equipo(p["equipo_id"]) if p["equipo_id"] else "—"
            orden_link = f"{p['orden_id']} (ver en Órdenes)" if p["orden_id"] else "—"
            box("Datos", [
                fila_campo("Cliente", paint(self.db.nombre_cliente(p["cliente_id"]), "bold")),
                fila_campo("Equipo", equipo_txt),
                fila_campo("Estado", pintar_estado(p["estado"], ESTILO_PRESUPUESTO)),
                fila_campo("Modalidad", p["modalidad"]),
                fila_campo("Problema", p["problema"]),
                fila_campo("Válido por", f"{p['validez_dias']} días"),
                fila_campo("Orden vinculada", orden_link),
                fila_campo("Creado", p["creado"]),
            ])
            self._mostrar_items_presupuesto(pid)
            hist = self._historial(p)
            if hist:
                box("Historial", [paint("  " + h, "dim") for h in hist[-6:]])
            acciones = [
                ("Cambiar estado", "estado"),
                ("Agregar / quitar ítem", "items"),
                ("Ver / imprimir presupuesto", "imprimir"),
                ("Avisar aprobación por WhatsApp", "whatsapp"),
                ("Convertir en orden de reparación", "convertir"),
                ("Eliminar presupuesto", "eliminar"),
            ]
            op = elegir("Acciones", acciones, columnas=2)
            if op is None:
                return
            if op == "estado":
                self._cambiar_estado_presupuesto(pid)
            elif op == "items":
                sub = elegir("Ítems", [("Agregar ítem", "a"), ("Quitar ítem", "q")])
                if sub == "a":
                    self._agregar_items_presupuesto(pid)
                elif sub == "q":
                    self._quitar_item_presupuesto(pid)
            elif op == "imprimir":
                self._imprimir_presupuesto(pid)
            elif op == "whatsapp":
                self._whatsapp_presupuesto(pid)
            elif op == "convertir":
                if p["estado"] != "Aprobado":
                    aviso_final("El presupuesto debe estar «Aprobado» para convertirse en orden.")
                    pausa()
                    continue
                if confirmar(f"¿Crear la orden de reparación a partir de {p['id']}?"):
                    oid = servicios.convertir_presupuesto_en_orden(self.db, pid)
                    if oid:
                        ok(f"Presupuesto convertido: orden {oid} creada.")
                        pausa()
                        self._detalle_orden(oid)
                        return
            elif op == "eliminar":
                if confirmar(f"¿Eliminar el presupuesto {p['id']} definitivamente?"):
                    self.db.borrar("presupuesto_items", "presupuesto_id", pid)
                    self.db.borrar("presupuestos", "id", pid)
                    ok("Presupuesto eliminado.")
                    pausa()
                    return

    def _cambiar_estado_presupuesto(self, pid: str) -> None:
        p = self.db.presupuesto(pid)
        if not p:
            return
        posibles = servicios.estados_posibles_presupuesto(self.db, pid)
        if not posibles:
            aviso_final(f"El estado «{p['estado']}» es final.")
            pausa()
            return
        nuevo = elegir(f"Estado actual: {pintar_estado(p['estado'], ESTILO_PRESUPUESTO)}. ¿A cuál pasás?",
                       [(x, x) for x in posibles])
        if nuevo and servicios.cambiar_estado_presupuesto(self.db, pid, nuevo):
            ok(f"Estado actualizado: {nuevo}")
            if nuevo == "Aprobado":
                aviso_registros("Presupuesto aprobado. ¡Podés convertirlo en orden desde el detalle!")
            pausa()

    def _nuevo_presupuesto(self) -> None:
        limpiar()
        self._titulo("NUEVO PRESUPUESTO")
        cliente = self._elegir_cliente("Elegí el cliente del presupuesto")
        if not cliente:
            return
        equipo = self._elegir_equipo_del_cliente(cliente["id"])
        modalidad = elegir("Modalidad del servicio", [(m, m) for m in MODALIDADES])
        if modalidad is None:
            modalidad = "En taller"
        problema = pedir("Problema / motivo del presupuesto", required=True)
        if not problema:
            aviso_cancelado()
            return
        validez = pedir_num("Validez del presupuesto (días)", default=30, minimo=1)
        pid = servicios.crear_presupuesto(
            self.db, cliente["id"], equipo["id"] if equipo else "",
            modalidad, problema, validez or 30,
        )
        ok(f"Presupuesto {pid} creado.")
        pausa()
        self._agregar_items_presupuesto(pid)
        self._detalle_presupuesto(pid)

    def _agregar_items_presupuesto(self, pid: str) -> None:
        while True:
            limpiar()
            self._titulo(f"ÍTEMS DE {pid}", "sumá los servicios o repuestos del presupuesto")
            self._mostrar_items_presupuesto(pid)
            op = elegir("Agregar", [
                ("Elegir de la lista de precios", "precio"),
                ("Cargar repuesto / ítem manual", "manual"),
            ], etiqueta_volver="Terminar presupuesto")
            if op is None:
                return
            if op == "precio":
                if not self.db.precios_todos():
                    aviso_registros("La lista de precios está vacía. Cargala en el menú Lista de precios.")
                    pausa()
                    continue
                filas = [
                    [p["id"], p["codigo"], p["descripcion"], p["categoria"],
                     fmt_money(p["precio"])]
                    for p in self.db.precios_todos()
                ]
                sel = ver_lista(["ID", "CÓD", "DESCRIPCIÓN", "CATEGORÍA", "PRECIO"],
                                filas, titulo="Lista de precios", pagina_tam=10)
                if not sel:
                    continue
                p = self.db.precio(sel)
                cant = pedir_num("Cantidad", default=1, minimo=1)
                if not cant:
                    continue
                tipo = "repuesto" if p["unidad"] in ("unidad", "mes") else "servicio"
                servicios.agregar_item_presupuesto(
                    self.db, pid, f"{p['descripcion']} ({p['codigo']})",
                    cant, p["precio"], tipo,
                )
                ok("Ítem agregado.")
            else:
                desc = pedir("Descripción del ítem", required=True)
                if not desc:
                    continue
                tipo = elegir("Tipo", [("Servicio", "servicio"), ("Repuesto / material", "repuesto")])
                if tipo is None:
                    tipo = "servicio"
                precio = pedir_monto("Precio unitario")
                cant = pedir_num("Cantidad", default=1, minimo=1)
                if not cant:
                    continue
                servicios.agregar_item_presupuesto(self.db, pid, desc, cant, precio, tipo)
                ok("Ítem agregado.")

    def _mostrar_items_presupuesto(self, pid: str) -> None:
        items = self.db.presupuesto_items(pid)
        if items:
            filas = [
                [str(i), it["descripcion"], str(it["cantidad"]),
                 fmt_money(it["precio_unitario"]),
                 fmt_money(it["cantidad"] * it["precio_unitario"]), it["tipo"]]
                for i, it in enumerate(items, 1)
            ]
            table(["#", "DESCRIPCIÓN", "CANT", "P.UNIT", "SUBTOTAL", "TIPO"], filas,
                  alineacion=["r", "l", "r", "r", "r", "l"])
        else:
            print(paint("  (presupuesto vacío)", "dim"))
        total = servicios.total_presupuesto(self.db, pid)
        box("Total del presupuesto", [
            f"  {paint('TOTAL', 'bold', 'b_yellow'):<26}"
            f"{paint(fmt_money(total), 'bold', 'b_yellow')}",
        ])

    def _quitar_item_presupuesto(self, pid: str) -> None:
        items = self.db.presupuesto_items(pid)
        if not items:
            aviso_registros("No hay ítems en este presupuesto.")
            pausa()
            return
        filas = [
            [str(i + 1), it["descripcion"], str(it["cantidad"]), fmt_money(it["precio_unitario"])]
            for i, it in enumerate(items)
        ]
        table(["#", "DESCRIPCIÓN", "CANT", "P.UNIT"], filas)
        n = pedir_num("Nº del ítem a quitar (0 = cancelar)", minimo=0, maximo=len(items))
        if n:
            if servicios.quitar_item_presupuesto(self.db, pid, n - 1):
                ok("Ítem quitado.")
                pausa()

    def _imprimir_presupuesto(self, pid: str) -> None:
        ruta = servicios.guardar_presupuesto_html(self.db, pid)
        ok(f"Presupuesto guardado en {ruta}")
        if confirmar("¿Abrirlo en el navegador para imprimir?"):
            webbrowser.open(f"file://{ruta.replace(chr(92), '/')}")
        pausa()

    def _whatsapp_presupuesto(self, pid: str) -> None:
        p = self.db.presupuesto(pid)
        if not p:
            return
        c = self.db.cliente(p["cliente_id"])
        if not c or not c["telefono"]:
            aviso_registros("El cliente no tiene teléfono cargado.")
            pausa()
            return
        total = servicios.total_presupuesto(self.db, pid)
        equipo_txt = self.db.descripcion_equipo(p["equipo_id"]) if p["equipo_id"] else ""
        texto = servicios.mensaje_presupuesto_aprobado(
            c["nombre"], pid, total, equipo_txt, self._negocio()["nombre"],
        )
        url = servicios.whatsapp_url(c["telefono"], texto)
        if confirmar("Abrir WhatsApp con el mensaje de aprobación?"):
            webbrowser.open(url)
        pausa()
# ------------------------------------------------------------ util suelta --


def aviso_cancelado() -> None:
    print(paint("  ⚠ Operación cancelada.", "b_yellow"))


def aviso_registros(texto) -> None:
    print(paint("  ⚠ " + texto, "b_yellow"))


def aviso_final(texto) -> None:
    print(paint("  ✗ " + texto, "b_red"))
