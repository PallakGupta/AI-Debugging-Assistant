# Do past outcomes improve debugging suggestions?

The prototype asks whether excluding previously unsuccessful suggestions and slightly preferring reported successes improves first-attempt repairs for recurring bugs. A user vote describes a particular attempt. It does not establish that a patch is correct.

## Try it locally

Run the migration before starting the upgraded server. Existing sessions have no rating or recorded retrieval evidence. New sessions save both the generated advice and a snapshot of retrieval IDs and scores. Changing a vote affects later retrieval. It will not rewrite a snapshot. A deleted source may leave an unopenable reference.

Paste a Python example and submit with Ctrl+Enter.

```python
employee = {"name": "Sam"}
print(employee["email"])
# KeyError: 'email'
# An absent email should display "Not provided".
```

Review the suggested change. Try it in your own test environment with a missing key and a present key. Record whether it worked. Try the same issue with a different dictionary and inspect the evidence. If a suggestion failed, the retry button prepares an editable follow-up with that failed approach. Describe what happened before resubmitting. The assistant never runs pasted code. The model may omit a patch or test.

## Modes under Language, extra context & memory

- Ignore history skips retrieval. It still saves and embeds the new case.
- Similarity only uses the original similarity ordering regardless of votes.
- Use my feedback ignores failed candidate sessions. If a worked candidate shares a detected exception type, its ranking score gets a 0.05 bonus after applying the raw 0.65 eligibility threshold. The displayed cosine is the raw score, not a probability. These values are starting hypotheses.

All retrieval uses the latest 20 cases in a project, filters language and conflicting known exception types, keeps the most recent duplicate by language, trace and code, and supplies at most three cases. A failed vote excludes that candidate, not every possible paraphrase of its advice. Heuristic language detection can be overridden. Mixed languages, ambiguous traces and similar errors with different causes can lead to poor matches.

## Evaluation plan

1. Start with a pilot of 12 small reproducible bugs across several exception families. Include near duplicates, identical exceptions with distinct causes, and unrelated bugs. Write failing and regression tests before collecting answers. Keep test assertions out of prompts.
2. Prepare a fixed, pre-rated history from separate examples. Keep test cases and their solutions out of it. Use a disposable test database. For every trial restore the same snapshot or use a fresh project with identical seeded cases and ratings. Running all three modes sequentially inside one changing project contaminates the comparison.
3. Randomize mode order for each bug. Keep the model, settings, input text and test environment identical. Record the actual model ID, prompts, version, candidate IDs, votes and retrieval failures locally. Repeat to measure model variability. Do not feed evaluation results back into the seed set.
4. Blind reviewers to mode. Apply only a proposed first patch to a disposable, isolated test fixture after human review. Count missing, unsafe or unusable patches as no first-attempt repair. Count success only when the failing test and all regression tests pass. Record adverse regressions separately.
5. Compare paired success rates with uncertainty across bugs. Report retrieval failures and response times separately. The stored elapsed time covers retrieval through model parsing, excluding final embedding and database commit. Evaluate usability separately with consent, measuring time to a correct fix and interactions versus the old form. A pilot alone does not establish superiority.
6. For a paper, review related work on case-based reasoning, retrieval-augmented program repair, negative feedback and test-based patch validation. Compare exclusion alone versus reranking alone before attributing any effect. Predefine the primary outcome and size the full study from pilot data.

## Local diagnostics

From PowerShell at the project root, run:

```powershell
python tests/test_fix_memory.py
Get-Content -Raw scripts\fix_memory_metrics.sql | docker exec -i ai-debug-postgres psql -U postgres -d ai_debug_db
```

The query aggregates all local projects by project ID. These are descriptive self-reports, subject to missing ratings and self-selection. Never publish private code or logs. Store experiment fixtures separately from personal projects.
