-- Active users in the last week
SELECT
    u.id,
    u.name,
    u.meta->>'email' AS email,
    u.meta->'prefs' AS prefs
FROM users AS u
WHERE u.id = $1
  AND u.meta @> '{"active": true}'::jsonb
  AND u.created_at >= NOW() - INTERVAL '7 days'
  AND u.tags ?| ARRAY['pro', 'trial']
ORDER BY u.created_at DESC;

/* nested /* comment */ still open then closed */
CREATE FUNCTION bump(n integer) RETURNS integer AS $$
BEGIN
    RETURN n + 1;
END;
$$ LANGUAGE plpgsql;

SELECT E'line\nbreak', $tag$dollar$tag$, "Quoted""Ident"
FROM analytics.events;
