#!/usr/bin/env python

import os
import sys
import json
from lib_vm import VM, NET
import logging
import subprocess
import time
import shutil

log = logging.getLogger('auto-p2')

def init_log(debug):
    # Creacion y configuracion del logger
    log = logging.getLogger('auto-p2')
    log.setLevel(logging.DEBUG if debug else logging.INFO)
    ch = logging.StreamHandler(sys.stdout)
    formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s', "%Y-%m-%d %H:%M:%S")
    ch.setFormatter(formatter)
    log.addHandler(ch)
    log.propagate = False

def cargar_config():
    # Comprobamos si ya hay un escenario definido y lo cargamos
    if os.path.exists("temporales/escenario.json"):        
        with open("temporales/escenario.json", "r", encoding="utf-8") as f:
            config = json.load(f)

        # Comprobamos que no se haya modificado auto-p2.json
        if os.path.exists("auto-p2.json"):
            with open("auto-p2.json", "r", encoding="utf-8") as f:
                new_config = json.load(f)
            if new_config != config:
                print("El archivo auto-p2.json no coincide con el escenario actualmente definido\nPuede borrar el escenario actual ('python auto-p2.py undefine) y definir uno nuevo ('python auto-p2.py define')\nContinuamos con el escenario previamente definido...")
    else:
        # Si no, comprobamos que exista el fichero de config y lo cargamos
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

def define(escenario):
    # Creamos una copia del escenario en la carpeta temporales para que no pueda ser modificado tras definirlo
    if os.path.exists("temporales/escenario.json"):
        print("Error: ya has definido el escenario, primero ejecuta undefine para definir uno nuevo")
        sys.exit(1)
    subprocess.call("cp auto-p2.json temporales/escenario.json", shell=True)

    # Definimos las redes
    for red in escenario["redes"]:
        red.create_net()
    
    # Definimos el host
    host = escenario["host"]
    subprocess.call(f"sudo ifconfig {host["bridge"]} up", shell=True)
    subprocess.call(f"sudo ifconfig {host["bridge"]} {host["addr"]}", shell=True)
    for route in host["routes"]:
        subprocess.call(f"sudo ip route add {route}", shell=True)
    log.debug("Host configurado: %s en %s", host["addr"], host["bridge"])

    # Obtenemos las IP de los servidores web
    servidores_web = []

    for datos_vm in escenario["vms"]:
        vm = datos_vm["vm"]

        if vm.name.startswith("s"):
            ip = datos_vm["interfaces"][0]["address"].split("/")[0] # Para configurar el backend de HAProxy necesitamos únicamente la IP, sin mascara
            servidores_web.append((vm.name, ip))
    log.debug("Servidores web: %s", servidores_web)

    # Definimos las VMs
    for datos_vm in escenario["vms"]:
        vm = datos_vm["vm"]
        vm.define_vm("cdps-vm-base-pc1.qcow2", "plantilla-vm-pc1.xml", datos_vm["interfaces"], datos_vm.get("ip_forward", False), servidores_web if vm.name == "lb" else None)

def start(escenario, nombre_vm=None):
    for datos_vm in escenario["vms"]:
        vm = datos_vm["vm"]

        if nombre_vm is None or vm.name == nombre_vm:
            vm.start_vm()
            vm.show_console_vm()

def stop(escenario, nombre_vm=None):
    for datos_vm in escenario["vms"]:
        vm = datos_vm["vm"]

        if nombre_vm is None or vm.name == nombre_vm:
            vm.stop_vm()

def undefine(escenario):
    for datos_vm in escenario["vms"]:
        vm = datos_vm["vm"]
        vm.undefine_vm()

    for red in escenario["redes"]:
        red.destroy_net()

    # Eliminamos los ficheros temporales
    shutil.rmtree("temporales", ignore_errors=True)
    log.debug("Ficheros temporales borrados")

    #Comprobamos que no queda nada
    subprocess.call("sudo virsh list --all", shell=True)
    subprocess.call("sudo ovs-vsctl show", shell=True)

def watch(escenario):
    try:
        while True:
            print(f"===== {time.strftime('%H:%M:%S')} =====")
            print(f"{'VM':<5} {'ESTADO':<11} {'ID':<4} {'UUID':<36} {'CPUs':<5} {'CPU TIME':<10} {'IP':<13} {'PING':<5}")
            print("-" * 96)

            for datos_vm in escenario["vms"]:
                vm = datos_vm["vm"]
                estado = vm.state_vm()
                info = vm.info_vm()
                id_vm = info.get('Id', '-')
                uuid = info.get('UUID', '-')
                cpus = info.get('CPU(s)', '-')
                cpu_time = info.get('Hora de la CPU', '-')

                for i, interfaz in enumerate(datos_vm["interfaces"]):
                    ip = interfaz["address"].split("/")[0]
                    respuesta = subprocess.call(f"ping -c 1 -W 1 {ip}", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    ping = "OK" if respuesta == 0 else "ERROR"

                    if i == 0:
                        print(f"{vm.name:<5} {estado:<11} {id_vm:<4} {uuid:<10} {cpus:<5} {cpu_time:<10} {ip:<13} {ping:<5}")
                    else:
                        print(f"{'':<5} {'':<11} {'':<4} {'':<36} {'':<5} {'':<10} {ip:<13} {ping:<5}")

            print("-" * 96)
            print()
            time.sleep(2)
    except KeyboardInterrupt:
        return
    

def main():
    print("CDPS - Práctica creativa 1")

    # Validamos la orden introducida
    if len(sys.argv) not in (2, 3):
        print("Uso: auto-p2.py <define|start|stop|undefine|watch> [nombre_vm]")
        sys.exit(1)

    orden = sys.argv[1]

    ordenes_validas = ["define", "start", "stop", "undefine", "watch"]

    if orden not in ordenes_validas:
        print("Error: orden no válida")
        print("Órdenes permitidas: define, start, stop, undefine, watch")
        sys.exit(1)
    
    if len(sys.argv) == 3 and orden not in ["start", "stop"]:
        print("Solo se puede pasar el nombre de una VM si se quiere ejecutar start o stop")
        sys.exit(1)

    nombre_vm = sys.argv[2] if len(sys.argv) == 3 else None

    # Crearmos un directorio donde almacenamos los ficheros creados
    os.makedirs("temporales/", exist_ok=True)

    # Cargamos la configuración del escenario
    num_servers, debug = cargar_config()
    init_log(debug)
    
    print(f"Orden recibida: {orden}\nNúmero de servidores: {num_servers}\nDebug: {debug}")

    # Creamos el escenario
    escenario = crear_escenario(num_servers)

    # Ejecutamos la orden
    if orden == "define":
        define(escenario)
    elif orden == "start":
        start(escenario, nombre_vm)
    elif orden == "stop":
        stop(escenario, nombre_vm)
    elif orden == "undefine":
        undefine(escenario)
    elif orden == "watch":
        watch(escenario)


if __name__ == "__main__":
    main()