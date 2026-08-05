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

## Referencia: despliegue real

El primer despliegue en producción de esta guía:

- **Servidor:** `prometheus` — Ubuntu 24.04 LTS, Docker 29, Compose v5
- **URL:** https://tec-app.itn.com.ar
- **Proxy:** nginx-proxy-manager con certificado Let's Encrypt
- **Base:** SQLite en el volumen `tecnicoapp_data` (motor a elección, ver README)

---

Hecho con esfuerzo por ITN · Informatizá tu negocio · Buenos Aires
