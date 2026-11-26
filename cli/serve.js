// SPDX-License-Identifier: MIT
// Copyright (C) 2026 GNX contributors
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";

export async function serveSelector() {
  const assets = new Map();
  for (const [path, file, type] of [
    ["/", "ui/index.html", "text/html; charset=utf-8"],
    ["/selector.js", "dist/selector.js", "application/javascript"],
    ["/gpuix-web_bg.wasm", "dist/gpuix-web_bg.wasm", "application/wasm"],
  ]) {
    const body = await readFile(new URL(file, import.meta.url));
    assets.set(path, { body, type });
  }
  const server = createServer((request, response) => {
    const asset = assets.get(request.url);
    response.writeHead(asset ? 200 : 404, {
      "Content-Type": asset?.type ?? "text/plain",
      "Cross-Origin-Opener-Policy": "same-origin",
      "Cross-Origin-Embedder-Policy": "require-corp",
    });
    response.end(asset?.body ?? "No encontrado");
  });
  server.listen(0, "127.0.0.1", () => console.log(`GNX · http://127.0.0.1:${server.address().port}/ · Ctrl+C para cerrar`));
}
