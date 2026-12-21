SELECT
    column_name,
    data_type,
    is_nullable
FROM information_schema.columns
WHERE table_schema = 'bundesliga'
  AND table_name = 'fact_match'
ORDER BY ordinal_position;
