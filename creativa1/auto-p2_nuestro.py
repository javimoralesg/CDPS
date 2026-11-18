#!/usr/bin/env python

from lib_vm import VM, NET
import logging, sys



def main():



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


if __name__ == "__main__":
    main()

    pasos = []
    for paso in pasos:
        if not paso():
            sys.exit(1)



if __name__ == "__main__":
    main()