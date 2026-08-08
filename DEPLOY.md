# Despliegue en servidor casero (Docker + nginx-proxy-manager)

Guía paso a paso para dejar Tecnicoapp **accesible desde internet con tu propio
dominio y HTTPS**, corriendo en un servidor casero con Docker. Es el "Camino B
del README" llevado a producción: la app en un contenedor, un **proxy inverso
(nginx-proxy-manager)** por delante y certificado **Let's Encrypt** automático.

> Esta guía es la que se usó para el despliegue real de referencia:
> `https://tec-app.itn.com.ar` en un servidor Ubuntu 24.04 casero.

---

## Arquitectura

```
                internet                     LAN
┌───────────┐  80/443   ┌───────────────┐   ┌────────────────────────────┐
│ Cualquier │ ────────► │    Router     │ ─►│  prometheus (Ubuntu)       │
│ dispositivo│ (DNS)     │ (reenvío de   │   │  ├── npm (proxy inverso)   │
└───────────┘           │  puertos)     │   │  │   :80 :81 :443           │
                        └───────────────┘   │  └──► tecnicoapp :8080      │
                                            │      volumen tecnicoapp_data│
                                            └────────────────────────────┘
```

- **npm** (nginx-proxy-manager) recibe todo el tráfico de internet y lo
  reenvía al contenedor de la app según el dominio.
- Los datos quedan en el **volumen Docker** `tecnicoapp_data` (SQLite por
  defecto): sobreviven reinicios y actualizaciones.

---

## 1. Requisitos

| Requisito | Detalle |
|---|---|
| Servidor con Linux | Ubuntu 24.04 (como esta guía), Debian o similar |
| Docker + Compose | `sudo apt install docker.io docker-compose-v2` |
| **nginx-proxy-manager** | Corriendo en el servidor, con los puertos 80/81/443 publicados (ver paso 5) |
| Un dominio | o subdominio, con acceso al DNS (o un DDNS tipo `duckdns.org`) |
| Firewall del servidor (si usás `ufw`) | abrí 22, 80 y 443: `sudo ufw allow 22,80,443/tcp` |
| Router con reenvío de puertos | TCP 80 y 443 hacia el servidor (paso 4) |

Si todavía no tenés npm, levantalo con Docker (una sola vez):

```bash
sudo docker run -d --name npm \
  -p 80:80 -p 81:81 -p 443:443 \
  -v npm_data:/data -v npm_letsencrypt:/etc/letsencrypt \
  --restart unless-stopped \
  jc21/nginx-proxy-manager:latest
```

> La app en sí corre en el puerto **8080**; npm lo alcanza por `IP-del-servidor:8080`.

---

## 2. Preparar el servidor: usuario y acceso SSH

Creá un usuario dedicado (nunca operes como `root`) y agregalo al grupo
`docker` para que pueda administrar contenedores:

```bash
sudo adduser deploy
sudo usermod -aG docker deploy
```

Desde tu PC, generá una **clave SSH** (solo la parte pública viaja al
servidor — la privada nunca sale de tu PC):

```bash
ssh-keygen -t ed25519 -f ~/.ssh/servidor_casero -N "" -C "mi-servidor"
cat ~/.ssh/servidor_casero.pub   # copiá esta línea
```

En el servidor, autorizala para el usuario `deploy`:

```bash
sudo su - deploy
mkdir -p ~/.ssh && chmod 700 ~/.ssh
echo "ssh-ed25519 AAAA... (la línea que copiaste)" >> ~/.ssh/authorized_keys
chmod 600 ~/.ssh/authorized_keys
```

Y en tu PC, configurá un alias para no tipear IP cada vez
(`~/.ssh/config`):

```
Host servidor-casero
  HostName 192.168.100.22        # ← la IP de tu servidor
  User deploy
  IdentityFile ~/.ssh/servidor_casero
```

Probalo: `ssh servidor-casero "docker --version && docker compose version"`.

> **Seguridad:** si querés cerrar el acceso por contraseña (solo llaves),
> en el servidor: `sudo nano /etc/ssh/sshd_config` → `PasswordAuthentication no`
> → `sudo systemctl restart ssh`. Recomendado si el servidor mira a internet.

---

## 3. DNS: apuntá tu subdominio al servidor

En el panel de tu registrador (o en Cloudflare / DDNS), creá un registro **A**:

| Tipo | Nombre | Valor |
|---|---|---|
| A | `tec-app` (o el subdominio que quieras) | la **IP pública** de tu servidor |

Verificá que quedó propagado (desde el servidor):

```bash
getent hosts tec-app.tudominio.com
# → 203.0.113.10  tec-app.tudominio.com   (tu IP pública)
```

> No sabés tu IP pública? `curl -4 ifconfig.me` desde el servidor.
> La IP pública y la del DNS tienen que **coincidir** exactamente.

---

## 4. Router: reenviá los puertos 80 y 443

Entrá al panel de tu router (suele ser `192.168.100.1` o `192.168.0.1`) y
creá dos reglas de **reenvío de puertos** (Port Forwarding / Virtual Server):

| Protocolo | Puerto externo | Puerto interno | IP destino |
|---|---|---|---|
| TCP | 80 | 80 | la IP local del servidor (ej: `192.168.100.22`) |
| TCP | 443 | 443 | la IP local del servidor |

**Verificación externa real** (no desde tu red — el "hairpin" del router
puede mentir). Desde un dispositivo con **datos móviles** (WiFi apagado)
abrís `http://tu-dominio` y tenés que ver algo, aunque sea la página por
defecto del proxy. O probá con un servicio externo de chequeo de puertos.

> ⚠️ **CGNAT:** si tu proveedor te da IP compartida, el reenvío no va a
> funcionar. Señal de alerta: el puerto 80 responde en tu red pero no desde
> afuera. Solución: pedí IP pública fija o usá un túnel (Cloudflare Tunnel,
> ver README).

---

## 5. Instalá la app en el servidor

Cloná el repo, creá el archivo de entorno con un **token aleatorio** y
levantá:

```bash
mkdir -p ~/apps && cd ~/apps
git clone https://github.com/Re1M0n/itn-tecnicoapp.git
cd itn-tecnicoapp

# Token de instalación (llave maestra para acceso externo):
echo "ITN_TOKEN=$(openssl rand -hex 24)" > .env

docker compose up -d --build
```

El primer build tarda unos minutos (compila el frontend con Node e instala
Python). Cuando termine:

```bash
docker compose ps
# → tecnicoapp   Up (healthy)
```

Verificá que la API responda:

```bash
curl -s http://localhost:8080/api/auth
# → {"autenticado":false,"setup_pendiente":true,...}
```

> El `.env` contiene el token y no debe subirse al repo (está en
> `.gitignore`). Datos y respaldos van al volumen `tecnicoapp_data`.

---

## 6. Proxy inverso: creá el host en nginx-proxy-manager

1. Entrá al panel de npm: `http://IP-del-servidor:81` (login por defecto
   `admin@example.com` / `changeme` — **cambialo**).
2. **Hosts → Proxy Hosts → Add Proxy Host**.
3. Pestaña **Details**:

   | Campo | Valor |
   |---|---|
   | Domain Names | `tec-app.tudominio.com` |
   | Forward Hostname / IP | la IP local del servidor (ej: `192.168.100.22`) |
   | Forward Port | `8080` |
   | Block Common Exploits | ✅ activado |
   | WebSockets Support | ✅ activado |

4. Pestaña **SSL**:
   - **SSL Certificate:** *Request a new SSL Certificate*
   - **Force SSL** ✅ · **HTTP/2 Support** ✅
   - Email real (lo usa Let's Encrypt) y aceptá los términos.
5. **Save** — npm emite el certificado solo (~30 segundos).

---

## 7. Verificación final

Desde un dispositivo **fuera de tu red** (datos móviles):

| Prueba | Resultado esperado |
|---|---|
| `https://tec-app.tudominio.com` | El login de Tecnicoapp, con candado ✅ |
| `http://tec-app.tudominio.com` | Redirige solo a HTTPS |

La primera vez que entres con `admin` / `$1234$` te aparece la pantalla de
**primera configuración**: cambiá la clave, poné el nombre de tu negocio,
teléfono y logo. **No dejes la clave de fábrica en producción.**

Para revisar el certificado: `echo | openssl s_client -servername
tec-app.tudominio.com -connect 127.0.0.1:443 2>/dev/null | openssl x509
-noout -subject -issuer -dates` (npm renueva solo antes de expirar).

---

## 8. Actualizar la app

```bash
cd ~/apps/itn-tecnicoapp
git pull
docker compose up -d --build
```

Los datos no se tocan (viven en el volumen). También podés administrar todo
desde **Portainer** (`:9000`): logs, reinicios, stacks y actualizaciones.

---

## 9. Respaldos

Lo mínimo que respaldar es el volumen `tecnicoapp_data`:

```bash
docker run --rm -v tecnicoapp_data:/data -v $(pwd):/backup \
  alpine tar czf /backup/tecnicoapp-$(date +%F).tar.gz -C /data .
```

Dentro de la app, **Datos → Respaldos** también genera `.zip` descargables
(automáticos al salir, conserva los últimos 10). Para un servidor de verdad,
programá la copia con `cron` y mandala a otro disco o a la nube.

---

## 10. Problemas frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| En `http://` se ve "Default Site" de npm | El proxy host no existe para ese dominio | Crear el host (paso 6) |
| `ERR_SSL_UNRECOGNIZED_NAME_ALERT` en HTTPS | No hay certificado para ese dominio | Pedir el certificado en la pestaña SSL |
| `502 Bad Gateway` | La app no responde en el puerto configurado | `docker compose ps` y verificá el puerto del Forward (8080) |
| No carga desde afuera pero sí en tu red | DNS no propagado, CGNAT o puertos no reenviados | Pasos 3 y 4 + prueba con datos móviles |
| La IP cambia y deja de andar | IP pública dinámica | Usá DDNS (`duckdns.org`) y actualizá el DNS |

---

## 11. Activar el modo SaaS (multi-tenant)

El modo SaaS está **activo solo si definís la clave del superadmin**
(`ITN_SUPERADMIN_CLAVE`). Sin ella la app sigue siendo una instalación
única (standalone) — el código ya viaja en la imagen, así que activarlo es
solo configuración + infraestructura. Al activarlo:

- El **dominio raíz** pasa a ser el **panel del superadmin** (login propio).
- Cada negocio entra por su URL propia: `https://<slug>.<dominio>`, con su
  **base SQLite separada** (`/app/data/tenants/<slug>/itn.db`).
- El superadmin crea/edita negocios, registra pagos, manda recordatorios y
  ve métricas totales; los datos internos de cada negocio son privados.

### Checklist de activación

**1. Variables en el servidor.** Agregá al `.env` (junto a `ITN_TOKEN`):

```bash
ITN_SUPERADMIN=superadmin
ITN_SUPERADMIN_CLAVE=<clave-fuerte-al-azar>   # openssl rand -hex 24
ITN_DOMAIN=tec-app.itn.com.ar
```

Y pasalas al contenedor en `docker-compose.yml` (sección `environment:`):

```yaml
      # Modo SaaS (multi-tenant): activo si ITN_SUPERADMIN_CLAVE no está vacía.
      - ITN_SUPERADMIN=${ITN_SUPERADMIN:-superadmin}
      - ITN_SUPERADMIN_CLAVE=${ITN_SUPERADMIN_CLAVE:-}
      - ITN_DOMAIN=${ITN_DOMAIN:-tec-app.itn.com.ar}
```

Recreá el contenedor: `docker compose up -d`.

**2. DNS wildcard.** En tu registrador/DDNS, un registro **A wildcard** para
que TODOS los subdominios apunten al servidor:

| Tipo | Nombre | Valor |
|---|---|---|
| A | `*.tec-app` | la **IP pública** de tu servidor |

> Sin wildcard podés probar con un solo subdominio (creá el registro A para
> ese slug puntual, ej. `gremio.tec-app`).

**3. nginx-proxy-manager.** Creá un proxy host para el wildcard:

- **Domain Names:** `*.tec-app.itn.com.ar` (y `tec-app.itn.com.ar` para el panel)
- **Forward Hostname / IP:** IP local del servidor · **Forward Port:** `8080`
- **Block Common Exploits** ✅ · **WebSockets Support** ✅
- **SSL:** certificado Let's Encrypt **wildcard** (DNS challenge) o por
  subdominio · **Force SSL** ✅ · **HTTP/2** ✅

**4. Migrar el negocio existente** (si ya hay una instalación standalone
con datos, ej. `GREMIO DE CHANTAS`):

1. Respaldá el volumen primero (paso 9).
2. Con el SaaS activo, entrá al panel (`https://tec-app.itn.com.ar`) y creá
   el negocio con el slug deseado — se crea `data/tenants/<slug>/itn.db` nueva.
3. Detené el contenedor (`docker compose stop`) y **reemplazá la base nueva
   por la existente**: `mv /app/data/itn.db /app/data/tenants/<slug>/itn.db`
   (mové también `logo.png` y `backups/` si existen).
4. Arrancá (`docker compose start`). El negocio conserva su clave, nombre,
   clientes, órdenes y respaldos — entra por `https://<slug>.tec-app.itn.com.ar`.

**5. Verificación post-activación:**

- `https://tec-app.itn.com.ar` → login del **panel superadmin** (no el de la app).
- Login de superadmin → crear un negocio de prueba → aparece con su URL.
- Entrar por `https://<slug>.tec-app.itn.com.ar` con la clave del negocio →
  la app normal de ese negocio, con SUS datos (0 clientes si es nuevo).
- **Aislamiento:** un segundo negocio no ve los clientes del primero, y la
  sesión de uno no funciona en el subdominio del otro (401).
- En el panel: **Seguridad** muestra HTTPS en verde (detrás del proxy) y
  cualquier negocio con clave por defecto/débil marcado en rojo/ámbar.

> ⚠️ **Riesgo al activar:** sin los pasos 2-4, el dominio raíz pasa a ser el
> panel y un negocio standalone existente quedaría sin URL de acceso. Hacé
> primero la migración (paso 4) o probá en un contenedor aparte con la misma
> imagen antes de tocar producción.

---

## 12. Cobrar las mensualidades con MercadoPago (modo SaaS)

El cobro online es opcional y **se configura desde el panel** (botón
**Cobranza**), no por variables de entorno: el panel guarda el **access token**
en su propia base y **nunca lo expone** (solo muestra los últimos 4 caracteres).
Con MercadoPago configurado, cada negocio puede pagar con su **link de pago**
propio (desde la pantalla "Cuenta bloqueada" o "Mi cuenta") y el cobro se
registra **solo**, sin intervención del superadmin:

```
negocio paga en MercadoPago
        │  (link de pago por su deuda)
        ▼
MercadoPago avisa al webhook (POST) ──► app consulta el pago real
        ▼                                      │
app registra el cobro · reactiva el negocio · comprobante PDF por email
        · recordatorio "Pago recibido por MercadoPago" en su historial
```

### 12.1 Requisito: URL pública

El webhook necesita que la app sea **alcanzable desde internet** en la URL
`https://<dominio>/api/pagos/mercadopago/notificacion`. Esto ya queda resuelto
con los pasos 3 (DNS), 4 (router) y 6 (proxy) de esta guía: el tráfico entra por
nginx-proxy-manager y llega al contenedor. **Sin URL pública MercadoPago no
puede avisar los cobros** (el link de pago sí se genera, pero el cobro quedaría
sin registrar).

> La URL exacta del webhook se muestra con botón **Copiar** en el modal
> **Cobranza** del panel, lista para pegar en MercadoPago.

### 12.2 Conseguir las credenciales de prueba

1. Entrá a <https://www.mercadopago.com.ar/developers> con tu cuenta.
2. En **Credenciales de prueba** copiá el **access token** (`TEST-…`) y la
   **public key** (`TEST-…`) de la cuenta de pruebas.
3. En **Usuarios de prueba** creá (o usá) un **vendedor** y un **comprador** de
   prueba.
4. Tarjetas de prueba para Argentina (CVV `123`, vencimiento futuro):

   | Marca | Número |
   |---|---|
   | Mastercard | `5031 7557 3453 0604` |
   | Visa | `4509 9535 6623 3704` |
   | American Express | `3711 8030 3257 5206` |

### 12.3 Configurar el token y el webhook

1. Entrá al panel (`https://<dominio>`) → **Cobranza** → **MercadoPago**.
2. Pegá el **access token de prueba** → **Guardar**.
3. En MercadoPago (**Developers → Webhooks**) pegá la **URL del webhook**
   (botón Copiar del modal) y guardá.
4. Verificá en el panel: **Seguridad** debe mostrar en verde **"MercadoPago:
   Token configurado y webhook accesible."** (el panel autochequea que el
   endpoint responda).

> ⚙️ **Cada instalación configura sus propias credenciales.** El access token
> (y la public key) se guardan en la base del panel de esa instalación y
> **no viajan en el código ni en el repositorio** — el código solo sabe leer
> el token configurado. Por eso es el **primer arranque** de cada instalación
> el momento de pegarlo: hasta que no se configura la cobranza (MercadoPago
> **o** transferencia), el panel no deja crear negocios (ver 12.1 y el banner
> "Primer paso" del panel). Si vendés la app, cada cliente hace este paso con
> **su** cuenta de MercadoPago.

### 12.4 Probar de punta a punta (sandbox)

1. Creá un negocio de prueba con **precio mensual** (o usá uno existente).
2. Botón **Cobrar** en su fila (o el link de pago del propio negocio) → abre el
   **checkout de prueba** de MercadoPago por el monto de la deuda.
3. Pagá con la **tarjeta de prueba** y los datos del **comprador de prueba**.
4. Al confirmarse, el webhook registra el cobro **solo**. Verificás:
   - El negocio queda **al día** (deuda baja / "Activo").
   - Su historial: **1 pago** y **1 recordatorio** "Pago recibido por
     MercadoPago" con el comprobante.
   - En la **Auditoría** del panel, el evento de pago automático.
   - El **comprobante PDF** llega por email si el negocio tiene email y hay
     **SMTP** configurado (`ITN_SMTP_HOST`/`ITN_SMTP_PUERTO`/`ITN_SMTP_USUARIO`/
     `ITN_SMTP_CLAVE` y `ITN_SMTP_DESDE`).

> Reproducible con el script `_e2e_mp.sh` del repo (ver 12.5): genera el link
> real, crea el pago con la tarjeta de prueba por API y verifica todo solo.

### 12.5 Script de prueba automatizado

```bash
# con las credenciales de prueba de tu cuenta de desarrollador:
ITN_MP_TEST_TOKEN=TEST-… ITN_MP_TEST_PUBLIC_KEY=TEST-… bash _e2e_mp.sh
```

El script levanta un servidor local, configura el token en Cobranza, crea un
negocio de prueba con deuda, genera el **link de pago real** contra el sandbox
de MercadoPago y crea el **pago con la tarjeta de prueba por API**; entrega la
notificación al webhook local y verifica que el cobro se registre solo (pago +
reactivación + recordatorio). Si preferís pagar a mano, usá `--manual`: imprime
el link y espera a que pagues en el checkout de prueba.

### 12.6 Pasar a cobrar de verdad (producción)

1. En MercadoPago cambiá la cuenta a **producción** y copiá el **access token
   productivo** (`APP_USR-…`) y la public key productiva.
2. Pegá el token productivo en **Cobranza** (reemplaza al de prueba).
3. En **Webhooks** de MercadoPago verificá que la URL siga siendo la pública.
4. Probá con una tarjeta real por un monto chico antes de avisar a los clientes.

> ⚠️ El token de prueba y el productivo conviven en el mismo panel de
> MercadoPago; **no mezcles cuentas**: los cobros de prueba quedan en el
> historial del negocio igual que los reales.

---

## Referencia: despliegue real

El primer despliegue en producción de esta guía:

- **Servidor:** `prometheus` — Ubuntu 24.04 LTS, Docker 29, Compose v5
- **URL:** https://tec-app.itn.com.ar
- **Proxy:** nginx-proxy-manager con certificado Let's Encrypt
- **Base:** SQLite en el volumen `tecnicoapp_data` (motor a elección, ver README)

---

Hecho con esfuerzo por ITN · Informatizá tu negocio · Buenos Aires
