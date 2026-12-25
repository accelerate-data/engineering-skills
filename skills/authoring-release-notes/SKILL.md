---
name: authoring-release-notes
description: Generate consistent, well-structured release notes from git history, with authoritative breaking changes authored in PR descriptions rendered verbatim and the release build identified.
triggers:
- /release-notes
---

# Authoring Release Notes

Fork of the OpenHands `release-notes` plugin, used by the Studio release workflow as a composite GitHub Action. The agent writes the editorial release note (overview, highlights, Features, Bug Fixes, Documentation, New Contributors, coverage appendix). The action reads the full PR descriptions in the release range, validates and extracts every `## Breaking change` block, renders those blocks verbatim with build identity, and validates the final body.

## Breaking-change authoring contract

A PR that introduces an operator-facing breaking change carries the `breaking` label and a `## Breaking change` section in its description. The section has a `### <operator-facing headline>`, an optional `#### Who is affected`, a required non-empty `#### What to do` with steps, and an optional `#### Not affected`. A valid block surfaces even without the label; a `breaking`-labeled PR with no valid block fails generation.

## Release Notes Format

Generated release notes follow this structure:

```markdown
## [v1.2.0] - 2026-03-06

Built 2026-03-06 from commit [abc1234](https://github.com/org/repo/commit/abc1234).

Overview paragraph.

### ⚠️ Breaking changes

#### <operator-facing headline>

##### Who is affected
<scope>

##### What to do
1. <step>

First included in: v1.2.0, build 2026-03-06 (commit abc1234). [#456](https://github.com/org/repo/pull/456) @maintainer

### ✨ New Features
- Add support for Claude Sonnet 4.6 model (#445) @contributor1

### 🐛 Bug Fixes
- Fix WebSocket reconnection on network interruption (#451) @contributor3

**Full Changelog**: https://github.com/org/repo/compare/v1.1.0...v1.2.0
```

- The build stamp sits immediately under the title.
- The breaking section appears before highlights and Features when there are breaking records; it is omitted when there are none.
- Breaking blocks are rendered verbatim (headings demoted one level) and are never paraphrased, merged, dropped or invented by the agent.
- Breaking PRs are not repeated in Features/Bug Fixes/Documentation.
- The rest of the note remains agent-edited: overview, up to 3 highlight bullets, Features, Bug Fixes, Documentation, New Contributors, and the `### 🔎 Small Fixes/Internal Changes` coverage appendix.

## Change Categorization

- Breaking changes come from the PR `breaking` label and the structured PR body block, not from commit-prefix guessing.
- Features, Bug Fixes, Documentation and Internal follow conventional prefixes and PR labels as hints for the editorial sections.

## Validation Guardrail

The action validates that the build stamp is present, every extracted breaking block appears verbatim with its build line, no unexpected breaking section appears when none is in range, every user-facing bullet has explicit PR/commit references and author handles, and all range PRs are covered (with the compact coverage appendix appended when needed).
