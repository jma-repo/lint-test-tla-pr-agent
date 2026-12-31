import sys

from conversion.pipeline import connect, run

connection = connect()
batches, problems = run(connection)
for batch in batches:
    print(
        f"{batch['batch_id']}  rows {batch['actual_rows']}/{batch['expected_rows']}"
        f"  cents {batch['actual_cents']}/{batch['expected_cents']}"
    )
for row in connection.execute("SELECT * FROM rejected_invoice"):
    print(f"rejected {row['batch_id']}/{row['legacy_id']}: {row['reason']}")
print("\n".join(problems) or "reconciled")
sys.exit(bool(problems))
