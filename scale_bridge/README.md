# scale_bridge — puente local para báscula Baxtran XTI (RS232)

Lee la báscula por puerto serie (TPV0 tipo A, modo continuo, 9600 8N1) y expone el peso por HTTP
**solo en 127.0.0.1**, para que el navegador del usuario (Odoo) lo consulte. Va con el módulo `embutidos_scale_weight`.
Documentación completa: `../embutidos_scale_weight/doc/documentacion_bascula.pdf`.

## Endpoints

| Endpoint | Respuesta |
|---|---|
| `GET /peso` | Última lectura: `{"peso": 0.386, "estable": true, "estado": "A", "timestamp": 1795175305.1, "confirmaciones": 5, "confirmada": true}`. `503` si el puerto está cerrado o no hay datos recientes. |
| `GET /peso/estable?timeout=5` | Espera una lectura **confirmada nueva** y la devuelve. `408` si no llega a tiempo (máx. `SCALE_MAX_WAIT`). |
| `GET /salud` | `{"puerto_abierto": bool, "recibiendo_datos": bool, "ultima_lectura": ts, ...}` |

- `estable`: la letra de estado de la báscula está en `STABLE_STATES` (`A`, `I`; constante en `scale_bridge.py`).
- `confirmada`: hay `SCALE_CONFIRMATIONS` lecturas estables **consecutivas e iguales** (±`SCALE_TOLERANCE` kg). Es lo que exige `/peso/estable`, para no depender solo de la letra de estado (que es una deducción).
- `timestamp`: segundos epoch (UTC).

## Instalación en Linux (recomendada)

```bash
cd scale_bridge
sudo ./install.sh --origins https://odoo.empresa.es --serial /dev/bascula
curl http://127.0.0.1:8765/salud
```

El script (idempotente): copia a `/opt/scale_bridge`, crea el usuario `bascula` (grupo `dialout`), el venv y las
dependencias, genera `.env` (no pisa uno existente), instala la regla udev y la unidad systemd y arranca el servicio.
Opciones: `--http-port`, `--prefix`, `--user`, `--no-systemd`, `--no-user`, `--no-udev`.
Logs: `journalctl -u scale-bridge -f`.

> Probado: la copia, el venv, la generación de `.env` y su no sobrescritura (con `--no-systemd --no-user --no-udev`,
> sin root). **No probado**: creación de usuario, regla udev real y unidad systemd.

### Nombre fijo del puerto (udev)

`99-bascula.rules` crea `/dev/bascula` para el adaptador Prolific `067b:23a3` aunque cambie de puerto USB.
Comprueba tus IDs: `udevadm info -a -n /dev/ttyUSB0 | grep -E "idVendor|idProduct"` y ajusta la regla si difieren.
Con la regla, usa `SCALE_SERIAL_PORT=/dev/bascula`.

## Instalación en Windows (sin probar)

1. Instala Python 3 y copia la carpeta `scale_bridge`.
2. Copia `.env.example` a `.env` y pon `SCALE_SERIAL_PORT=COM3` (el que muestre el Administrador de dispositivos) y el origen de Odoo.
3. Prueba a mano: `windows\run_bridge.bat`.
4. Arranque automático al iniciar sesión: `powershell -ExecutionPolicy Bypass -File windows\install_task.ps1`.

## Configuración (`.env`)

| Variable | Defecto | Descripción |
|---|---|---|
| `SCALE_SERIAL_PORT` | `/dev/ttyUSB0` | Puerto serie |
| `SCALE_BAUDRATE` | `9600` | Baudios |
| `SCALE_HTTP_PORT` | `8765` | Puerto HTTP (127.0.0.1) |
| `SCALE_ALLOWED_ORIGINS` | *(vacío)* | Orígenes de Odoo permitidos en CORS, separados por comas y sin `/` final. `*` = cualquiera. Vacío = ninguno. |
| `SCALE_RECONNECT_SECONDS` | `3` | Espera antes de reintentar abrir el puerto |
| `SCALE_STALE_SECONDS` | `3` | Una lectura más antigua se considera "sin datos" |
| `SCALE_MAX_WAIT` | `60` | Tope del parámetro `timeout` |
| `SCALE_CONFIRMATIONS` | `2` | Lecturas estables consecutivas e iguales para aceptar el peso (1 = solo la letra) |
| `SCALE_TOLERANCE` | `0.0` | Diferencia máxima (kg) para considerar iguales dos lecturas |

Varias básculas/PCs: una instancia del puente por báscula, cada una con su `SCALE_HTTP_PORT`, y la URL de cada
usuario en sus Preferencias de Odoo. Un único proceso con varias básculas **no está soportado**.

## Pruebas

```bash
python3 -m venv venv && venv/bin/pip install -r requirements.txt
venv/bin/python -m unittest test_scale_bridge -v        # 10 pruebas sin hardware
socat -d -d pty,raw,echo=0,link=/tmp/ttyA pty,raw,echo=0,link=/tmp/ttyB &   # puertos virtuales
venv/bin/python simulador.py /tmp/ttyB 1.250 &                               # "báscula"
SCALE_SERIAL_PORT=/tmp/ttyA SCALE_ALLOWED_ORIGINS='*' venv/bin/python scale_bridge.py
curl localhost:8765/peso/estable
```

`simulador.py` repite: cero estable (`I`) → subida inestable (`!`) → peso estable (`A`) → bajada.
Desconexión: mata `socat` y relánzalo; el puente reconecta solo.

## Seguridad

Solo escucha en loopback, pero cualquier web abierta en ese PC podría pedirle el peso si
`SCALE_ALLOWED_ORIGINS=*`. Lista el origen exacto de tu Odoo.
