"""Tests for the release-notes action's breaking-change extraction and validation."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills" / "authoring-release-notes" / "scripts"))

from breaking_changes import render_build_stamp, render_breaking_section  # noqa: E402
from extract_breaking_changes import extract_breaking_changes  # noqa: E402
from generate_release_notes import Change, ReleaseNotes  # noqa: E402
from prompt import PROMPT  # noqa: E402
from validate_release_notes import validate_breaking_section  # noqa: E402

COMMIT = "c6845825dcb07a1cc3dccc7b16cd5a4c19757c7a"
REPO = "accelerate-data/studio"
VALID_BODY = """## Summary

Intro text padded to push the breaking section past four hundred characters. """ + ("x" * 420) + """

## Breaking change

### Every saved key must be re-entered

#### Who is affected
Every saved key.

#### What to do
1. Open settings.
2. Enter the key.

#### Not affected
Cloud roles.
"""


def notes_with(changes: list[Change]) -> ReleaseNotes:
    return ReleaseNotes(
        tag="v0.1.94",
        previous_tag="v0.1.93",
        date="2026-12-21",
        repo_name=REPO,
        tag_commit=COMMIT,
        changes={"breaking": [], "features": changes, "fixes": [], "docs": [], "internal": [], "other": []},
    )


class ExtractBreakingChangesTests(unittest.TestCase):
    def test_labeled_valid_block_yields_record_even_past_400_chars(self) -> None:
        change = Change(
            message="VD-1: thing",
            sha="abc1234",
            author="alice",
            pr_number=7467,
            pr_labels=["breaking"],
            body=VALID_BODY,
        )
        records, errors = extract_breaking_changes(notes_with([change]))
        self.assertEqual(errors, [])
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["pr_number"], 7467)
        self.assertEqual(records[0]["headline"], "Every saved key must be re-entered")
        self.assertIn("#### What to do", records[0]["markdown"])

    def test_labeled_pr_without_block_is_an_error(self) -> None:
        change = Change(
            message="VD-2: thing",
            sha="abc1235",
            author="bob",
            pr_number=7656,
            pr_labels=["breaking"],
            body="## Summary\nNo section.\n",
        )
        records, errors = extract_breaking_changes(notes_with([change]))
        self.assertEqual(records, [])
        self.assertTrue(any("#7656" in error for error in errors), errors)

    def test_unlabeled_valid_block_still_surfaces(self) -> None:
        change = Change(
            message="VD-3: thing",
            sha="abc1236",
            author="carol",
            pr_number=7529,
            pr_labels=[],
            body=VALID_BODY,
        )
        records, errors = extract_breaking_changes(notes_with([change]))
        self.assertEqual(errors, [])
        self.assertEqual([record["pr_number"] for record in records], [7529])

    def test_malformed_block_is_an_error(self) -> None:
        change = Change(
            message="VD-4: thing",
            sha="abc1237",
            author="dave",
            pr_number=7600,
            pr_labels=["breaking"],
            body="## Breaking change\n\n#### What to do\n1. step\n",
        )
        records, errors = extract_breaking_changes(notes_with([change]))
        self.assertEqual(records, [])
        self.assertTrue(any("#7600" in error and "headline" in error for error in errors), errors)


class ValidateBreakingSectionTests(unittest.TestCase):
    RECORD = {
        "pr_number": 7467,
        "author": "alice",
        "headline": "Every saved key must be re-entered",
        "markdown": "### Every saved key must be re-entered\n\n#### What to do\n1. Open settings.\n",
    }

    def markdown(self, records: list[dict[str, str]]) -> str:
        stamp = render_build_stamp("2026-12-21", COMMIT, REPO)
        section = render_breaking_section(records, "v0.1.94", "2026-12-21", COMMIT, REPO)
        return f"## [v0.1.94] - 2026-12-21\n\n{stamp}\n\nOverview.\n\n{section}\n### ✨ New Features\n\n- x (#1) @alice\n"

    def test_valid_block_and_stamp_pass(self) -> None:
        errors = validate_breaking_section(
            self.markdown([self.RECORD]), [self.RECORD], "v0.1.94", "2026-12-21", COMMIT, REPO
        )
        self.assertEqual(errors, [])

    def test_missing_block_fails(self) -> None:
        markdown = self.markdown([])
        errors = validate_breaking_section(
            markdown, [self.RECORD], "v0.1.94", "2026-12-21", COMMIT, REPO
        )
        self.assertTrue(any("Breaking change" in error for error in errors), errors)

    def test_paraphrased_block_fails(self) -> None:
        markdown = self.markdown([self.RECORD]).replace(
            "#### Every saved key must be re-entered", "#### Enter your key again"
        )
        errors = validate_breaking_section(
            markdown, [self.RECORD], "v0.1.94", "2026-12-21", COMMIT, REPO
        )
        self.assertTrue(any("verbatim" in error.lower() or "Breaking change" in error for error in errors), errors)

    def test_no_records_and_no_breaking_heading_passes(self) -> None:
        errors = validate_breaking_section(
            self.markdown([]), [], "v0.1.94", "2026-12-21", COMMIT, REPO
        )
        self.assertEqual(errors, [])

    def test_no_records_but_unexpected_breaking_heading_fails(self) -> None:
        markdown = self.markdown([]) + "\n### ⚠️ Breaking changes\n\n- invented (#1) @alice\n"
        errors = validate_breaking_section(
            markdown, [], "v0.1.94", "2026-12-21", COMMIT, REPO
        )
        self.assertTrue(any("unexpected" in error.lower() for error in errors), errors)

    def test_missing_build_stamp_fails(self) -> None:
        markdown = self.markdown([self.RECORD]).replace(
            render_build_stamp("2026-12-21", COMMIT, REPO), ""
        )
        errors = validate_breaking_section(
            markdown, [self.RECORD], "v0.1.94", "2026-12-21", COMMIT, REPO
        )
        self.assertTrue(any("build stamp" in error.lower() for error in errors), errors)


class PromptTests(unittest.TestCase):
    def test_prompt_forbids_agent_written_breaking_section(self) -> None:
        self.assertIn("Do not write a breaking changes section", PROMPT)
        self.assertIn("generator inserts", PROMPT)
        self.assertNotIn("### ⚠️ Breaking Changes` when applicable", PROMPT)


if __name__ == "__main__":
    unittest.main()
