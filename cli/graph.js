// SPDX-License-Identifier: LicenseRef-GNX-No-Public-License
// Copyright (C) 2026 GNX contributors
import { Annotation, END, START, StateGraph } from "@langchain/langgraph";
import { describeProfile } from "./profiles.js";

const State = Annotation.Root({
  profile: Annotation(),
  session: Annotation(),
  output: Annotation(),
});

export function createAvailabilityGraph(runtime) {
  return new StateGraph(State)
    .addNode("resolveProfile", ({ profile }) => ({
      output: { profile, recipe: describeProfile(profile), availability: "not-checked", url: null },
    }))
    .addNode("observeSession", async ({ profile, session, output }) => {
      if (!session) return {};
      if (!runtime) throw new Error("Consultar una sesión requiere su runtime GNX.");
      return { output: { ...output, session, ...await runtime.status(profile, session) } };
    })
    .addEdge(START, "resolveProfile")
    .addEdge("resolveProfile", "observeSession")
    .addEdge("observeSession", END)
    .compile();
}
