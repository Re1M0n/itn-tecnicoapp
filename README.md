# ITN Tecnicoapp

Gestión de taller para técnicos de PC, **gratis y de código abierto (FOSS)**.

Organizá tus órdenes de reparación, retiro y entrega de equipos, tickets,
servicio a domicilio y soporte remoto. Llevá tu listado de clientes y una
lista de precios que se actualiza importando un archivo (CSV / Excel / TXT).

Pensada para ser simple: **cero dependencias, corre en cualquier Windows con
Python instalado**, y cada taller que la quiera usar puede clonarla y
desplegarla por su cuenta.

---

## Puesta en marcha (3 pasos, para cualquier técnico)

1. **Instalá Python** (si no lo tenés): https://www.python.org/downloads/
   En el instalador, tildá **"Add Python to PATH"**.
2. **Descargá esta carpeta** desde el repo **`itn-tecnicoapp`** en GitHub
   (botón *Code → Download ZIP*, o `git clone`).
3. **Doble clic en `iniciar.bat`** y listo.

Alternativa desde una terminal:

```bash
python main.py            # inicia la app
python main.py --demo     # carga datos de ejemplo para probar
python main.py --check    # autocontrol del sistema
```

> Los datos quedan en la carpeta `data/` de tu instalación. Cada taller tiene
> los suyos: la app no usa ningún servidor externo.
>
> ¿Linux o Mac? En vez del `.bat`, corré `python3 main.py` en una terminal.

## Módulos

| Módulo           | Qué hace                                                    |
|------------------|-------------------------------------------------------------|
| Clientes         | Listado, búsqueda, alta / edición / baja                     |
| Equipos          | Equipos por cliente, estados (en taller, listo, etc.)        |
| Órdenes          | Presupuesto con ítems, estados, adelantos, recibo, WhatsApp  |
| Retiros/Entregas | Agenda de retiro y entrega de equipos                       |
| Tickets          | Soporte (remoto, teléfono, WhatsApp…), prioridades, sesión   |
| Lista de precios | Importa / exporta archivos, actualización por porcentaje     |
| Reportes         | Resumen, estados, ingresos por mes, pendientes, CSV          |
| Datos            | Respaldos (.zip), restauración, datos de ejemplo, ayuda      |

## Actualizar la lista de precios

1. En la app: **Lista de precios → Generar plantilla** (crea `data/plantilla_precios.csv`).
2. Abrila con Excel, cambiá los precios, guardala.
3. **Lista de precios → IMPORTAR desde archivo** y elegí tu archivo.

Columnas (en cualquier orden, con o sin encabezado): `categoria, codigo,
descripcion, precio, unidad`. Formatos: **.csv** (coma o punto y coma, como
exporta Excel en español), **.xlsx** y **.txt**. Los montos se entienden en
formato argentino (`15000`, `12.500,50`, `$ 1.250.000`).

- ¿Importar `.xlsx`? Una sola vez: `pip install openpyxl`
- ¿Subieron los precios 10%? **Lista de precios → Actualizar por porcentaje**.

## Datos y privacidad

- Base SQLite: `data/itn.db` (nunca se sube al repo).
- Respaldos automáticos al salir: `data/backups/` (conserva los últimos 10).
- Recibos: `data/recibos/` · Exportación CSV: `data/export/`.

## Hoja de ruta

- **Capa web** (en desarrollo): API + interfaz en el navegador para usar desde
  PC, LAN, celular y tablet, con impresión de tickets en impresora térmica
  desde el lugar del retiro o el domicilio.
- Importar clientes desde CSV.
- El motor de negocio (`servicios.py`) ya está separado de la terminal para
  que la versión web reutilice toda la lógica.

## Contribuir

¿Encontraste un bug o querés una función? Abrí un *issue* en GitHub.
La app es FOSS bajo licencia **GPL-3.0**: usala, modificala y compartila,
pero las versiones modificadas tienen que seguir siendo de código abierto.

---

Hecho con esfuerzo por ITN · Informatizá tu negocio · Buenos Aires
