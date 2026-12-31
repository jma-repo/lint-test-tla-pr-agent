WITH both_sides AS (
    SELECT
        account_no,
        amount_cents AS expected_cents,
        0 AS actual_cents
    FROM control_account
    UNION ALL
    SELECT
        account_no,
        0 AS expected_cents,
        amount_cents AS actual_cents
    FROM invoice
    UNION ALL
    SELECT
        account_no,
        0 AS expected_cents,
        COALESCE(amount_cents, 0) AS actual_cents
    FROM rejected_invoice
)

SELECT
    account_no,
    SUM(expected_cents) AS expected_cents,
    SUM(actual_cents) AS actual_cents
FROM both_sides
GROUP BY account_no
HAVING SUM(expected_cents) <> SUM(actual_cents)
ORDER BY account_no
