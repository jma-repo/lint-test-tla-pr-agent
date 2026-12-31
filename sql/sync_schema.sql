CREATE TABLE source_change (
    change_id TEXT PRIMARY KEY,
    updated_at INTEGER NOT NULL,
    is_committed INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE synced_change (
    change_id TEXT PRIMARY KEY
);

CREATE TABLE sync_state (
    watermark INTEGER NOT NULL
);

INSERT INTO sync_state (watermark) VALUES (-1);
