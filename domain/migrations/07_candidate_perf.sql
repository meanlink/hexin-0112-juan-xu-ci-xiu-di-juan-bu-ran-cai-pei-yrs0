-- 大库存下的候选查询与按缸裁单/布段检索索引。
-- 候选匹配固定先按作坊、经纬等值，再按门幅与连续裁长下界过滤；
-- 覆盖索引带回 join 与排序所需列，万张旧裁单/数千布段时保持毫秒级。
CREATE INDEX IF NOT EXISTS bolts_candidate_slice
    ON bolts(studio, grain, width_mm, metres, vat, bolt, rev);

-- 裁单按缸号经 bolts.vat 回溯时使用。
CREATE INDEX IF NOT EXISTS bolts_vat ON bolts(vat);

-- 跨单分配扫描同作坊开放纸样。
CREATE INDEX IF NOT EXISTS patterns_open_studio
    ON patterns(studio, state, pattern);

-- 按缸汇总裁单（cuts_bolt 已覆盖按布段查裁单）。
CREATE INDEX IF NOT EXISTS cuts_pattern ON cuts(pattern);
