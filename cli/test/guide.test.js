// SPDX-License-Identifier: MIT
// Copyright (C) 2026 GNX contributors
import { test } from "node:test";
import assert from "node:assert/strict";
import { AIMessage, ToolMessage } from "@langchain/core/messages";
import { BaseChatModel } from "@langchain/core/language_models/chat_models";
import { createProfileGuide, consultProfile } from "../agents.js";

test("la guía entrega al modelo el perfil real que pidió, sin un proveedor externo", async () => {
  class Reader extends BaseChatModel {
    _llmType() { return "test"; }
    bindTools() { return this; }
    async _generate(messages) {
      const last = messages.at(-1);
      const message = last instanceof ToolMessage
        ? new AIMessage(JSON.parse(last.content).target)
        : new AIMessage({ content: "", tool_calls: [{ id: "read", name: "consultar_perfil", args: { profile: "compute" } }] });
      return { generations: [{ message, text: "" }] };
    }
  }
  const result = await createProfileGuide(new Reader({})).invoke(
    { messages: [{ role: "user", content: "¿Dónde se ejecuta Cómputo?" }] }, { recursionLimit: 6 });
  assert.match(result.messages.at(-1).content, /amd64 · nodo/);
  await assert.rejects(consultProfile.invoke({ profile: "desconocido" }));
});
