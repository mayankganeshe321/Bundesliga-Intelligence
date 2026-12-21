SELECT
    table_name,
    column_name,
    data_type
FROM information_schema.columns
WHERE table_schema = 'bundesliga'
  AND table_name IN ('fact_match', 'fact_goal')
ORDER BY table_name, ordinal_position;
