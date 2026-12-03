# CDPS

Prácticas de la asignatura **Centros de Datos y Provisión de Servicios** (CDPS) de la Universidad Politécnica de Madrid.

Autores: Javier Morales y Álvaro García.

## Prácticas

| Carpeta | Práctica | Contenido |
|---|---|---|
| [creativa1/](creativa1/) | Práctica creativa 1 | Script en Python que despliega con KVM/libvirt y Open vSwitch un escenario con cliente, router, balanceador HAProxy y de 1 a 5 servidores Apache. |

Cada carpeta tiene su propio README con los requisitos, la puesta en marcha y el uso.

## Empezar

```bash
git clone https://github.com/javimoralesg/CDPS.git
cd CDPS/creativa1/
```

A partir de aquí, sigue el [README de la práctica creativa 1](creativa1/README.md).

## Estructura

```
CDPS/
├── README.md
└── creativa1/
    ├── README.md
    ├── auto-p2.py                      # script principal
    ├── lib_vm.py                       # clases VM y NET
    ├── auto-p2.json                    # configuración del escenario
    ├── plantilla-vm-pc1.xml            # plantilla libvirt de las VM
    └── Memoria Practica creativa 1.pdf
```
