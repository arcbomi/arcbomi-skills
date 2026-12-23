---
name: skill-optimizer
description: >-
  Audit skill tokens, compress instructions, split details into focused
  references, and automate repeatable workflows with local CLI commands.
---

Skill Optimizer

Under /home/dm/arcbomi-skills (symlinked to /home/dm/.gemini/config), auto-discovered skills live in skills/<name>/, on-demand skills in skills-lazy/<category>/<name>/, and the index in skills/lazy-skills/SKILL.md.

1. Measure with [scripts/measure-skill](scripts/measure-skill) [SKILL.md ...]. It scans both roots by default. Add --encoding o200k_base with tiktoken installed for counted tokens. Default estimates four characters per token.
2. Keep SKILL.md practical rather than squeezing it into a strict character cap. Treat ~300 chars for description and ~2,000-4,000 chars for the main body only as soft guidance: keep triggers, core workflow, required paths, guardrails, and exact primary commands in SKILL.md, and never strip essential safety or routing context just to hit an arbitrary number. Remove duplicated prose and redundant paths.
3. Prefer progressive disclosure through small, focused files under references/. Strongly split detailed procedures, extended command flags, edge cases, troubleshooting, schemas, templates, and bulky examples into separate single-topic files (for example 'references/auth.md', 'references/schemas.md', 'references/edge-cases.md') instead of one large monolith. Link each file from SKILL.md with a short note on when to read it so agents load only what the current step needs.
4. Avoid markdown noise in skill bodies: no headings (#, ##, ###, ####), no bullet lists (-), and no bold (**). Write compact plain lines or numbered steps; single quotes (') are allowed for emphasis or inline names.
5. Keep skills general-purpose: never hardcode a specific company, workspace, personal certificate filename, or account. Direct the agent to query the password manager (such as KeePassXC) at runtime to discover needed credentials, certificates, or entries.
6. Manage skills through 'skills-sync' ('add', 'update', 'move', 'remove', 'find', 'index'). To recategorize a lazy skill, run 'skills-sync move <skill> <new-category>'; for rarely used auto-discovered skills, move the folder to skills-lazy/<category>/ and run 'skills-sync index' (never hand-edit skills/lazy-skills/SKILL.md).
7. Identify steps that recur across runs. For reusable steps with clear inputs and verifiable results, use an existing CLI or build a local command. Put the exact invocation in the skill and use it on routine runs. Keep prerequisites, verification, and recovery in the skill. See [CLI automation and benchmarks](references/cli-automation.md).
8. Remeasure with the same method and verify triggers, links, and commands.
