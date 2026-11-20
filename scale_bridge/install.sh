#!/usr/bin/env bash
# Instalador del puente de la báscula en Linux (idempotente).
# Uso: sudo ./install.sh [--origins https://odoo.empresa.es] [--serial /dev/bascula]
#                        [--http-port 8765] [--prefix /opt/scale_bridge] [--user bascula]
#                        [--no-systemd] [--no-user] [--no-udev]
set -euo pipefail

PREFIX=/opt/scale_bridge; SVC_USER=bascula; ORIGINS=""; SERIAL=/dev/ttyUSB0; HTTP_PORT=8765
SYSTEMD=1; MAKE_USER=1; UDEV=1
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

usage() { sed -n '2,5p' "$0"; exit "${1:-0}"; }
while [[ $# -gt 0 ]]; do
  case "$1" in
    --origins) ORIGINS="$2"; shift 2;;
    --serial) SERIAL="$2"; shift 2;;
    --http-port) HTTP_PORT="$2"; shift 2;;
    --prefix) PREFIX="$2"; shift 2;;
    --user) SVC_USER="$2"; shift 2;;
    --no-systemd) SYSTEMD=0; shift;;
    --no-user) MAKE_USER=0; shift;;
    --no-udev) UDEV=0; shift;;
    -h|--help) usage 0;;
    *) echo "Opción desconocida: $1" >&2; usage 1 >&2;;
  esac
done

need_root() { [[ $EUID -eq 0 ]] || { echo "Ejecuta con sudo (se necesita root para $1)." >&2; exit 1; }; }
[[ $SYSTEMD -eq 1 || $MAKE_USER -eq 1 || $UDEV -eq 1 ]] && need_root "systemd/usuario/udev (o usa --no-systemd --no-user --no-udev)"
command -v python3 >/dev/null || { echo "Falta python3" >&2; exit 1; }
[[ -n "$ORIGINS" ]] || echo "AVISO: sin --origins el navegador no podrá leer el puente (CORS). Edita $PREFIX/.env después."

echo ">> Copiando ficheros a $PREFIX"
mkdir -p "$PREFIX"
install -m 0644 "$SRC/scale_bridge.py" "$SRC/requirements.txt" "$PREFIX/"

if [[ $MAKE_USER -eq 1 ]] && ! id "$SVC_USER" >/dev/null 2>&1; then
  echo ">> Creando usuario $SVC_USER (grupo dialout)"
  useradd -r -s /usr/sbin/nologin -G dialout "$SVC_USER"
elif [[ $MAKE_USER -eq 1 ]]; then
  usermod -aG dialout "$SVC_USER"
fi

echo ">> Entorno virtual y dependencias"
python3 -m venv "$PREFIX/venv"
"$PREFIX/venv/bin/pip" install -q -r "$PREFIX/requirements.txt"

if [[ ! -f "$PREFIX/.env" ]]; then
  echo ">> Creando $PREFIX/.env"
  sed -e "s#^SCALE_SERIAL_PORT=.*#SCALE_SERIAL_PORT=$SERIAL#" \
      -e "s#^SCALE_HTTP_PORT=.*#SCALE_HTTP_PORT=$HTTP_PORT#" \
      -e "s#^SCALE_ALLOWED_ORIGINS=.*#SCALE_ALLOWED_ORIGINS=$ORIGINS#" \
      "$SRC/.env.example" > "$PREFIX/.env"
else
  echo ">> $PREFIX/.env ya existe: no se toca"
fi
if id "$SVC_USER" >/dev/null 2>&1; then chown -R "$SVC_USER": "$PREFIX"; fi

if [[ $UDEV -eq 1 ]]; then
  echo ">> Regla udev (/dev/bascula)"
  install -m 0644 "$SRC/99-bascula.rules" /etc/udev/rules.d/99-bascula.rules
  udevadm control --reload-rules && udevadm trigger --subsystem-match=tty || true
fi

if [[ $SYSTEMD -eq 1 ]]; then
  echo ">> Servicio systemd"
  sed -e "s#^User=.*#User=$SVC_USER#" \
      -e "s#/opt/scale_bridge#$PREFIX#g" \
      "$SRC/scale-bridge.service" > /etc/systemd/system/scale-bridge.service
  systemctl daemon-reload
  systemctl enable --now scale-bridge
  sleep 2
  systemctl --no-pager --lines=5 status scale-bridge || true
fi

echo ">> Hecho. Comprueba:  curl http://127.0.0.1:$HTTP_PORT/salud"
