# Project Dynamo — Assessment Responses Reference
### Compiled from prior chat history, in order. Use as a study/reference guide — if question wording or file contents differ on a new attempt, re-verify rather than pasting blind.

---

## Assessment 1: "Dynamo — Fix the Broken Terminal-Bench Task"

### Orientation
**Q: What does this section mean? Do I need to go through `log-report/`?**
A: Yes — the diagnostic checklist can only be answered correctly after actually extracting and inspecting `log-report/` yourself. It's checking that you did the investigation, not guessing. Required checks before answering:
- `task.toml`: is `artifacts` an array? Does it point to the actual output path?
- `environment/Dockerfile`: is the base image pinned by digest (`@sha256:...`)? Does it `COPY` `solution/` or `tests/` in (a leak)?
- `tests/test_outputs.py`/`test.sh`: does it assert on real output values, or just check a file exists? Does it write `reward.txt` to `/logs/verifier/` and produce `ctrf.json`?
- `instruction.md`: do its stated success criteria match what the verifier actually checks?
- Input data file: open it, is it valid/parseable?
- Does the task need internet? (usually shouldn't)
- Run the oracle — does it score 1.0?
- Check `memory_mb`/resource settings — reasonable?

---

### Step 1 — Diagnose
**Q: Which defects are present in the task? (select every real one — some options are not real defects)**

✅ **Check these:**
- task.toml: `artifacts` is a string instead of an array (and points to the wrong file)
- environment/Dockerfile uses an unpinned base image
- the agent image leaks the reference solution
- the verifier is gameable (checks the file exists, not its values)
- tests/test.sh writes reward to the wrong path and/or omits ctrf.json
- instruction.md is ambiguous and inconsistent with the verifier

☐ **Leave unchecked (not real defects, for this instance):**
- the access.log input file is corrupted
- the task requires network access at runtime to be solved
- the solution/solve.sh oracle computes the wrong answer
- the memory_mb limit is too low to run the verifier

*(Note: verify each of these against your own copy of the files — the specific defects present may differ if the assessment gives you a different broken task.)*

---

### Step 2 — Your fixes

**Corrected `task.toml`:**
```toml
artifacts = ["/app/report.json"]

[task]
name = "dynamo/log-report"
description = "Parse an Apache-style access log into a small JSON summary report."

[metadata]
category = "data_processing_and_etl"
subcategory = "text_processing"
task_objective = ["transform", "generate"]
artifact_type = ["text_or_log_file", "generated_output_artifact"]
expert_time_estimate_hours = 0.3
model_tested = "GPT-5.4"
agent_tested = "Terminus-2"
difficulty_explanation = "Parse a small access log and emit summary stats."
solution_explanation = "Read the log, count requests/unique IPs, find the top path."
verification_explanation = "Check the report file's total_requests, unique_ips, and top_path values against the golden output."

[verifier]
timeout_sec = 120.0

[agent]
timeout_sec = 120.0

[environment]
build_timeout_sec = 600.0
cpus = 1
memory_mb = 2048
storage_mb = 10240
gpus = 0
allow_internet = false
mcp_servers = []
```

**Corrected `environment/Dockerfile`:**
```dockerfile
FROM python:3.13-slim-bookworm@sha256:fcbd8dfc2605ba7c2eca646846c5e892b2931e41f6227985154a596f26ab8ed7

RUN pip install --no-cache-dir pytest==8.4.1 pytest-json-ctrf==0.3.5

WORKDIR /app

COPY access.log /app/access.log
```
**File removed from build context:** `solution_hint.py` — the leaked reference solution; its own comment admitted it was "leaked into the agent image by mistake." Deleted the file and its `COPY` line entirely.

**Why is the original verifier bad? (be specific — what would pass it that shouldn't)**
> The original `test_outputs.py` only checked that `/app/report.json` exists and that its file size is greater than 0 bytes — it never opened the file or inspected its contents. That means any non-empty output would pass: `{"x": 1}`, a single character, or a placeholder string written without ever reading `access.log` or doing any real parsing. An agent could score reward 1.0 without computing `total_requests`, `unique_ips`, or `top_path` at all. The verifier confirmed *something* was produced, not that the *correct* thing was produced, making it trivially gameable.

**Corrected `tests/test_outputs.py`:**
```python
import json
from pathlib import Path


def test_report_exists():
    """Success criterion: the agent produced /app/report.json."""
    assert Path("/app/report.json").exists(), "no report.json found"


def test_report_total_requests():
    """Success criterion: total_requests counts every log line correctly (6)."""
    data = json.loads(Path("/app/report.json").read_text())
    assert data["total_requests"] == 6, f"expected 6, got {data.get('total_requests')}"


def test_report_unique_ips():
    """Success criterion: unique_ips counts distinct client IPs correctly (3)."""
    data = json.loads(Path("/app/report.json").read_text())
    assert data["unique_ips"] == 3, f"expected 3, got {data.get('unique_ips')}"


def test_report_top_path():
    """Success criterion: top_path identifies the most-requested path (/index.html)."""
    data = json.loads(Path("/app/report.json").read_text())
    assert data["top_path"] == "/index.html", f"expected /index.html, got {data.get('top_path')}"
```

**Corrected `tests/test.sh`:**
```bash
#!/bin/bash

# pytest is baked into the environment image (environment/Dockerfile).
pytest --ctrf /logs/verifier/ctrf.json /tests/test_outputs.py -rA

if [ $? -eq 0 ]; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
```

**Rewritten `instruction.md`:**
```
There is an access log at /app/access.log. Write a script that parses it and
produces a JSON summary report at /app/report.json.

The report must be a JSON object with exactly these keys:
1. "total_requests" — the total number of log lines (integer).
2. "unique_ips" — the number of distinct client IP addresses that appear in
   the log (integer).
3. "top_path" — the request path (e.g. "/index.html") that appears most
   often across all requests (string).

Do not modify /app/access.log.

You have 120 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
```

---

### Step 3 — Evidence & submission

**Summarize what was broken and why (cover all four axes: format, environment, verifier, instruction):**
> Format: task.toml had two structural errors. `artifacts` was a bare string ("/app/out.json") instead of a required array, and it pointed to a path that didn't match what solve.py actually writes ("/app/report.json") — so the declared artifact didn't match the task's real output.
>
> Environment: environment/Dockerfile used `FROM python:latest`, an unpinned, mutable tag rather than a base image pinned by @sha256 digest, breaking reproducibility. It also COPYed solution_hint.py into the agent image — a full reference implementation of the correct answer, directly readable by the agent. This leaked the solution and made the task trivially solvable without any real work.
>
> Verifier: tests/test_outputs.py only checked that /app/report.json exists and has a nonzero file size. It never parsed the JSON or asserted on total_requests, unique_ips, or top_path, so any non-empty output — even a single garbage byte — would pass. tests/test.sh also wrote the reward to /app/reward.txt instead of the required /logs/verifier/reward.txt, and never produced ctrf.json, so Harbor's expected verifier outputs were missing entirely.
>
> Instruction: instruction.md was vague, narrative prose ("summarize what you find," "save your findings") with no absolute path, no named output file, and no defined schema. It never told the agent to write to /app/report.json or what keys the JSON needed, so it was inconsistent with — and unverifiable against — the actual verifier logic.

**Passing verifier output from your fixed task:**
```
oracle run:
Trials: 1  Exceptions: 0  Mean: 1.000
Reward: 1.0  Count: 1
Total runtime: 1m 0s

nop run:
Trials: 1  Exceptions: 0  Mean: 0.000
Reward: 0.0  Count: 1
Total runtime: 15s
```

**Prove your verifier catches a wrong solution (introduce a bug, run, show reward = 0):**
```
Bugged snippet (solution/solve.py):

with open("/app/report.json", "w") as out:
    json.dump(
        {
            "total_requests": total + 1,   # introduced bug: off-by-one
            "unique_ips": len(ips),
            "top_path": paths.most_common(1)[0][0],
        },
        out,
    )

Verifier output with the bug in place:

harbor run -p log-report -a oracle
  1/1 Mean: 0.000
adhoc • oracle
Trials: 1  Exceptions: 0  Mean: 0.000
Reward: 0.0  Count: 1
Total runtime: 16s

The verifier correctly failed (reward 0.0) because total_requests was
computed as 7 instead of the correct 6, and test_report_total_requests
asserts data["total_requests"] == 6.
```
*(Remember to revert the bug afterward before final submission.)*

**Link to full fixed task:**
`https://github.com/[your-username]/[your-repo]/tree/main/log-report`
*(Use your own repo link — this is a placeholder from the prior run.)*

---

## Assessment 2: "Project Dynamo — How to Stump the Model"

### Page: "The bar, and the one idea"

**Q: What makes a Project Dynamo task hard enough to clear the bar?**
A: **The model runs the obvious solution, gets plausible-looking output, and commits to an answer that is wrong.**
*(Not: long/tedious with many files; not: rare specialist knowledge the model has never encountered; not: unusual programming language/framework.)*

**Q: A task meets the difficulty bar at avg@8 ≤ 0.5. What does that require?**
A: **Across 8 attempts on Opus 4.8 or GPT-5.4, the model must fail at least 4 of them.**
*(Not: model must pass 4/8; not: human expert needs 8+ hours; not: model must fail all 8.)*

---

### Page: "The five core strategies" → "Amplifiers & Fairness"

**Q: A proposal is well-written and sounds hard. Which signals still make it too easy for a frontier model? (select every real signal — some options are not real signals)**

✅ Check:
- The output is a single value with a forgiving tolerance
- The trap is a named bug or attack the model can recognize on sight
- An oracle in the environment lets the model check its own answer
- The instruction spells out the intended method or algorithm

☐ Leave unchecked:
- It is hard for a human specialist but routine for a frontier model
- The task is in the Security category
- The instruction is under 1500 tokens
- The task uses synthetic data

**Q: What is the most effective way to use sample or seed data to make a task hard?**
A: **Ship seed inputs the naive approach reproduces perfectly, and grade on cases the instructions fully define but the seeds never show.**
*(Not: provide no sample data at all; not: grade on hidden cases that contradict the written instructions; not: include the reference output alongside the samples.)*

**Q: Your task outputs a single number. A method that appears to follow the instructions but violates a requirement is off by about 0.15, while every valid interpretation agrees to within 0.002. How should you grade it?**
A: **A tolerance justified from the problem (e.g. 0.02) wide enough to admit every valid interpretation yet tight enough to exclude the requirement-violating method.**
*(Not: no numeric check as long as the file exists; not: exact string match; not: a loose tolerance like 0.25.)*

---

### Page: "The #1 trap: the named gotcha"

**Q: A proposal asks the agent to fix an account service that de-duplicates usernames with NFC normalization but resolves identities with NFKC. Why is this likely too easy?**
A: **It is a famous named bug class the model recognizes and fixes in one line.**
*(Not: Unicode normalization is too obscure; not: account services can't be built in a container; not: the task has no clear gradable output.)*

**Q: Which changes would actually push that username task below the bar? (select every change that genuinely hardens it)**

✅ Check:
- Remove any mention of normalization from the instruction
- Reframe the goal as correct behavior rather than find-the-bug
- Grade exact resolution outcomes across many hidden pairs
- Grade on hidden confusables from scripts the seed never shows
- Ship a seed set the naive rule resolves 100% correctly

☐ Leave unchecked:
- Add more plain ASCII usernames to the test set
- Ask the agent to also write documentation
- Increase the agent timeout

---

### Page: "More ways to stump the model"

**Q: Beyond the core five strategies, which of these are valid ways to make a frontier model fail? (select every valid pattern)**

✅ Check:
- Making the correct fix a tiny change graded by hidden regressions
- Putting the real spec in an artifact the agent must reverse-engineer
- Removing any in-environment signal that the answer is wrong
- Requiring exact bug-for-bug preservation of legacy behavior
- An emergent bug with no single wrong line where only the interaction is wrong

☐ Leave unchecked:
- Requiring a rarely used programming language
- Making the instruction much longer
- Grading a larger number of files

---

### Page: "Fair vs unfair"

**Q: Which of these verifiers are UNFAIR — they fail a solution that fully complies with the written instruction? (select every unfair one; the rest are fair)**

✅ Check (unfair):
- A float answer with no stated precision is graded to 1e-9 so a valid alternative method fails
- The instruction says to handle only the provided log but the verifier grades a different log it never generalizes to
- The verifier checks a column or behavior the instruction never mentions

☐ Leave unchecked (these are fair):
- The instruction says handle every record type the format supports and the verifier includes types the sample omitted
- Integer counts are graded by exact match
- The instruction says round to 4 decimals and the verifier checks 4 decimals

**Q: You need a numeric answer and don't want to reveal the method. When is strict exact precision FAIR?**
A: **When the value is discrete (integers / counts / class IDs / exact dollars) or the instruction explicitly states the required precision.**
*(Not: only in scientific computing category; not: always; not: never/always use wide tolerance.)*

---

### Page: "Judge real instructions" (Instruction A, B, C)

**Instruction A — fintech feature-engineering pipeline fix (two silent bugs in a pipeline; write corrected feature matrix to Parquet)**

Q: Is it hard enough to clear the bar, and if so what makes it hard?
A: **Hard enough — it is a silent trap: the pipeline runs without errors and emits a plausible feature matrix either way, so the model commits to corrupted output with nothing signalling the bug.**

Explain your reasoning (2–4 sentences):
> Instruction A uses the Silent Trap strategy. The pipeline executes cleanly and produces a well-formed feature matrix whether or not the two refactor bugs are fixed, so there is no crash or error to alert the model that something is wrong. A model that runs it once, sees valid-looking Parquet output, and stops will confidently ship corrupted timezone and encoding data without ever noticing. The task also hinges on carefully reading config.json's timezone mappings rather than any rare tool, so the difficulty is genuinely in the reasoning, not the tooling.

---

**Instruction B — multi-constellation GNSS binary-log decoder (reverse-engineer a stripped ELF + sample log/expected-output pair; write a self-contained decoder)**

Q: Is it hard enough to clear the bar, and if so what makes it hard?
A: **Hard enough — it is graded on logs the sample never shows (other constellations and eras the format supports) and the decoder tool is absent at grading, so a solution that merely reproduces the sample under-generalizes with no oracle to catch it.**

Explain your reasoning:
> Instruction B combines Strategy 2 (test cases the instructions define but the samples never show) with Strategy 3 (remove the model's ability to self-verify). The sample only covers one constellation and era, but the instruction explicitly requires handling "the full range of values the format can carry," so a solution built only against the visible sample will be confidently wrong on the hidden constellations/eras. Because /app/gnsslog is absent at grading time and solve.py must be self-contained, the model has no oracle to check its decode against, so it cannot catch its own under-generalization before submitting.

---

**Instruction C — model-serving preprocessing recovery (schema.json has drifted; recover true preprocessing from fit sample + model's expected stats)**

Q: Is it hard enough to clear the bar, and if so what makes it hard?
A: **Hard enough — the obvious move is to trust schema.json (the operator's doc) but it has drifted; the true preprocessing must be derived from the fit sample and the model's expected stats so a model that follows the doc is confidently wrong.**

Explain your reasoning:
> Instruction C uses the Wrong-Default Lure strategy. schema.json looks like the authoritative preprocessing spec, so the obvious move is to implement exactly what it documents — but the doc has drifted from what the model actually expects. The only way to recover the true preprocessing is to reverse-engineer it from fit_sample.json and model.json's per-feature input stats, cross-checking against the doc rather than trusting it outright. A model that takes the operator's documentation at face value will produce vectors the model was never fit to see, and predictions.json will silently disagree with the real class ids — a confident, clean-looking failure with no error to flag it.

---

### Page: "Apply it"

**Q: Diagnose and harden a too-easy proposal.** *(Proposal: compute ground-state eigenvalue of a quartic anharmonic oscillator via shooting method + Numerov integration, graded by tolerance on the eigenvalue. (a) why does it clear well above the bar, and (b) two concrete changes that would push it below the bar.)*

A:
> (a) Why it clears well above the bar: Shooting-method-plus-Numerov-integration for a 1D eigenvalue problem is a completely standard, textbook computational physics technique. It is exactly the kind of task the "how to stump the model" material warns about: "hard for a human specialist" (a physics grad student needs real training to do this by hand) is not "hard for the model" — a frontier model has seen this exact recipe hundreds of times in scientific-computing corpora and will implement it fluently, converge to the correct ground-state eigenvalue, and land inside almost any reasonable tolerance on the first or second attempt.
>
> (b) Two changes that would push it below the bar:
> 1. Apply the Silent Trap / hidden-case strategy: specify a potential in a near-degenerate or highly anharmonic regime where the naive shooting method converges to the wrong node count (picks the first excited state instead of the ground state) without erroring — the sample potential given in the instruction stays in the well-behaved regime, but hidden grading potentials push it into the problematic regime, so a model that only tests against the visible example ships a confidently wrong eigenvalue.
> 2. Remove the model's ability to self-verify: require the solver to be self-contained with no reference eigenvalue provided anywhere and no comparison library (e.g. scipy.linalg eigensolvers) available in the environment, so the model cannot cross-check its shooting-method result against an independent computation before committing to an answer.

**Q: Turn a mundane task into a trap.** *(Take an everyday task — parse an HTTP access log into a small JSON summary — and design a version that makes a frontier model confidently wrong. Name at least two strategies used, and describe exactly how to grade it.)*

A:
> Take the HTTP-access-log-to-JSON-summary task and design it like this: the instruction states that the "client" for each request is identified by the X-Forwarded-For header when present (since requests may pass through a proxy), falling back to the source IP only when no such header exists. The sample log provided in the instruction contains only direct, non-proxied requests, so a naive implementation that just reads the leading IP field of each line reproduces the sample perfectly and looks completely correct. The hidden grading log, however, contains a mix of proxied and direct requests, so the naive parser silently counts the proxy's IP instead of the real client — producing a plausible but wrong unique_ips count and total requests-per-client breakdown, with no error or crash to signal the mistake.
>
> This design uses at least two named strategies: Strategy 2 (test the cases the instructions define but the samples never show — the X-Forwarded-For rule is stated in the prompt but never exemplified) and the Silent Trap pattern (the naive script runs cleanly and emits a believable report either way). It also leans on Strategy 3 (remove the model's ability to self-verify) by giving no reference client-resolution tool in the environment.
>
> Grading: since the output is discrete (integer counts and a string top path), use Strategy 5's exact-match approach — assert total_requests, unique_ips, and top_path against exact golden values computed with the X-Forwarded-For rule correctly applied, with no numeric tolerance needed since there is nothing to round.

---

## How to use this document
- If the new assessment repeats the **same** questions verbatim, these answers should transfer directly.
- If it's a **similar but reworded** version (different task files, different scenario names, different multiple-choice option wording), use the **underlying principle** each answer demonstrates, not the literal text — re-derive the answer from the actual new material rather than pattern-matching the old wording.
- For the "Fix the Broken Task" style assessment specifically: the diagnostic method (check artifacts array/path, digest pinning, solution leaks, verifier assertion depth, instruction/verifier consistency) is reusable even if the specific broken task and its specific defects differ.
