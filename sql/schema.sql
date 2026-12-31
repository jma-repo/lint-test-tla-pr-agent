CREATE TABLE batch_control (
    batch_id TEXT PRIMARY KEY,
    state TEXT NOT NULL CHECK (state IN ('pending', 'claimed', 'done')),
    owner TEXT,
    lease_until INTEGER
);

CREATE TABLE stg_invoice (
    batch_id TEXT NOT NULL,
    legacy_id TEXT NOT NULL,
    account_no TEXT NOT NULL,
    invoice_date TEXT NOT NULL,
    amount TEXT NOT NULL,
    status_code TEXT NOT NULL
);

CREATE TABLE control_total (
    batch_id TEXT PRIMARY KEY,
    row_count INTEGER NOT NULL,
    amount_cents INTEGER NOT NULL
);

CREATE TABLE control_account (
    account_no TEXT PRIMARY KEY,
    amount_cents INTEGER NOT NULL
);

CREATE TABLE invoice (
    invoice_id INTEGER PRIMARY KEY,
    batch_id TEXT NOT NULL,
    legacy_id TEXT NOT NULL,
    account_no TEXT NOT NULL,
    invoice_date TEXT NOT NULL,
    amount_cents INTEGER NOT NULL,
    invoice_status TEXT NOT NULL
);

CREATE TABLE rejected_invoice (
    batch_id TEXT NOT NULL,
    legacy_id TEXT NOT NULL,
    account_no TEXT NOT NULL,
    reason TEXT NOT NULL,
    amount_cents INTEGER
);
