"""Every plug-in's Dockerfile pins each base image by digest, so an upstream change cannot break a build by surprise.
Dependabot (.github/dependabot.yml) proposes newer digests."""
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FROM = re.compile(r"^FROM\s+(?:--platform=\S+\s+)?(\S+)(?:\s+AS\s+\S+)?\s*$", re.I)


class BaseImages(unittest.TestCase):
    def dockerfiles(self):
        out = ["Dockerfile"] if os.path.isfile(os.path.join(ROOT, "Dockerfile")) else []
        for d in sorted(os.listdir(ROOT)):
            if d != "drafts" and os.path.isfile(os.path.join(ROOT, d, "Dockerfile")):
                out.append(os.path.join(d, "Dockerfile"))
        return out

    def test_every_base_image_is_pinned_by_digest(self):
        files = self.dockerfiles()
        self.assertGreater(len(files), 20)
        for rel in files:
            stages = set()
            for line in open(os.path.join(ROOT, rel), encoding="utf-8"):
                m = FROM.match(line.strip())
                if not m:
                    continue
                image = m.group(1)
                if image in stages or image == "scratch":  # an earlier stage of the same file
                    continue
                self.assertRegex(image, r"^[^@\s]+:[^@\s]+@sha256:[0-9a-f]{64}$", f"{rel}: {line.strip()} needs a tag and a digest")
                alias = re.search(r"\sAS\s+(\S+)", line, re.I)
                if alias:
                    stages.add(alias.group(1))

    def test_dependabot_watches_the_dockerfiles(self):
        text = open(os.path.join(ROOT, ".github", "dependabot.yml"), encoding="utf-8").read()
        self.assertIn("package-ecosystem: docker", text)


if __name__ == "__main__":
    unittest.main()
