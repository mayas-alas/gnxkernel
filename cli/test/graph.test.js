// SPDX-License-Identifier: LicenseRef-GNX-No-Public-License
// Copyright (C) 2026 GNX contributors
import { test } from "node:test";
import assert from "node:assert/strict";
import { createAvailabilityGraph } from "../graph.js";
import { createGnx } from "../runtime.js";

test("la receta sin sesión no publica un enlace y las sesiones desconocidas no están listas", async () => {
  const graph = createAvailabilityGraph(createGnx());
  const recipe = (await graph.invoke({ profile: "debian" })).output;
  assert.equal(recipe.recipe.runtime.distro, "debian");
  assert.equal(recipe.availability, "not-checked");
  assert.equal(recipe.url, null);
  const missing = (await graph.invoke({ profile: "debian", session: "missing" })).output;
  assert.equal(missing.availability, "unknown-session");
  assert.equal(missing.url, null);
  await assert.rejects(graph.invoke({ profile: "desconocido" }), /Perfil desconocido/);
});
