-- 隔离缸拆验派工台账。
-- 一个染缸在当前当班至多有一张获派拆验的原裁单：以缸号为持久自然键，
-- 两坊并发提交同一张复测、或派工回执丢失后重试，都只能取回同一行。
CREATE TABLE IF NOT EXISTS inspection_dispatches (
    vat TEXT PRIMARY KEY REFERENCES dye_vats(vat),
    dispatch_no TEXT NOT NULL UNIQUE,
    reservation TEXT NOT NULL UNIQUE REFERENCES cuts(reservation),
    pattern TEXT NOT NULL,
    bolt TEXT NOT NULL,
    studio TEXT NOT NULL,
    metres REAL NOT NULL CHECK (metres > 0),
    selection_reason TEXT NOT NULL,
    shift TEXT NOT NULL DEFAULT 'current',
    status TEXT NOT NULL DEFAULT 'assigned'
        CHECK (status IN ('assigned', 'inspecting', 'done', 'cancelled')),
    receipt_key TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 按缸号查派工结果走主键；按作坊/状态交班统计走此索引。
CREATE INDEX IF NOT EXISTS inspection_dispatches_studio_status
    ON inspection_dispatches(studio, status);
CREATE INDEX IF NOT EXISTS inspection_dispatches_reservation
    ON inspection_dispatches(reservation);
