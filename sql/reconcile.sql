WITH landed AS (
    SELECT
        batch_id,
        legacy_id,
        amount_cents
    FROM invoice
    UNION ALL
    SELECT
        batch_id,
        legacy_id,
        amount_cents
    FROM rejected_invoice
),

totals AS (
    SELECT
        batch_id,
        COUNT(*) AS actual_rows,
        COUNT(DISTINCT legacy_id) AS distinct_rows,
        COALESCE(SUM(amount_cents), 0) AS actual_cents
    FROM landed
    GROUP BY batch_id
)

SELECT
    control_total.batch_id,
    control_total.row_count AS expected_rows,
    control_total.amount_cents AS expected_cents,
    COALESCE(totals.actual_rows, 0) AS actual_rows,
    COALESCE(totals.distinct_rows, 0) AS distinct_rows,
    COALESCE(totals.actual_cents, 0) AS actual_cents
FROM control_total
LEFT JOIN totals ON control_total.batch_id = totals.batch_id
ORDER BY control_total.batch_id
