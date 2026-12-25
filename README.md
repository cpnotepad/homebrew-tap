# NotepadCP Homebrew Tap

Install the latest verified stable release on macOS (Intel or Apple Silicon):

```sh
brew install --cask cpnotepad/tap/notepadcp
```

Upgrade or remove the app:

```sh
brew upgrade --cask cpnotepad/tap/notepadcp
brew uninstall --cask notepadcp
```

The Cask uses the architecture-specific ZIPs from the
[official NotepadCP release](https://github.com/cpnotepad/notepadcp/releases),
with fixed SHA-256 checksums. Removing the Cask does not intentionally remove
your files or user settings.

This tap is maintained by NotepadCP, not the Homebrew project. Current upstream
macOS packages are ad-hoc signed and not Apple Developer ID signed or notarized.
Homebrew does not bypass macOS security protections.

## Maintenance

[Sync workflow](https://github.com/cpnotepad/homebrew-tap/actions/workflows/sync-release.yml)
checks hourly and can be run manually. It checks a public, stable GitHub Release,
the exact tag commit and successful desktop CI run, every published asset digest
against `SHA256SUMS`, and both downloaded macOS ZIPs when updating. It refuses
downgrades and same-version checksum changes. The read-only inspection job
hands validated version and digests to the write-scoped publish job. Only the
tap's own ephemeral `GITHUB_TOKEN` is used for read-only public API metadata
requests (avoiding the shared anonymous rate limit) and, separately, for a
normal fast-forward Cask update. Public ZIP downloads never receive the token;
no personal token or signing credential is needed.

Automatic runs (including ordinary pushes) require only an Ubuntu runner.
They verify the release and package contents without claiming an actual macOS
installation or Apple notarization. To additionally perform real Homebrew
installation checks on both macOS architectures, select **Run workflow** and
enable **native_install_check** (off by default). Those optional checks use
native hosted macOS runners and may wait for runner capacity; they do not
disable Gatekeeper or bypass security checks.

For a local verification, run:

```sh
python3 -m unittest discover -s scripts -p 'test_*.py'
python3 scripts/sync_cask.py --force-download
```

## 简体中文

使用上面的命令安装、升级与卸载 NotepadCP，自动匹配 Apple Silicon 和 Intel。
每小时检查正式发布，在通过双架构 ZIP、SHA-256 和发布工作流来源验证后更新 Cask。
目前 macOS 安装包仅 ad-hoc 签名，未经 Apple Developer ID 签名或公证。

日常推送和每小时自动同步只需要 Ubuntu runner，保留正式发布来源、双架构包内容及哈希校验，不代表已经在 macOS 实际安装。需要实机安装验证时，可在 Actions 手动运行工作流并勾选 `native_install_check`（默认关闭），分别验证 Intel 和 Apple Silicon；不会关闭 Gatekeeper。
