CREATE TABLE patterns (
    pattern TEXT PRIMARY KEY,
    standard TEXT NOT NULL REFERENCES swatches(standard),
    grain TEXT NOT NULL CHECK(grain IN ('warp','weft')),
    width_mm INTEGER NOT NULL CHECK(width_mm>0),
    panels INTEGER NOT NULL CHECK(panels BETWEEN 1 AND 20),
    per_panel REAL NOT NULL CHECK(per_panel>0),
    studio TEXT NOT NULL,
    revision INTEGER NOT NULL DEFAULT 1,
    state TEXT NOT NULL DEFAULT 'open' CHECK(state IN ('open','cut'))
);
CREATE INDEX patterns_studio ON patterns(studio,state);
