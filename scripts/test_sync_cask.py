# SPDX-License-Identifier: MIT
import io
import os
import plistlib
import struct
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from macos_release_zip import CPU, EXEC, PLIST, verify_macos_zip
from sync_cask import API, DOWNLOAD, SafeRedirect, assess, checksums, current, render, apply, request_for


def fixture(arch, version="0.3.5", extra=None):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr(EXEC, struct.pack("<IIIIIIII", 0xFEEDFACF, CPU[arch], 0, 2, 0, 0, 0, 0))
        archive.writestr(PLIST, plistlib.dumps({
            "CFBundleIdentifier": "app.notepadcp.editor",
            "CFBundleExecutable": "NotepadCP",
            "CFBundleVersion": version,
            "CFBundleShortVersionString": version,
        }))
        if extra is not None:
            archive.writestr(extra, b"unexpected")
    return stream.getvalue()


class VerifyTests(unittest.TestCase):
    def test_api_authentication_does_not_reach_downloads_or_redirects(self):
        # This is a deliberately fake test credential, never a real secret.
        with patch.dict(os.environ, {"NOTEPADCP_GITHUB_API_TOKEN": "fake-test-value"}):
            api_req = request_for(API + "/releases/latest")
            self.assertEqual(api_req.get_header("Authorization"), "Bearer fake-test-value")
            self.assertNotIn("Authorization", api_req.headers)
            archive_req = request_for(DOWNLOAD + "v0.3.5/test.zip")
            self.assertFalse(archive_req.has_header("Authorization"))
            redirect = "https://release-assets.githubusercontent.com/test.zip"
            with self.assertRaises(ValueError):
                SafeRedirect().redirect_request(api_req, None, 302, "Found", {}, redirect)
            redirected = SafeRedirect().redirect_request(archive_req, None, 302, "Found", {}, redirect)
            self.assertFalse(redirected.has_header("Authorization"))
            with self.assertRaises(ValueError):
                request_for("https://api.github.com/repos/unrelated/project/releases/latest")
            with self.assertRaises(ValueError):
                SafeRedirect().redirect_request(archive_req, None, 302, "Found", {}, "https://not-github.test/file")
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(request_for(API + "/releases/latest").has_header("Authorization"))

    def test_arch_version_and_layout(self):
        for arch in CPU:
            verify_macos_zip(fixture(arch), "0.3.5", arch)
        for bad in (
            fixture("x86_64"),
            fixture("arm64", "0.3.4"),
            fixture("arm64", extra="../unexpected"),
            fixture("arm64", extra="other.app/Contents/MacOS/unexpected"),
        ):
            with self.assertRaises(ValueError):
                verify_macos_zip(bad, "0.3.5", "arm64")

    def test_digest_list(self):
        good = f"{'a'*64}  a.zip\n{'b'*64}  b.zip\n".encode()
        self.assertEqual(checksums(good, {"a.zip", "b.zip"})["a.zip"], "a"*64)
        for wrong in (good + good, good.splitlines()[0], good.replace(b"a.zip", b"../a.zip")):
            with self.assertRaises(ValueError):
                checksums(wrong, {"a.zip", "b.zip"})

    def test_monotonic_and_same_version(self):
        old = ("0.3.5", "a"*64, "b"*64)
        self.assertFalse(assess(old, old))
        self.assertTrue(assess(old, ("0.3.6", "c"*64, "d"*64)))
        for bad in (("0.3.4", "c"*64, "d"*64), ("0.3.5", "c"*64, "d"*64)):
            with self.assertRaises(ValueError):
                assess(old, bad)

    def test_template_idempotence(self):
        new = ("0.3.5", "a"*64, "b"*64)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "notepadcp.rb"
            apply(path, new)
            self.assertEqual(current(path), new)
            apply(path, new)
            self.assertEqual(path.read_text(), render(*new))
            path.write_text(path.read_text() + "# unauthorized change\n")
            with self.assertRaises(ValueError):
                current(path)


if __name__ == "__main__":
    unittest.main()
