// SPDX-License-Identifier: MIT
// Copyright (C) 2026 GNX contributors
import { createAgent, tool } from "langchain";
import { z } from "zod";
import { describeProfile, profiles } from "./profiles.js";

export const consultProfile = tool(({ profile }) => describeProfile(profile), {
  name: "consultar_perfil",
  description: "Consulta la receta GNX y su prueba de aceptación. No consulta servicios en ejecución.",
  schema: z.object({ profile: z.enum(profiles()) }).strict(),
});

// El integrador aporta el modelo; consultar la herramienta directamente funciona sin él.
export function createProfileGuide(model) {
  return createAgent({
    model,
    tools: [consultProfile],
    systemPrompt: "Explica en español el perfil solicitado usando consultar_perfil. Distingue el plan del estado del servicio: no puedes observar si está en ejecución.",
  });
}
