-- Local aggregate only. No inputs, code, fixes or names are returned.
SELECT project_id, guidance->>'mode' AS mode,
       count(*) AS sessions, count(outcome) AS rated,
       count(*) FILTER (WHERE outcome = 'worked') AS reported_worked,
       count(*) FILTER (WHERE outcome = 'failed') AS reported_failed,
       count(*) FILTER (WHERE guidance->>'status' = 'unavailable') AS retrieval_errors,
       sum((guidance->>'excluded')::int) AS skipped_failed,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY (guidance->>'elapsed_ms')::int) AS median_ms
FROM debug_sessions WHERE guidance IS NOT NULL
GROUP BY project_id, guidance->>'mode' ORDER BY 1,2;
