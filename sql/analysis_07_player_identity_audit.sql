WITH player_names AS (
    SELECT
        goal_getter_id,
        NULLIF(BTRIM(REGEXP_REPLACE(goal_getter_name, '\s+', ' ', 'g')), '') AS normalized_name
    FROM bundesliga.fact_goal
),
identity_audit AS (
    SELECT
        goal_getter_id,
        COUNT(DISTINCT normalized_name) FILTER (
            WHERE normalized_name IS NOT NULL
        ) AS distinct_names,
        COUNT(*) FILTER (
            WHERE normalized_name IS NULL
        ) AS unnamed_events,
        STRING_AGG(
            DISTINCT normalized_name,
            ' | ' ORDER BY normalized_name
        ) FILTER (
            WHERE normalized_name IS NOT NULL
        ) AS observed_names
    FROM player_names
    GROUP BY goal_getter_id
)
SELECT
    COUNT(*) AS total_player_ids,
    COUNT(*) FILTER (WHERE distinct_names = 0) AS ids_without_any_name,
    COUNT(*) FILTER (WHERE distinct_names = 1) AS ids_with_one_name,
    COUNT(*) FILTER (WHERE distinct_names > 1) AS ids_with_multiple_names,
    SUM(unnamed_events) AS unnamed_goal_events
FROM identity_audit;

WITH player_names AS (
    SELECT
        goal_getter_id,
        NULLIF(BTRIM(REGEXP_REPLACE(goal_getter_name, '\s+', ' ', 'g')), '') AS normalized_name
    FROM bundesliga.fact_goal
)
SELECT
    goal_getter_id,
    COUNT(DISTINCT normalized_name) FILTER (
        WHERE normalized_name IS NOT NULL
    ) AS distinct_names,
    STRING_AGG(
        DISTINCT normalized_name,
        ' | ' ORDER BY normalized_name
    ) FILTER (
        WHERE normalized_name IS NOT NULL
    ) AS observed_names
FROM player_names
GROUP BY goal_getter_id
HAVING COUNT(DISTINCT normalized_name) FILTER (
    WHERE normalized_name IS NOT NULL
) > 1
ORDER BY distinct_names DESC, goal_getter_id
LIMIT 50;
