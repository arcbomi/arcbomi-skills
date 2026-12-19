# Local CLI automation

1. Pick a repeatable workflow with clear inputs, a verifiable result, and known failure states. Reuse the existing helpers and interfaces behind one command. Use the shortest entry point that carries the full workflow.
2. Let the command check prerequisites, reuse valid state, perform the work, verify the result, and return a useful error on failure. Use an isolated session if the operation would otherwise affect a different workflow. Expose a manual fallback when a device or external service needs the user's input.
3. Read secrets from the existing credential store at runtime. Pass them only to the process that needs them, in memory, and keep them out of arguments, logs, and files. Validate the target before sending credentials or codes. Preserve existing authorization requirements for consequential actions.
4. Keep `SKILL.md` focused on discovery and execution. Include the command, defaults, prerequisites, verification, and recovery. Link detailed procedures only when needed. Execute the CLI directly during routine runs and read its source when changing or diagnosing it.

## Measuring the result

- Compare full before and after skill text with the same named tokenizer. Count frontmatter, the lazy catalog, invocation text, and optional references separately. Label character-based numbers as estimates. Text counts exclude conversation history, tool output, and model responses.
- Direct terminal execution uses zero AI tokens when the command has no model calls. Agent-mediated execution still uses tokens for the surrounding interaction. Report actual usage only when the runtime exposes it.
- Time a fresh live run and a run that reuses valid state. Report the sample count and what the timer covers. Keep mock results separate from live timings. Use mocks to verify branching and failure handling when a service or device is unavailable.

## eGov login example

`egov-login` reads the certificate password from KeePassXC, signs locally, opens an isolated Firefox session, captures the iPhone eGov Mobile code, and confirms the signed-in state. `egov-login --manual-otp` accepts the code in a hidden prompt when automatic capture is unavailable.

- Skill text with `o200k_base` went from 1,937 to 880 tokens, a reduction of 54.6%. The literal command is 3 tokens.
- The first live login took 44.9 seconds. Reusing the authenticated session took 2.1 seconds. Each live path was measured once.
