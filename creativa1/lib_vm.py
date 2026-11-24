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
    log.debug("define_vm " + self.name)
    # Creamos el fichero XML y su imagen de diferencias
    subprocess.call(f"cp {plantilla} temporales/{self.name}.xml", shell=True)
    subprocess.call(f"qemu-img create -F qcow2 -f qcow2 -b {os.path.abspath(image)} temporales/{self.name}.qcow2", shell=True)
   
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
        f.write(f"runcmd:\n")

        # Hay un proceso dhcpcd que sobreescribe la interfaz eth0 de todas las vms
        # Editamos /etc/network/interfaces sustituyendo dhcp por manual (de "iface eth0 inet dhcp" a "iface eth0 inet manual")
        f.write("    - sed -i s/dhcp/manual/ /etc/network/interfaces\n")
        # Eliminamos los procesos dhcpcd creados
        f.write("    - pkill dhcpcd\n")
        # Reaplicamos la config manual (network-config --> addresses y gateway)
        f.write("    - netplan apply\n")
        
        if self.name.startswith("s"):
            f.write("    - systemctl enable --now apache2\n")
            f.write(f"    - bash -c 'echo {self.name} > /var/www/html/index.html'\n")

        if self.name == "lb":
            f.write("    - systemctl enable --now haproxy\n")   

        # Configuración de HAProxy en la máquina LB
            f.write("\nwrite_files:\n")
            f.write("  - path: /etc/haproxy/haproxy.cfg\n")
            f.write("    owner: root:root\n")
            f.write("    permissions: '0644'\n")
            f.write("    content: |\n")
            f.write("      global\n")
            f.write("          log /dev/log local0\n")
            f.write("          log /dev/log local1 notice\n")
            f.write("          daemon\n")
            f.write("\n")
            f.write("      defaults\n")
            f.write("          log global\n")
            f.write("          mode http\n")
            f.write("          option httplog\n")
            f.write("          option dontlognull\n")
            f.write("          timeout connect 5000\n")
            f.write("          timeout client 50000\n")
            f.write("          timeout server 50000\n")
            f.write("\n")
            f.write("      frontend servidor_web\n")
            f.write("          bind *:80\n")
            f.write("          default_backend servidores_apache\n")
            f.write("\n")
            f.write("      backend servidores_apache\n")
            f.write("          balance roundrobin\n")

            for nombre, ip in servidores_web:
                f.write(f"          server {nombre} {ip}:80 check\n")

        if ip_forward:
            f.write(f"    - sysctl -w net.ipv4.ip_forward=1\n")

    subprocess.call(f"genisoimage -output temporales/{self.name}-cdata.iso -volid cidata -joliet -rock temporales/{self.name}/user-data temporales/{self.name}/meta-data temporales/{self.name}/network-config", shell=True)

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

    # Definimos la VM
    subprocess.call(f"sudo virsh define temporales/{self.name}.xml", shell=True)

  def start_vm (self):
    log.debug("start_vm " + self.name)
    subprocess.call(f"sudo virsh start {self.name}", shell=True)

  def show_console_vm (self):
    log.debug("show_console_vm " + self.name)
    subprocess.call(f"xterm -e 'sudo virsh console {self.name}' &", shell=True)

  def stop_vm (self):
    log.debug("stop_vm " + self.name)

    resultado = subprocess.call(f"sudo virsh shutdown {self.name}", shell=True)

    if resultado != 0:
      log.error("No se pudo parar la VM %s", self.name)
      return False

    log.info("VM %s parada", self.name)
    return True

  def undefine_vm (self):
    log.debug("destroy_vm " + self.name)

    if subprocess.getoutput(f"sudo virsh domstate {self.name}"):
      log.warning(f"No se puede eliminar {self.name}: la maquina no está parada")
      return

    resultado = subprocess.call(f"sudo virsh undefine {self.name}", shell=True)

    if resultado != 0:
      log.error("No se pudo liberar la VM %s", self.name)
      return False

    log.info("VM %s liberada", self.name)
    return True

  def state_vm(self):
    log.debug("state_vm " + self.name)
    resultado = subprocess.run(f"sudo virsh domstate {self.name}", shell=True, capture_output=True, text=True)
    return resultado.stdout.strip()
  
  def info_vm(self):
    log.debug("info_vm " + self.name)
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
      subprocess.call(f"sudo ovs-vsctl add-br {self.name}", shell=True)

  def destroy_net(self):
      log.debug('destroy_net ' + self.name)
      subprocess.call(f"sudo ovs-vsctl --if-exists del-br {self.name}", shell=True)