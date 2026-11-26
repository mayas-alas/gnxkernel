<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
<!-- Copyright (C) 2026 GNX contributors -->

# GNX · Abre un servicio Linux desde un enlace

La primera demo debe responder una pregunta: **¿puedo abrir una aplicación que corre en Debian, usarla aquí mismo y decidir si conservo mi trabajo?** La persona que abre el enlace no debería tener que instalar Docker, elegir una máquina ni escribir en una terminal.

Proponemos empezar con **Notas**, una aplicación web ya existente, en una sesión Debian 13 ligera. Al abrirla se ofrecen dos opciones:

| Si eliges… | Al volver… |
| --- | --- |
| **Probar sin guardar** | Encuentras una aplicación nueva. Tu nota no pasa a otra sesión. |
| **Guardar en este dispositivo** | Reabres tu sesión con nombre y encuentras la nota que escribiste. Compartir el enlace no comparte tus datos. |

La misma operación tendrá una CLI y un SDK propios. Así se leería la CLI de la beta:

```sh
gnx start notas --ephemeral
gnx start notas --session taller
gnx status taller
gnx stop taller
```

**Proxmox tendrá su propio perfil, `compute`.** El servicio correrá como Quadlet en un nodo Debian amd64 compatible. El navegador abrirá su panel; el nodo conservará los datos. Así podremos mostrar una aplicación local y un servicio de infraestructura sin confundir dónde se ejecuta cada uno.

**Estado:** propuesta de producto, no beta publicada. [El primer ciclo](docs/primer-ciclo.md) fija el contrato del SDK, las decisiones de arquitectura y la demostración que habilitaría el release. El código de partida y el escritorio anterior están en la rama `legacy`; se pueden consultar, por ejemplo, con `git show legacy:README.md`.
