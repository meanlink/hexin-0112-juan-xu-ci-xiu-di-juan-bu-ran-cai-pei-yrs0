CREATE TABLE bolts (
    bolt TEXT PRIMARY KEY,
    vat TEXT NOT NULL REFERENCES dye_vats(vat),
    studio TEXT NOT NULL,
    metres REAL NOT NULL CHECK(metres>=0),
    grain TEXT NOT NULL CHECK(grain IN ('warp','weft')),
    width_mm INTEGER NOT NULL CHECK(width_mm>0),
    rev INTEGER NOT NULL DEFAULT 1,
    intake_metres REAL CHECK(intake_metres>=metres)
);
CREATE TABLE damage_notes (
    note TEXT PRIMARY KEY,
    bolt TEXT NOT NULL REFERENCES bolts(bolt),
    lost REAL NOT NULL CHECK(lost>0),
    observed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX bolts_studio ON bolts(studio,grain,width_mm);
