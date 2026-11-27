<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
<!-- Copyright (C) 2026 GNX contributors -->

# Primer ciclo: decisiones y aceptación

[De la receta al enlace](alcance.html) fija el alcance y el contrato de GNX. El [README](../README.md) muestra cómo usar el PoC. Aquí quedan las decisiones de ingeniería que permiten pasar de ese PoC a Notas, Cómputo y el selector del escritorio.

## Puerta del PoC: Debian por enlace local

El corte se acredita con la [prueba del paquete instalado](../cli/test/ingest.mjs): abrir `debian`, confirmar ARM64 y la página servida por el invitado, consultar `ready` con LangGraph y comprobar que el enlace deja de responder al cerrar. Los artefactos se generan desde el mismo checkout y llevan revisión y checksums. La prueba del paquete se distingue del compilado del kernel o de una consulta del catálogo sin sesión.

## Próximo corte: Notas en el dispositivo

- Preparar Debian 13 ARM64 de solo lectura con systemd, Podman y [Quadlet](https://docs.podman.io/en/latest/markdown/podman-systemd.unit.5.html). Fijar la imagen OCI de [Memos](https://github.com/usememos/memos) y su volumen `/var/opt/memos`. Ensayar en orden: PID 1 → cgroup v2 → almacenamiento de Podman → Quadlet → Memos por HTTP. Al cambiar el init del PoC, conservar el canal de procesos y HTTP del SDK.
- Usar el relay HTTP del SDK para la vista del navegador y probar recursos, cookies e inicio de sesión en un origen de vista aislado. Aceptar desde HTTPS en un navegador con JSPI: escribir y recuperar una nota tras reabrir una sesión guardada; repetir en efímero y confirmar que la nueva sesión empieza vacía.
- Proponer un disco por sesión guardada, en IndexedDB para el navegador y en archivo para Node. Admitir un solo escritor y hacer visibles los fallos de cuota o sincronización. `start` usa la receta elegida, `status` observa sin arrancar y `stop` conserva los datos solo en el modo guardado. El enlace de receta versionada identifica qué abrir; la persona decide el modo de datos.

## Cómputo: el servicio vive en el nodo

Preparar un nodo Debian amd64 con systemd, Podman, cgroup v2 y FUSE. La [imagen OCI](https://github.com/mayas-alas/tailnet-proxmox/blob/master/.github/workflows/build.yml) se consume por digest; [Distribution](https://github.com/distribution/distribution) puede servirla con ese mismo digest. El [Quadlet de referencia](https://github.com/mayas-alas/quetzalcoatl/blob/main/config/quadlet/gnx-core-compute.container) publica 8006 en loopback y mantiene `/var/lib/vz` y `/var/lib/pve-cluster` en el nodo.

**Aceptación:** comprobar `pveproxy` y `pvedaemon`, entrar con TLS verificado, consultar el inventario real y comprobar los datos tras reiniciar. Cerrar el cliente no detiene el nodo. La capacidad de crear VMs con KVM requiere prueba propia. [bootc](https://bootc-dev.github.io/bootc/) queda como opción para instalar, actualizar o revertir el sistema de una VM en Proxmox VE/KVM.

## Escritorio: selector y respuesta visual

Probar [GPUI Kit](https://github.com/longbridge/gpui-kit) para el selector de sesión: primer cuadro, foco, teclado, accesibilidad y acción **Abrir**. Las aplicaciones HTTP se abren en el navegador; para ventanas Linux se conserva [wland](https://github.com/pithings/wland).

**Objetivo:** abrir una ventana Wayland junto a Notas y arrastrarla y redimensionarla durante 30 s a 1280×720 en pantalla de al menos 120 Hz. Medir ≥60 cuadros distintos presentados en cada segundo y publicar el p95 de tiempo de cuadro, navegador, GPU y backend. Registrar también el tiempo hasta una respuesta útil, tamaño transferido y pico de memoria en frío y con caché.

## Rust: alternativa evaluable

El PoC usa el SDK JavaScript y Debian descritos en el alcance. Un host en Rust se evaluaría si existe una necesidad concreta, como ejecutar sin JSPI. La comparación debe demostrar las capacidades que GNX usa: arrancar Debian, controlar procesos, alcanzar el servicio por enlace y retirar el enlace al cerrar. El perfil, la sesión y la consulta desde LangGraph siguen siendo el contrato de GNX.

## Fuentes de la edición editorial

En [De la receta al enlace](alcance.html), la comparación se limita al motor y a dos ramas públicas con decisiones arquitectónicas distintas:

- [unkernel: SDK de máquina](https://github.com/pithings/unkernel/blob/96e4bd7ebb54b93ad5ec68feab4eda94b3073927/README.md), base de la adaptación de GNX.
- [Akuma PoC](https://github.com/netoneko/unkernel/blob/2d24bf4e352e1d9f12246e29e96ce52c257d94f9/poc/akuma/README.md), otro kernel sobre kwemu.
- [Fork Wasmer: implementación y límites](https://github.com/jymchng/unkernel/blob/ab9d8150dc874e13a811deedf6f0cd2406892ec5/docs/architecture/native-runtime.md#11-implementation-status-as-built), un host nativo Rust para el kernel Linux.

Las figuras usan la variante *full editorial* de [Diagram Design](https://github.com/cathrynlavery/diagram-design) y la paleta y familia tipográfica de [Quetzalcoatl](https://github.com/mayas-alas/quetzalcoatl/blob/main/config/web/index.html). El estado del build se consulta en [GNX ingest](https://github.com/mayas-alas/gnxkernel/actions/workflows/release.yml).
