-- These links can never be opened, because the service's own routes come first.
SELECT code
FROM links
WHERE LOWER(code) IN ('api', 'docs', 'health', 'metrics', 'redoc', 'version')
ORDER BY code
