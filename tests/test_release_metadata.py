import json
from pathlib import Path
import re
import tomllib
import unittest


ROOT = Path(__file__).resolve().parents[1]
RELEASE_VERSION = "0.3.0"
RELEASE_TAG = f"v{RELEASE_VERSION}"


class ReleaseMetadataTests(unittest.TestCase):
    def test_package_and_citation_versions_match(self):
        with (ROOT / "pyproject.toml").open("rb") as handle:
            project = tomllib.load(handle)

        citation = (ROOT / "CITATION.cff").read_text(encoding="utf-8")

        self.assertEqual(project["project"]["version"], RELEASE_VERSION)
        self.assertEqual(project["project"]["license"], "Apache-2.0")
        self.assertRegex(citation, rf'(?m)^version: "{re.escape(RELEASE_VERSION)}"$')
        self.assertRegex(citation, r'(?m)^date-released: "2026-12-25"$')
        self.assertRegex(citation, r'(?m)^license: Apache-2\.0$')

    def test_zenodo_archive_metadata_matches_release_tag(self):
        metadata = json.loads((ROOT / ".zenodo.json").read_text(encoding="utf-8"))

        self.assertEqual(metadata["version"], RELEASE_TAG)
        self.assertEqual(metadata["license"], "Apache-2.0")
        self.assertEqual(
            metadata["related_identifiers"][0]["identifier"],
            f"https://github.com/RFT-SIRM/ARITHION/tree/{RELEASE_TAG}",
        )
        self.assertEqual(metadata["creators"][0]["orcid"], "0009-0007-8052-390X")

    def test_version_badge_and_changelog_match_release(self):
        badge = (ROOT / "docs/badges/package-version.svg").read_text(encoding="utf-8")
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")

        self.assertIn(f"aria-label=\"PACKAGE VERSION: {RELEASE_VERSION}\"", badge)
        self.assertIn(f">{RELEASE_VERSION}</text>", badge)
        self.assertIn(f"## [{RELEASE_VERSION}] — 2026-12-25", changelog)

    def test_previous_release_record_remains_untouched(self):
        # Historical records retain their own versioned metadata and DOI.
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")

        self.assertIn("## [0.2.1] — 2026-12-23", changelog)
        self.assertIn(
            "doi:10.5281/zenodo.25558139",
            readme,
        )


if __name__ == "__main__":
    unittest.main()
