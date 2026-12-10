CREATE TABLE cuts (
    reservation TEXT PRIMARY KEY,
    pattern TEXT NOT NULL UNIQUE REFERENCES patterns(pattern),
    bolt TEXT NOT NULL REFERENCES bolts(bolt),
    metres REAL NOT NULL CHECK(metres>0),
    pattern_revision INTEGER NOT NULL,
    bolt_revision INTEGER NOT NULL,
    vat_revision INTEGER NOT NULL,
    swatch_revision INTEGER NOT NULL,
    warning TEXT,
    returned_at TEXT
);
CREATE INDEX cuts_bolt ON cuts(bolt,reservation);
