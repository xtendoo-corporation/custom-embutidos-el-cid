#!/usr/bin/env python3
"""Simula la báscula: escribe tramas TPV0 tipo A en un puerto serie (p. ej. de socat).

Uso: python simulador.py /tmp/ttyBASCULA [peso_kg]
Ciclo: cero estable -> peso inestable subiendo -> peso estable (se mantiene).
"""
import sys
import time

import serial

port = sys.argv[1]
target = float(sys.argv[2]) if len(sys.argv) > 2 else 1.250


def frame(estado, peso):
    return b"\x02" + estado.encode() + b"   " + ("%.3f" % peso).encode() + b"\r\x03"


with serial.Serial(port, 9600, timeout=1) as ser:
    while True:
        for _ in range(15):  # cero estable
            ser.write(frame("I", 0.0)); time.sleep(0.1)
        for i in range(1, 11):  # subiendo
            ser.write(frame("!", target * i / 10)); time.sleep(0.1)
        for _ in range(60):  # estable
            ser.write(frame("A", target)); time.sleep(0.1)
        for i in range(9, -1, -1):  # bajando
            ser.write(frame("!" if i else ")", target * i / 10)); time.sleep(0.1)
