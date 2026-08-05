"""seed.py — Datos de ejemplo para probar ITN Tecnicoapp (python main.py --demo)."""

from __future__ import annotations

import datetime

import kb
import precios
from database import DB
from model import ahora, hoy_iso


def crear_demo(db: DB) -> None:
    """Carga un taller ficticio: clientes, equipos, precios, órdenes, tickets y retiros."""
    # Cada cliente demo tiene su carpeta en la Knowledge base.
    kb.sincronizar_carpetas_cliente(db)

    # ------------------------------------------------------------ clientes --
    c = []
    datos_clientes = [
        ("Librería El Sol", "Empresa", "11 2233-4455", "info@elsol.com.ar", "Av. Corrientes 1234, CABA"),
        ("María Fernández", "Particular", "11 5544-3322", "", "Palermo 980, CABA"),
        ("Estudio Contable Ríos", "Empresa", "11 6677-8899", "contacto@rioscontable.com.ar", "Belgrano 210, CABA"),
        ("Café Aroma", "Empresa", "11 7788-9900", "", "San Telmo 45, CABA"),
        ("Juan Pérez", "Particular", "11 1122-3344", "juanperez@gmail.com", "Flores 333, CABA"),
    ]
    for nombre, tipo, tel, mail, domicilio in datos_clientes:
        cid = db.proximo_id("clientes", "C")
        db.insertar("clientes", {
            "id": cid, "nombre": nombre, "telefono": tel, "email": mail,
            "direccion": domicilio, "tipo": tipo, "notas": "", "creado": ahora(),
        })
        c.append(cid)
    c1, c2, c3, c4, c5 = c

    # ------------------------------------------------------------- equipos --
    def equipo(cliente_id, tipo, marca, modelo, serial, estado, notas=""):
        eid = db.proximo_id("equipos", "E")
        db.insertar("equipos", {
            "id": eid, "cliente_id": cliente_id, "tipo": tipo, "marca": marca,
            "modelo": modelo, "serial": serial, "estado": estado, "notas": notas,
        })
        return eid

    e1 = equipo(c1, "PC de escritorio", "HP", "ProDesk 400", "HPC-88213", "En taller", "Pantalla parpadea")
    equipo(c1, "Impresora", "Epson", "L3250", "EPS-5512", "En uso", "Chip de tinta")
    e3 = equipo(c2, "Notebook", "Lenovo", "IdeaPad 3", "LNV-99001", "En taller", "No carga")
    equipo(c3, "Servidor / Red", "Mikrotik", "RB951", "MKT-7007", "En uso", "Router principal")
    e5 = equipo(c4, "POS", "GAOS", "GAOS 9600", "POS-1122", "En taller", "Falla en la impresora de tickets")

    # -------------------------------------------------------------- precios --
    plantilla = precios.generar_plantilla()
    items, errores, pct = precios.parsear_archivo(plantilla)
    precios.aplicar(db, items, reemplazar=True)

    # -------------------------------------------------------------- órdenes --
    def item(desc, cant, pu, tipo="servicio"):
        return {"descripcion": desc, "cantidad": cant, "precio_unitario": pu, "tipo": tipo}

    def orden(cliente_id, equipo_id, modalidad, estado, problema, diag, items, adelanto=0):
        oid = db.proximo_id("ordenes", "ORD")
        mes = datetime.date.today().strftime("%Y-%m")
        entrega = f"{mes}-05 18:00" if estado == "Entregado" else ""
        db.insertar("ordenes", {
            "id": oid, "cliente_id": cliente_id, "equipo_id": equipo_id,
            "modalidad": modalidad, "estado": estado, "problema": problema,
            "diagnostico": diag, "adelanto": adelanto, "fecha_prometida": "",
            "entregado_fecha": entrega, "historial": "", "creado": ahora(),
        })
        db.guardar_items(oid, items)
        return oid

    orden(c1, e1, "En taller", "En reparación",
          "No enciende tras corte de luz", "Fuente dañada. Se reemplaza y se prueba carga.",
          [item("Diagnóstico y presupuesto (DIA-01)", 1, 15000),
           item("Fuente 500W 80+ (HRD-01)", 1, 45000, "repuesto")], adelanto=15000)
    orden(c2, e3, "Servicio a domicilio", "Listo",
          "Batería no carga y tira error", "Conector de carga flojo. Reparado y probado.",
          [item("Servicio a domicilio (visita) (DOM-01)", 1, 15000),
           item("Reparación de conector de carga", 1, 20000)])
    orden(c4, e5, "En taller", "Esperando repuesto",
          "Impresora de tickets no imprime", "Cabezal térmico quemado. Esperando repuesto.",
          [item("Diagnóstico y presupuesto (DIA-01)", 1, 15000),
           item("Cabezal térmico 80mm", 1, 38000, "repuesto")], adelanto=5000)
    orden(c3, "", "Remoto", "Entregado",
          "Actualizar router y configurar red", "Configuración completada y documentada.",
          [item("Soporte remoto (por hora) (REM-01)", 2, 8000)])
    orden(c5, "", "En taller", "Recibido",
          "Limpieza general y cambio de pasta térmica", "",
          [item("Limpieza interna + cambio de pasta térmica (LIM-01)", 1, 20000)])

    # -------------------------------------------------------------- tickets --
    def ticket(cliente_id, modo, prioridad, estado, asunto, desc, sesion=""):
        tid = db.proximo_id("tickets", "TKT")
        db.insertar("tickets", {
            "id": tid, "cliente_id": cliente_id, "asunto": asunto, "modo": modo,
            "prioridad": prioridad, "estado": estado, "descripcion": desc,
            "sesion_remota": sesion, "historial": "", "creado": ahora(),
        })

    ticket(c1, "Remoto", "Urgente", "En progreso", "Servidor de archivos caído",
           "Nadie accede a la carpeta compartida.", sesion="AnyDesk 123 456 789")
    ticket(c3, "WhatsApp", "Media", "Abierto", "Consultar plan mensual",
           "Quieren el plan de mantenimiento mensual para 12 equipos.")
    ticket(c2, "Remoto", "Alta", "Resuelto", "Outlook no sincroniza",
           "Se recreó el perfil de correo y quedó andando.", sesion="TeamViewer 987 654 321")

    # ------------------------------------------------------ retiro/entrega --
    def retiro(cliente_id, tipo, estado, fecha, direccion, descripcion):
        rid = db.proximo_id("retiros", "RE")
        db.insertar("retiros", {
            "id": rid, "cliente_id": cliente_id, "orden_id": "", "tipo": tipo,
            "estado": estado, "fecha": fecha, "direccion": direccion,
            "descripcion": descripcion, "creado": ahora(),
        })

    retiro(c4, "Retiro", "Pendiente", hoy_iso(), "San Telmo 45, CABA",
           "Retirar la impresora POS para reparación.")
    retiro(c1, "Entrega", "Completado", hoy_iso(), "Av. Corrientes 1234, CABA",
           "Entrega del monitor reparado.")
    retiro(c2, "Retiro", "En camino", hoy_iso(), "Palermo 980, CABA",
           "Retirar notebook para revisión.")
