# Práctica creativa 1: escenario virtualizado con balanceo de carga

Javier Morales y Álvaro García

Un script en Python (`auto-p2.py`) crea, arranca, para, monitoriza y borra un escenario de red virtualizado con KVM/libvirt y Open vSwitch. El escenario tiene:

- 3 redes virtuales Open vSwitch: **RED1**, **RED2** y **RED3**
- el **host** anfitrión
- un cliente (**c1**)
- un router (**fw**)
- un balanceador de carga HAProxy (**lb**)
- de 1 a 5 servidores web Apache (**s1–s5**)

La explicación completa está en la [memoria](Memoria%20Practica%20creativa%201.pdf).

## Topología

```
        RED1                     RED2                       RED3
   10.0.10.0/26            10.0.10.128/26              10.0.10.64/26
        │                        │                          │
c1 .2 ──┤                        │                          ├── .66  s1
        │                        │                          ├── .67  s2
        ├── .1   fw   .129 ──────┤                          ├── .68  s3
        │                        ├── .130   lb   .65 ───────┤
host .3─┤                        │                          ├── .69  s4
        │                        │                          ├── .70  s5
```

| Máquina | Papel | Interfaces (bridge → IP) | Puerta de enlace |
|---|---|---|---|
| `c1` | Cliente | RED1 → `10.0.10.2/26` | `10.0.10.1` (fw) |
| `fw` | Router | RED1 → `10.0.10.1/26`<br>RED2 → `10.0.10.129/26` | `10.0.10.130` (lb) |
| `lb` | Balanceador HAProxy | RED2 → `10.0.10.130/26`<br>RED3 → `10.0.10.65/26` | `10.0.10.129` (fw) |
| `s1`…`s5` | Servidor web Apache | RED3 → `10.0.10.66/26` … `10.0.10.70/26` | `10.0.10.65` (lb) |
| host | Anfitrión | RED1 → `10.0.10.3/26` | Rutas a RED2 y RED3 por `10.0.10.1` |

El número de servidores (`num_servers`, de 1 a 5) se fija en `auto-p2.json`. El servidor `sN` recibe la IP `10.0.10.(65+N)`.

Todas las VM se crean a partir de [plantilla-vm-pc1.xml](plantilla-vm-pc1.xml): KVM, 2 vCPU, 1 GiB de RAM, disco virtio y consola serie.

## Requisitos

Están todos en el laboratorio:

- Linux con KVM, libvirt (`virsh`) y Open vSwitch (`ovs-vsctl`)
- `qemu-img`, `genisoimage` y `xterm` (`start` abre una consola por VM, así que hace falta una sesión gráfica)
- Permisos de `sudo`
- Python 3.12 o superior, con `lxml`
- `virsh` en castellano, como en el laboratorio: el script lee los estados `ejecutando` y `apagado`

## Puesta en marcha

1. Crea una carpeta de trabajo:

   ```bash
   mkdir /mnt/tmp/<nueva carpeta>
   cd /mnt/tmp/<nueva carpeta>
   ```

2. Descarga el código. Puedes clonar el repositorio:

   ```bash
   git clone https://github.com/javimoralesg/CDPS.git
   cd CDPS/creativa1/
   ```

   O puedes descomprimir aquí la entrega de Moodle.

3. Copia la imagen base. Las imágenes de diferencias de cada VM se apoyan en ella:

   ```bash
   cp /lab/cdps/pc1/cdps-vm-base-pc1.qcow2 .
   ```

4. Prepara el entorno:

   ```bash
   /lab/cnvr/bin/prepare-vnx-debian
   ```

## Configuración

[auto-p2.json](auto-p2.json):

```json
{
    "num_servers": 2,
    "debug": true
}
```

| Parámetro | Valores | Efecto |
|---|---|---|
| `num_servers` | 1–5 | Número de servidores web que se crean |
| `debug` | `true` / `false` | Con `true` se muestran también los mensajes `DEBUG` de cada paso interno. Con `false`, solo `INFO`, `WARNING` y `ERROR` |

## Uso

```bash
python3 auto-p2.py <define|start|stop|undefine|watch> [nombre_vm]
```

| Orden | Qué hace |
|---|---|
| `define` | Crea los bridges RED1–RED3 y configura la IP y las rutas del host. Para cada VM genera la imagen de diferencias `.qcow2`, la ISO de cloud-init y el XML, y la registra en libvirt con `virsh define`. Falla si ya hay un escenario definido. |
| `start [vm]` | Arranca todas las VM o solo la indicada y abre su consola en un `xterm`. Avisa si la VM ya está en marcha. |
| `stop [vm]` | Apaga todas las VM o solo la indicada con `virsh shutdown`. Los discos conservan los cambios. |
| `undefine` | Elimina de libvirt las VM apagadas, borra los bridges y el directorio `temporales/`, y muestra `virsh list --all` y `ovs-vsctl show` para comprobar que no queda nada. |
| `watch` | Cada 2 segundos muestra una tabla con el estado, ID, UUID, vCPU y tiempo de CPU de cada VM, y el resultado de un ping a cada una de sus interfaces. Se sale con `Ctrl+C`. |

Ciclo completo:

```bash
python3 auto-p2.py define
python3 auto-p2.py start
python3 auto-p2.py watch       # Ctrl+C para salir
python3 auto-p2.py stop
python3 auto-p2.py undefine
```

Al hacer `undefine`, las VM tienen que estar ya apagadas. `virsh shutdown` tarda unos segundos, así que comprueba con `watch` que todas aparecen como `apagado` antes de lanzarlo. Si alguna sigue encendida, el script avisa y no la elimina.

## Comprobación del balanceo

Desde el host o desde `c1`:

```bash
curl http://10.0.10.130      # responde s1, s2, s1, s2…
```

Cada servidor devuelve una página con su propio nombre, así que se ve qué servidor ha atendido cada petición. El balanceador reparte en modo `roundrobin` y deja de enviar tráfico a los servidores que no responden a la comprobación de salud (`check`).

La interfaz web de estadísticas y administración de HAProxy está en <http://10.0.10.130:8001>.

## Cómo funciona

- **Escenario en un diccionario.** `crear_escenario()` en [auto-p2.py](auto-p2.py) guarda toda la topología en un único diccionario: las redes (`NET`), la configuración del host y las VM con sus interfaces y su enrutamiento. Las órdenes recorren esa estructura, y el número de servidores sale de `num_servers`.
- **La configuración se fija al definir.** `define` copia `auto-p2.json` en `temporales/escenario.json`. `start`, `stop`, `undefine` y `watch` leen esa copia, así que actúan sobre las máquinas que se crearon aunque después se cambie `auto-p2.json`. Si el fichero ha cambiado, el script avisa.
- **Librería orientada a objetos.** [lib_vm.py](lib_vm.py) define las clases `VM` y `NET`, que hacen todas las llamadas al sistema (`qemu-img`, `genisoimage`, `virsh`, `ovs-vsctl`) con `subprocess`.
- **Imágenes de diferencias.** Cada VM tiene su propio `.qcow2` apoyado en la imagen base (`qemu-img create -F qcow2 -f qcow2 -b <ruta_absoluta_base>`). La imagen base no se modifica y los datos no se duplican.
- **cloud-init.** Para cada VM se generan `meta-data`, `network-config` y `user-data`, y se empaquetan en una ISO que la VM monta como CD-ROM:
  - En el primer arranque, `runcmd` activa Apache en los servidores y HAProxy en `lb`.
  - En `fw` y `lb`, el reenvío de paquetes se escribe en `/etc/sysctl.d/99-ip-forward.conf`. `runcmd` solo se ejecuta en el primer arranque, y así el reenvío sigue activo después de reiniciar.
  - En `lb`, `write_files` (con `append: true`) añade a `/etc/haproxy/haproxy.cfg` tres bloques: el frontend HTTP en el puerto 80, el backend `roundrobin` con las IP de los servidores definidos y el frontend de estadísticas en el puerto 8001.
- **XML generado con lxml.** El script copia la plantilla y rellena con XPath el nombre de la VM, las rutas absolutas al disco y a la ISO, y el bridge de la interfaz. Para `fw` y `lb`, que tienen dos interfaces, clona el nodo `<interface>` con `copy.deepcopy()` y le asigna el segundo bridge.
- **Mensajes.** Todo el programa usa un mismo logger, `auto-p2`, configurado por `init_log(debug)`.

## Ficheros

| Fichero | Contenido |
|---|---|
| [auto-p2.py](auto-p2.py) | Programa principal: valida la orden, carga la configuración, monta el escenario y ejecuta la orden pedida |
| [lib_vm.py](lib_vm.py) | Clases `VM` y `NET` |
| [auto-p2.json](auto-p2.json) | Configuración: número de servidores y modo debug |
| [plantilla-vm-pc1.xml](plantilla-vm-pc1.xml) | Plantilla libvirt de la que salen los XML de las VM |
| [Memoria Practica creativa 1.pdf](Memoria%20Practica%20creativa%201.pdf) | Memoria de la práctica |

`define` crea en `temporales/`, y `undefine` borra:

```
temporales/
├── escenario.json          # copia de auto-p2.json en el momento de define
├── <vm>.qcow2              # imagen de diferencias
├── <vm>.xml                # definición libvirt
├── <vm>-cdata.iso          # ISO de cloud-init
└── <vm>/
    ├── meta-data
    ├── network-config
    └── user-data
```
