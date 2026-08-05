# Tecnicoapp

Gestión de taller para técnicos de PC, **gratis y de código abierto (FOSS)**.

Organizá tus órdenes de reparación, retiro y entrega de equipos, tickets,
servicio a domicilio y soporte remoto. Llevá tu listado de clientes y una
lista de precios que se actualiza importando un archivo (CSV / Excel / TXT).

Pensada para ser simple: la **CLI no necesita ninguna dependencia externa** y
la app corre en **Windows, Linux y Mac** — tanto en tu PC de trabajo como en
un servidor casero con Docker. Cada taller que la quiera usar puede clonarla
y desplegarla por su cuenta: los datos quedan en su propia instalación y la
app no usa ningún servidor externo.

---

## Elegí tu camino

Antes de seguir, definí **dónde** vas a correr la app: las instrucciones de
abajo cambian según el caso.

| Tu caso | Camino |
|---|---|
| La vas a usar **en tu PC de trabajo** (Windows, Linux o Mac), para el uso diario del taller | **Camino A — Python directo** |
| Tenés un **servidor casero, NAS o VPS** que queda siempre encendido, para acceder desde la red y desde afuera | **Camino B — Docker** |

> El **modo web** (interfaz en el navegador, para PC / LAN / celular / tickets
> en el lugar) es el mismo en ambos caminos y se explica una sola vez en la
> sección **"Usar la app (modo web)"**.

---

## Camino A — Python directo (PC de trabajo)

La forma más simple de empezar: instalás Python, descargás la app y la corrés.
Ideal para el uso diario en la PC del taller.

### 1. Requisito: Python 3.10 o superior

- **Windows:** https://www.python.org/downloads/ — en el instalador, tildá
  **"Add Python to PATH"**.
- **Linux:** casi siempre ya viene instalado (comprobá con `python3 --version`).
  Si no: `sudo apt install python3 python3-venv` en Debian/Ubuntu, o el
  equivalente de tu distribución.
- **Mac:** https://www.python.org/downloads/ o `brew install python`.

### 2. Descargá la app

Desde el repo **`itn-tecnicoapp`** en GitHub: botón *Code → Download ZIP* y
descomprimila, o clonala:

```bash
git clone https://github.com/Re1M0n/itn-tecnicoapp.git
```

### 3. Arrancala según tu sistema

**Windows** — doble clic en el lanzador:

| Archivo | Qué abre |
|---|---|
| `iniciar.bat` | La **CLI** (menú de terminal) |
| `iniciar_web.bat` | El **modo web** (navegador) — la primera vez crea el entorno virtual e instala las dependencias solo |

**Linux / Mac** — desde una terminal, dentro de la carpeta de la app:

```bash
python3 main.py                 # CLI (no necesita instalar nada)
```

Para el **modo web**, la primera vez instalá las dependencias (así como
`iniciar_web.bat` lo hace solo en Windows):

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python main.py --web   # modo web (navegador)
```

Y de ahí en más, arrancalo siempre con `.venv/bin/python main.py --web` (o
activá el entorno con `source .venv/bin/activate` y usá `python` a secas).

Otros comandos útiles:

```bash
python main.py --demo     # carga datos de ejemplo para probar
python main.py --check    # autocontrol del sistema
```

> En **Linux / Mac**, reemplazá `python` por `python3` en esos comandos.
> El `--token` para proteger el acceso se explica en **"Usar la app"**.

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

## Camino B — Docker (servidor casero, NAS o VPS)

Ideal si tenés una máquina que queda **siempre encendida** (un servidor
casero, un NAS, un mini-PC o un VPS): Docker levanta la app en un contenedor,
los datos quedan en un volumen persistente, y se administra con un par de
comandos — o con **Portainer** si preferís interfaz gráfica.

> ¿Querés dejarla **accesible desde internet** con tu propio dominio y HTTPS
> (proxy inverso + Let's Encrypt)? Seguí la guía completa en **`DEPLOY.md`**.

### 1. Requisito: Docker

- **Windows / Mac:** instalá Docker Desktop (https://www.docker.com/products/docker-desktop/).
- **Linux:** `sudo apt install docker.io docker-compose-v2` (Debian/Ubuntu)
  o el paquete de tu distribución; luego `sudo systemctl enable --now docker`.
  Para no tipear `sudo` en cada comando, agregá tu usuario al grupo
  `docker` (`sudo usermod -aG docker $USER`) y volvé a iniciar sesión.

### 2. Opción 1 — SQLite, la más simple (recomendada para empezar)

```bash
docker compose up -d --build
# → http://localhost:8080
```

Un solo contenedor y **un solo archivo** de base en el volumen
`tecnicoapp_data` (se respalda copiando el volumen). Si no tocás nada, esta
es la configuración que usa la app.

### 3. Opción 2 — PostgreSQL o MySQL incluidos por Docker

Sin instalar nada: el repo trae dos archivos extra que levantan el motor
junto con la app y la conectan automáticamente. Elegí el comando según el
motor que quieras:

```bash
# PostgreSQL:
docker compose -f docker-compose.yml -f docker-compose.postgres.yml up -d --build

# MySQL / MariaDB:
docker compose -f docker-compose.yml -f docker-compose.mysql.yml up -d --build
```

Los datos del motor quedan en sus propios volúmenes (`pg_data` /
`mysql_data`). **Cambiá la clave por defecto** (`cambiame`) antes de salir a
producción con las variables `POSTGRES_PASSWORD` / `MYSQL_PASSWORD`.

### 4. Opción 3 — ya tenés tu propio motor (en otro servidor o un host)

Abrí `docker-compose.yml` con un editor y cambiá **una línea**. El detalle
exacto —qué línea y por qué valor— está en la sección
**"Motor de base de datos a elección"**.

### Portainer

Si administrás tus contenedores con **Portainer**, importá `docker-compose.yml`
como *Stack*. Para usar un motor incluido, pegá el contenido del override
elegido (`docker-compose.postgres.yml` / `docker-compose.mysql.yml`) al final
del mismo archivo del stack. Portainer te muestra logs, estado del
healthcheck y los volúmenes.

---

## Usar la app (modo web)

La misma app corre como **servidor web**: una interfaz en el navegador para
usar desde la PC del taller, cualquier equipo de la red (LAN) y el celular
cuando vas a retirar un equipo o a un domicilio (con impresión de tickets en
impresora térmica).

### Cómo entrar

| Desde | URL |
|---|---|
| La PC donde corre la app | `http://localhost:8080` |
| Otros equipos de la **misma red** | `http://IP-de-esa-PC:8080` (en Windows mirá con `ipconfig`; en Linux `ip a` — aceptá el aviso del firewall) |
| **Desde afuera** (sin VPN) | túnel — ver abajo |

> El puerto por defecto es **8080**. Si corre en Docker, es el mismo
> (`8080:8080` en el compose).

### Login y token opcional

La web **siempre pide login** (usuario **admin** y la clave que definiste en
la primera configuración). Si además vas a exponerla por internet, activá un
**token de instalación** como llave maestra:

- **Python directo:** `python main.py --web --token MI-TOKEN-SECRETO`
- **Docker:** definí la variable `ITN_TOKEN` (ya está prevista en
  `docker-compose.yml`) antes de levantar.

El login (usuario/clave) sigue funcionando igual; el token es una vía
alternativa para acceso externo.

### Desde internet sin VPN (Cloudflare Tunnel)

Gratis y sin abrir puertos en el router. En la máquina donde corre la app:

1. Instalá `cloudflared` (https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/).
2. Corré, apuntando al servidor de la app:
   ```bash
   cloudflared tunnel --url http://localhost:8080
   ```
3. Te da una URL `https://algo.trycloudflare.com`: abrila desde cualquier
   lugar con internet, en el celular del técnico que hace el domicilio.

> El dominio es temporal en modo prueba. Para una URL fija, creá un túnel con
> nombre y (opcional) un dominio barato. En el panel de Cloudflare podés
> además pedir **código por email** antes de entrar (Cloudflare Access, gratis
> hasta ~50 usuarios): indispensable porque por esa URL circulan nombres,
> teléfonos y direcciones de clientes.

### Impresión de tickets (impresora térmica)

Desde una **orden**: botones **Ticket 80 mm** (térmicas de escritorio) y
**Ticket 58 mm** (posnet y mini impresoras portátiles) → se abre el ticket en
blanco y negro a ese ancho → botón Imprimir (o Ctrl+P) apuntando a la térmica.
Desde **Retiros y entregas**: botón de impresora por movimiento (80 y 58 mm)
— ideal para imprimir el ticket en el lugar del retiro/domicilio.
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
instalado o porque querés uno incluido en Docker), **cambiás una línea** en el
archivo `docker-compose.yml` — o una variable al arrancar, si usás Python
directo — y listo.

La variable que decide el motor es **`ITN_DB`** (o su alias `DATABASE_URL`):

| Valor de `ITN_DB` | Motor que usa | ¿Qué hay que instalar? |
|---|---|---|
| (vacío) o una ruta como `/app/data/itn.db` | **SQLite** (por defecto) | Nada |
| `postgres://usuario:clave@host:5432/tecnicoapp` | **PostgreSQL** | El motor (o usar el compose incluido) |
| `mysql://usuario:clave@host:3306/tecnicoapp` | **MySQL / MariaDB** | El motor (o usar el compose incluido) |

> La clave de conexión va dentro de la URL, así que no puede contener los
> caracteres `@` `:` `/` `%` (no se escapan). Si necesitás una clave rara,
> usá una simple y configurala directo en el motor.

### En Docker: cambiá una línea en `docker-compose.yml`

Abrí el archivo con un editor de texto y buscá la línea del motor (dentro de
`environment`):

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
> misma máquina, o el nombre/IP del servidor de base de datos. Si el motor
> corre **dentro de otro contenedor** del mismo compose, usá el nombre del
> servicio (como hacen los overrides incluidos).

### En Python directo: definí la variable al arrancar

La misma regla aplica: no cambiás nada → SQLite. Para usar otro motor, definí
la variable antes del comando:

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

- **SQLite:** copiá el volumen (`tecnicoapp_data`) o la carpeta `data/`. La
  app además respalda sola al salir (`data/backups/`, conserva los últimos 10).
- **PostgreSQL / MySQL:** la app usa `pg_dump` / `mysqldump` para los
  respaldos automáticos (`.zip` descargable desde Datos).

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

## Repuestos, insumos y proveedores

Al crear una **orden**, cada ítem puede marcarse como **Servicio**, **Repuesto**
o **Insumo** (pasta/pad térmico, por ejemplo), y si es repuesto/insumo:

- **En taller** → sale del inventario local (descuenta stock si el ítem lo
  tiene controlado).
- **A pedir (proveedor)** → se pide afuera: no bloquea la orden por falta de
  stock, no descuenta inventario, y en el ticket figura «→ pedir» con el
  proveedor.

La lista de proveedores (arranca con **Mercadolibre**) se administra en
**Lista de precios → Proveedores**; el campo proveedor de cada ítem elige de
esa lista. Los ítems con stock 0 en la lista de precios arrancan directo
como «a pedir» al agregarlos a una orden.

## Datos y privacidad

- Base SQLite: `data/itn.db` (nunca se sube al repo).
- Respaldos automáticos al salir: `data/backups/` (conserva los últimos 10).
- Recibos: `data/recibos/` · Exportación CSV: `data/export/`.
- **Knowledge base y clientes:** cada cliente de la base tiene su propia
  carpeta `C-0001 — Nombre` en la raíz de la Knowledge base, creada sola.
  Si renombrás un cliente, su carpeta se renombra; si lo borrás, se borra.
  Las carpetas de cliente no se renombran ni se borran a mano desde la web.

## Hoja de ruta

- Importar clientes desde CSV (como ya se hace con los precios).
- Automatizar el túnel de Cloudflare para exposición externa (hoy se crea a
  mano, ver **"Usar la app (modo web)"**).

## Contribuir

¿Encontraste un bug o querés una función? Abrí un *issue* en GitHub.
La app es FOSS bajo licencia **GPL-3.0**: usala, modificala y compartila,
pero las versiones modificadas tienen que seguir siendo de código abierto.

---

Hecho con esfuerzo por ITN · Informatizá tu negocio · Buenos Aires
