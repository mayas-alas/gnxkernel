// SPDX-License-Identifier: LicenseRef-GNX-No-Public-License
// Copyright (C) 2026 GNX contributors
import catalog from "./profiles.json" with { type: "json" };

export function profiles() {
  return Object.keys(catalog);
}

export function describeProfile(id) {
  if (!Object.hasOwn(catalog, id)) {
    throw new Error(`Perfil desconocido. Disponibles: ${profiles().join(", ")}.`);
  }
  return structuredClone(catalog[id]);
}
