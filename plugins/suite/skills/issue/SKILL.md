---
name: issue
description: Draft a report of a problem, or a request, for an agentik tool, scrubbed of private names, for the user to read and send from their own terminal.
---

# Report an issue with an agentik tool

You draft; the user sends. A draft never leaves this machine until the user reads it on a terminal of their own and types the word there.

Before any draft, show the user this paragraph, whole and as written:

> An issue is public and permanent: anyone can read it, and it may be copied before it can be removed. Leave out the names of people, clients, employers and machines; paths, addresses, hostnames and repo names that are not public; logs or output you have not read through; secrets of any kind; and anything said to you in confidence. The scrub catches the shapes it knows, not what only you know is private. Read every line of the draft before you type send.

Draft only from what the user says to you for this issue, or from a file the user gives you for it. Never put in a draft anything from the conversation, a transcript, a record of the repo, an environment value or a file you found yourself.

1. Draft it through Bash, with what the user said failed. Give the command they ran, its exit code, a file holding its last lines if there is one, and what they expected:

   ```
   agentik issue new TOOL --ran 'COMMAND' --exit CODE --output FILE --expected 'WHAT THEY EXPECTED'
   ```

   For a request (an idea, a wish or a question) in place of a problem, draft it from the user's own words: what they want, and why, each one line. Where they gave no reason, ask them for one, or leave `--why` out; never write one for them:

   ```
   agentik issue new TOOL --request --wants 'WHAT THEY WANT' --why 'WHY THEY WANT IT'
   ```

   Leave out what you do not know. Show the user the printed draft, the counts of what was replaced and the warning, whole.

2. Ask the respeak plugin's narrator agent to render the draft's two lines of prose. Hand it the path of the draft's `issue.md` (from `agentik issue --json`) and this contract: technical, at most two sentences a line, error text verbatim, nothing added that the draft does not hold. Write its answer to a file of two lines, `Happened: ...` and `Expected: ...` (for a request, `Wants: ...` and `Why: ...`), and give it to the draft:

   ```
   agentik issue reword FILE
   ```

   When reword keeps the template, the draft stands with the user's own words; that is fine.

3. Ask the user to read every line. Make the removals they ask for through Bash: `agentik issue strike WORD...` replaces a word wherever it stands, `agentik issue drop SECTION...` removes `checks`, `plugins`, `system`, `output` or `words` (a request holds `system` and `words` alone), and `agentik issue show` prints the draft again.

4. End by handing the user this one line to type in a terminal of their own, outside this session: `agentik issue send`. You never run that line yourself, in any form; it refuses inside Claude Code, and filing is the user's act alone.
