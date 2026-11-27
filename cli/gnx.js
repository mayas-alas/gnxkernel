#!/usr/bin/env node
// SPDX-License-Identifier: LicenseRef-GNX-No-Public-License
// Copyright (C) 2026 GNX contributors
import { describeProfile, profiles } from "./profiles.js";

const [command, id, ...extra] = process.argv.slice(2);
const usage = `GNX · Perfiles y sesiones\n  gnx perfiles\n  gnx plan <perfil>\n  gnx guia <perfil>   (LangGraph)\n  gnx start debian    (sesión efímera con enlace local)`;
try {
  if (!command || (command === "--help" && !id)) console.log(usage);
  else if (command === "perfiles" && !id) console.log(profiles().join("\n"));
  else if (["plan", "guia"].includes(command) && id && !extra.length) {
    const profile = command === "plan" ? describeProfile(id)
      : (await (await import("./graph.js")).createAvailabilityGraph().invoke({ profile: id })).output.recipe;
    console.log(`${profile.name} · ${profile.target}\n${profile.purpose}\nVista: ${profile.view}\nDatos: ${profile.storage.join(" / ")}\nPara aceptar: ${profile.acceptance}`);
  } else if (command === "start" && id && !extra.length) {
    const { createGnx } = await import("./runtime.js");
    const { createAvailabilityGraph } = await import("./graph.js");
    const runtime = createGnx({ distroDir: process.env.GNX_DISTRO_DIR });
    const session = await runtime.start(id);
    process.once("SIGINT", session.stop);
    process.once("SIGTERM", session.stop);
    try {
      const { output } = await createAvailabilityGraph(runtime).invoke({ profile: id, session: session.id });
      if (output.availability !== "ready") throw new Error("Se perdió el enlace tras arrancar.");
      console.log(`GNX · ${session.id} · ${output.url} · Ctrl+C para cerrar`);
      await session.vm.exited;
    } finally {
      process.off("SIGINT", session.stop);
      process.off("SIGTERM", session.stop);
      await session.stop();
    }
  } else throw new Error(usage);
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
