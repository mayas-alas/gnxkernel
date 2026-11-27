<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
<!-- Copyright (C) 2026 GNX contributors -->

<img src="web/public/gnxkernel.svg" alt="" width="56">

# GNX

GNX abre un perfil Linux como sesión y entrega un enlace cuando el servicio responde. El primer perfil ejecutable, `debian`, arranca Debian ARM64 y sirve una página desde el invitado. `notas` y `compute` son recetas de diseño del [primer ciclo](docs/primer-ciclo.md).

## Usar un build de GNX

Descarga `gnx-kernel.tgz`, `gnx-cli.tgz`, `debian.erofs` y `SHA256SUMS` de la misma [prerelease de GNX](https://github.com/mayas-alas/gnxkernel/releases). Verifica los archivos descargados frente al manifiesto. En un directorio de proyecto, con Node 24 o posterior:

```sh
npm install ./gnx-kernel.tgz ./gnx-cli.tgz
npx gnx perfiles
npx gnx plan debian
npx gnx guia debian
GNX_DISTRO_DIR="$PWD" npx gnx start debian
```

`start` imprime el enlace loopback tras verificarlo. `Ctrl+C` cierra la sesión efímera. Si omites `GNX_DISTRO_DIR`, el SDK obtiene Debian de la publicación de GNX correspondiente a la versión instalada y comprueba tamaño y SHA-256. Los paquetes se distribuyen en GitHub.

El escritorio GNX se distribuye en `gnx-desktop.tar.gz`. Extráelo y ejecuta `node server/index.mjs` desde ese directorio; abre la URL que imprime el servidor. Para una instalación remota, sirve el escritorio por HTTPS con sus cabeceras de aislamiento. El empaquetado usa el logo GNX y las imágenes de invitado del mismo build.

## SDK

El paquete `@mayas-alas/gnx-kernel` compila el motor y el SDK TypeScript de este repositorio. Conserva el contrato de bajo nivel: consola y streams, `write`, `resize`, `sync`, `stats`, ejecución de procesos, discos y `exited`.

```js
import { createKernel, fetchDistro } from "@mayas-alas/gnx-kernel";

const vm = await createKernel({ distro: await fetchDistro("debian") });
vm.onOutput(bytes => process.stdout.write(bytes));
vm.resize(120, 40);
console.log(await vm.exec("/bin/uname", ["-a"]));
await vm.sync();
console.log(vm.stats());
vm.write("poweroff\n");
console.log(await vm.exited);
```

La capa GNX añade **perfil**, **sesión** y **disponibilidad**. El grafo observa la URL de una sesión del SDK; una receta por sí sola no está lista ni tiene un enlace.

```js
import { createGnx } from "@mayas-alas/gnx/runtime";
import { createAvailabilityGraph } from "@mayas-alas/gnx/graph";

const gnx = createGnx();
const session = await gnx.start("debian");
try {
  const graph = createAvailabilityGraph(gnx);
  const { output } = await graph.invoke({ profile: session.profile, session: session.id });
  console.log(output.availability, output.url);
  // Usa el enlace mientras la sesión está abierta.
} finally {
  await session.stop();
}
```

## Fuentes y compilación

- [`cli/profiles.json`](cli/profiles.json) es el catálogo editable. [`cli/runtime.js`](cli/runtime.js) aplica la receta; [LangGraph](cli/graph.js) lee el perfil y consulta la disponibilidad.
- [`guest/base`](guest/base) contiene el initramfs y el entorno común. [`guest/distro/debian/rootfs`](guest/distro/debian/rootfs) contiene el árbol de Debian, incluido [`usr/sbin/gnx-serve`](guest/distro/debian/rootfs/usr/sbin/gnx-serve).
- [`js/`](js) es el SDK de Node y navegador; [`kernel/`](kernel) y [`src/`](src) contienen los parches de Linux y el emulador. [`web/`](web) contiene el escritorio y su marca.
- [GNX ingest](.github/workflows/release.yml) compila desde un checkout Linux. Para compilar localmente, usa `./setup.sh --check` y el flujo como referencia. El build emite `BUILD.json` y `SHA256SUMS`; los `.wasm` y discos generados salen en los paquetes de la publicación.

GNX parte del código de [unkernel](https://github.com/pithings/unkernel). Las atribuciones y componentes de terceros están en [THIRD-PARTY.md](THIRD-PARTY.md).
