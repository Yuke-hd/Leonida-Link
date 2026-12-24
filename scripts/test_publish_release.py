"""Exercise publication without contacting GitHub or mutating releases."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import publish_release as publisher


class PublishTests(unittest.TestCase):
    tag = "v0.1.3"
    ipk = f"{publisher.APP}_0.1.3_all.ipk"
    zip = "leonida-link-extension-v0.1.3.zip"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dist = Path(self.tmp.name)
        self.output = self.dist / "output"
        self.repo = "owner/repo"
        env = patch.dict(os.environ, GITHUB_REPOSITORY=self.repo, GITHUB_OUTPUT=str(self.output),
                         GITHUB_EVENT_NAME="push")
        env.start()
        self.addCleanup(env.stop)
        self.calls = []
        self.hosted = {self.ipk: b"existing package", self.zip: b"extension"}
        self.url = f"https://github.com/{self.repo}/releases/download/{self.tag}/{self.ipk}"
        manifest = {"version": "0.1.3", "ipkUrl": self.url}
        (self.dist / "manifest.json").write_text(json.dumps(manifest))
        (self.dist / "apps.json").write_text(json.dumps({"packages": [{"manifest": manifest}]}))
        for name in self.hosted:
            (self.dist / name).write_bytes(b"fresh build")
        self.release = {"id": 1, "tag_name": self.tag, "draft": False, "prerelease": False,
                        "assets": [self.asset(self.ipk)]}
        self.latest = {"id": 1}
        self.tag_sha = "commit"
        self.release_exists = True

    def asset(self, name):
        data = self.hosted[name]
        return {"name": name, "state": "uploaded", "size": len(data),
                "digest": "sha256:" + hashlib.sha256(data).hexdigest(),
                "browser_download_url": f"https://github.com/{self.repo}/releases/download/{self.tag}/{name}"}

    def api(self, endpoint, missing_ok=False):
        if endpoint.endswith("/latest"):
            return self.latest
        return self.release if self.release_exists else None

    def command(self, *args):
        self.calls.append(args)
        if args[:2] == ("git", "rev-parse"):
            return "commit"
        if args[:3] == ("gh", "release", "create"):
            self.release_exists = True
            self.tag_sha = "commit"
            self.release["assets"] = [self.asset(n) for n in self.hosted]
        elif args[:3] == ("gh", "release", "upload"):
            self.release["assets"].extend(self.asset(Path(n).name) for n in args[4:])
        elif args[:3] == ("gh", "release", "download"):
            name = args[5]
            (Path(args[7]) / name).write_bytes(self.hosted[name])
        return ""

    def publish(self):
        with patch.object(publisher, "api", side_effect=self.api), \
             patch.object(publisher, "run", side_effect=self.command), \
             patch.object(publisher, "tag_commit", side_effect=lambda _: self.tag_sha), \
             patch.object(publisher, "validate"):
            publisher.publish(self.tag, self.dist)

    def test_existing_release_upload_missing_only_and_use_hosted_hash(self):
        self.publish()
        uploads = [c for c in self.calls if c[:3] == ("gh", "release", "upload")]
        self.assertEqual(uploads, [("gh", "release", "upload", self.tag, str(self.dist / self.zip))])
        manifest = json.loads((self.dist / "manifest.json").read_text())
        self.assertEqual(manifest["ipkHash"]["sha256"], hashlib.sha256(self.hosted[self.ipk]).hexdigest())
        self.assertEqual(json.loads((self.dist / "apps.json").read_text())["packages"][0]["manifest"], manifest)
        self.assertEqual(self.output.read_text(), "deploy=true\n")

    def test_new_release_creates_tag_at_checked_commit(self):
        self.release_exists = False
        self.tag_sha = None
        self.publish()
        create = next(c for c in self.calls if c[:3] == ("gh", "release", "create"))
        self.assertIn("--target", create)
        self.assertEqual(create[create.index("--target") + 1], "commit")
        self.assertEqual(self.output.read_text(), "deploy=true\n")

    def test_old_release_does_not_deploy(self):
        self.latest = {"id": 2}
        self.publish()
        self.assertEqual(self.output.read_text(), "deploy=false\n")

    def test_wrong_tag_refused(self):
        self.tag_sha = "different"
        with self.assertRaises(RuntimeError):
            self.publish()
        self.assertFalse(any(c[0] == "gh" for c in self.calls))

    def test_immutable_release_refused(self):
        self.release["immutable"] = True
        with self.assertRaises(RuntimeError):
            self.publish()
        self.assertFalse(any(c[0] == "gh" for c in self.calls))

    def test_api_error_not_treated_as_absence(self):
        def denied(*args, **kwargs):
            raise RuntimeError("HTTP 403")
        self.api = denied
        with self.assertRaises(RuntimeError):
            self.publish()
        self.assertFalse(any(c[0] == "gh" for c in self.calls))

    def test_bad_hosted_digest_prevents_feed(self):
        self.release["assets"][0]["digest"] = "sha256:bad"
        with self.assertRaises(RuntimeError):
            self.publish()
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
