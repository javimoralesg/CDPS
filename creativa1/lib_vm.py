import logging
import subprocess
from lxml import etree
import os
import copy

log = logging.getLogger('auto-p2')

class VM: 
  def __init__(self, name):
    self.name = name
    log.debug('init VM ' + self.name)

  def define_vm (self, image, plantilla, interfaces, ip_forward=False, servidores_web=None):
    log.debug(f"define_vm {self.name}: {interfaces}")
    # Creamos el fichero XML y su imagen de diferencias
    subprocess.call(f"cp {plantilla} temporales/{self.name}.xml", shell=True)
    subprocess.call(f"qemu-img create -F qcow2 -f qcow2 -b {os.path.abspath(image)} temporales/{self.name}.qcow2", shell=True)
    log.debug("%s: XML e imagen qcow2 creados", self.name)

    # Creamos imagen ISO
    os.makedirs(f"temporales/{self.name}", exist_ok=True)

    with open(f"temporales/{self.name}/meta-data", "w") as f:
        f.write(f"instance-id: {self.name}-id\n")
        f.write(f"local-hostname: {self.name}\n")

    with open(f"temporales/{self.name}/network-config", "w") as f:
        f.write(f"version: 2\n")
        f.write(f"ethernets:\n")
        for idx, i in enumerate(interfaces):
            f.write(f"    eth{idx}:\n")
            f.write(f"        addresses:\n")
            f.write(f"            - {i['address']}\n")
            if "gateway" in i:
              f.write(f"        gateway4: {i['gateway']}\n")

    with open(f"temporales/{self.name}/user-data", "w") as f:
        f.write(f"#cloud-config\n")
        f.write(f"hostname: {self.name}\n")
        f.write(f"manage_etc_hosts: true\n")
        f.write(f"# Comandos ejecutados en el primer arranque\n")

        comandos = []

        if self.name.startswith("s"):
          comandos += ["systemctl enable --now apache2", f"bash -c 'echo {self.name} > /var/www/html/index.html'"]

        if self.name == "lb":
          comandos.append("systemctl enable --now haproxy")
          
        if ip_forward:
          # runcmd solo corre en el primer arranque así que dejamos ip_forward persistente en sysctl.d
          comandos += ["bash -c 'echo net.ipv4.ip_forward=1 > /etc/sysctl.d/99-ip-forward.conf'", "sysctl -p /etc/sysctl.d/99-ip-forward.conf"]

        if comandos:
          f.write("runcmd:\n")
          for c in comandos:
            f.write(f"    - {c}\n")

        if self.name == "lb":
          # Configuración de HAProxy en la máquina LB
          f.write("\nwrite_files:\n")
          f.write("  - path: /etc/haproxy/haproxy.cfg\n")
          f.write("    append: true\n")
          f.write("    content: |\n")
          f.write("\n")
          f.write("      frontend lb\n")
          f.write("          bind *:80\n")
          f.write("          mode http\n")
          f.write("          default_backend webservers\n")
          f.write("\n")
          f.write("      backend webservers\n")
          f.write("          mode http\n")
          f.write("          balance roundrobin\n")

          for nombre, ip in servidores_web:
              f.write(f"          server {nombre} {ip}:80 check\n")

          # Acceso a interfaz web del HAproxy del LB
          f.write("\n")
          f.write("      frontend stats\n")
          f.write("          bind *:8001\n")
          f.write("          mode http\n")
          f.write("          stats enable\n")
          f.write("          stats uri /\n")
          f.write("          stats refresh 10s\n")
          f.write("          stats admin if TRUE\n")

    subprocess.call(f"genisoimage -output temporales/{self.name}-cdata.iso -volid cidata -joliet -rock temporales/{self.name}/user-data temporales/{self.name}/meta-data temporales/{self.name}/network-config", shell=True)
    log.debug("%s: ISO cloud-init creada", self.name)

    # Modificamos el XML
    tree = etree.parse(f"temporales/{self.name}.xml")
    root = tree.getroot()
    root.find('name').text = self.name
    root.find("./devices/disk[@device='disk']/source").set("file", os.path.abspath(f"temporales/{self.name}.qcow2"))
    root.find("./devices/disk[@device='cdrom']/source").set("file", os.path.abspath(f"temporales/{self.name}-cdata.iso"))

    interfaz1 = root.find("./devices/interface")
    interfaz1.find("source").set("bridge", interfaces[0]["bridge"])
    if len(interfaces)>1:
      interfaz2 = copy.deepcopy(interfaz1)
      interfaz2.find("source").set("bridge", interfaces[1]["bridge"])
      root.find("./devices").append(interfaz2)

    tree.write(f"temporales/{self.name}.xml", pretty_print=True)
    log.debug("%s: XML configurado", self.name)

    # Definimos la VM
    resultado = subprocess.call(f"sudo virsh define temporales/{self.name}.xml", shell=True)

    if resultado != 0:
      log.error("No se pudo definir la VM %s", self.name)
      return

    log.info("VM %s definida", self.name)

  def start_vm (self):
    log.debug("start_vm " + self.name)
    if self.state_vm() == "ejecutando":
      log.warning(f"No se puede iniciar {self.name}: la maquina ya está corriendo")
      return
    resultado = subprocess.call(f"sudo virsh start {self.name}", shell=True)

    if resultado != 0:
      log.error("No se pudo arrancar la VM %s", self.name)
      return

    log.info("VM %s arrancada", self.name)

  def show_console_vm (self):
    log.debug("show_console_vm " + self.name)
    subprocess.call(f"xterm -e 'sudo virsh console {self.name}' &", shell=True)

  def stop_vm (self):
    log.debug("stop_vm " + self.name)
    if self.state_vm() != "ejecutando":
      log.warning(f"No se puede parar {self.name}: la maquina no está corriendo")
      return

    resultado = subprocess.call(f"sudo virsh shutdown {self.name}", shell=True)

    if resultado != 0:
      log.error("No se pudo parar la VM %s", self.name)
      return

    log.info("VM %s parada", self.name)

  def undefine_vm (self):
    log.debug("undefine_vm " + self.name)

    if self.state_vm() != "apagado":
      log.warning(f"No se puede eliminar {self.name}: la maquina no está parada")
      return

    resultado = subprocess.call(f"sudo virsh undefine {self.name}", shell=True)

    if resultado != 0:
      log.error("No se pudo liberar la VM %s", self.name)
      return

    log.info("VM %s liberada", self.name)

  def state_vm(self):
    resultado = subprocess.run(f"sudo virsh domstate {self.name}", shell=True, capture_output=True, text=True)
    return resultado.stdout.strip()
  
  def info_vm(self):
    resultado = subprocess.run(f"sudo virsh dominfo {self.name}", shell=True, capture_output=True, text=True)
    info = {}
    for linea in resultado.stdout.splitlines():
      if ":" in linea:
        clave, valor = linea.split(":", 1)
        info[clave.strip()] = valor.strip()
    return info

class NET:
  def __init__(self, name):
    self.name = name
    log.debug('init net ' + self.name)

  def create_net(self):
      log.debug('create_net ' + self.name)
      resultado = subprocess.call(f"sudo ovs-vsctl add-br {self.name}", shell=True)

      if resultado != 0:
        log.error("No se pudo crear la red %s", self.name)
        return

      log.info("Red %s creada", self.name)

  def destroy_net(self):
      log.debug('destroy_net ' + self.name)
      resultado = subprocess.call(f"sudo ovs-vsctl --if-exists del-br {self.name}", shell=True)

      if resultado != 0:
        log.error("No se pudo eliminar la red %s", self.name)
        return

      log.info("Red %s eliminada", self.name)