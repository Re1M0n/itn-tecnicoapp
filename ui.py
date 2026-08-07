"""ui.py — Toolkit ASCII para la interfaz de consola de ITN Tecnicoapp.

Todo lo visual vive acá: colores ANSI, cajas, tablas, menús y pedido de datos.
El resto de la app solo llama a estas funciones.
"""

from __future__ import annotations

import math
import os
import re
import sys
from typing import Optional

_RESET = "\x1b[0m"
ANSI = {
    "bold": "\x1b[1m",
    "dim": "\x1b[2m",
    "italic": "\x1b[3m",
    "underline": "\x1b[4m",
    "red": "\x1b[31m",
    "green": "\x1b[32m",
    "yellow": "\x1b[33m",
    "blue": "\x1b[34m",
    "magenta": "\x1b[35m",
    "cyan": "\x1b[36m",
    "white": "\x1b[37m",
    "b_black": "\x1b[90m",
    "b_red": "\x1b[91m",
    "b_green": "\x1b[92m",
    "b_yellow": "\x1b[93m",
    "b_blue": "\x1b[94m",
    "b_magenta": "\x1b[95m",
    "b_cyan": "\x1b[96m",
    "b_white": "\x1b[97m",
}


def _color_activo() -> bool:
    return not os.environ.get("NO_COLOR") and not os.environ.get("ITN_NO_COLOR")


def paint(texto, *estilos: str) -> str:
    """Colorea texto con uno o más estilos ANSI."""
    texto = str(texto)
    if not _color_activo() or not estilos:
        return texto
    cods = "".join(ANSI.get(e, "") for e in estilos)
    return f"{cods}{texto}{_RESET}" if cods else texto


_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def strip_ansi(texto: str) -> str:
    return _ANSI_RE.sub("", texto)


def ancho(texto: str) -> int:
    """Ancho visible de un texto (ignora códigos ANSI)."""
    return len(strip_ansi(texto))


def enable_ansi() -> None:
    """Activa secuencias ANSI en consolas de Windows (cmd/PowerShell)."""
    if os.name == "nt":
        try:
            import ctypes

            k = ctypes.windll.kernel32
            h = k.GetStdHandle(-11)
            modo = ctypes.c_uint32()
            if k.GetConsoleMode(h, ctypes.byref(modo)):
                k.SetConsoleMode(h, modo.value | 0x0004)
        except Exception:
            pass


def ensure_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def limpiar() -> None:
    print("\x1b[2J\x1b[H", end="")


# ------------------------------------------------------------ montos ------
def fmt_money(v: float) -> str:
    """Formatea montos a la argentina: 12500.5 -> '$ 12.500,50'"""
    s = f"{abs(v):.2f}"
    entero, dec = s.split(".")
    entero = f"{int(entero):,}".replace(",", ".")
    signo = "-" if v < 0 else ""
    return f"{signo}$ {entero},{dec}"


def parse_monto(t) -> float:
    """Convierte cualquier formato de precio a float.

    Acepta formato argentino y de EE.UU./Excel:
      '15000', '12.500,50' (AR), '12,500.50' (US), '$ 1.250.000',
      '15000.00' (Excel), '12,5', '1,234,567.89' (US).
    Regla: con dos separadores, el último es el decimal; con uno solo y
    exactamente 3 dígitos después, es separador de miles.
    """
    t = str(t).strip()
    t = t.replace("$", "").replace("ARS", "").replace("USD", "").replace(" ", "")
    t = t.replace("'", "").replace("_", "").strip()
    if not t:
        raise ValueError("monto vacío")
    if "," in t and "." in t:
        # Dos separadores: el ÚLTIMO es el decimal (12.500,50 AR o 12,500.50 US)
        if t.rfind(",") > t.rfind("."):
            t = t.replace(".", "").replace(",", ".")
        else:
            t = t.replace(",", "")
    elif t.count(",") > 1:
        t = t.replace(",", "")  # 1,234,567 → miles
    elif "," in t:
        parte_dec = t.rsplit(",", 1)[1]
        if parte_dec.isdigit() and len(parte_dec) == 3:
            t = t.replace(",", "")  # 12,500 → miles (US)
        else:
            t = t.replace(",", ".")  # 12,5 → decimal
    elif t.count(".") == 1:
        parte_dec = t.rsplit(".", 1)[1]
        if parte_dec.isdigit() and len(parte_dec) == 3:
            t = t.replace(".", "")  # 15.000 → miles
    elif t.count(".") > 1:
        t = t.replace(".", "")
    try:
        return float(t)
    except ValueError:
        raise ValueError(f"«{t}» no es un número válido")


# ------------------------------------------------------------ cajas -------
def box(titulo: Optional[str], lineas, ancho_min: int = 0) -> None:
    lineas = [str(l) for l in lineas]
    w = max([ancho(l) for l in lineas] + [ancho_min, (len(titulo) + 8 if titulo else 0), 20])
    if titulo:
        t = paint(titulo, "bold", "b_cyan")
        print(paint("╭─ ", "cyan") + t + paint(" " + "─" * max(0, w - ancho(titulo)) + "╮", "cyan"))
    else:
        print(paint("╭" + "─" * (w + 2) + "╮", "cyan"))
    for l in lineas:
        print(paint("│ ", "cyan") + l + " " * max(0, w - ancho(l)) + paint(" │", "cyan"))
    print(paint("╰" + "─" * (w + 2) + "╯", "cyan"))


def subtitulo(texto: str) -> None:
    print(paint("  ▸ " + texto, "bold", "b_yellow"))


def fila_campo(etiqueta: str, valor, ancho_et: int = 18) -> str:
    e = paint(f"{etiqueta}:", "dim")
    return e + " " * max(0, ancho_et - ancho(e)) + str(valor)


# ------------------------------------------------------------ tablas ------
def _truncar(txt: str, w: int) -> str:
    """Recorta texto conservando los códigos ANSI (agrega '…')."""
    if ancho(txt) <= w:
        return txt
    partes = re.split(r"(\x1b\[[0-9;]*m)", txt)
    out, vis = [], 0
    for p in partes:
        if p.startswith("\x1b["):
            out.append(p)
        else:
            resto = w - vis
            if resto <= 0:
                break
            out.append(p[:resto])
            vis += len(p[:resto])
    out.append("…")
    return "".join(out)


def table(cabeceras, filas, alineacion=None, vacio="(sin registros)", ancho_max_col: int = 36) -> None:
    alineacion = alineacion or ["l"] * len(cabeceras)
    anchos = [ancho(h) for h in cabeceras]
    for f in filas:
        for i, celda in enumerate(f):
            if i < len(anchos):
                anchos[i] = max(anchos[i], min(ancho(celda), ancho_max_col))
    anchos = [min(a, ancho_max_col) for a in anchos]

    def celda_render(i, txt):
        w = anchos[i]
        txt = _truncar(txt, w)
        if alineacion[i] == "r":
            return " " * (w - ancho(txt)) + txt
        return txt + " " * (w - ancho(txt))

    def borde(izq, med, der):
        print(paint(izq + med.join("─" * (a + 2) for a in anchos) + der, "cyan"))

    def fila(txts):
        return (
            paint("│ ", "cyan")
            + paint(" │ ", "cyan").join(celda_render(i, t) for i, t in enumerate(txts))
            + paint(" │", "cyan")
        )

    borde("┌", "┬", "┐")
    print(fila([paint(h, "bold") for h in cabeceras]))
    borde("├", "┼", "┤")
    if not filas:
        print(fila([paint(vacio, "dim")] + [""] * (len(cabeceras) - 1)))
    for f in filas:
        print(fila(f))
    borde("└", "┴", "┘")


def ver_lista(cabeceras, filas, titulo=None, pagina_tam: int = 12, mensaje=None) -> Optional[str]:
    """Lista paginada con búsqueda. Devuelve el id de la fila elegida o None.

    filas: listas [id, *celdas]. El usuario elige por número, busca por texto
    o navega con n/a. 0 = volver.
    """
    busq = ""
    pagina = 0
    if mensaje is None:
        mensaje = "Nº para elegir · texto para buscar · n/a página · 0 volver"
    while True:
        filtradas = filas
        if busq:
            b = busq.lower()
            filtradas = [f for f in filas if b in " ".join(strip_ansi(c) for c in f).lower()]
        total = len(filtradas)
        total_pag = max(1, math.ceil(total / pagina_tam)) if total else 1
        pagina = min(pagina, total_pag - 1)
        limpiar()
        print()
        if titulo:
            print(paint(f"  {titulo}", "bold", "b_cyan"))
        if busq:
            print(paint(f"  Filtro: «{busq}»   (b para limpiar)", "b_yellow"))
        if total == 0:
            print(paint("  (no hay resultados)", "dim"))
        else:
            inicio = pagina * pagina_tam
            porcion = filtradas[inicio : inicio + pagina_tam]
            filas_mostradas = [
                [paint(inicio + i + 1, "b_yellow")] + f for i, f in enumerate(porcion)
            ]
            table(["Nº"] + cabeceras, filas_mostradas)
            print(paint(f"  Página {pagina + 1}/{total_pag} · {total} resultado(s)", "dim"))
        print(paint("  " + "─" * 56, "dim"))
        print(paint(f"  {mensaje}", "dim"))
        try:
            r = input(paint("  › ", "b_cyan")).strip().lower()
        except EOFError:
            return None
        if r in ("", "0", "q", "v", "volver", "salir", "atras"):
            return None
        if r in ("n", "s", "sig", "siguiente", "+"):
            pagina = (pagina + 1) % total_pag
            continue
        if r in ("a", "p", "ant", "prev", "-"):
            pagina = (pagina - 1) % total_pag
            continue
        if r in ("b", "buscar", "f", "filtro", "l", "limpiar"):
            if busq:
                busq = ""
            else:
                busq = input(paint("  Buscar: ", "b_cyan")).strip()
            pagina = 0
            continue
        if r.isdigit():
            n = int(r)
            if 1 <= n <= total:
                return filtradas[n - 1][0]
            print(paint("  ✗ Número fuera de rango.", "b_red"))
            input(paint("  Enter para continuar…", "dim"))
            continue
        busq = r
        pagina = 0


# ------------------------------------------------------------ menús -------
def elegir(texto, opciones, volver: bool = True, columnas: int = 1, etiqueta_volver: str = "Volver"):
    """Menú numerado. opciones: [(etiqueta, valor)]. Devuelve valor o None (volver)."""
    while True:
        print()
        if texto:
            print(paint(f"  {texto}", "bold"))
        if columnas == 1:
            for i, (l, _) in enumerate(opciones, 1):
                print(f"    {paint(f'{i:>2}.', 'b_yellow')} {l}")
        else:
            ancho_col = max(ancho(l) for l, _ in opciones) + 10
            mitad = math.ceil(len(opciones) / 2)
            for fila in range(mitad):
                izq = opciones[fila]
                izq_s = f"    {paint(f'{fila + 1:>2}.', 'b_yellow')} {izq[0]}"
                der_idx = fila + mitad
                if der_idx < len(opciones):
                    der = opciones[der_idx]
                    der_s = f"{paint(f'{der_idx + 1:>2}.', 'b_yellow')} {der[0]}"
                    print(izq_s + " " * max(1, ancho_col - ancho(izq_s)) + der_s)
                else:
                    print(izq_s)
        if volver:
            print(f"    {paint(' 0.', 'b_yellow')} {paint(etiqueta_volver, 'dim')}")
        try:
            r = input(paint("  › ", "b_cyan")).strip().lower()
        except EOFError:
            return None
        if r in ("", "0", "v", "q", "volver", "salir", "atras", "cancelar"):
            return None
        if r.isdigit():
            n = int(r)
            if 1 <= n <= len(opciones):
                return opciones[n - 1][1]
        print(paint("  ✗ Opción inválida. Elegí un número de la lista.", "b_red"))


# ------------------------------------------------------------ prompts -----
def pedir(texto: str, default=None, required: bool = False, validar=None):
    """Pide texto. Enter con default lo mantiene. validar: fn(str)->valor o raise ValueError."""
    while True:
        suf = paint(f" [{default}]", "dim") if default is not None else ""
        try:
            r = input(paint(f"  {texto}{suf}: ", "b_cyan")).strip()
        except EOFError:
            return ""
        if not r and default is not None:
            r = str(default)
        if not r:
            if required:
                print(paint("  ✗ Este campo es obligatorio.", "b_red"))
                continue
            return ""
        if validar:
            try:
                return validar(r)
            except ValueError as e:
                print(paint(f"  ✗ {e}", "b_red"))
                continue
        return r


def pedir_num(texto: str, default=None, minimo=None, maximo=None):
    def val(r):
        try:
            n = int(r)
        except ValueError:
            raise ValueError("Ingresá un número entero.")
        if minimo is not None and n < minimo:
            raise ValueError(f"Mínimo: {minimo}.")
        if maximo is not None and n > maximo:
            raise ValueError(f"Máximo: {maximo}.")
        return n

    return pedir(texto, default=default, required=(default is None), validar=val)


def pedir_monto(texto: str, default=None):
    return pedir(texto, default=default, required=(default is None), validar=parse_monto)


def confirmar(texto: str = "¿Confirmás?", por_defecto: bool = False) -> bool:
    suf = " [s/N]" if not por_defecto else " [S/n]"
    try:
        r = input(paint(f"  {texto}{suf}: ", "b_cyan")).strip().lower()
    except EOFError:
        return por_defecto
    if r in ("s", "si", "y", "yes", "dale", "ok"):
        return True
    if r in ("n", "no"):
        return False
    return por_defecto


def pausa(texto: str = "Presioná Enter para continuar…") -> None:
    try:
        input(paint(f"  {texto}", "dim"))
    except (EOFError, KeyboardInterrupt):
        pass


def ok(texto) -> None:
    print(paint(f"  ✔ {texto}", "b_green"))


def aviso(texto) -> None:
    print(paint(f"  ⚠ {texto}", "b_yellow"))


def error(texto) -> None:
    print(paint(f"  ✗ {texto}", "b_red"))


# ------------------------------------------------------------ estados -----
# Cada estado de dominio se pinta con su color: verde listo, rojo urgente, etc.
ESTILO_ORDEN = {
    "Recibido": ("b_cyan",),
    "En diagnóstico": ("b_yellow",),
    "En reparación": ("b_magenta",),
    "Esperando repuesto": ("b_red",),
    "Listo": ("b_green",),
    "Entregado": ("b_green", "dim"),
    "Cancelado": ("b_red", "dim"),
}
ESTILO_EQUIPO = {
    "En uso": ("b_cyan",),
    "En taller": ("b_yellow",),
    "Listo para retirar": ("b_green",),
    "Entregado": ("b_green", "dim"),
    "Baja": ("b_red", "dim"),
}
ESTILO_TICKET = {
    "Abierto": ("b_cyan",),
    "En progreso": ("b_yellow",),
    "Resuelto": ("b_green",),
    "Cerrado": ("dim",),
}
ESTILO_PRIORIDAD = {
    "Baja": ("dim",),
    "Media": ("b_cyan",),
    "Alta": ("b_yellow",),
    "Urgente": ("b_red", "bold"),
}
ESTILO_RETIRO = {
    "Pendiente": ("b_yellow",),
    "En camino": ("b_cyan",),
    "Completado": ("b_green",),
    "Cancelado": ("b_red", "dim"),
}
ESTILO_PRESUPUESTO = {
    "Pendiente": ("b_cyan",),
    "Aprobado": ("b_green",),
    "Rechazado": ("b_red", "dim"),
    "Vencido": ("b_yellow", "dim"),
}


def pintar_estado(estado: str, mapa: dict) -> str:
    return paint(estado, *mapa.get(estado, ()))


# ------------------------------------------------------------ banner ------
def banner(nombre: str = "ITN", tagline: str = "Informatizá tu negocio") -> None:
    logo = [
        "██╗████████╗███╗   ██╗",
        "██║╚══██╔══╝████╗  ██║",
        "██║   ██║   ██╔██╗ ██║",
        "██║   ██║   ██║╚██╗██║",
        "╚═╝   ╚═╝   ╚═╝  ╚═══╝",
    ]
    derecha = [
        "GESTIÓN DE TALLER",
        "Reparación · Retiro/Entrega",
        "Tickets · Domicilio · Remoto",
        "",
        tagline or "",
    ]
    w = 58
    lineas = []
    for l, d in zip(logo, derecha):
        izq = paint(l, "b_cyan")
        lineas.append(izq + " " * max(1, w - ancho(izq) - ancho(d)) + paint(d, "dim"))
    box(None, lineas, ancho_min=w)
