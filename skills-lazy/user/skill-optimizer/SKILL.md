---
name: skill-optimizer
description: >-
  Audit, compress, and lazy-load Antigravity skills to minimize system-prompt
  and on-demand token usage without losing triggers or guardrails.
---

# Skill Optimizer

## Locations
- Auto-discovered (loaded every turn): `/home/dm/.gemini/config/skills/<name>/SKILL.md`
- Lazy-loaded (on-demand): `/home/dm/.gemini/config/skills-lazy/{user,cloudflare}/<name>/SKILL.md`
- Lazy index: `/home/dm/.gemini/config/skills/lazy-skills/SKILL.md`

## 1. Measure
Run a quick size check (`~4 chars/token`) on frontmatter (base prompt cost) and full body (on-demand cost):
```bash
python3 -c '
import glob, re
for p in sorted(glob.glob("/home/dm/.gemini/config/skills*/**/*/SKILL.md", recursive=True)):
    t = open(p).read()
    m = re.match(r"^---\s*\n(.*?)\n---", t, re.S)
    print(f"{len(t):6d}c (~{len(t)//4:5d}t) | meta {len(m.group(1)) if m else 0:4d}c | {p}")
'
```

## 2. Compress Rules
- Frontmatter `description`: trigger keywords only, target <= 300 chars.
- Factor out repeated paths/prefixes once at top.
- Group related items onto single lines; avoid wide Markdown tables.
- Strip decorative formatting (`**`, filler prose, redundant examples).
- Split bulky reference tables/templates into `<skill>/references/` so `SKILL.md` stays <= 2,000 chars.
- Never drop: exact skill/command names, file paths, or safety guardrails.

## 3. Lazy-Load Migration
1. Move rarely-used skill folder from `skills/<name>` to `skills-lazy/user/<name>`.
2. Add `<name>` + terse trigger to `lazy-skills/SKILL.md` and update skill count in its frontmatter.

## 4. Verify
- Re-run size check and report before/after chars and `~tokens`.
- Confirm all skill names, paths, and triggers remain intact.
