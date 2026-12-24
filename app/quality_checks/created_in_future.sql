-- The database sets created_at, so a future value means a bad import or a wrong clock.
SELECT code
FROM links
WHERE created_at > CURRENT_TIMESTAMP
ORDER BY code
