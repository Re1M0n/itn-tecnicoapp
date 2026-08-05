"""model.py — Constantes, reglas de estado y utilidades de dominio de ITN Tecnicoapp.

Acá viven las "reglas del negocio" puras (qué estados existen, a dónde se puede
pasar, cómo se formatean los montos). No depende de la terminal ni de la GUI.
"""

from __future__ import annotations

import datetime

# ------------------------------------------------------------ clientes ----
TIPOS_CLIENTE = ["Particular", "Empresa"]

# -------------------------------------------------------------- equipos ----
TIPOS_EQUIPO = [
    "PC de escritorio",
    "Notebook",
    "All-in-One",
    "Impresora",
    "Servidor / Red",
    "Celular / Tablet",
    "CCTV",
    "POS",
    "Otro",
]
ESTADOS_EQUIPO = ["En uso", "En taller", "Listo para retirar", "Entregado", "Baja"]

# -------------------------------------------------------------- órdenes ----
MODALIDADES = ["En taller", "Servicio a domicilio", "Remoto"]
ESTADOS_ORDEN = [
    "Recibido",
    "En diagnóstico",
    "En reparación",
    "Esperando repuesto",
    "Listo",
    "Entregado",
    "Cancelado",
]

# Qué estados se pueden alcanzar desde cada uno (máquina de estados)
TRANSICIONES_ORDEN = {
    "Recibido": ["En diagnóstico", "Listo", "Cancelado"],
    "En diagnóstico": ["En reparación", "Esperando repuesto", "Listo", "Cancelado"],
    "En reparación": ["Esperando repuesto", "Listo", "Cancelado"],
    "Esperando repuesto": ["En reparación", "Listo", "Cancelado"],
    "Listo": ["Entregado", "En reparación"],
    "Entregado": ["En reparación"],  # reapertura
    "Cancelado": [],
}

# -------------------------------------------------------------- tickets ----
MODOS_TICKET = ["Remoto", "Teléfono", "WhatsApp", "Correo", "Presencial"]
PRIORIDADES = ["Baja", "Media", "Alta", "Urgente"]
ESTADOS_TICKET = ["Abierto", "En progreso", "Resuelto", "Cerrado"]
TRANSICIONES_TICKET = {
    "Abierto": ["En progreso", "Resuelto", "Cerrado"],
    "En progreso": ["Resuelto", "Cerrado"],
    "Resuelto": ["Cerrado", "En progreso"],
    "Cerrado": [],
}

# ------------------------------------------------------- retiro/entrega ----
TIPOS_RETIRO = ["Retiro", "Entrega"]
ESTADOS_RETIRO = ["Pendiente", "En camino", "Completado", "Cancelado"]
TRANSICIONES_RETIRO = {
    "Pendiente": ["En camino", "Cancelado"],
    "En camino": ["Completado", "Cancelado"],
    "Completado": [],
    "Cancelado": [],
}

# ------------------------------------------------------- presupuestos ----
ESTADOS_PRESUPUESTO = ["Pendiente", "Aprobado", "Rechazado", "Vencido"]
TRANSICIONES_PRESUPUESTO = {
    "Pendiente": ["Aprobado", "Rechazado", "Vencido"],
    "Aprobado": [],
    "Rechazado": [],
    "Vencido": [],
}

# --------------------------------------------------------------- precios ----
CATEGORIAS_PRECIO = [
    "Diagnóstico",
    "Software",
    "Limpieza",
    "Hardware / Repuestos",
    "Servicio a domicilio",
    "Soporte remoto",
    "Instalación",
    "Mantenimiento",
    "Otros",
]

# ---------------------------------------------------------- fechas y hora ----
def ahora() -> str:
    """Fecha-hora local: '2026-08-04 21:30'"""
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


def hoy_iso() -> str:
    return datetime.date.today().isoformat()


def _dias_semana():
    return ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]


def fecha_linda() -> str:
    hoy = datetime.date.today()
    return f"{_dias_semana()[hoy.weekday()]} {hoy.day:02d}/{hoy.month:02d}/{hoy.year}"
