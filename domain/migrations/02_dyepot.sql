CREATE TABLE dye_vats (
    vat TEXT PRIMARY KEY,
    standard TEXT NOT NULL REFERENCES swatches(standard),
    inspector TEXT NOT NULL,
    lightness REAL NOT NULL CHECK (lightness BETWEEN 0 AND 100),
    a_coord REAL NOT NULL,
    b_coord REAL NOT NULL,
    method TEXT NOT NULL CHECK(method='d65'),
    revision INTEGER NOT NULL DEFAULT 1,
    state TEXT NOT NULL DEFAULT 'usable' CHECK(state IN ('usable','quarantined')),
    recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX vats_standard_state ON dye_vats(standard,state);
CREATE TABLE satellites (
    vat TEXT NOT NULL REFERENCES dye_vats(vat),
    label TEXT NOT NULL,
    lightness REAL NOT NULL,
    a_coord REAL NOT NULL,
    b_coord REAL NOT NULL,
    method TEXT NOT NULL,
    PRIMARY KEY(vat,label)
);
