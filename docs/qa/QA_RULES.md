# QA rules for the coding agent (read at the start of every session)

Project: D:\roles\agent2-metadata-validator (Agent 2, deterministic bulk RNA-seq data and metadata validator).
Python 3.13, Windows PowerShell 5.1. No network calls, no LLM calls.

## Rules

1. Read AGENTS.md first. It still applies, with one exception (rule 2).
2. **Owner ruling that overrides AGENTS.md "done" definition.** The final report
   (docs\spec\final_report.md) governs. Anything it rates Critical or Major means
   HOLD, and a HOLD must produce verdict FAIL. A PASS on such a fault is a
   FALSE CLEARANCE, even if a warning was attached. Do NOT edit AGENTS.md.
   Write any proposed amendment to docs\qa\PROPOSED_AGENTS_AMENDMENT.md.
3. **Evidence rule.** Every claim needs either a file:line reference, or the exact
   command you ran with its raw output pasted. No evidence means write UNKNOWN.
4. **Labels.** Mark each answer OBSERVED (you read or ran it), INFERRED (reasoned
   from what you read), or UNKNOWN. "I believe", "probably" and "should" are not
   answers.
5. **Read-only by default.** Change no project file unless the owner's message says
   "APPROVED PHASE n" for a phase that allows edits. Creating files under docs\qa\
   is allowed. Python may create __pycache__.
6. **Scratch runs** write only under D:\roles\qa_scratch\, never into data\,
   reports\ or tests\ of the project.
7. **Before any edit:** copy the project folder to
   ..\agent2-backup-<phase>-<timestamp> and save a SHA-256 manifest. After editing,
   list changed files by hash.
8. **Never** change a threshold, severity, fixture or expected value to make
   something pass. Never delete or weaken a test. Never rename a rule ID. New rule
   IDs need owner approval. Every threshold needs a source comment, or
   "arbitrary default, needs review".
9. **Never decide** the items in the DECISIONS PENDING list in PHASES.md. Present
   options, consequences and a recommendation, then wait.
10. **Write answers to the answers file as you go.** Do not summarize from memory
    at the end.
11. **Stop** at the end of every batch or phase and wait for the owner's message.
12. The banned words in AGENTS.md apply. Do not say "complete", "done", "fully
    working", "verified" or "all checks pass" without the command and its pasted
    output.

## Answer format (every question)

Answer: ...
Evidence: file:line, or command + raw output
Label: OBSERVED | INFERRED | UNKNOWN

## End of every message

List "NOT VERIFIED" (what you did not run or cannot check) and
"Noticed but not done". Then write exactly: STOP: awaiting the owner.
