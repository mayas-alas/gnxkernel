# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 GNX contributors
"""Small, offline Git fixtures; no API calls or guest/toolchain builds."""

import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import sync_upstream as sync


class FakeAPI:
    def __init__(self, manifest):
        self.manifest = manifest
        self.ref = None
        self.prs = []
        self.calls = []
        self.deny_pr = False

    def optional_ref(self, branch):
        return self.ref

    def sync_prs(self):
        return self.prs

    def candidate_prs(self, branch):
        return [p for p in self.prs if p["head"]["ref"] == branch]

    def request(self, method, path, data=None):
        self.calls.append((method, path, data))
        if path == "/git/blobs":
            import base64
            raw = base64.b64decode(data["content"])
            return {"sha": hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()}
        if path == "/git/trees":
            return {"sha": self.manifest["tree"]}
        if path == "/git/commits":
            # Independently hash the Git commit encoded by the API request.
            import datetime
            fields = ["tree " + data["tree"]] + ["parent " + p for p in data["parents"]]
            for role in ("author", "committer"):
                person = data[role]
                stamp = int(datetime.datetime.fromisoformat(person["date"]).timestamp())
                fields.append(f"{role} {person['name']} <{person['email']}> {stamp} +0000")
            raw = ("\n".join(fields) + "\n\n" + data["message"]).encode()
            return {"sha": hashlib.sha1(f"commit {len(raw)}\0".encode() + raw).hexdigest()}
        if path == "/git/refs":
            if self.ref:
                raise sync.Stop("GitHub POST /git/refs: HTTP 422: Reference already exists")
            self.ref = data["sha"]
            return {}
        if path == "/pulls":
            if self.deny_pr:
                raise sync.Stop("GitHub POST /pulls: HTTP 403: GitHub Actions is not permitted to create or approve pull requests")
            pr = {"html_url": "https://example.test/pr/1", "state": "open", "head": {
                "ref": self.manifest["branch"], "sha": self.manifest["candidate"]}}
            self.prs.append(pr)
            return pr
        return {}


class SyncTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        sync.git(self.repo, "init", "-b", "main")
        self.write("package.json", '{"name":"fixture"}\n')
        self.write("shared.txt", "original\n")
        self.common = self.commit("Base")
        self.write("fork.txt", "fork history\n")
        self.base = self.commit("Fork change")
        sync.git(self.repo, "checkout", "--detach", self.common)
        self.write("upstream.txt", "upstream history\n")
        self.upstream = self.commit("Upstream change")
        self.output = self.root / "output"

    def write(self, name, text):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")

    def commit(self, message):
        sync.git(self.repo, "add", ".")
        sync.git(self.repo, "commit", "-m", message)
        return sync.git(self.repo, "rev-parse", "HEAD")

    def candidate(self):
        return sync.prepare(self.repo, self.base, self.upstream, self.output)

    def test_merge_preserves_both_histories_and_fork_main(self):
        manifest = self.candidate()
        self.assertTrue(sync.ancestor(self.repo, self.base, manifest["candidate"]))
        self.assertTrue(sync.ancestor(self.repo, self.upstream, manifest["candidate"]))
        self.assertEqual(sync.git(self.repo, "rev-parse", "main"), self.base)
        self.assertEqual(sync.git(self.repo, "show", manifest["candidate"] + ":fork.txt"), "fork history")
        self.assertEqual(sync.git(self.repo, "show", manifest["candidate"] + ":upstream.txt"), "upstream history")
        bare = self.root / "bare"
        bare.mkdir()
        self.assertEqual(sync.load_bundle(self.output, bare), manifest)

    def test_noop_creates_no_bundle_or_candidate_ref(self):
        result = sync.prepare(self.repo, self.base, self.common, self.output)
        self.assertEqual(result["status"], "noop")
        self.assertFalse((self.output / "candidate.bundle").exists())
        self.assertNotEqual(sync.git(self.repo, "rev-parse", "--verify", "refs/heads/candidate", check=False).returncode, 0)

    def test_conflict_stops_without_candidate(self):
        sync.git(self.repo, "checkout", "--detach", self.base)
        self.write("shared.txt", "fork\n")
        base = self.commit("Fork conflict")
        sync.git(self.repo, "checkout", "--detach", self.upstream)
        self.write("shared.txt", "upstream\n")
        upstream = self.commit("Upstream conflict")
        with self.assertRaisesRegex(sync.Stop, "shared.txt"):
            sync.prepare(self.repo, base, upstream, self.output)
        self.assertFalse((self.output / "candidate.bundle").exists())

    def test_repeat_has_identical_merge_and_branch(self):
        first = self.candidate()
        second = self.candidate()
        self.assertEqual(first["candidate"], second["candidate"])
        self.assertEqual(first["branch"], second["branch"])

    def test_fast_forward_still_creates_two_parent_merge(self):
        result = sync.prepare(self.repo, self.common, self.upstream, self.output)
        self.assertEqual(sync.git(self.repo, "show", "-s", "--format=%P", result["candidate"]),
                         self.common + " " + self.upstream)

    def test_invalid_integrated_json_blocks_bundle(self):
        self.write("new.json", "{broken\n")
        self.upstream = self.commit("Invalid data")
        with self.assertRaises(json.JSONDecodeError):
            self.candidate()
        self.assertFalse((self.output / "candidate.bundle").exists())

    def test_bundle_tampering_is_rejected(self):
        self.candidate()
        with (self.output / "candidate.bundle").open("ab") as stream:
            stream.write(b"tampered")
        bare = self.root / "bare"
        bare.mkdir()
        with self.assertRaisesRegex(sync.Stop, "checksum"):
            sync.load_bundle(self.output, bare)

    def test_integrated_whitespace_failure_blocks_bundle(self):
        self.write("new.txt", "trailing space \n")
        self.upstream = self.commit("Whitespace failure")
        with self.assertRaisesRegex(sync.Stop, "trailing whitespace"):
            self.candidate()
        self.assertFalse((self.output / "candidate.bundle").exists())

    @patch.object(sync, "require_current")
    def test_publish_is_create_only_and_repeat_reuses_pr(self, current):
        manifest = self.candidate()
        api = FakeAPI(manifest)
        self.assertIn("Opened", sync.publish(self.repo, manifest, api))
        self.assertIn("Existing", sync.publish(self.repo, manifest, api))
        self.assertEqual(sum(path == "/pulls" for _, path, _ in api.calls), 1)
        self.assertEqual(sum(path == "/git/refs" for _, path, _ in api.calls), 1)
        self.assertTrue(all(method in ("GET", "POST") for method, _, _ in api.calls))

    @patch.object(sync, "require_current")
    def test_existing_third_party_branch_is_never_changed(self, current):
        manifest = self.candidate()
        api = FakeAPI(manifest)
        api.ref = self.base
        with self.assertRaisesRegex(sync.Stop, "refusing to update"):
            sync.publish(self.repo, manifest, api)
        self.assertEqual(api.calls, [])

    @patch.object(sync, "require_current")
    def test_earlier_open_sync_pr_blocks_new_candidate(self, current):
        manifest = self.candidate()
        api = FakeAPI(manifest)
        api.prs = [{"head": {"ref": "sync/upstream/earlier"}, "html_url": "https://example.test/pr/older"}]
        with self.assertRaisesRegex(sync.Stop, "earlier synchronization"):
            sync.publish(self.repo, manifest, api)
        self.assertEqual(api.calls, [])

    @patch.object(sync, "require_current")
    def test_closed_candidate_pr_is_not_duplicated(self, current):
        manifest = self.candidate()
        api = FakeAPI(manifest)
        closed = {"head": {"ref": manifest["branch"]}, "state": "closed",
                  "html_url": "https://example.test/pr/closed"}
        with patch.object(api, "candidate_prs", return_value=[closed]):
            with self.assertRaisesRegex(sync.Stop, "closed PR"):
                sync.publish(self.repo, manifest, api)
        self.assertEqual(api.calls, [])

    @patch.object(sync, "require_current")
    def test_workflow_changes_remain_an_artifact(self, current):
        self.write(".github/workflows/from-upstream.yml", "name: upstream\n")
        self.upstream = self.commit("Workflow change")
        manifest = self.candidate()
        api = FakeAPI(manifest)
        self.assertIn("BLOCKED", sync.publish(self.repo, manifest, api))
        self.assertEqual(api.calls, [])
        self.assertEqual(manifest["workflow_changes"], [".github/workflows/from-upstream.yml"])

    @patch.object(sync, "require_current")
    def test_disabled_pr_creation_leaves_reviewable_branch(self, current):
        manifest = self.candidate()
        api = FakeAPI(manifest)
        api.deny_pr = True
        result = sync.publish(self.repo, manifest, api)
        self.assertIn("HTTP 403", result)
        self.assertIn("/compare/main...", result)
        self.assertEqual(api.ref, manifest["candidate"])

    def test_concurrent_main_change_stops_before_ref_creation(self):
        manifest = self.candidate()
        api = FakeAPI(manifest)
        with patch.object(sync, "require_current", side_effect=[None, sync.Stop("main moved")]):
            with self.assertRaisesRegex(sync.Stop, "main moved"):
                sync.publish(self.repo, manifest, api)
        self.assertIsNone(api.ref)
        self.assertFalse(any(path == "/git/refs" for _, path, _ in api.calls))


if __name__ == "__main__":
    unittest.main()
