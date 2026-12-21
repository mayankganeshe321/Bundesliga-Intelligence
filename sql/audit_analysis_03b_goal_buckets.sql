WITH audit AS (
    SELECT
        COUNT(*) AS total_events,
        COUNT(*) FILTER (
            WHERE match_minute BETWEEN 1 AND 90
        ) AS regular_events,
        COUNT(*) FILTER (
            WHERE match_minute BETWEEN 91 AND 120
        ) AS extra_minute_events,
        COUNT(*) FILTER (
            WHERE match_minute IS NULL
        ) AS missing_events,
        COUNT(*) FILTER (
            WHERE match_minute NOT BETWEEN 1 AND 120
              AND match_minute IS NOT NULL
        ) AS anomalous_events,
        COUNT(*) FILTER (
            WHERE is_overtime = TRUE
        ) AS overtime_flagged_events,
        COUNT(*) FILTER (WHERE match_minute BETWEEN 1 AND 15) AS bucket_01_15,
        COUNT(*) FILTER (WHERE match_minute BETWEEN 16 AND 30) AS bucket_16_30,
        COUNT(*) FILTER (WHERE match_minute BETWEEN 31 AND 45) AS bucket_31_45,
        COUNT(*) FILTER (WHERE match_minute BETWEEN 46 AND 60) AS bucket_46_60,
        COUNT(*) FILTER (WHERE match_minute BETWEEN 61 AND 75) AS bucket_61_75,
        COUNT(*) FILTER (WHERE match_minute BETWEEN 76 AND 90) AS bucket_76_90
    FROM bundesliga.fact_goal
)
SELECT
    *,
    bucket_01_15 + bucket_16_30 + bucket_31_45
      + bucket_46_60 + bucket_61_75 + bucket_76_90
        AS six_bucket_total,
    regular_events + extra_minute_events
      + missing_events + anomalous_events
        AS classified_total,
    CASE
        WHEN total_events = 27983
         AND regular_events = 23890
         AND extra_minute_events = 731
         AND missing_events = 3361
         AND anomalous_events = 1
         AND overtime_flagged_events = 1061
         AND bucket_01_15 + bucket_16_30 + bucket_31_45
             + bucket_46_60 + bucket_61_75 + bucket_76_90 = 23890
         AND regular_events + extra_minute_events
             + missing_events + anomalous_events = total_events
        THEN 'PASS'
        ELSE 'FAIL'
    END AS audit_status
FROM audit;
