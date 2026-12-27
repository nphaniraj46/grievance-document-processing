CREATE TABLE IF NOT EXISTS cases (
    id INTEGER PRIMARY KEY,
    created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    source TEXT NOT NULL,
    body TEXT NOT NULL,
    prediction TEXT NOT NULL,
    confidence REAL NOT NULL CHECK(confidence BETWEEN 0 AND 1),
    summary TEXT NOT NULL,
    method TEXT NOT NULL DEFAULT 'Local',
    decision TEXT,
    notes TEXT NOT NULL DEFAULT '',
    reviewed TEXT
);
