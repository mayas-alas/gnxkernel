// SPDX-License-Identifier: MIT
// Copyright (C) 2026 GNX contributors
import React, { useState } from "react";
import { Button, render } from "@gpuix/react";
import catalog from "../profiles.json";

const ink = "#f7f7fb", lime = "#d0f59b", panel = "#222225";
function Selector() {
  const [id, choose] = useState("notas");
  const profile = catalog[id];
  return <div style={{ flexDirection: "column", padding: 28, gap: 16, background: "#111113" }}>
    <text style={{ color: lime, fontSize: 16 }}>GNX / GUÍA DE SERVICIOS</text>
    <text style={{ color: ink, fontSize: 28 }}>¿Qué quieres abrir?</text>
    <div style={{ flexDirection: "row", gap: 12 }}>
      {Object.entries(catalog).map(([key, p]) =>
        <Button key={key} onClick={() => choose(key)} style={{ padding: 12, background: id === key ? lime : panel }}>
          <text style={{ color: id === key ? "#253516" : ink }}>{p.name}</text>
        </Button>)}
    </div>
    <text style={{ color: ink }}>{profile.purpose}</text>
    <text style={{ color: ink }}>{profile.target}</text>
    <text style={{ color: ink }}>Datos: {profile.storage.join(" / ")}</text>
    <text style={{ color: "#c4a8ff" }}>Vista previa del perfil · no inicia el servicio</text>
  </div>;
}
render(<Selector />, { title: "GNX · Perfiles" });
