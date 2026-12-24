-- Click counts only ever go up from zero.
SELECT code
FROM links
WHERE clicks < 0
ORDER BY code
