CREATE TABLE IF NOT EXISTS demo_manifest (
    fixture TEXT PRIMARY KEY,
    installed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE swatches (
    standard TEXT PRIMARY KEY,
    lightness REAL NOT NULL CHECK(lightness BETWEEN 0 AND 100),
    a_coord REAL NOT NULL CHECK(a_coord BETWEEN -128 AND 127),
    b_coord REAL NOT NULL CHECK(b_coord BETWEEN -128 AND 127),
    tolerance REAL NOT NULL CHECK(tolerance BETWEEN 0.2 AND 10),
    folio TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1 CHECK(version>0),
    status TEXT NOT NULL DEFAULT 'displayed' CHECK(status IN ('displayed','retired')),
    UNIQUE(folio,standard)
);
CREATE INDEX swatches_folio ON swatches(folio,standard);
