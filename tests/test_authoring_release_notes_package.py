"""Package-level contract tests for the forked authoring-release-notes skill."""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "authoring-release-notes"
MANIFESTS = (
    ROOT / ".claude-plugin" / "plugin.json",
    ROOT / ".codex-plugin" / "plugin.json",
)


class AuthoringReleaseNotesPackageTests(unittest.TestCase):
    def test_skill_directory_has_expected_files(self) -> None:
        for relative in (
            "SKILL.md",
            "action.yml",
            "ATTRIBUTION.md",
            "scripts/agent_script.py",
            "scripts/generate_release_notes.py",
            "scripts/prompt.py",
            "scripts/validate_release_notes.py",
        ):
            self.assertTrue((SKILL / relative).is_file(), relative)

    def test_skill_frontmatter_names_authoring_release_notes(self) -> None:
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        frontmatter = text.split("---", 2)[1]
        self.assertIn("name: authoring-release-notes", frontmatter)

    def test_action_runs_local_scripts_not_upstream_checkout(self) -> None:
        action = (SKILL / "action.yml").read_text(encoding="utf-8")
        self.assertNotIn("OpenHands/extensions", action)
        self.assertIn("${{ github.action_path }}/scripts/", action)

    def test_attribution_records_upstream_and_mit_license(self) -> None:
        attribution = (SKILL / "ATTRIBUTION.md").read_text(encoding="utf-8")
        self.assertIn("OpenHands/extensions", attribution)
        self.assertIn("f51ce01c12b7f398f1217b8c3ce6267881ba93af", attribution)
        self.assertIn("MIT", attribution)
        self.assertIn("Permission is hereby granted", attribution)

    def test_manifests_bump_together_above_pinned_base(self) -> None:
        versions = []
        for manifest_path in MANIFESTS:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            versions.append(manifest["version"])
        self.assertEqual(versions[0], versions[1])
        parts = [int(part) for part in versions[0].split(".")]
        self.assertGreater(tuple(parts), (1, 18, 3))
        self.assertTrue(re.fullmatch(r"\d+\.\d+\.\d+", versions[0]))

    def test_repo_map_lists_new_skill(self) -> None:
        repo_map = (ROOT / "repo-map.json").read_text(encoding="utf-8")
        self.assertIn("authoring-release-notes", repo_map)


if __name__ == "__main__":
    unittest.main()
