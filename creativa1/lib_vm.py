import logging
import subprocess


log = logging.getLogger('auto-p2')

class VM: 
  def __init__(self, name):
    self.name = name
    log.debug('init VM ' + self.name)

  def define_vm (self, image, interfaces):
    # nota: interfaces es un array de diccionarios de python
    #       añadir los campos que se necesiten
    log.debug("create_vm " + self.name + " (image: " + image + ")")
    for i in interfaces:
      log.debug("  if: addr=" + i["addr"] + ", mask=" + i["mask"]) 

  def start_vm (self):
    log.debug("start_vm " + self.name)

  def show_console_vm (self):
    log.debug("show_console_vm " + self.name)

  def stop_vm (self):
    log.debug("stop_vm " + self.name)

    resultado = subprocess.call(
      ["sudo", "virsh", "shutdown", self.name], shell=True
      )
    

    if resultado != 0:
      log.error("No se pudo parar la VM %s", self.name)
      return False

    log.info("VM %s parada", self.name)
    return True

  def undefine_vm (self):
    log.debug("destroy_vm " + self.name)

    resultado = subprocess.call(
      ["sudo", "virsh", "undefine", self.name], shell=True
    )

    if resultado != 0:
      log.error("No se pudo liberar la VM %s", self.name)
      return False

    log.info("VM %s liberada", self.name)
    return True

class NET:
  def __init__(self, name):
    self.name = name
    log.debug('init net ' + self.name)

  def create_net(self):
      log.debug('create_net ' + self.name)

  def destroy_net(self):
      log.debug('destroy_net ' + self.name)