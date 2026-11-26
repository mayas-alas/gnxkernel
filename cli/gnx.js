#!/usr/bin/env node
// SPDX-License-Identifier: MIT
// Copyright (C) 2026 GNX contributors
import { describeProfile, profiles } from "./profiles.js";

const [command, id, ...extra] = process.argv.slice(2);
const usage = `GNX · Guía de servicios\n  gnx perfiles\n  gnx plan <perfil>\n  gnx guia <perfil>   (herramienta LangChain local)\n  gnx ui              (selector en tu navegador)`;
try {
  if (!command || (command === "--help" && !id)) console.log(usage);
  else if (command === "perfiles" && !id) console.log(profiles().join("\n"));
  else if (command === "ui" && !id) await (await import("./serve.js")).serveSelector();
  else if (["plan", "guia"].includes(command) && id && !extra.length) {
    const profile = command === "plan" ? describeProfile(id)
      : await (await import("./agents.js")).consultProfile.invoke({ profile: id });
    console.log(`${profile.name} · ${profile.target}\n${profile.purpose}\nVista: ${profile.view}\nDatos: ${profile.storage.join(" / ")}\nPara aceptar: ${profile.acceptance}`);
  } else throw new Error(usage);
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
