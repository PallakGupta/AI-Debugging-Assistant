# Debugging benchmark pilot

Run from the project root with the project virtual environment active.

- `python -m scripts.benchmark_debugging` runs the offline wiring check. It uses equal synthetic similarities and the same correct reference answer for each mode. All six cases should pass in each mode. Never use these results as model performance.
- `python -m scripts.benchmark_debugging --live --cases 1` runs the invoice pilot. It sends synthetic inputs to the configured Gemini services. Expect three generation calls and three embedding calls before any SDK retries. API charges or quotas may apply.
- `python -m scripts.benchmark_debugging --live` runs all six cases. Expect 18 generation calls and 18 embedding calls before retries. The script does not load project history or write database rows.

Each run creates a timestamped folder in DebuggingBenchmarks in your home directory. Override with --output. Keep run.json, trials.csv and summary.csv together. Record the Git commit separately. The default seed 118 controls case order and initial mode order. Each case rotates the order of the three modes. Model responses can vary independently of the seed.

## Design

Each Python task has three predefined numeric examples withheld from the generation prompt. Off uses no memory. Similarity uses the application ranker over two synthetic past suggestions with identical summaries. Feedback uses that same pool and filters failed advice. The shared summary deliberately creates a tie to test conflicting advice. Both modes use the application's similarity threshold. Inspect retrieved before interpreting results. If nothing matches, the generator sees the baseline prompt. Model inputs differ only through the retrieved context. Timing includes query embedding, ranking, generation and response parsing. It excludes initial memory indexing, database work, scoring and UI time.

## Reading the exports

- pass means all three expressions agreed with their expected numbers. fail means at least one disagreed. unchecked means no disagreement could be established and at least one expression was unsupported. Only restricted numeric expressions are evaluated. No proposed program is executed.
- error covers API or parsing failures. paired_cases excludes a task for every mode if any mode errored. paired_passes uses that same set. Report unchecked counts separately.
- retrieved_failed counts trials that supplied failed advice. repeated_outputs counts trials whose three outputs exactly matched the predefined wrong strategy, among comparable_outputs. Different programs may produce the same outputs. A match does not establish copying.
- mismatches uses the model's own suggested numeric example. examples_checked counts only supported examples. This metric is separate from the three predefined tests.
- median_ms includes successful responses with unsupported code. Compare timing only for live runs.

This is a diagnostic pilot with synthetic conflicts and narrow arithmetic coverage. A larger study should include varied independent tasks, non-conflicting histories, shuffled tie order, repeated runs, manual review of unsupported answers and separate correctness tests. Report per-task outcomes and uncertainty. Keep simulation and live results separate.
