"""Unit tests for breaking-change parsing, rendering, assembly and backfill."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills" / "authoring-release-notes" / "scripts"))

from breaking_changes import (  # noqa: E402
    assemble_release_notes,
    parse_breaking_section,
    patch_existing_notes,
    render_breaking_section,
    render_build_stamp,
)

COMMIT = "c6845825dcb07a1cc3dccc7b16cd5a4c19757c7a"
REPO = "accelerate-data/studio"


class ParseBreakingSectionTests(unittest.TestCase):
    def test_valid_block_ends_at_next_level_two_heading_and_ignores_comments(self) -> None:
        body = """## Summary

<!--
## Breaking change
commented example should be ignored
-->

Text.

## Breaking change

### Every saved key must be re-entered

#### Who is affected
Every saved key.

#### What to do
1. Open settings.
2. Enter the key.

#### Not affected
Cloud roles.

## Testing Instructions
- steps
"""
        block, errors = parse_breaking_section(body)
        self.assertEqual(errors, [])
        assert block is not None
        self.assertEqual(block["headline"], "Every saved key must be re-entered")
        self.assertIn("#### Who is affected", block["markdown"])
        self.assertIn("#### What to do", block["markdown"])
        self.assertNotIn("## Testing Instructions", block["markdown"])

    def test_missing_section_is_not_an_error(self) -> None:
        block, errors = parse_breaking_section("## Summary\nNone.\n")
        self.assertIsNone(block)
        self.assertEqual(errors, [])

    def test_missing_headline_is_an_error(self) -> None:
        body = "## Breaking change\n\n#### What to do\n1. Do it.\n"
        block, errors = parse_breaking_section(body)
        assert block is not None
        self.assertTrue(any("headline" in error for error in errors), errors)

    def test_empty_what_to_do_is_an_error(self) -> None:
        body = "## Breaking change\n\n### Do the thing\n\n#### What to do\n\n"
        block, errors = parse_breaking_section(body)
        assert block is not None
        self.assertTrue(any("What to do" in error for error in errors), errors)


class RenderTests(unittest.TestCase):
    def test_build_stamp_has_date_and_commit_hash(self) -> None:
        stamp = render_build_stamp("2026-12-21", COMMIT, REPO)
        self.assertEqual(
            stamp,
            "Built 2026-12-21 from commit [c684582](https://github.com/accelerate-data/studio/commit/c6845825dcb07a1cc3dccc7b16cd5a4c19757c7a).",
        )

    def test_render_demotes_headings_and_appends_build_and_source_line(self) -> None:
        records = [
            {
                "pr_number": 7467,
                "author": "hbanerjee74",
                "headline": "Every saved key must be re-entered",
                "markdown": "### Every saved key must be re-entered\n\n#### Who is affected\nEvery saved key.\n\n#### What to do\n1. Open settings.\n",
            }
        ]
        rendered = render_breaking_section(records, "v0.1.94", "2026-12-21", COMMIT, REPO)
        self.assertTrue(rendered.startswith("### ⚠️ Breaking changes\n"))
        self.assertIn("#### Every saved key must be re-entered", rendered)
        self.assertIn("##### Who is affected", rendered)
        self.assertIn("##### What to do", rendered)
        self.assertIn("First included in: v0.1.94, build 2026-12-21 (commit c684582).", rendered)
        self.assertIn("[#7467](https://github.com/accelerate-data/studio/pull/7467)", rendered)
        self.assertIn("@hbanerjee74", rendered)

    def test_headline_is_level_four_and_children_level_five(self) -> None:
        records = [
            {
                "pr_number": 1,
                "author": "alice",
                "headline": "Headline",
                "markdown": "### Headline\n\n#### Who is affected\nAll.\n\n#### What to do\n1. Step.\n",
            }
        ]
        rendered = render_breaking_section(records, "v0.1.94", "2026-12-21", COMMIT, REPO)
        self.assertIn("#### Headline\n", rendered)
        self.assertIn("##### Who is affected\n", rendered)
        self.assertIn("##### What to do\n", rendered)

    def test_render_returns_empty_for_no_records(self) -> None:
        self.assertEqual(render_breaking_section([], "v0.1.94", "2026-12-21", COMMIT, REPO), "")


class AssembleTests(unittest.TestCase):
    RECORDS = [
        {
            "pr_number": 7467,
            "author": "hbanerjee74",
            "headline": "Every saved key must be re-entered",
            "markdown": "### Every saved key must be re-entered\n\n#### What to do\n1. Open settings.\n",
        }
    ]

    AGENT = """## [v0.1.94] - 2026-12-21

Overview paragraph.

- **Highlight:** thing. (#1) @a

### ⚠️ Breaking Changes

- Old broken paraphrase (#7467) @hbanerjee74

### ✨ New Features

- A feature (#2) @b

**Full Changelog**: https://github.com/accelerate-data/studio/compare/v0.1.93...v0.1.94
"""

    def test_inserts_stamp_and_authoritative_section_and_removes_agent_breaking_section(self) -> None:
        assembled = assemble_release_notes(self.AGENT, self.RECORDS, "v0.1.94", "2026-12-21", COMMIT, REPO)
        self.assertIn("## [v0.1.94] - 2026-12-21\n\nBuilt 2026-12-21", assembled)
        self.assertIn("### ⚠️ Breaking changes", assembled)
        self.assertIn("#### Every saved key must be re-entered", assembled)
        self.assertNotIn("Old broken paraphrase", assembled)
        self.assertNotIn("### ⚠️ Breaking Changes", assembled)
        self.assertLess(assembled.index("### ⚠️ Breaking changes"), assembled.index("- **Highlight:**"))
        self.assertIn("- A feature (#2) @b", assembled)

    def test_no_records_keeps_stamp_and_no_breaking_section(self) -> None:
        assembled = assemble_release_notes(self.AGENT, [], "v0.1.94", "2026-12-21", COMMIT, REPO)
        self.assertIn("Built 2026-12-21 from commit", assembled)
        self.assertNotIn("### ⚠️ Breaking changes", assembled)
        self.assertNotIn("Old broken paraphrase", assembled)
        self.assertIn("- A feature (#2) @b", assembled)


class BackfillTests(unittest.TestCase):
    EXISTING = """## [v0.1.94] - 2026-12-21

Overview paragraph.

- **Highlight:** thing. (#1) @a

### ⚠️ Breaking Changes

- Old broken paraphrase (#7467) @hbanerjee74

### ✨ New Features

- A feature (#2) @b

**Full Changelog**: https://github.com/accelerate-data/studio/compare/v0.1.93...v0.1.94
"""

    RECORDS = [
        {
            "pr_number": 7467,
            "author": "hbanerjee74",
            "headline": "Every saved key must be re-entered",
            "markdown": "### Every saved key must be re-entered\n\n#### What to do\n1. Open settings.\n",
        }
    ]

    def test_patch_preserves_non_breaking_text_and_replaces_breaking_block(self) -> None:
        patched = patch_existing_notes(self.EXISTING, self.RECORDS, "v0.1.94", "2026-12-21", COMMIT, REPO)
        self.assertIn("- **Highlight:** thing. (#1) @a", patched)
        self.assertIn("- A feature (#2) @b", patched)
        self.assertIn("**Full Changelog**:", patched)
        self.assertNotIn("Old broken paraphrase", patched)
        self.assertIn("### ⚠️ Breaking changes", patched)
        self.assertIn("First included in: v0.1.94", patched)
        self.assertIn("Built 2026-12-21 from commit", patched)

    def test_patch_without_breaking_just_stamps_header(self) -> None:
        existing = """## [v0.1.95] - 2026-12-22

Overview.

### ✨ New Features

- A feature (#2) @b

**Full Changelog**: https://example.com
"""
        patched = patch_existing_notes(existing, [], "v0.1.95", "2026-12-22", COMMIT, REPO)
        self.assertIn("Built 2026-12-22 from commit", patched)
        self.assertNotIn("Breaking changes", patched)
        self.assertIn("- A feature (#2) @b", patched)


if __name__ == "__main__":
    unittest.main()
