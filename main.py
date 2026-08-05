"""main.py — Punto de entrada de ITN Tecnicoapp.

Comandos:
    python main.py                  → inicia la app (CLI)
    python main.py --demo           → carga datos de ejemplo (si no hay datos)
    python main.py --check          → autocontrol de los módulos principales
    python main.py --no-color       → desactiva colores
    python main.py --web            → modo web: API + interfaz en el navegador
    python main.py --web --port 8080
    python main.py --web --token MI-TOKEN   (protege el acceso)
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile

import ui
from database import DB


def selfcheck() -> None:
    """Prueba no interactiva: datos demo + importación de precios + reportes."""
    import precios
    import reportes
    import seed

    tmp = tempfile.mkdtemp()
    try:
        db = DB(os.path.join(tmp, "check.db"))
        seed.crear_demo(db)
        assert len(db.clientes_buscar()) == 5, "clientes demo"
        assert len(db.precios_todos()) > 5, "precios demo"
        assert len(db.ordenes_activas()) >= 3, "órdenes demo"

        plantilla = precios.generar_plantilla()
        items, errores, pct = precios.parsear_archivo(plantilla)
        assert len(items) > 0 and not errores, "plantilla parseable"
        precios.aplicar(db, items, reemplazar=False)
        n = precios.actualizar_porcentaje(db, "Diagnóstico", 10)
        assert n > 0, "actualización porcentual"

        reportes.resumen(db)
        reportes.ordenes_por_estado(db)
        reportes.ingresos_por_mes(db)
        reportes.trabajo_pendiente(db)

        print("OK · autocontrol superado (datos demo + precios + reportes).")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv=None) -> None:
    args = list(sys.argv[1:] if argv is None else argv)
    ui.ensure_utf8()
    ui.enable_ansi()
    if "--no-color" in args:
        os.environ["ITN_NO_COLOR"] = "1"

    if "--check" in args:
        selfcheck()
        return

    if "--web" in args:
        import servidor

        puerto = 8080
        host = "0.0.0.0"
        for i, a in enumerate(args):
            if a == "--port" and i + 1 < len(args):
                try:
                    puerto = int(args[i + 1])
                except ValueError:
                    pass
            if a == "--host" and i + 1 < len(args):
                host = args[i + 1]
            if a == "--token" and i + 1 < len(args):
                os.environ["ITN_TOKEN"] = args[i + 1]
        servidor.iniciar(host, puerto)
        return

    db = DB()
    if "--demo" in args or "--seed" in args:
        if db.clientes_buscar():
            ui.aviso("Ya hay datos cargados; no se agregan ejemplos.")
        else:
            import seed

            seed.crear_demo(db)
            ui.ok("Datos de ejemplo cargados. ¡A probarla!")

    from app import App

    try:
        App(db).run()
    except KeyboardInterrupt:
        print()
        ui.ok("¡Hasta la próxima! ITN · Informatizá tu negocio")
    finally:
        if db.dirty:
            destino = db.hacer_backup()
            db.limpiar_backups(10)
            print()
            ui.ok(f"Respaldo automático guardado: {destino}")
        db.cerrar()


if __name__ == "__main__":
    main()
