#!/usr/bin/env python

import os
import sys
import json
from lib_vm import VM, NET
import logging
import subprocess

def init_log():
    # Creacion y configuracion del logger
    logging.basicConfig(level=logging.DEBUG)
    log = logging.getLogger('auto_p2')
    ch = logging.StreamHandler(sys.stdout)
    formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s', "%Y-%m-%d %H:%M:%S")
    ch.setFormatter(formatter)
    log.addHandler(ch)
    log.propagate = False

def cargar_config():
    # Comprobamos que exista el fichero de config y lo cargamos
    if not os.path.exists("auto-p2.json"):
        print("Error: no existe el fichero auto-p2.json")
        sys.exit(1)

    with open("auto-p2.json", "r", encoding="utf-8") as f:
        config = json.load(f)

    num_servers = int(config.get("num_servers", 0))
    debug = bool(config.get("debug", False))

    if num_servers < 1 or num_servers > 5:
        print("Error: numero de servidores no valido, introduce un número entre 1 y 5")
        sys.exit(1)

    return num_servers, debug

def crear_escenario(num_servers):
    # Creamos el diccionario del escenario para automatizar los procesos
    escenario = {
        # Bridges ovs-vsctl
        "redes": [NET("RED1"), NET("RED2"), NET("RED3")],

        # Host
        "host": {
            # ifconfig
            "bridge": "RED1",
            "addr": "10.0.10.3/26",
            # ip route add
            "routes": [
                "10.0.10.128/26 via 10.0.10.1",
                "10.0.10.64/26 via 10.0.10.1"
            ]
        },

        # Máquinas viertuales
        "vms": [
            {
                "vm": VM("c1"),
                "interfaces": [{
                    # XML
                    "bridge": "RED1",
                    # networking-config
                    "address": "10.0.10.2/26",
                    "gateway": "10.0.10.1"
                }]
            },
            {
                "vm": VM("fw"),
                "interfaces": [
                    {
                        # XML
                        "bridge": "RED1",
                        # networking-config
                        "address": "10.0.10.1/26"
                    },
                    {
                        # XML
                        "bridge": "RED2",
                        # networking-config
                        "address": "10.0.10.129/26",
                        "gateway": "10.0.10.130"
                    }
                ],
                "ip_forward": True
            },
            {
                "vm": VM("lb"),
                "interfaces": [
                    {
                        # XML
                        "bridge": "RED2",
                        # networking-config
                        "address": "10.0.10.130/26",
                        "gateway": "10.0.10.129"
                    },
                    {
                        # XML
                        "bridge": "RED3",
                        # networking-config
                        "address": "10.0.10.65/26"
                    }
                ],
                "ip_forward": True
            }      
        ]
    }

    # Añadimos los servidores al escenario
    for i in range(1, num_servers + 1):
        escenario["vms"].append({
            "vm": VM(f"s{i}"),
            "interfaces": [
                {
                    # XML
                    "bridge": "RED3",
                    # networking-config
                    "address": f"10.0.10.{65 + i}/26",
                    "gateway": "10.0.10.65"
                }
            ]
        })

    return escenario

def define(escenario, num_servers):
    # Definimos las redes
    for red in escenario["redes"]:
        red.create_net()
    
    # Definimos el host
    host = escenario["host"]
    subprocess.call(f"ifconfig {host["bridge"]} up", shell=True)
    subprocess.call(f"ifconfig {host["bridge"]} {host["addr"]}", shell=True)
    for route in host["routes"]:
        subprocess.call(f"ip route add {route}", shell=True)

    # Definimos las VMs
    for datos_vm in escenario["vms"]:
        vm = datos_vm["vm"]
        vm.define_vm("cdps-vm-base-pc1.qcow2", "plantilla-vm-pc1.xml", datos_vm["interfaces"], datos_vm.get("ip_forward", False), num_servers)
    
    return

def start(escenario):
    for datos_vm in escenario["vms"]:
        vm = datos_vm["vm"]
        vm.start_vm()
    return

def stop(escenario):
    for datos_vm in escenario["vms"]:
        vm = datos_vm["vm"]
        vm.stop_vm()

def undefine(escenario):
    for datos_vm in escenario["vms"]:
        vm = datos_vm["vm"]
        vm.undefine_vm()
    

def main():
    init_log()
    print("CDPS - Práctica creativa 1")

    # Validamos la orden introducida
    if len(sys.argv) != 2:
        print("Uso: auto-p2.py <define|start|stop|undefine>")
        sys.exit(1)

    orden = sys.argv[1]

    ordenes_validas = ["define", "start", "stop", "undefine"]

    if orden not in ordenes_validas:
        print("Error: orden no válida")
        print("Órdenes permitidas: define, start, stop, undefine")
        sys.exit(1)

    # Cargamos la configuración del escenario
    num_servers, debug = cargar_config()
    print(f"Orden recibida: {orden}\nNúmero de servidores: {num_servers}\nDebug: {debug}")

    # Creamos el escenario
    escenario = crear_escenario(num_servers)

    os.makedirs("temporales/", exist_ok=True)

    # Ejecutamos la orden
    if orden == "define":
        define(escenario, num_servers)
    elif orden == "start":
        start(escenario)
    elif orden == "stop":
        stop(escenario)
    elif orden == "undefine":
        undefine(escenario)


if __name__ == "__main__":
    main()