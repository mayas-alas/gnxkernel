<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
<!-- Copyright (C) 2026 GNX contributors -->

# Primer ciclo: del enlace al servicio listo

**Decisión propuesta:** Debian 13, un perfil portátil (`notas`) y un perfil de nodo (`compute`). Éxito es escribir y recuperar una nota o entrar en el panel real de Proxmox. «Linux arrancó» no demuestra ninguna de esas dos cosas.

## El contrato que pertenece a GNX

| Palabra de producto | Qué significa | Quién decide |
| --- | --- | --- |
| **Perfil** | Receta versionada: aplicación, plataforma, artefactos por digest, datos y prueba de disponibilidad. Un enlace identifica una versión. | El catálogo resuelve `notas` o `compute` antes de arrancar. |
| **Sesión** | Una ejecución del perfil y la política de sus datos. Una sesión con nombre puede volver a abrirse; una efímera no se recupera. | El SDK gestiona identidad, apertura y cierre. |
| **Servicio** | La aplicación que se quiere usar. Está *lista* cuando responde por la misma ruta que usará la persona. | El perfil define la prueba; el adaptador aporta su resultado. |
| **Nodo** | Linux preparado para alojar servicios con requisitos de host. Tiene identidad y almacenamiento propios, independientes de una pestaña. | El operador prepara el nodo. El SDK no lo elige como sustituto silencioso del navegador. |

CLI y escritorio llaman al mismo SDK de aplicación. Este resuelve el perfil, abre la sesión y pide al adaptador que arranque o consulte el servicio. Solo el adaptador conoce `createKernel`, vsock, systemd o Podman. Basta una biblioteca y dos adaptadores; no hacen falta cuatro servicios de backend.

```ts
// Contrato propuesto para navegador y Node; equivalente a «gnx start notas --session taller».
const taller = await gnx.start("notas", { session: "taller" });
await taller.ready();       // Resuelve tras la prueba de la aplicación; un fallo explica la causa.
mostrarAplicacion(taller.url);
// Cuando la persona elige «Cerrar sesión»:
await taller.stop();        // Termina la ejecución y conserva el disco de «taller».
```

De la [CLI de Quetzalcoatl](https://github.com/mayas-alas/quetzalcoatl) tomamos tres semánticas: `start` no actualiza; `status` observa sin arrancar; `stop` conserva los datos de una sesión con nombre. Repetir `start` con el mismo perfil y nombre recupera la sesión. En dos pestañas, solo una escribe el disco. `--session` y `--ephemeral` son excluyentes. El enlace `?profile=notas&version=0.1.0-beta.1` identifica la receta; la persona elige el modo en su dispositivo.

## Dónde corre cada cosa

**`notas` · en el dispositivo.** Usar [Memos](https://github.com/usememos/memos): ya tiene editor web, guarda en `/var/opt/memos` y escucha en el puerto 5230. Preparar la imagen Debian arm64 de solo lectura con systemd, Podman, el Quadlet `notas.container` y la imagen OCI arm64 fijada. La pestaña carga el kernel y el disco por HTTP; no ejecuta `apt` ni construye contenedores al abrir. El adaptador Node usa el mismo perfil y expone la aplicación en loopback.

El primer ensayo es **systemd como PID 1 → cgroup v2 → Podman → Quadlet → página de Memos**. El Debian heredado arranca con `kw-init`: añadir un `.container` no basta. Hay que conservar el canal `kwtty` del SDK al cambiar de init y probar el almacenamiento de Podman en un sistema de archivos compatible. En navegador, reutilizar el relay de `vm.fetch()` para abrir la aplicación dentro de la misma pestaña. Probar también sus recursos, cookies e inicio de sesión en un origen de vista aislado; el relay heredado presupone contenido de confianza.

Sin disco persistente, las escrituras de la sesión quedan en almacenamiento temporal. Con nombre, se usa un disco por sesión en IndexedDB (archivo en Node). Al cerrar ordenadamente, se sincronizan las escrituras y se conserva el volumen de Memos. Un error de cuota o de escritura se muestra como tal; nunca se informa «guardado» ni se cambia a efímero silenciosamente. La caché del kernel y de la imagen puede sobrevivir en ambos modos: *sin instalación* no significa *cero descargas*. No se reutiliza el disco del escritorio heredado.

**`compute` · en el nodo.** El [Dockerfile solicitado](https://raw.githubusercontent.com/mayas-alas/tailnet-proxmox/refs/heads/master/Dockerfile) construye la aplicación sobre Trixie; no es un sistema arrancable de GNX. Declara bases amd64 y arm64, pero el [flujo del productor](https://github.com/mayas-alas/tailnet-proxmox/blob/master/.github/workflows/build.yml) prepara y prueba amd64. El [entrypoint](https://github.com/mayas-alas/tailnet-proxmox/blob/master/src/entrypoint.sh) comprueba privilegios, FUSE y, por defecto, KVM. Unkernel ejecuta binarios arm64: ni el `FROM` ni una pantalla de login resuelven esa diferencia.

Partir del Quadlet `config/quadlet/gnx-core-compute.container` de Quetzalcoatl: declara los volúmenes `/var/lib/vz` y `/var/lib/pve-cluster`, publica 8006 en loopback y contempla un perfil sin KVM. Preparar **un nodo dedicado amd64** con systemd, Podman, cgroup v2 y FUSE; exigir KVM si se ofrece virtualización acelerada. Consumir la imagen pública por digest, inyectar la credencial del operador y exponer el panel por HTTPS con CA verificada. `gnx start compute --node demo` da acceso al servicio preparado; cerrar el cliente no detiene el nodo. La política efímera de `notas` nunca borra volúmenes de `compute`.

## Qué reutilizar y qué construir

| Referencia                                                                                                                                                                                       | Decisión para el ciclo                                                                                                                                                                                                                                                                                                                                                                                               |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [Unkernel](https://github.com/pithings/unkernel) y la rama `legacy`                                                                                                                              | Fijar una versión del motor y reutilizar kernel, SDK TypeScript, discos y relay. GNX posee perfiles, sesiones y disponibilidad. Un cambio de marca no cambia licencias ni autoría. {ADAPTAR LANGGRAPH HERE}                                                                                                                                                                                                          |
| [TryNix](https://github.com/fzakaria/trynix)                                                                                                                                                     | Adoptar el enlace reproducible, la descarga bajo demanda y un solo comando para servir. El enlace lleva perfil y versión, nunca credenciales ni identidad del disco. [container2wasm](https://github.com/container2wasm/container2wasm) muestra otra vía, convertir cada imagen; aquí conviene compartir el motor entre perfiles. {DEFINIR PARADIGMA NUESTRO CONGRUENTE SIN REDUNDANCIAS}                            |
| [Quadlet](https://docs.podman.io/en/latest/markdown/podman-systemd.unit.5.html), [Distribution](https://github.com/distribution/distribution) y [nerdctl](https://github.com/containerd/nerdctl) | Podman ejecuta; Quadlet declara; Distribution **sirve** imágenes. Para el nodo de distribución, un `registry.container` con volumen persistente: el mantenedor copia una imagen pública con `skopeo copy --preserve-digests` y el nodo `demo` la descarga por el mismo digest. `nerdctl` es un cliente de containerd útil para probar interoperabilidad, no el registro ni un segundo runtime obligatorio en Debian. |
| [GPUI](https://github.com/zed-industries/zed/tree/main/crates/gpui), [GPUI Kit](https://github.com/longbridge/gpui-kit) y [wland](https://github.com/pithings/wland)                             | Probar el escritorio GNX con GPUI Kit compilado para web: selector de sesión, estado y acción **Abrir**. La aplicación HTTP sigue usando el navegador. Para ventanas Linux, reutilizar el relay/compositor Wayland de wland; no reescribir el escritorio React ni dibujar HTML con GPUI.                                                                                                                             |
| [bootc](https://bootc-dev.github.io/bootc/)                                                                                                                                                      | Reconsiderar Fedora/bootc cuando necesitemos actualizar y revertir el **SO del nodo** por imagen. No llevar otro sistema base al primer ciclo para distribuir una aplicación OCI. {PARADIGMA SOLO PARA CUANDO TENGAMOS KVM Y VM's EN PVE AHI SE INTEGRA BOOTC COMO PARADIGMA}                                                                                                                                        |

## Cómo se ganaría la etiqueta beta

Estos son **criterios propuestos**, no resultados medidos. Trabajar en orden para que el primer fallo indique qué decisión revisar.

1. **Arranque reproducible.** Para quien mantiene el perfil: checkout limpio en Linux, Node 24 y Podman; `pnpm install --frozen-lockfile` y el futuro `pnpm gnx build notas`. Ese comando usará un constructor fijado y ensamblará el kernel verificado, el disco Debian y el sitio servible, con sus digests. Quien consume la beta abre la URL o usa `gnx start notas --ephemeral` sin toolchain del kernel. Registrar arquitectura y versiones, tamaño transferido, pico de RAM y tiempo hasta una respuesta útil, en frío y con caché. Si el ensayo de PID 1 falla, resolverlo antes de pulir el escritorio.
2. **Una persona completa la tarea.** En un navegador con JSPI, desde HTTPS y sin instalar nada, abrir Notas, crear una nota y recargar. En modo guardado debe recuperarse tras cerrar y reabrir; en efímero una nueva sesión no debe contenerla. Abrir el mismo enlace desde otro perfil de navegador tampoco debe mostrarla. Repetir el caso guardado desde la CLI en su propio disco.
3. **Proxmox y distribución reales.** Desde el nodo de demo, descargar del registro la imagen fijada, arrancar su Quadlet, comprobar `pveproxy` y `pvedaemon`, entrar por HTTPS y consultar el inventario de PVE. Reiniciar el servicio y verificar sus datos. Si falta el dispositivo o la arquitectura declarada, `status` explica el requisito. La creación de VMs requiere una prueba aparte.
4. **Escritorio a 60 fps.** En un equipo y navegador de referencia documentados, abrir una ventana Wayland junto a Notas, arrastrar y redimensionar durante 30 s a 1280×720. Contar fotogramas distintos presentados, no llamadas a `requestAnimationFrame`. Objetivo: ≥60 en cada intervalo de un segundo en pantalla de al menos 120 Hz; publicar también p95 de tiempo de cuadro, GPU y backend. Una shell fluida o una media de 60 no acreditan este mínimo.

**Primera entrega de ingeniería:** demostrar el punto 1 y abrir una nota servida desde el invitado. Si solo funciona en el nodo, se comunica como prueba de nodo. La beta completa exige además las dos políticas de sesión, el panel real y la medición gráfica.
