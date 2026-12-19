---
name: skill-optimizer
description: >-
  Audit skill tokens, compress instructions, lazy-load references, and automate
  repeatable workflows with local CLI commands.
---

# Skill Optimizer

Under `/home/dm/.gemini/config`, auto-discovered skills live in `skills/<name>/`,
on-demand skills in `skills-lazy/{user,cloudflare}/<name>/`, and the index in
`skills/lazy-skills/SKILL.md`.

1. Measure with [scripts/measure-skill](scripts/measure-skill) `[SKILL.md ...]`.
   It scans both roots by default. Add `--encoding o200k_base` with `tiktoken`
   installed for counted tokens. The default estimates four characters per token.
2. Aim for a description under 300 characters and a main file under 2,000.
   Remove duplicated prose and paths. Keep triggers, exact commands, required
   paths, and guardrails. Move bulky examples and templates into `references/`.
3. For rarely used skills, move the folder to `skills-lazy/user/` and update the
   index trigger and skill count.
4. For every skill, identify steps that recur across runs. For reusable steps
   with clear inputs and verifiable results, use an existing CLI or build a
   local command. Put the exact invocation in the skill and use it on routine
   runs. Keep prerequisites, verification, and recovery in the skill. See
   [CLI automation and benchmarks](references/cli-automation.md).
5. Remeasure with the same method and verify triggers, links, and commands.
