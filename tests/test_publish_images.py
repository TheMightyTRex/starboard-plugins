"""tools/publish_images.py: pins a built image only when it was built from the files there now (17 November 2026)."""
import contextlib
import glob
import io
import os
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import publish_images as pi  # noqa: E402

D1 = "sha256:" + "a" * 64
D2 = "sha256:" + "b" * 64


class Targets(unittest.TestCase):
    def test_every_image_workflow_is_a_target_with_its_paths(self):
        names = {t["repo"] for t in pi.targets()}
        built = set()
        for wf in glob.glob(os.path.join(ROOT, ".github", "workflows", "*.yml")):
            with open(wf, encoding="utf-8") as f:
                text = f.read()
            m = re.search(r"ghcr\.io/themightytrex/(starboard-plugin-[a-z0-9-]+):\$\{\{", text)
            if m:
                built.add(m.group(1))
        self.assertEqual(names, built)
        for t in pi.targets():
            self.assertTrue(t["paths"], t["repo"])
            self.assertFalse(any(p.startswith(".github/") for p in t["paths"]))

    def test_every_image_is_labelled_with_the_commit_it_was_built_from(self):
        for wf in glob.glob(os.path.join(ROOT, ".github", "workflows", "*.yml")):
            with open(wf, encoding="utf-8") as f:
                text = f.read()
            if "docker/build-push-action" in text:
                self.assertIn("org.opencontainers.image.revision=${{ github.sha }}", text, wf)

    def test_the_publish_workflow_follows_every_image_workflow(self):
        with open(os.path.join(ROOT, ".github", "workflows", "publish.yml"), encoding="utf-8") as f:
            publish = f.read()
        for wf in glob.glob(os.path.join(ROOT, ".github", "workflows", "*.yml")):
            with open(wf, encoding="utf-8") as f:
                text = f.read()
            if "docker/build-push-action" in text:
                name = re.search(r"^name: (.+)$", text, re.M).group(1).strip()
                self.assertIn(f'"{name}"', publish, f"add {name!r} to workflow_run in publish.yml")


class Pinning(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.manifest = os.path.join(self.dir, "starboard-plugin.json")
        with open(self.manifest, "w", encoding="utf-8") as f:
            f.write('{"x": {"image": "ghcr.io/themightytrex/starboard-plugin-demo:1.0.0"}}')
        self.t = {"name": "Demo", "repo": "starboard-plugin-demo", "tag": "1.0.0", "paths": ["demo/app.py"],
                  "pin": ("manifest", self.manifest)}

    def test_a_tag_is_replaced_by_the_digest_and_a_digest_by_a_newer_one(self):
        pi.pin(self.t, D1)
        with open(self.manifest, encoding="utf-8") as f:
            text = f.read()
        self.assertIn(f"starboard-plugin-demo@{D1}\"", text)
        self.assertEqual(pi.pinned(self.t), D1)
        pi.pin(self.t, D2)
        self.assertEqual(pi.pinned(self.t), D2)
        with open(self.manifest, encoding="utf-8") as f:
            text = f.read()
        self.assertNotIn(D1, text)

    def test_every_manifest_naming_the_image_is_pinned_too(self):
        other = os.path.join(self.dir, "other")
        os.mkdir(other)
        hand = os.path.join(other, "starboard-plugin.json")
        with open(hand, "w", encoding="utf-8") as f:
            f.write(f'{{"image": "ghcr.io/themightytrex/starboard-plugin-demo@{D1}"}}')
        unrelated = os.path.join(self.dir, "unrelated")
        os.mkdir(unrelated)
        unrelated_manifest = os.path.join(unrelated, "starboard-plugin.json")
        with open(unrelated_manifest, "w", encoding="utf-8") as f:
            f.write(f'{{"image": "ghcr.io/themightytrex/starboard-plugin-else@{D1}"}}')
        pi.pin(self.t, D2, root=self.dir)
        with open(hand, encoding="utf-8") as f:
            hand_text = f.read()
        with open(unrelated_manifest, encoding="utf-8") as f:
            unrelated_text = f.read()
        self.assertIn(D2, hand_text)
        self.assertIn(D1, unrelated_text)

    def test_on_main_every_manifest_of_the_shared_image_names_the_same_digest(self):
        with open(os.path.join(ROOT, "tools", "examples-digest.txt"), encoding="utf-8") as f:
            digest = f.read().strip()
        for m in glob.glob(os.path.join(ROOT, "*", "starboard-plugin.json")):
            with open(m, encoding="utf-8") as f:
                text = f.read()
            for d in re.findall(r"starboard-plugin-examples@(sha256:[0-9a-f]{64})", text):
                self.assertEqual(d, digest, m)

    def run_main(self, digest, revision, same):
        with mock.patch.object(pi, "targets", return_value=[self.t]), \
             mock.patch.object(pi, "registry", return_value=(digest, revision)), \
             mock.patch.object(pi, "same_files", return_value=same):
            pi.main([])
        return pi.pinned(self.t)

    def test_pinned_only_when_built_from_the_same_files(self):
        self.assertEqual(self.run_main(D1, "abc1234", False), "")
        self.assertEqual(self.run_main(D1, None, True), "")
        self.assertEqual(self.run_main(None, None, True), "")
        self.assertEqual(self.run_main(D1, "abc1234", True), D1)

    def said(self, tag_found, pinned_revision, same):
        """What main says when the version's tag is not in the registry but a digest is pinned (DASH-592)."""
        pi.pin(self.t, D2)
        def reg(repo, ref):
            return (None, None) if ref == self.t["tag"] else (ref, pinned_revision)
        out = io.StringIO()
        with mock.patch.object(pi, "targets", return_value=[self.t]), mock.patch.object(pi, "registry", side_effect=reg), \
             mock.patch.object(pi, "same_files", return_value=same), contextlib.redirect_stdout(out):
            pi.main([])
        return out.getvalue(), pi.pinned(self.t)

    def test_a_version_bumped_for_words_needs_no_new_image(self):
        text, kept = self.said(False, "abc1234", True)
        self.assertIn("no new image needed", text)
        self.assertNotIn("not built yet", text)
        self.assertEqual(kept, D2)

    def test_a_changed_file_since_the_pinned_image_is_still_reported(self):
        text, kept = self.said(False, "abc1234", False)
        self.assertIn("not built yet", text)
        self.assertEqual(kept, D2)
        text, _ = self.said(False, None, True)
        self.assertIn("not built yet", text)

    def test_same_files_compares_with_git(self):
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        self.assertTrue(pi.same_files(head, ["tools/examples_src.py"]) in (True, False))
        self.assertFalse(pi.same_files("0" * 40, ["tools/examples_src.py"]))
        self.assertFalse(pi.same_files(None, ["tools/examples_src.py"]))
        self.assertFalse(pi.same_files(head, []))


class Registry(unittest.TestCase):
    def test_a_refused_pull_token_is_no_such_tag_not_a_stop(self):
        """An image never pushed gets a 403 for its pull token. That must not stop the images after it (26 December 2026)."""
        import urllib.error
        for code in (401, 403, 404):
            err = urllib.error.HTTPError("https://ghcr.io/token", code, "refused", {}, None)
            with mock.patch.object(pi.urllib.request, "urlopen", side_effect=err):
                self.assertEqual(pi.registry("starboard-plugin-new", "0.1.0"), (None, None))
        err = urllib.error.HTTPError("https://ghcr.io/token", 500, "broken", {}, None)
        with mock.patch.object(pi.urllib.request, "urlopen", side_effect=err):
            with self.assertRaises(urllib.error.HTTPError):
                pi.registry("starboard-plugin-new", "0.1.0")


if __name__ == "__main__":
    unittest.main()
