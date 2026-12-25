"""Breaking-change parsing, rendering, assembly and historical backfill helpers."""

from __future__ import annotations

import re
from typing import Any

HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
LEVEL_TWO_HEADING_RE = re.compile(r"^##\s+")
BREAKING_PR_HEADING_RE = re.compile(r"^##\s+Breaking change\s*$", re.IGNORECASE)
HEADLINE_RE = re.compile(r"^###\s+(.+?)\s*$")
SUBHEADING_RE = re.compile(r"^#{1,4}\s+")
CHILD_LEVEL_RE = re.compile(r"^###\s+")
WHAT_TO_DO_RE = re.compile(r"^####\s+What to do\s*$", re.IGNORECASE)
RELEASE_BREAKING_HEADING_RE = re.compile(
    r"^###\s+(?:⚠️\s*)?Breaking changes?\s*$", re.IGNORECASE | re.MULTILINE
)
BUILD_STAMP_RE = re.compile(r"^Built .+ from commit ")


def parse_breaking_section(body: str) -> tuple[dict[str, str] | None, list[str]]:
    """Find and validate the first ``## Breaking change`` block in a PR body."""
    cleaned = HTML_COMMENT_RE.sub("", body or "")
    lines = cleaned.splitlines()

    start = next(
        (index for index, line in enumerate(lines) if BREAKING_PR_HEADING_RE.match(line.strip())),
        None,
    )
    if start is None:
        return None, []

    block_lines: list[str] = []
    for line in lines[start + 1 :]:
        if LEVEL_TWO_HEADING_RE.match(line.strip()):
            break
        block_lines.append(line)

    while block_lines and not block_lines[0].strip():
        block_lines.pop(0)
    while block_lines and not block_lines[-1].strip():
        block_lines.pop()

    markdown = "\n".join(block_lines)
    if not block_lines:
        return {"headline": "", "markdown": ""}, ["Breaking change section is empty; add a ### headline"]

    first = block_lines[0].strip()
    headline_match = HEADLINE_RE.match(first)
    reserved = {
        "what to do",
        "who is affected",
        "not affected",
    }
    if not headline_match or headline_match.group(1).strip().lower() in reserved:
        return (
            {"headline": "", "markdown": markdown},
            ["Breaking change section is missing a ### headline"],
        )

    headline = headline_match.group(1)
    errors: list[str] = []
    if any(CHILD_LEVEL_RE.match(line.strip()) for line in block_lines[1:]):
        errors.append("Breaking change subheadings must use #### level headings")
    if not any(WHAT_TO_DO_RE.match(line.strip()) for line in block_lines):
        errors.append("Breaking change section is missing a #### What to do subsection")
    else:
        subheading_index = next(
            index
            for index, line in enumerate(block_lines)
            if WHAT_TO_DO_RE.match(line.strip())
        )
        action_lines: list[str] = []
        for line in block_lines[subheading_index + 1 :]:
            if SUBHEADING_RE.match(line.strip()):
                break
            action_lines.append(line)
        if not any(line.strip() for line in action_lines):
            errors.append("Breaking change section has an empty #### What to do subsection")

    return {"headline": headline, "markdown": markdown}, errors


def render_build_stamp(build_date: str, commit_sha: str, repo: str) -> str:
    short = commit_sha[:7]
    return (
        f"Built {build_date} from commit [{short}]"
        f"(https://github.com/{repo}/commit/{commit_sha})."
    )


def _demote_headings(markdown: str) -> str:
    demoted: list[str] = []
    for line in markdown.splitlines():
        if re.match(r"^#{1,5}\s", line):
            demoted.append(f"#{line}")
        else:
            demoted.append(line)
    return "\n".join(demoted)


def render_breaking_section(
    records: list[dict[str, Any]],
    tag: str,
    build_date: str,
    commit_sha: str,
    repo: str,
) -> str:
    if not records:
        return ""
    short = commit_sha[:7]
    parts = ["### ⚠️ Breaking changes"]
    for record in records:
        block = _demote_headings(str(record.get("markdown", "")).strip())
        included = f"First included in: {tag}, build {build_date} (commit {short})."
        pr_number = record.get("pr_number")
        author = record.get("author")
        source_parts: list[str] = []
        if pr_number:
            source_parts.append(
                f"[#{pr_number}](https://github.com/{repo}/pull/{pr_number})"
            )
        if author:
            source_parts.append(f"@{author}")
        if source_parts:
            included += " " + " ".join(source_parts)
        parts.extend(["", block, "", included])
    return "\n".join(parts) + "\n"


def _remove_release_breaking_section(lines: list[str]) -> list[str]:
    output: list[str] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        if RELEASE_BREAKING_HEADING_RE.match(line.strip()):
            index += 1
            while index < len(lines):
                candidate = lines[index].strip()
                if (
                    candidate.startswith("### ")
                    or candidate.startswith("## ")
                    or candidate.startswith("**Full Changelog**")
                ):
                    break
                index += 1
            continue
        output.append(line)
        index += 1
    return output


def _apply_build_stamp(lines: list[str], stamp: str) -> list[str]:
    title_index = next(
        (index for index, line in enumerate(lines) if line.startswith("## ")), None
    )
    if title_index is None:
        return ["", stamp, ""] + lines
    for index in range(title_index + 1, min(title_index + 4, len(lines))):
        if BUILD_STAMP_RE.match(lines[index].strip()):
            patched = list(lines)
            patched[index] = stamp
            return patched
    rest_index = title_index + 1
    while rest_index < len(lines) and not lines[rest_index].strip():
        rest_index += 1
    return lines[: title_index + 1] + ["", stamp, ""] + lines[rest_index:]


def _insert_breaking_section(lines: list[str], rendered: str) -> list[str]:
    if not rendered.strip():
        return lines
    rendered_lines = rendered.rstrip().splitlines()
    title_index = next(
        (index for index, line in enumerate(lines) if line.startswith("## ")), None
    )
    start = 0 if title_index is None else title_index + 1
    # Insert before top-level highlights or the first ### section, after the overview.
    insert_at = None
    for index in range(start, len(lines)):
        stripped = lines[index].strip()
        if stripped.startswith("### ") or stripped.startswith("**Full Changelog**"):
            insert_at = index
            break
        if stripped.startswith("- "):
            insert_at = index
            break
    if insert_at is None:
        insert_at = len(lines)
    patched = list(lines)
    prefix: list[str] = []
    if insert_at > 0 and patched[insert_at - 1].strip():
        prefix.append("")
    suffix: list[str] = [""]
    patched[insert_at:insert_at] = prefix + rendered_lines + suffix
    return patched


def _assemble(
    markdown: str,
    records: list[dict[str, Any]],
    tag: str,
    build_date: str,
    commit_sha: str,
    repo: str,
) -> str:
    lines = markdown.splitlines()
    lines = _remove_release_breaking_section(lines)
    lines = _apply_build_stamp(lines, render_build_stamp(build_date, commit_sha, repo))
    rendered = render_breaking_section(records, tag, build_date, commit_sha, repo)
    lines = _insert_breaking_section(lines, rendered)
    text = "\n".join(lines)
    return text.rstrip() + "\n"


def assemble_release_notes(
    agent_markdown: str,
    records: list[dict[str, Any]],
    tag: str,
    build_date: str,
    commit_sha: str,
    repo: str,
) -> str:
    """Assemble the final release note from agent editorial markdown."""
    return _assemble(agent_markdown, records, tag, build_date, commit_sha, repo)


def patch_existing_notes(
    existing_body: str,
    records: list[dict[str, Any]],
    tag: str,
    build_date: str,
    commit_sha: str,
    repo: str,
) -> str:
    """Surgical historical backfill: update build stamp and breaking section only."""
    return _assemble(existing_body, records, tag, build_date, commit_sha, repo)
