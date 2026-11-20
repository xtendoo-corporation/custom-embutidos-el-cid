#!/usr/bin/env python3
"""Puente local báscula Baxtran XTI (RS232, TPV0 tipo A continuo) -> HTTP.

Lee el puerto serie en un hilo de fondo, guarda la última lectura y la expone
por HTTP en 127.0.0.1 para que el navegador (Odoo) la consulte.
"""
import asyncio
import logging
import os
import re
import sys
import threading
import time
from pathlib import Path

import serial
from aiohttp import web

_logger = logging.getLogger("scale_bridge")

# Trama: 02 <estado> 20 20 20 <peso> 0d 03   ej.: b"\x02A   0.386\r\x03"
FRAME_RE = re.compile(rb"\x02(.)\s*(-?\d+\.\d+)\r\x03")
# Letras de estado que se consideran peso/cero ESTABLE (deducido, no está en el
# manual). Ajustar aquí si se observan otros códigos.
STABLE_STATES = {"A", "I"}
MAX_BUFFER = 100  # bytes que se conservan entre lecturas para tramas partidas


def load_env_file(path):
    """Carga un .env sencillo (CLAVE=valor) sin pisar variables ya definidas."""
    p = Path(path)
    if not p.is_file():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip("'\""))


class Config:
    def __init__(self):
        env = os.environ.get
        self.serial_port = env("SCALE_SERIAL_PORT", "/dev/ttyUSB0")
        self.baudrate = int(env("SCALE_BAUDRATE", "9600"))
        self.http_port = int(env("SCALE_HTTP_PORT", "8765"))
        self.allowed_origins = [
            o.strip().rstrip("/")
            for o in env("SCALE_ALLOWED_ORIGINS", "").split(",")
            if o.strip()
        ]
        self.reconnect_seconds = float(env("SCALE_RECONNECT_SECONDS", "3"))
        # Una lectura más vieja que esto se considera "sin datos".
        self.stale_seconds = float(env("SCALE_STALE_SECONDS", "3"))
        self.max_wait = float(env("SCALE_MAX_WAIT", "60"))
        # Lecturas estables CONSECUTIVAS e iguales (dentro de la tolerancia, en kg) que hacen
        # falta para dar el peso por bueno. No depende solo de la letra de estado.
        self.confirmations = max(1, int(env("SCALE_CONFIRMATIONS", "2")))
        self.tolerance = float(env("SCALE_TOLERANCE", "0.0"))


class ScaleState:
    """Última lectura + notificación a las peticiones que esperan peso estable."""

    def __init__(self, loop, confirmations=1, tolerance=0.0):
        self.loop = loop
        self.confirmations = confirmations
        self.tolerance = tolerance
        self._streak = 0
        self._streak_weight = None
        self.lock = threading.Lock()
        self.last = None  # dict con la última lectura
        self.port_open = False
        self.last_error = None
        self._waiters = set()  # asyncio.Future

    def set_port(self, is_open, error=None):
        with self.lock:
            self.port_open = is_open
            self.last_error = error
            if not is_open:
                self._streak, self._streak_weight = 0, None

    def publish(self, reading):
        """Llamado desde el hilo lector. Añade `confirmaciones` y `confirmada`."""
        with self.lock:
            if reading["estable"]:
                if (
                    self._streak_weight is not None
                    and abs(reading["peso"] - self._streak_weight) <= self.tolerance + 1e-9
                ):
                    self._streak += 1
                else:
                    self._streak, self._streak_weight = 1, reading["peso"]
            else:
                self._streak, self._streak_weight = 0, None
            reading["confirmaciones"] = self._streak
            reading["confirmada"] = self._streak >= self.confirmations
            self.last = reading
        if reading["confirmada"]:
            self.loop.call_soon_threadsafe(self._wake, reading)

    def _wake(self, reading):  # en el loop asyncio
        for fut in list(self._waiters):
            if not fut.done():
                fut.set_result(reading)

    async def wait_stable(self, timeout):
        fut = self.loop.create_future()
        self._waiters.add(fut)
        try:
            return await asyncio.wait_for(fut, timeout)
        finally:
            self._waiters.discard(fut)

    def snapshot(self):
        with self.lock:
            return dict(self.last) if self.last else None, self.port_open, self.last_error


def parse_frames(buf):
    """Devuelve (lecturas, resto_del_buffer)."""
    readings, end = [], 0
    for m in FRAME_RE.finditer(buf):
        end = m.end()
        estado = m.group(1).decode("latin-1")
        readings.append(
            {
                "peso": float(m.group(2)),
                "estado": estado,
                "estable": estado in STABLE_STATES,
                "timestamp": time.time(),
            }
        )
    return readings, buf[end:][-MAX_BUFFER:]


def reader_loop(cfg, state, stop):
    """Hilo: lee el puerto continuamente; reconecta si se desconecta."""
    while not stop.is_set():
        try:
            _logger.info("Abriendo %s a %s baudios", cfg.serial_port, cfg.baudrate)
            with serial.Serial(
                cfg.serial_port, cfg.baudrate, bytesize=8, parity="N", stopbits=1, timeout=1
            ) as ser:
                state.set_port(True)
                buf = b""
                while not stop.is_set():
                    buf += ser.read(64)
                    readings, buf = parse_frames(buf)
                    for r in readings:
                        state.publish(r)
        except (serial.SerialException, OSError) as exc:
            _logger.warning("Puerto serie no disponible: %s", exc)
            state.set_port(False, str(exc))
        except Exception:  # no dejar morir el hilo por un fallo inesperado
            _logger.exception("Error inesperado en el lector")
            state.set_port(False, "error inesperado")
        stop.wait(cfg.reconnect_seconds)


# ---------------------------------------------------------------- HTTP ----
def json_error(status, message, **extra):
    return web.json_response({"error": message, **extra}, status=status)


@web.middleware
async def cors_middleware(request, handler):
    cfg = request.app["cfg"]
    origin = request.headers.get("Origin")
    allowed = bool(origin) and ("*" in cfg.allowed_origins or origin.rstrip("/") in cfg.allowed_origins)
    if request.method == "OPTIONS":
        response = web.Response(status=204)
    else:
        try:
            response = await handler(request)
        except web.HTTPException as exc:
            response = json_error(exc.status, exc.reason)
    if allowed:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Vary"] = "Origin"
        response.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = request.headers.get(
            "Access-Control-Request-Headers", "*"
        )
        response.headers["Access-Control-Max-Age"] = "600"
        if request.headers.get("Access-Control-Request-Private-Network") == "true":
            response.headers["Access-Control-Allow-Private-Network"] = "true"
    response.headers["Cache-Control"] = "no-store"
    return response


def fresh(reading, cfg):
    return reading is not None and time.time() - reading["timestamp"] <= cfg.stale_seconds


async def get_peso(request):
    cfg, state = request.app["cfg"], request.app["state"]
    last, port_open, err = state.snapshot()
    if not port_open:
        return json_error(503, "Puerto serie cerrado", detalle=err)
    if not fresh(last, cfg):
        return json_error(503, "Sin datos recientes de la báscula")
    return web.json_response(last)


async def get_peso_estable(request):
    cfg, state = request.app["cfg"], request.app["state"]
    try:
        timeout = float(request.query.get("timeout", "5"))
    except ValueError:
        return json_error(400, "timeout no válido")
    timeout = min(max(timeout, 0.1), cfg.max_wait)
    _, port_open, err = state.snapshot()
    if not port_open:
        return json_error(503, "Puerto serie cerrado", detalle=err)
    try:
        # Siempre una lectura NUEVA y confirmada (N estables iguales seguidas).
        return web.json_response(await state.wait_stable(timeout))
    except asyncio.TimeoutError:
        return json_error(408, "Sin lectura estable confirmada en %.1f s" % timeout)


async def get_salud(request):
    cfg, state = request.app["cfg"], request.app["state"]
    last, port_open, err = state.snapshot()
    return web.json_response(
        {
            "puerto_abierto": port_open,
            "recibiendo_datos": fresh(last, cfg),
            "ultima_lectura": last["timestamp"] if last else None,
            "puerto": cfg.serial_port,
            "error": err,
        }
    )


def make_app(cfg, state):
    app = web.Application(middlewares=[cors_middleware])
    app["cfg"], app["state"] = cfg, state
    app.router.add_get("/peso", get_peso)
    app.router.add_get("/peso/estable", get_peso_estable)
    app.router.add_get("/salud", get_salud)
    return app


async def main_async(cfg):
    state = ScaleState(asyncio.get_running_loop(), cfg.confirmations, cfg.tolerance)
    stop = threading.Event()
    thread = threading.Thread(target=reader_loop, args=(cfg, state, stop), daemon=True, name="serial-reader")
    thread.start()
    runner = web.AppRunner(make_app(cfg, state))
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", cfg.http_port).start()
    _logger.info("Puente escuchando en http://127.0.0.1:%s", cfg.http_port)
    try:
        await asyncio.Event().wait()
    finally:
        stop.set()
        await runner.cleanup()


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    load_env_file(os.environ.get("SCALE_ENV_FILE", Path(__file__).with_name(".env")))
    try:
        asyncio.run(main_async(Config()))
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
