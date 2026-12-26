-- Q10: How many duplicate order rows did you remove?
-- Queried dynamically from audit tables populated from cleaning_audit.json (no hardcoding).
SELECT
    bucket,
    exact_duplicates,
    non_exact_duplicates,
    total_duplicates
FROM duplicate_audit_matrix
UNION ALL
SELECT
    'TOTAL_ALL_BUCKETS' AS bucket,
    SUM(exact_duplicates) AS exact_duplicates,
    SUM(non_exact_duplicates) AS non_exact_duplicates,
    SUM(total_duplicates) AS total_duplicates
FROM duplicate_audit_matrix;
