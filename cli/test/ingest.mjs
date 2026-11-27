// SPDX-License-Identifier: LicenseRef-GNX-No-Public-License
// Copyright (C) 2026 GNX contributors
import assert from "node:assert/strict";
import { createGnx } from "@mayas-alas/gnx/runtime";
import { createAvailabilityGraph } from "@mayas-alas/gnx/graph";

const runtime = createGnx({ distroDir: process.env.GNX_DISTRO_DIR });
const session = await runtime.start("debian");
const graph = createAvailabilityGraph(runtime);
const input = { profile: "debian", session: session.id };
try {
  const { output } = await graph.invoke(input);
  assert.equal(output.availability, "ready");
  assert.equal(output.url, session.url);
  const response = await fetch(output.url);
  assert.ok(response.ok);
  assert.match(await response.text(), /gnx-debian-ready/);
  const machine = await session.vm.exec("/bin/uname", ["-m"]);
  assert.equal(machine.exitCode, 0);
  assert.equal(machine.stdout.trim(), "aarch64");
  console.log(`GNX Debian: ${machine.stdout.trim()}, link verified through LangGraph`);
} finally {
  await session.stop();
}
assert.equal((await graph.invoke(input)).output.availability, "unknown-session");
await assert.rejects(fetch(session.url));
