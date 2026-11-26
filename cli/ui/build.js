// SPDX-License-Identifier: MIT
// Copyright (C) 2026 GNX contributors
import { join } from "node:path";
import { mkdir, copyFile } from "node:fs/promises";

const outdir = join(import.meta.dir, "../dist");
const bundle = await Bun.build({
  entrypoints: [join(import.meta.dir, "selector.jsx")],
  outdir, target: "browser", format: "esm",
  naming: { entry: "selector.js", asset: "[name].[ext]" },
  minify: true, define: { "process.env.NODE_ENV": '"production"' },
});
if (!bundle.success) throw new AggregateError(bundle.logs, "No se pudo empaquetar el selector");
await mkdir(join(outdir, "licenses"), { recursive: true });
for (const name of ["@gpuix/native", "@gpuix/react", "react", "react-reconciler", "scheduler"]) {
  await copyFile(join(import.meta.dir, "../node_modules", name, "LICENSE"),
    join(outdir, "licenses", name.replace("/", "-") + ".txt"));
}
