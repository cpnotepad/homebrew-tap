#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Verify and synchronize a public, stable NotepadCP release; optional read-only API authentication."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from macos_release_zip import MAX_ASSET_BYTES, verify_macos_zip

REPO = "cpnotepad/notepadcp"
API = f"https://api.github.com/repos/{REPO}"
DOWNLOAD = f"https://github.com/{REPO}/releases/download/"
VERSION = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)")
HASH = re.compile(r"[a-f0-9]{64}")
SHA_LINE = re.compile(r"([a-f0-9]{64})  ([A-Za-z0-9._-]+)")
CASK = Path(__file__).resolve().parents[1] / "Casks/notepadcp.rb"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # API metadata must come from its exact public repository endpoint.
        # Redirects are expected only for public release asset downloads.
        require(not req.full_url.startswith(API + "/"), "Unexpected API redirect")
        target = urlsplit(newurl)
        require(
            target.scheme == "https"
            and target.hostname in ("release-assets.githubusercontent.com", "objects.githubusercontent.com")
            and target.port in (None, 443)
            and target.username is None and target.password is None,
            "Untrusted redirect target",
        )
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def request_for(url: str) -> Request:
    is_api = url.startswith(API + "/")
    require(is_api or url.startswith(DOWNLOAD), "Unexpected request URL")
    req = Request(url, headers={
        "User-Agent": "NotepadCP-Homebrew-Tap",
        "Accept": "application/vnd.github+json" if is_api else "application/octet-stream",
    })
    # On hosted Actions runners, the shared anonymous API quota is often
    # exhausted. Use only the job's own ephemeral read-only GitHub token for
    # these public metadata GETs. Never send credentials to ZIP downloads.
    token = os.environ.get("NOTEPADCP_GITHUB_API_TOKEN") if is_api else None
    if token:
        req.add_unredirected_header("Authorization", "Bearer " + token)
    return req


def get(url: str, limit: int) -> bytes:
    req = request_for(url)
    with build_opener(SafeRedirect()).open(req, timeout=45) as response:
        data = response.read(limit + 1)
    require(0 < len(data) <= limit, "Unexpected response size")
    return data


def api(path: str):
    return json.loads(get(API + "/" + path, 4 * 1024 * 1024))


def version_tuple(version: str):
    require(VERSION.fullmatch(version) is not None, "Invalid stable version")
    return tuple(int(p) for p in version.split("."))


def render(version: str, arm: str, intel: str) -> str:
    version_tuple(version)
    require(HASH.fullmatch(arm) is not None and HASH.fullmatch(intel) is not None and arm != intel, "Invalid architecture checksums")
    return f'''cask "notepadcp" do
  arch arm: "arm64", intel: "x86_64"

  version "{version}"
  sha256 arm:   "{arm}",
         intel: "{intel}"

  url "https://github.com/cpnotepad/notepadcp/releases/download/v#{{version}}/NotepadCP-#{{version}}-macos-#{{arch}}.zip"
  name "NotepadCP"
  desc "Native text and code editor"
  homepage "https://cpnotepad.github.io/"

  livecheck do
    url :url
    strategy :github_latest
  end

  depends_on :macos

  app "NotepadCP.app"

  uninstall quit: "app.notepadcp.editor"
end
'''


def current(path: Path):
    if not path.exists():
        return None
    text = path.read_text(encoding="utf-8")
    match = re.search(r'^  version "([^"]+)"\n  sha256 arm:   "([a-f0-9]{64})",\n         intel: "([a-f0-9]{64})"', text, re.MULTILINE)
    require(match is not None, "Existing Cask format does not match the managed template")
    result = match.groups()
    require(text == render(*result), "Existing Cask differs from managed template; review manually")
    return result


def assess(old, new) -> bool:
    if old is None:
        return True
    require(version_tuple(new[0]) >= version_tuple(old[0]), "Refusing to downgrade Cask")
    if version_tuple(new[0]) == version_tuple(old[0]):
        require(old == new, "Published same-version checksums changed; manual security review required")
        return False
    return True


def tag_commit(tag: str) -> str:
    ref = api(f"git/ref/tags/{tag}")
    require(ref.get("ref") == "refs/tags/" + tag, "Tag ref mismatch")
    obj = ref["object"]
    for _ in range(4):
        require(re.fullmatch(r"[0-9a-f]{40}", obj["sha"]) is not None, "Invalid Git object")
        if obj["type"] == "commit":
            return obj["sha"]
        require(obj["type"] == "tag", "Unexpected tag object")
        obj = api("git/tags/" + obj["sha"])["object"]
    raise ValueError("Nested tag depth exceeded")


def verified_run(tag: str, commit: str):
    query = urlencode({"head_sha": commit, "event": "push", "per_page": 100})
    runs = api("actions/workflows/desktop.yml/runs?" + query)["workflow_runs"]
    matching = [
        r for r in runs
        if r.get("head_sha") == commit and r.get("head_branch") == tag
        and r.get("event") == "push" and r.get("path") == ".github/workflows/desktop.yml"
        and r.get("status") == "completed" and r.get("conclusion") == "success"
    ]
    require(bool(matching), "The matching tag-only desktop workflow has not completed successfully")
    return matching[0]["id"]


def checksums(data: bytes, names: set[str]) -> dict[str, str]:
    result = {}
    for line in data.decode("ascii").splitlines():
        match = SHA_LINE.fullmatch(line)
        require(match is not None and match[2] not in result, "Malformed or duplicate SHA256SUMS row")
        result[match[2]] = match[1]
    require(set(result) == names, "Unexpected SHA256SUMS asset set")
    return result


def metadata(release):
    tag = release.get("tag_name", "")
    require(not release.get("draft") and not release.get("prerelease") and tag.startswith("v"), "Not a published stable release")
    version = tag[1:]
    version_tuple(version)
    require(release.get("author", {}).get("login") == "github-actions[bot]", "Release not published by the designated Actions bot")
    require(release.get("html_url") == f"https://github.com/{REPO}/releases/tag/{tag}", "Unexpected release URL")
    prefix = "NotepadCP-" + version + "-"
    names = {prefix + suffix for suffix in ("macos-arm64.zip", "macos-x86_64.zip", "windows-x64-setup.exe", "windows-x64.zip", "winpe-x64.exe", "linux-x86_64.AppImage")}
    assets = {}
    for asset in release["assets"]:
        name = asset["name"]
        require(name in names | {"SHA256SUMS"} and name not in assets, "Unexpected/duplicate release asset")
        require(asset.get("state") == "uploaded" and 0 < asset["size"] <= MAX_ASSET_BYTES, "Release asset not uploaded or too large")
        require(asset.get("browser_download_url") == DOWNLOAD + tag + "/" + name, "Unexpected release download URL")
        digest = asset.get("digest", "")
        require(isinstance(digest, str) and digest.startswith("sha256:") and HASH.fullmatch(digest[7:]) is not None, "Missing valid GitHub release digest")
        assets[name] = asset
    require(set(assets) == names | {"SHA256SUMS"}, "Incomplete release asset set")
    return tag, version, prefix, names, assets


def verified_release(old, force: bool):
    release = api("releases/latest")
    tag, version, prefix, names, assets = metadata(release)
    commit = tag_commit(tag)
    run = verified_run(tag, commit)
    arm = prefix + "macos-arm64.zip"
    intel = prefix + "macos-x86_64.zip"
    new = (version, assets[arm]["digest"][7:], assets[intel]["digest"][7:])
    changed = assess(old, new)

    def download(name):
        asset = assets[name]
        limit = 8192 if name == "SHA256SUMS" else MAX_ASSET_BYTES
        data = get(DOWNLOAD + tag + "/" + name, limit)
        require(len(data) == asset["size"] and hashlib.sha256(data).hexdigest() == asset["digest"][7:], "GitHub asset size or SHA-256 mismatch: " + name)
        return data

    sums = checksums(download("SHA256SUMS"), names)
    require(all(sums[name] == assets[name]["digest"][7:] for name in names), "SHA256SUMS and GitHub asset digests disagree")
    if changed or force:
        verify_macos_zip(download(arm), version, "arm64")
        verify_macos_zip(download(intel), version, "x86_64")
    print(f"Verified published {tag}, tag commit {commit}, desktop CI run {run}; changed={changed}")
    return new, changed


def apply(path: Path, new) -> None:
    # The caller passes only validated numeric version and 64-hex digests.
    old = current(path)
    if assess(old, new):
        path.write_text(render(*new), encoding="utf-8", newline="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force-download", action="store_true")
    parser.add_argument("--apply", action="store_true", help="Verify live upstream and apply locally")
    parser.add_argument("--apply-verified", nargs=3, metavar=("VERSION", "ARM_SHA", "INTEL_SHA"))
    parser.add_argument("--github-output", type=Path)
    args = parser.parse_args()
    if args.apply_verified:
        require(not args.apply and not args.github_output, "Conflicting flags")
        apply(CASK, tuple(args.apply_verified))
        return
    old = current(CASK)
    new, changed = verified_release(old, args.force_download)
    if args.apply:
        apply(CASK, new)
    if args.github_output:
        output = f"changed={'true' if changed else 'false'}\nversion={new[0]}\narm_sha={new[1]}\nintel_sha={new[2]}\n"
        with args.github_output.open("a", encoding="utf-8") as stream:
            stream.write(output)


if __name__ == "__main__":
    main()
