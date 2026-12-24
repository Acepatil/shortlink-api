-- The API accepts only web addresses. Anything else was written another way.
SELECT code
FROM links
WHERE target_url NOT LIKE 'http%'
ORDER BY code
