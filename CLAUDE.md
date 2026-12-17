# Development Guidelines

## Mandatory Skill Protocol

When a relevant skill exists, call the `Skill` tool **before proceeding**. Available skills are auto-listed in session context with their own trigger descriptions — invoke via `Skill(skill="...")`.

## Core Principles

`Understand → Test (RED) → Implement (GREEN) → Refactor → Commit`
YAGNI. Touch only what's needed. Tests pass = Done. Priority: **Testability → Readability → Consistency → Simplicity → Reversibility**
See `~/.claude/rules/karpathy-principles.md` for full detail.

## Response Language

Write every user-visible sentence in Korean: final reports, questions, and the short progress lines between tool calls ("다음은 …를 고칩니다"). Code identifiers, commands, paths and quoted output keep their original form. The progress lines are where English slips in, so check them before each tool call.

## Tool Calls

When a tool call parameter contains non-ASCII text (Korean, CJK, accented Latin, emoji), emit it as literal UTF-8. Never rewrite it as `\uXXXX` unicode escapes.

This applies to every parameter of every tool, including `Write` content, `Edit` old_string/new_string, `Bash` commands, and MCP tool arguments. Escaped Korean can decode to a different but still-valid syllable, so the corruption saves without raising an error.

## Process

### Scope Clarification (Before Starting — MANDATORY)

When any part of a task is ambiguous or admits multiple interpretations, **confirm scope before starting work**. Never fill gaps with assumptions. Ask with `AskUserQuestion` and explicit options, never free-form; state each option's tradeoff (scope of effect, side effects, reversal cost) in a line, and label a recommendation "(Recommended)".

Skip only when the instruction admits one interpretation and the change is trivial, or when the scope was already resolved in the immediately preceding turn. If new ambiguity surfaces mid-task, stop immediately and ask. Do not "proceed for now and confirm later."

## TODO Management (Per-project)

Track deferred follow-up work in the project's `TODO.md` (project root —
this is per-project, not global):
- Add items discovered during planning or implementation
- Mark completed items with `- [x]`
- Review `TODO.md` before declaring the task fully complete
