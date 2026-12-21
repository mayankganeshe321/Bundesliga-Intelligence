SELECT
    table_name,
    column_name,
    data_type
FROM information_schema.columns
WHERE table_schema = 'bundesliga'
  AND table_name IN ('dim_team', 'dim_league')
ORDER BY table_name, ordinal_position;
