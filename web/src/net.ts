// SPDX-License-Identifier: MIT
// Copyright (C) 2026 Pooya Parsa <pooya@pi0.io>
// The page's guest network: the SDK's NetStack over Wisp servers, with the
// plain-HTTP hosts of the route table (config.ts DEFAULT_ROUTES) answered by
// fetch() (the SDK's fetchRoutes()).
import { DEFAULT_WISP_SERVERS, NetStack, fetchRoutes, wispBackend, type NetSpec } from "./sdk.ts";

/** Guest-visible host name to base URL; null or empty: none. */
type Routes = Record<string, string> | null;

/**
 * The page's network: a NetStack whose backend is the fastest of the Wisp
 * servers (default: the SDK's DEFAULT_WISP_SERVERS; the project's server
 * accepts only page origins on its allow list), or none when `enabled` is
 * false (config.ts: `?net=0`, `?wisp=0`; `?wisp=URL[,URL...]` sets `servers`;
 * `routes` is config.ts DEFAULT_ROUTES unless `?routes=0`).
 */
export function browserNet(opts: { enabled: boolean; servers: string[] | null; routes: Routes; log?: (m: string) => void }): NetStack | undefined {
	if (!opts.enabled) return undefined;
	const wisp = wispBackend(opts.servers ?? [...DEFAULT_WISP_SERVERS], { log: opts.log });
	const backend = opts.routes && Object.keys(opts.routes).length ? fetchRoutes(wisp, opts.routes, { log: opts.log }) : wisp;
	return new NetStack({ backend, log: opts.log });
}

/** The same network as a spec, for worker mode (?worker=1): the worker builds the NetStack and opens the WebSocket. */
export function browserNetSpec(opts: { enabled: boolean; servers: string[] | null; routes: Routes }): NetSpec | undefined {
	if (!opts.enabled) return undefined;
	return { kind: "net", backend: { kind: "wisp", servers: opts.servers ?? [...DEFAULT_WISP_SERVERS], routes: opts.routes ?? undefined } };
}

/**
 * The route table, unless its mirror refuses this page's origin: a string
 * route is answered with fetch() from a CORS mirror (mirror.unkernel.dev),
 * which serves an allow list of origins only and answers 403 "Origin not
 * allowed" to every other one (127.0.0.1, a LAN name, another deployment),
 * for which apt prints Ign: and Err: for every file. Asked once per tab
 * session with the first base as the probe (its directory: 404 where the
 * origin is allowed, 403 where not); a refusal drops every route, so the
 * guest's plain HTTP goes through Wisp (?routes=0). No answer (offline, a
 * slow mirror) keeps them.
 */
export async function allowedRoutes(routes: Routes, log?: (m: string) => void): Promise<Routes> {
	if (!routes) return routes;
	const base = Object.values(routes)[0];
	if (!base) return routes;
	let origin: string;
	try { origin = new URL(base).origin; } catch { return routes; }
	const key = `kw-routes:${origin}`;
	const remember = (verdict: "ok" | "blocked"): void => { try { sessionStorage.setItem(key, verdict); } catch {} };
	let seen: string | null = null;
	try { seen = sessionStorage.getItem(key); } catch {}
	if (seen === "ok") return routes;
	if (seen !== "blocked") {
		// A timer of its own, cleared once the answer is read: AbortSignal.timeout() would abort the
		// (already answered) request later, which the browser reports as a failed request.
		const ctl = new AbortController();
		const timer = setTimeout(() => ctl.abort(), 2000);
		let status: number;
		try {
			// A GET whose body is read: a HEAD of this path shows in the browser's network panel as
			// an aborted request (the mirror answers it with a body), and an unread body would stay open.
			const res = await fetch(`${base.replace(/\/+$/, "")}/`, { cache: "no-store", signal: ctl.signal });
			status = res.status;
			await res.arrayBuffer();
		} catch {
			return routes; // no answer: as before
		} finally {
			clearTimeout(timer);
		}
		if (status !== 403) {
			remember("ok");
			return routes;
		}
		remember("blocked");
	}
	log?.(`[net] ${origin} refuses this page's origin (403): the guest's plain HTTP goes through Wisp`);
	return null;
}
