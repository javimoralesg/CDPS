#!/usr/bin/env python

import json
from lib_vm import VM, NET
import logging, sys

def define():
    return

def start():
    return

def stop():
    return

def undefine():
    return

def main():
    if len(sys.argv) != 2:
        print("Uso: auto-p2.py <define|start|stop|undefine>")
        sys.exit(1)

    orden = sys.argv[1]

    ordenes_validas = ["define", "start", "stop", "undefine"]

    if orden not in ordenes_validas:
        print("Error: orden no válida")
        print("Órdenes permitidas: define, start, stop, undefine")
        sys.exit(1)

    print("Orden recibida:", orden)

    if orden == "define":
        define()
    elif orden == "start":
        start()
    elif orden == "stop":
        stop()
    elif orden == "undefine":
        undefine()


escenario = {
    "servidores" : {"s1", "s2", "s3"},
    "equipos": {"c1", "host"},
    "sw" : {"FW", "LB"}
}




if __name__ == "__main__":
    main()