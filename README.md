# Tecnicoapp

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

> Los datos quedan en la carpeta `data/` de tu instalación (incluida la
> **Knowledge base** en `data/knowledge/`). Cada taller tiene los suyos: la
> app no usa ningún servidor externo.
>
> **Knowledge base y clientes:** cada cliente de la base tiene su propia
> carpeta `C-0001 — Nombre` en la raíz de la Knowledge base, creada sola.
> Si renombrás un cliente, su carpeta se renombra; si lo borrás, se borra.
> Las carpetas de cliente no se renombran ni se borran a mano desde la web
> (su nombre lo maneja el registro del cliente).
>
> ¿Linux o Mac? En vez del `.bat`, corré `python3 main.py` en una terminal.

### Primera configuración (login + tu negocio)

La primera vez que inicies la app (CLI o web) vas a definir:

1. **Clave de administrador** — la clave por defecto es **admin / `$1234$`**
   y se te va a pedir que la cambies por una propia.
2. **Nombre de tu negocio** (obligatorio) y **tagline** (opcional) — reemplazan
   al nombre de fábrica y salen en la interfaz, recibos, presupuestos y tickets.
3. **Tel/WhatsApp** (opcional) — aparece en los tickets térmicos.
4. **Logo** (opcional, solo web) — se ajusta solo a 256×256 (si no coincide
   el tamaño, se escala manteniendo proporción) y se muestra en el login y
   la barra lateral.

Desde la **web**, al entrar con la clave por defecto te aparece la pantalla de
primera configuración. Desde la **CLI**, te lo pregunta antes del menú.

---

## Modo web (PC, celular, tablet, tickets en el lugar)

La misma app corre como **servidor web**: una interfaz en el navegador para
usar desde la PC del taller, cualquier equipo de la red (LAN) y el celular
cuando vas a retirar un equipo o a un domicilio (con impresión de tickets
en impresora térmica).

### 1. Arrancar el servidor (en la PC del taller)

**Windows:** doble clic en **`iniciar_web.bat`** (la primera vez crea un
entorno virtual e instala FastAPI + uvicorn automáticamente).

**Linux / Mac:**

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python main.py --web
```

### 2. Entrar

| Desde | URL |
|---|---|
| La PC del taller | `http://localhost:8080` |
| Otros equipos de la **misma red** | `http://IP-de-la-PC:8080` (mirá con `ipconfig`; aceptá el aviso del firewall) |
| **Desde afuera** (sin VPN) | túnel — ver abajo |

### 3. Acceso (login + token opcional)

La web **siempre pide login** (usuario **admin** y la clave que definiste en
la primera configuración). Si además vas a exponerla por internet, activá un
token de instalación como llave maestra:

```bash
python main.py --web --token MI-TOKEN-SECRETO
```

El login (usuario/clave) sigue funcionando igual; el token es una vía
alternativa para acceso externo.

### 4. Desde internet sin VPN (Cloudflare Tunnel)

Gratis y sin abrir puertos en el router. En la PC del taller:

1. Instalá `cloudflared` (https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/).
2. Corré, apuntando al servidor de la app:
   ```bash
   cloudflared tunnel --url http://localhost:8080
   ```
3. Te da una URL `https://algo.trycloudflare.com`: abrila desde cualquier
   lugar con internet, en el celular del técnico que hace el domicilio.

> El dominio es temporal en modo prueba. Para una URL fija, creá un túnel
> con nombre y (opcional) un dominio barato. En el panel de Cloudflare podés
> además pedir **código por email** antes de entrar (Cloudflare Access,
> gratis hasta ~50 usuarios): indispensable porque por esa URL circulan
> nombres, teléfonos y direcciones de clientes.

### Impresión de tickets (impresora térmica)

Desde una **orden**: botón **Ticket 80 mm** → se abre el ticket (ancho 80 mm,
blanco y negro) → botón Imprimir (o Ctrl+P) apuntando a la térmica.
Desde **Retiros y entregas**: botón de impresora por movimiento — ideal para
imprimir el ticket en el lugar del retiro/domicilio.
También hay **Recibo A4** para entregar al cliente cuando retira el equipo.

### Desarrollo del frontend

La interfaz es una SPA en React (carpeta `web/`). Para tocarla:

```bash
cd web && npm install && npm run dev   # servidor de desarrollo en :5173
npm run build                           # compila a web/dist (va al repo)
```

El backend sirve `web/dist` ya compilado, así los colegas no necesitan Node.

---

## Motor de base de datos a elección

**Regla general:** si no cambiás nada, la aplicación usa **SQLite**: un solo
archivo local (`data/itn.db`) que no necesita instalar ningún motor ni
servidor. Si preferís PostgreSQL, MySQL o MariaDB (ya sea porque ya lo tenés
instalado o porque querés uno incluido en Docker), cambiás **una línea** en
el archivo `docker-compose.yml` y listo.

La variable que decide el motor es **`ITN_DB`** (o su alias `DATABASE_URL`):

| Valor de `ITN_DB` | Motor que usa | ¿Qué hay que instalar? |
|---|---|---|
| (vacío) o una ruta como `/app/data/itn.db` | **SQLite** (por defecto) | Nada |
| `postgres://usuario:clave@host:5432/tecnicoapp` | **PostgreSQL** | El motor (o usar el compose incluido) |
| `mysql://usuario:clave@host:3306/tecnicoapp` | **MySQL / MariaDB** | El motor (o usar el compose incluido) |

> La clave de conexión va dentro de la URL, así que no puede contener los
> caracteres `@` `:` `/` `%` (no se escapan). Si necesitás una clave rara,
> usá una simple y configurala directo en el motor.

### Opción 1 — SQLite (por defecto, sin hacer nada)

```bash
docker compose up -d --build
# → http://localhost:8080
```

Un solo contenedor, un archivo de base en el volumen `tecnicoapp_data`.
Es la opción recomendada para la mayoría de los talleres: se respalda
copiando la carpeta de datos.

### Opción 2 — PostgreSQL o MySQL incluidos por Docker (sin instalar nada)

El repo trae dos archivos extra que levantan el motor junto con la app y la
conectan automáticamente. **No tenés que tocar ningún archivo**: solo elegí
el comando según el motor que quieras.

```bash
# PostgreSQL:
docker compose -f docker-compose.yml -f docker-compose.postgres.yml up -d --build

# MySQL / MariaDB:
docker compose -f docker-compose.yml -f docker-compose.mysql.yml up -d --build
```

Los datos del motor quedan en sus propios volúmenes (`pg_data` /
`mysql_data`). La clave por defecto es `cambiame`: cambiala antes de salir a
producción con las variables `POSTGRES_PASSWORD` / `MYSQL_PASSWORD`
(ver el archivo override correspondiente).

### Opción 3 — ya tenés tu propio motor (en esta PC, otra máquina o un host)

Abrí el archivo **`docker-compose.yml`** con un editor de texto y buscá la
línea del motor (dentro de `environment`):

```yaml
      - ITN_DB=/app/data/itn.db      # ← esta línea
```

**Cambiá** el valor `/app/data/itn.db` **por** tu URL de conexión, según el
motor que uses:

```yaml
      - ITN_DB=postgres://usuario:clave@host:5432/tecnicoapp   # PostgreSQL
      # o
      - ITN_DB=mysql://usuario:clave@host:3306/tecnicoapp      # MySQL / MariaDB
```

Guardá el archivo y levantá la app:

```bash
docker compose up -d --build
```

> `host` es la dirección donde corre tu motor: `localhost` si está en la
> misma máquina, o el nombre/IP del servidor de base de datos.

### Sin Docker (instalación directa de Python)

La misma regla aplica: no cambiás nada → SQLite. Para usar otro motor, definí
la variable antes de arrancar:

```bash
# SQLite (default):
python main.py --web

# Con PostgreSQL:
ITN_DB="postgres://usuario:clave@localhost:5432/tecnicoapp" python main.py --web

# Con MySQL / MariaDB:
DATABASE_URL="mysql://usuario:clave@localhost:3306/tecnicoapp" python main.py --web
```

Para PostgreSQL y MySQL la app necesita los drivers `psycopg` y `PyMySQL`,
que vienen en `requirements.txt` (se instalan solos con
`pip install -r requirements.txt`). SQLite no necesita ninguno.

### Respaldos según el motor

- **SQLite:** copiá el volumen o la carpeta `data/`. La app además respalda
  sola al salir (`data/backups/`, conserva los últimos 10).
- **PostgreSQL / MySQL:** la app usa `pg_dump` / `mysqldump` para los
  respaldos automáticos (`.zip` descargable desde Datos).

### Portainer

Si administrás tus contenedores con **Portainer**, importá el archivo
`docker-compose.yml` como *Stack*. Para los motores incluidos, agregá el
override del motor elegido como parte del stack (o pegá el contenido de
`docker-compose.postgres.yml` / `docker-compose.mysql.yml` al final del
archivo). La UI de Portainer te muestra logs, healthcheck y los volúmenes.

---

## Módulos

| Módulo           | Qué hace                                                    |
|------------------|-------------------------------------------------------------|
| Clientes         | Listado, búsqueda, alta / edición / baja                     |
| Equipos          | Equipos por cliente, estados (en taller, listo, etc.)        |
| Presupuestos     | Cotización con ítems, aprobación y conversión en orden       |
| Órdenes          | Presupuesto con ítems, estados, adelantos, recibo, WhatsApp  |
| Retiros/Entregas | Agenda de retiro y entrega de equipos                       |
| Tickets          | Soporte (remoto, teléfono, WhatsApp…), prioridades, sesión   |
| Lista de precios | Importa / exporta archivos, actualización por porcentaje     |
| Reportes         | Resumen, estados, ingresos por mes, pendientes, CSV          |
| Datos            | Respaldos (.zip), restauración, datos de ejemplo, ayuda      |

## Actualizar la lista de precios

1. En la app: **Lista de precios → Plantilla Excel**. Baja un `.xlsx` con
   **todos los ítems actuales** y una celda de ajuste global.
2. Abrila con Excel y ajustá precios:
   - **Todo a la vez**: escribí el porcentaje en la celda **B1**
     (ej: `4` si el IPC subió 4%). Al importar se aplica a todos los precios.
   - **Ítem por ítem**: cambiá el precio en la columna `precio`.
3. **Lista de precios → Importar** y elegí el archivo.

Los **ítems nuevos se agregan desde la web** (botón *Nuevo*): la planilla
solo actualiza precios de ítems existentes. También podés ajustar todo por
porcentaje desde la web: **Lista de precios → Ajuste global por porcentaje**.

Columnas: `categoria, codigo, descripcion, precio, unidad`. Formatos:
**.xlsx**, **.csv** (coma o punto y coma) y **.txt**. Montos en formato
argentino (`15000`, `12.500,50`, `$ 1.250.000`).

- ¿Importar `.xlsx`? Una sola vez: `pip install openpyxl`
- ¿Subieron los precios 10%? **Lista de precios → Actualizar por porcentaje**.

## Datos y privacidad

- Base SQLite: `data/itn.db` (nunca se sube al repo).
- Respaldos automáticos al salir: `data/backups/` (conserva los últimos 10).
- Recibos: `data/recibos/` · Exportación CSV: `data/export/`.

## Hoja de ruta

- Importar clientes desde CSV (como ya se hace con los precios).
- Reportes en la web (ingresos por mes, trabajo pendiente, exportación CSV).
- Docker + Cloudflare Tunnel listos para levantar con un comando.

> Docker ya está listo (ver sección **Motor de base de datos a elección**): el tunnel de
> Cloudflare para exposición externa sigue pendiente.

## Contribuir

¿Encontraste un bug o querés una función? Abrí un *issue* en GitHub.
La app es FOSS bajo licencia **GPL-3.0**: usala, modificala y compartila,
pero las versiones modificadas tienen que seguir siendo de código abierto.

---

Hecho con esfuerzo por ITN · Informatizá tu negocio · Buenos Aires
