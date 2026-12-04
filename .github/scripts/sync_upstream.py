# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 GNX contributors
"""Prepare an ancestry-preserving merge without executing candidate code.

The separate publisher consumes only Git objects and a validated manifest. It
never checks out the candidate, runs its scripts, or updates an existing ref.
"""

import argparse
import base64
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request


FORK = "mayas-alas/quetzal"
UPSTREAM = "pithings/unkernel"
SHA = re.compile(r"[0-9a-f]{40}\Z")
IDENTITY = {"name": "Quetzal upstream sync", "email": "sync@users.noreply.github.com"}


class Stop(RuntimeError):
    pass


class MergeConflict(Stop):
    pass


def git(repo, *args, check=True, binary=False, env=None):
    clean = dict(os.environ, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                 GIT_TERMINAL_PROMPT="0", GIT_NO_REPLACE_OBJECTS="1")
    clean.update(env or {})
    result = subprocess.run(
        ["git", "-c", "core.hooksPath=/dev/null", "-c", "credential.helper=",
         "-c", "http.extraHeader=", "-c", "commit.gpgsign=false",
         "-c", "user.name=" + IDENTITY["name"], "-c", "user.email=" + IDENTITY["email"],
         "-C", str(repo), *args],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=clean,
    )
    if check and result.returncode:
        raise Stop(result.stderr.decode("utf-8", errors="replace").strip()
                   or result.stdout.decode("utf-8", errors="replace").strip())
    if not check:
        return result
    return result.stdout if binary else result.stdout.decode("utf-8").strip()


def ancestor(repo, older, newer):
    result = git(repo, "merge-base", "--is-ancestor", older, newer, check=False)
    if result.returncode not in (0, 1):
        raise Stop(result.stderr.decode("utf-8", errors="replace"))
    return result.returncode == 0


def branch_name(base, upstream):
    return f"sync/upstream/{base}-{upstream}"


def inspect_candidate(repo, base, upstream, candidate):
    if not all(SHA.fullmatch(value) for value in (base, upstream, candidate)):
        raise Stop("Invalid commit ID")
    if not ancestor(repo, base, candidate) or not ancestor(repo, upstream, candidate):
        raise Stop("Candidate does not preserve both histories")
    if git(repo, "show", "-s", "--format=%P", candidate).split() != [base, upstream]:
        raise Stop("Candidate must be a merge with exactly the fork and upstream parents")
    git(repo, "diff", "--check", base, candidate)
    # Parse data, never import modules or run package lifecycle/build scripts.
    changed = git(repo, "diff", "--name-only", "-z", "--diff-filter=ACMRT", base,
                  candidate, binary=True).decode("utf-8").split("\0")
    parsed = []
    for path in sorted(set(changed + ["package.json"])):
        if not path.endswith(".json"):
            continue
        mode = git(repo, "ls-tree", candidate, "--", path).split()[0]
        if mode not in ("100644", "100755"):
            raise Stop(f"JSON must be a regular file: {path!r}")
        data = git(repo, "show", f"{candidate}:{path}", binary=True)
        if len(data) > 8 * 1024 * 1024:
            raise Stop(f"JSON exceeds the lightweight check's 8 MiB limit: {path!r}")
        json.loads(data)
        parsed.append(path)
    workflows = git(repo, "diff", "--name-only", "-z", base, candidate, "--",
                    ".github/workflows", binary=True).decode("utf-8").strip("\0").split("\0")
    return {"tree": git(repo, "rev-parse", f"{candidate}^{{tree}}"),
            "json_checked": parsed, "workflow_changes": [p for p in workflows if p]}


def prepare(repo, base, upstream, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    if ancestor(repo, upstream, base):
        return {"status": "noop", "base": base, "upstream": upstream}
    git(repo, "checkout", "--detach", base)
    result = git(repo, "merge", "--no-ff", "--no-commit", upstream, check=False)
    if result.returncode:
        conflicts = git(repo, "diff", "--name-only", "--diff-filter=U", "-z",
                        binary=True).decode("utf-8").strip("\0")
        failure = MergeConflict if conflicts else Stop
        raise failure("Merge stopped; no candidate published. Conflicting paths: "
                   + repr(conflicts.split("\0") if conflicts else []) + "\n"
                   + result.stderr.decode("utf-8", errors="replace")
                   + result.stdout.decode("utf-8", errors="replace"))
    # Identical parents produce the same candidate and immutable ref on reruns.
    stamp = max(int(git(repo, "show", "-s", "--format=%ct", commit))
                for commit in (base, upstream)) + 1
    date = f"{stamp} +0000"
    message = f"Merge {UPSTREAM} main ({upstream}) into Quetzal\n"
    git(repo, "commit", "-m", message, env={
        "GIT_AUTHOR_NAME": IDENTITY["name"], "GIT_AUTHOR_EMAIL": IDENTITY["email"],
        "GIT_COMMITTER_NAME": IDENTITY["name"], "GIT_COMMITTER_EMAIL": IDENTITY["email"],
        "GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date,
    })
    candidate = git(repo, "rev-parse", "HEAD")
    details = inspect_candidate(repo, base, upstream, candidate)
    manifest = {"status": "candidate", "base": base, "upstream": upstream,
                "candidate": candidate, "branch": branch_name(base, upstream),
                "date": datetime.datetime.fromtimestamp(stamp, datetime.timezone.utc).isoformat(),
                "message": message, **details}
    git(repo, "update-ref", "refs/heads/candidate", candidate)
    git(repo, "bundle", "create", str(output.resolve() / "candidate.bundle"),
        "refs/heads/candidate")
    manifest["bundle_sha256"] = hashlib.sha256((output / "candidate.bundle").read_bytes()).hexdigest()
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def remote_head(url):
    with tempfile.TemporaryDirectory() as directory:
        git(directory, "init", "--bare")
        line = git(directory, "ls-remote", "--exit-code", url, "refs/heads/main")
    sha, ref = line.split()
    if ref != "refs/heads/main" or not SHA.fullmatch(sha):
        raise Stop("Unexpected main ref")
    return sha


def require_current(manifest):
    if remote_head(f"https://github.com/{FORK}.git") != manifest["base"]:
        raise Stop("Fork main moved during verification/publication; rerun from the new main")
    if remote_head(f"https://github.com/{UPSTREAM}.git") != manifest["upstream"]:
        raise Stop("Upstream main moved during verification/publication; rerun with its new tip")


def review_text(manifest):
    if manifest["status"] == "noop":
        return (f"Upstream is already an ancestor of fork main; no branch or PR needed.\n\n"
                f"Fork: `{manifest['base']}`; upstream: `{manifest['upstream']}`.\n")
    return (f"Verified candidate `{manifest['candidate']}`\n\n"
            f"Fork parent: `{manifest['base']}`\n\nUpstream parent: `{manifest['upstream']}`\n\n"
            f"Both ancestors, exact merge parents, whitespace check, and "
            f"{len(manifest['json_checked'])} JSON files passed. No upstream scripts were executed.\n\n"
            f"Workflow changes: `{json.dumps(manifest['workflow_changes'])}`. The built-in "
            "token has no configurable Workflows write permission; these changes require human review.\n\n"
            "Download this run's `upstream-candidate` artifact and extract it. In a trusted clone, "
            "use a new local branch name (do not overwrite an existing one):\n\n"
            "```sh\nsha256sum candidate.bundle\ngit bundle verify candidate.bundle\n"
            f"git fetch ./candidate.bundle refs/heads/candidate:refs/heads/review-upstream-{manifest['candidate'][:12]}\n"
            f"git merge-base --is-ancestor {manifest['base']} {manifest['candidate']}\n"
            f"git merge-base --is-ancestor {manifest['upstream']} {manifest['candidate']}\n"
            f"git diff {manifest['base']} {manifest['candidate']}\n```\n\n"
            f"Expected bundle SHA-256: `{manifest['bundle_sha256']}`.\n\n"
            "Review source and workflows before running code. If publication is blocked, a maintainer "
            "can push that new review branch with their own authorized credentials and open a PR "
            "against main. Recheck both remote main tips first. Integrate with **Create a merge commit** "
            "to preserve ancestry; do not squash or rebase. No auto-merge is configured.\n")


class API:
    def __init__(self, token):
        self.token = token

    def request(self, method, path, data=None):
        payload = None if data is None else json.dumps(data).encode()
        req = urllib.request.Request("https://api.github.com/repos/" + FORK + path,
            data=payload, method=method, headers={
                "Authorization": "Bearer " + self.token,
                "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
                "Content-Type": "application/json", "User-Agent": "quetzal-upstream-sync"})
        try:
            with urllib.request.urlopen(req, timeout=60) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            body = error.read().decode("utf-8", errors="replace")
            raise Stop(f"GitHub {method} {path}: HTTP {error.code}: {body}") from error

    def optional_ref(self, branch):
        try:
            return self.request("GET", "/git/ref/heads/" + urllib.parse.quote(branch, safe="/"))["object"]["sha"]
        except Stop as error:
            if "HTTP 404:" in str(error):
                return None
            raise

    def sync_prs(self):
        found = []
        for page in range(1, 101):
            items = self.request("GET", f"/pulls?state=open&base=main&per_page=100&page={page}")
            found.extend(p for p in items if p["head"]["ref"].startswith("sync/upstream/")
                         and (p["head"].get("repo") or {}).get("full_name") == FORK)
            if len(items) < 100:
                return found
        raise Stop("Too many open PRs to establish that publication is unique")

    def candidate_prs(self, branch):
        head = urllib.parse.quote(FORK.split("/")[0] + ":" + branch, safe="")
        return self.request("GET", f"/pulls?state=all&base=main&head={head}&per_page=100")


def check_existing(api, manifest):
    prs = api.sync_prs()
    for pr in prs:
        if pr["head"]["ref"] != manifest["branch"]:
            raise Stop(f"An earlier synchronization still needs review: {pr['html_url']}; "
                       "no branch or PR changed. Review it before rerunning")
        if pr["head"]["sha"] != manifest["candidate"]:
            raise Stop("Existing synchronization PR head differs; refusing to overwrite it")
    for pr in api.candidate_prs(manifest["branch"]):
        if pr["state"] == "closed":
            raise Stop(f"This candidate already has a closed PR: {pr['html_url']}; "
                       "review or reopen it manually instead of creating a duplicate")
    existing = api.optional_ref(manifest["branch"])
    if existing is not None and existing != manifest["candidate"]:
        raise Stop("Candidate branch already belongs to a different commit; refusing to update it")
    return prs, existing


def upload_objects(api, repo, manifest):
    # Ancestors must already be present in this fork network. Otherwise preserve
    # the bundle for a human instead of publishing an incomplete history.
    api.request("GET", "/git/commits/" + manifest["upstream"])
    base_tree = git(repo, "rev-parse", manifest["base"] + "^{tree}")
    raw = git(repo, "diff-tree", "--no-commit-id", "--raw", "-r", "-z", "--no-renames",
              manifest["base"], manifest["candidate"], binary=True).split(b"\0")
    entries = []
    for index in range(0, len(raw) - 1, 2):
        metadata, path = raw[index].decode("ascii").split(), raw[index + 1].decode("utf-8")
        new_mode, new_sha = metadata[1], metadata[3]
        if new_mode == "000000":
            entries.append({"path": path, "mode": metadata[0][1:], "type": "blob", "sha": None})
            continue
        kind = "commit" if new_mode == "160000" else "blob"
        if kind == "blob":
            blob = git(repo, "cat-file", "blob", new_sha, binary=True)
            uploaded = api.request("POST", "/git/blobs", {
                "content": base64.b64encode(blob).decode("ascii"), "encoding": "base64"})
            if uploaded["sha"] != new_sha:
                raise Stop("Uploaded blob differs from verified object")
        entries.append({"path": path, "mode": new_mode, "type": kind, "sha": new_sha})
    tree = api.request("POST", "/git/trees", {"base_tree": base_tree, "tree": entries})
    if tree["sha"] != manifest["tree"]:
        raise Stop("Uploaded tree differs from verified candidate")
    identity = dict(IDENTITY, date=manifest["date"])
    commit = api.request("POST", "/git/commits", {
        "message": manifest["message"], "tree": tree["sha"],
        "parents": [manifest["base"], manifest["upstream"]],
        "author": identity, "committer": identity})
    if commit["sha"] != manifest["candidate"]:
        raise Stop("Uploaded commit differs from verified candidate; no ref created")


def publish(repo, manifest, api):
    require_current(manifest)
    prs, existing = check_existing(api, manifest)
    if prs:
        return "Existing verified synchronization PR: " + prs[0]["html_url"]
    if manifest["workflow_changes"]:
        return ("BLOCKED: candidate changes .github/workflows. GITHUB_TOKEN cannot be granted "
                "Workflows write in workflow permissions. No ref or PR created. "
                "Use the verified bundle and human review instructions above; no settings or secrets changed.")
    if existing is None:
        upload_objects(api, repo, manifest)
        require_current(manifest)
        # POST is create-only, including concurrent collisions. Never PATCH refs,
        # push with force, or fast-forward a branch owned by somebody else.
        api.request("POST", "/git/refs", {"ref": "refs/heads/" + manifest["branch"],
                                         "sha": manifest["candidate"]})
    require_current(manifest)
    # Recheck after object upload to catch PRs opened during publication.
    prs, _ = check_existing(api, manifest)
    if prs:
        return "Existing verified synchronization PR: " + prs[0]["html_url"]
    compare = f"https://github.com/{FORK}/compare/main..." + urllib.parse.quote(manifest["branch"], safe="")
    try:
        pr = api.request("POST", "/pulls", {
            "title": "Merge verified pithings/unkernel main into Quetzal",
            "head": manifest["branch"], "base": "main", "body": review_text(manifest),
            "maintainer_can_modify": False})
    except Stop as error:
        if "HTTP 403:" not in str(error) and "HTTP 422:" not in str(error):
            raise
        # Handle a concurrently created PR as a repeat, never create another.
        prs, _ = check_existing(api, manifest)
        if prs:
            return "Existing verified synchronization PR: " + prs[0]["html_url"]
        return (f"BLOCKED: candidate branch is verified and published, but PR creation was denied.\n\n"
                f"{error}\n\nOpen the comparison manually: {compare}\n\n"
                "The repository must permit Actions to create PRs for automatic PR creation. "
                "No settings were changed. Use Create a merge commit after human review.")
    require_current(manifest)
    return "Opened synchronization PR (no auto-merge): " + pr["html_url"]


def load_bundle(directory, repo):
    directory = Path(directory)
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    for field in ("base", "upstream", "candidate", "tree"):
        if not SHA.fullmatch(manifest[field]):
            raise Stop("Invalid manifest SHA")
    if manifest["status"] != "candidate" or manifest["branch"] != branch_name(manifest["base"], manifest["upstream"]):
        raise Stop("Invalid candidate manifest")
    bundle = directory.resolve() / "candidate.bundle"
    if hashlib.sha256(bundle.read_bytes()).hexdigest() != manifest["bundle_sha256"]:
        raise Stop("Bundle checksum mismatch")
    git(repo, "init", "--bare")
    git(repo, "bundle", "verify", str(bundle))
    git(repo, "fetch", "--no-tags", str(bundle), "refs/heads/candidate:refs/heads/candidate")
    if git(repo, "rev-parse", "refs/heads/candidate") != manifest["candidate"]:
        raise Stop("Bundle head differs from manifest")
    details = inspect_candidate(repo, manifest["base"], manifest["upstream"], manifest["candidate"])
    if any(details[key] != manifest[key] for key in details):
        raise Stop("Candidate data differs from verified manifest")
    return manifest


def summary(text):
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as stream:
            stream.write(text + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "publish"))
    parser.add_argument("--directory", required=True)
    parser.add_argument("--report-conflicts", action="store_true",
                        help="Report expected merge conflicts as a read-only rehearsal outcome")
    args = parser.parse_args()
    directory = Path(args.directory).resolve()
    started = time.monotonic()
    try:
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            if args.mode == "prepare":
                if directory.exists() and any(directory.iterdir()):
                    raise Stop("Output directory must be empty; choose a fresh directory")
                git(repo, "init")
                for name, slug in (("fork", FORK), ("upstream", UPSTREAM)):
                    git(repo, "fetch", "--no-tags", f"https://github.com/{slug}.git",
                        f"refs/heads/main:refs/remotes/{name}/main")
                base = git(repo, "rev-parse", "refs/remotes/fork/main")
                upstream = git(repo, "rev-parse", "refs/remotes/upstream/main")
                counts = git(repo, "rev-list", "--left-right", "--count", base + "..." + upstream)
                summary(f"Read-only inputs: fork `{base}`, upstream `{upstream}`; "
                        f"fork-only / upstream-only commits: `{counts}`.")
                result = prepare(repo, base, upstream, directory)
                require_current(result)
                text = review_text(result)
                (directory / "review.md").write_text(text, encoding="utf-8")
                if os.environ.get("GITHUB_OUTPUT"):
                    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as stream:
                        stream.write(f"status={result['status']}\n")
                summary(text)
            else:
                if (os.environ.get("GITHUB_REPOSITORY") != FORK
                        or os.environ.get("GITHUB_REF") != "refs/heads/main"
                        or os.environ.get("GITHUB_EVENT_NAME") not in ("schedule", "workflow_dispatch")):
                    raise Stop("Publication is allowed only from this fork's main schedule/dispatch")
                manifest = load_bundle(directory, repo)
                summary(review_text(manifest))
                outcome = publish(repo, manifest, API(os.environ["GH_TOKEN"]))
                summary(outcome)
                if outcome.startswith("BLOCKED"):
                    print("::warning::Publication needs human review; see the job summary")
    except MergeConflict as error:
        summary("BLOCKED by merge conflicts: " + str(error))
        if args.mode != "prepare" or not args.report_conflicts:
            return 1
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as stream:
                stream.write("status=conflict\n")
        summary("Read-only rehearsal completed with conflicts; no candidate, branch or PR published.")
    except (Stop, ValueError, KeyError, OSError) as error:
        summary("STOPPED: " + str(error))
        return 1
    finally:
        summary(f"Elapsed: {time.monotonic() - started:.3f} seconds.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
