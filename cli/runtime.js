// SPDX-License-Identifier: LicenseRef-GNX-No-Public-License
// Copyright (C) 2026 GNX contributors
import { randomUUID } from "node:crypto";
import { createServer } from "node:http";
import { resolve } from "node:path";
import { setTimeout as delay } from "node:timers/promises";
import { describeProfile } from "./profiles.js";

export function createGnx({ distroDir } = {}) {
  const sessions = new Map();

  return {
    async start(profile) {
      const recipe = describeProfile(profile);
      if (!recipe.runtime) throw new Error(`El perfil «${profile}» todavía no tiene runtime.`);
      const { distro, service, port, readyMarker } = recipe.runtime;
      const { createKernel, fetchDistro } = await import("@mayas-alas/gnx-kernel");
      const boot = new AbortController();
      const timer = setTimeout(() => boot.abort(), 60_000);
      let vm;
      try {
        const image = distroDir ? resolve(distroDir, `${distro}.erofs`) : await fetchDistro(distro, { signal: boot.signal });
        vm = await createKernel({ distro: image, signal: boot.signal });
      } finally {
        clearTimeout(timer);
      }
      const id = randomUUID();
      const server = createServer(async (request, response) => {
        if (request.method !== "GET" || request.url !== "/") {
          response.writeHead(404).end();
          return;
        }
        try {
          const page = await vm.fetch(`http://127.0.0.1:${port}/`, { signal: AbortSignal.timeout(2_000) });
          const body = await page.text();
          response.writeHead(page.status, { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store" }).end(body);
        } catch {
          response.writeHead(503).end();
        }
      });
      let closing;
      const close = () => closing ??= new Promise(resolveClose => {
        sessions.delete(id);
        server.close(() => resolveClose());
        server.closeAllConnections();
      });
      const stop = async () => {
        const closed = close();
        vm.stop();
        await Promise.all([closed, vm.exited]);
      };
      try {
        await vm.spawn(service, [String(port)], { timeout: 30_000, pty: false });
        await new Promise((listening, reject) => {
          server.once("error", reject);
          server.listen(0, "127.0.0.1", listening);
        });
        const url = `http://127.0.0.1:${server.address().port}/`;
        const check = async () => {
          try {
            const response = await fetch(url, { signal: AbortSignal.timeout(2_500) });
            return response.ok && (await response.text()).includes(readyMarker);
          } catch {
            return false;
          }
        };
        const deadline = Date.now() + 10_000;
        while (!await check()) {
          if (Date.now() >= deadline) throw new Error(`El servicio de «${profile}» no respondió por ${url}.`);
          await delay(100);
        }
        sessions.set(id, { profile, check, url });
        vm.exited.then(close, close);
        return { id, profile, url, vm, stop };
      } catch (error) {
        await stop();
        throw error;
      }
    },

    async status(profile, id) {
      const session = sessions.get(id);
      if (!session || session.profile !== profile) return { availability: "unknown-session", url: null };
      if (!await session.check() || sessions.get(id) !== session) return { availability: "unavailable", url: null };
      return { availability: "ready", url: session.url };
    },
  };
}
