"""Extract and validate authoritative breaking-change blocks from a PR range."""

from __future__ import annotations

from typing import Any

from breaking_changes import parse_breaking_section
from generate_release_notes import Change, ReleaseNotes


def extract_breaking_changes(
    notes: ReleaseNotes,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Return breaking records keyed by PR and any validation errors.

    A valid ``## Breaking change`` block surfaces even when the PR lacks the
    ``breaking`` label. A PR carrying the label with no valid block is an error.
    """
    records: list[dict[str, Any]] = []
    errors: list[str] = []
    seen: set[str] = set()

    changes: list[Change] = []
    for category_changes in notes.changes.values():
        changes.extend(category_changes)

    for change in changes:
        ref = f"#{change.pr_number}" if change.pr_number else change.sha[:7]
        if ref in seen:
            continue
        seen.add(ref)

        block, block_errors = parse_breaking_section(change.body or "")
        labels = {label.lower() for label in change.pr_labels}
        labeled = "breaking" in labels

        if block is None:
            if labeled:
                errors.append(
                    f"PR {ref} is labeled breaking but has no ## Breaking change section"
                )
            continue

        for error in block_errors:
            errors.append(f"PR {ref}: {error}")
        if block_errors:
            continue

        records.append(
            {
                "pr_number": change.pr_number,
                "author": change.author,
                "headline": block["headline"],
                "markdown": block["markdown"],
            }
        )

    records.sort(key=lambda record: (record.get("pr_number") or 0))
    return records, errors
