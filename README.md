<p align="center">
  <img src="assets/banner.svg" alt="SCL — Bots &amp; automatización" width="700"/>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/language-python-bd5622?style=flat-square" alt="Python"/>
  <img src="https://img.shields.io/badge/maintainer-christian__nilo-8b949e?style=flat-square" alt="maintainer"/>
  <img src="https://img.shields.io/badge/brand-SCL__San__Enrique-58a6ff?style=flat-square" alt="brand"/>
  <img src="https://img.shields.io/badge/license-MIT-green?style=flat-square" alt="MIT"/>
</p>

*Monorepo de automatización y administración para servidores de juego sobre **Pterodactyl** (Killing Floor 2, Cobblemon, PaperMC, Mordhau, Enshrouded, Palworld, Valheim, Zomboid, etc.), con bot interactivo de Telegram, monitoreo en tiempo real con IA local y defensas de red con nftables.*

---

## 🚀 Arquitectura y Componentes

### 1. Bot Comunitario & Moderación (`bot.py`)
Bot principal de Telegram (`scl-bot.service`) para jugadores y administradores:
- **Públicos:** `/status` (estado en vivo y jugadores), `/connect` (instrucciones de conexión), `/ranking` (top jugadores del día o por juego), `/novedades` y `/changelog`.
- **Administración General:** `/whitelist` o `/wl` (gestión de whitelist Minecraft PaperMC), `/report` (resumen diario on-demand), `/pareto` (análisis de RAM/disco), `/paises` (geolocalización de IPs).
- **Moderación en vivo de Killing Floor 2:**
  - `/kf2jug [srv]` — Lista jugadores en línea y sus identificadores internos.
  - `/kf2mute <jugador> [srv]` — Mutea el chat de texto de un jugador tóxico vía WebAdmin.
  - `/kf2kick <jugador> [srv]` — Expulsa al jugador del servidor en tiempo real.
  - `/kf2ban <steamid64> [srv]` — Pide confirmación interactiva con botón antes de registrar el baneo permanente.
  - `/kf2bans [srv]` — Lista la tabla de baneos vigentes.
  - `/kf2say <mensaje> [srv]` — Envía un anuncio oficial al chat dentro de la partida.
  *(El parámetro `srv` acepta `KF2-1` o `KF2-2` indistintamente al principio o al final; por defecto `KF2-1`)*.

### 2. ChatGuard — Vigilante con IA Local (`kf2-chatguard.py` y `kf2-action.py`)
Daemon de monitoreo en tiempo real (`kf2-chatguard.service`):
- **Tail rotativo:** Monitorea continuamente `chats-*.log` detectando cambios de mapa y reinicios.
- **Doble umbral con Decisor LLM:** 
  - Filtro léxico preliminar de alta sensibilidad.
  - Evaluación contextual mediante modelo local en Ollama (`tev1:4b` vía endpoint `/v1/systemone`).
  - **Umbral corroborado (0.50):** ráfagas de insultos o múltiples autores.
  - **Umbral aislado (0.75):** expresiones aisladas para evitar falsos positivos por bromas internas.
- **KICKWATCH:** Detección de abuso de votaciones de kick entre jugadores coordinados.
- **Marcha blanca segura (`CHATGUARD_SHADOW=1`):** Audita en `reports/chatguard-audit.jsonl` y envía alertas a Telegram sin sancionar automáticamente hasta confirmación del administrador.

### 3. Monitoreo e Infraestructura
- **`daily-summary.py`:** Cron matinal (06:10) que genera reportes de actividad, consulta GeoLite2 para clasificar jugadores por país y audita versiones de los servidores.
- **`ip-monitor.py`:** Monitor de IP pública dinámica que actualiza configuraciones y reinicia servidores afectados vía la API de Wings (Pterodactyl).
- **`kf2-promo.py`:** Daemon que saluda a nuevos jugadores y promociona la comunidad en el chat del juego.
- **`vigia-dns/`:** Monitor de salud DNS local (Pi-hole FTL, resolutores y upstream) con notificaciones a prueba de fallos de red.
- **`geo-filter/`:** Reglas `nftables` (tabla `geogame`) para limitar el tráfico entrante a regiones geográficas específicas en los puertos de juego.

---

## 🛠️ Puesta en Marcha (Quick Start)

### Requisitos
- Linux (probado en Ubuntu 24.04 LTS).
- Python 3.10+ (con entorno virtual recomendado).
- Servidores de juego administrados con Pterodactyl o accesibles localmente.

### 1. Clonar e Instalar Dependencias
```bash
git clone https://github.com/Christiannilo/scl-bot.git /opt/scl-bot
cd /opt/scl-bot
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
```

### 2. Configurar Variables de Entorno
Copia la plantilla de ejemplo y ajusta tus credenciales:
```bash
cp .env.example /root/.scl-bot.env
chmod 600 /root/.scl-bot.env
nano /root/.scl-bot.env
```
*Revisa la tabla de variables de entorno abajo para los detalles de cada campo.*

### 3. Instalar Unidades systemd
Las unidades preconfiguradas se encuentran en la carpeta `systemd/`:
```bash
sudo cp systemd/scl-bot.service /etc/systemd/system/
sudo cp systemd/kf2-chatguard.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now scl-bot kf2-chatguard
```

Verificar estado:
```bash
systemctl status scl-bot kf2-chatguard
```

---

## ⚙️ Variables de Entorno

| Variable | Descripción | Obligatorio |
|---|---|:---:|
| `SCL_BOT_TOKEN` | Token del bot de Telegram entregado por @BotFather | Sí |
| `SCL_ALERT_CHAT` | Chat ID numérico donde se reciben las alertas críticas | Sí |
| `SCL_ADMINS` | IDs numéricos autorizados para ejecutar comandos de moderación | Sí |
| `SCL_ALLOWED_CHATS` | Lista de chats donde el bot interactúa | No |
| `WINGS_TOKEN` | Token de acceso a la API del nodo Pterodactyl (Wings) | Para IP monitor |
| `KF2_ADMIN_PW` | Contraseña administrativa del WebAdmin de Killing Floor 2 | Para moderación |
| `CHATGUARD_SHADOW` | `1` para modo sombra (solo alerta) o `0` para sanción automática | Opcional (def: 1) |
| `KF2_GUARD_OLLAMA` | URL del endpoint de inferencia para el decisor LLM | Opcional |
| `KF2_GUARD_DECISOR` | Nombre del modelo local en Ollama (ej. `tev1:4b`) | Opcional |

---

## 🔒 Buenas Prácticas y Privacidad

- **Sin secretos en el repositorio:** Toda credencial, token o ID privado se aísla en `/root/.scl-bot.env`.
- **Datos de terceros excluidos:** Registros de chat de jugadores, bases de datos GeoIP MaxMind (`*.mmdb`), logs de auditoría y archivos `.conf` de WireGuard están ignorados en `.gitignore`.

---

## 📄 Licencia

Este proyecto está bajo la licencia [MIT](LICENSE).

<p align="center">
  <i>Desarrollado y mantenido para la infraestructura de <b>SCL_San_Enrique</b> · Santiago, Chile 🇨🇱</i>
</p>
