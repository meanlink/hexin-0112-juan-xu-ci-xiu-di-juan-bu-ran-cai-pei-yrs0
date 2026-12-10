"""纸样候选的精确长度裁决与排序。

长度以米存储，业务边界却在毫米：要求长度 ``per_panel * panels`` 与布段
存量都来自十进制录入，直接用二进制浮点相乘会让 ``3 * 0.1`` 变成
``0.30000000000000004``，从而把恰好够长（或恰好短一毫米）的布段误判。
SQL 谓词只负责用索引收窄扫描，权威的长度闸门由 :class:`decimal.Decimal`
按最短往返文本裁决；色差仍按既有 CIELAB 欧氏距离复核。

候选排序固定为色差、裁余、卷码（色差、裁余、卷码）。
"""
from decimal import Decimal

from domain.inputs import rows
from domain.standard import delta

# SQL 预过滤只留一个微米的浮点噪声余量，远小于一毫米边界。
SQL_LENGTH_EPS = Decimal('0.000001')

CANDIDATE_SQL = """
SELECT b.bolt, b.metres, b.width_mm, b.rev AS bolt_revision,
       d.revision AS vat_revision, d.lightness, d.a_coord, d.b_coord
FROM bolts b
JOIN dye_vats d ON d.vat = b.vat
JOIN swatches s ON s.standard = d.standard
WHERE b.studio = ?
  AND b.grain = ?
  AND b.width_mm >= ?
  AND b.metres >= ?
  AND d.state = 'usable'
  AND d.standard = ?
  AND s.status = 'displayed'
  AND (s.lightness - d.lightness) * (s.lightness - d.lightness)
      + (s.a_coord - d.a_coord) * (s.a_coord - d.a_coord)
      + (s.b_coord - d.b_coord) * (s.b_coord - d.b_coord)
      <= s.tolerance * s.tolerance + 1e-9
"""


def required_decimal(task):
    """Paper-pattern continuous requirement as an exact decimal."""
    return decimal_product(task['per_panel']) * int(task['panels'])


def decimal_product(value):
    return Decimal(str(value))


def required_float(task):
    """Canonical float form (e.g. ``0.3`` rather than ``0.30000000000000004``)."""
    return float(required_decimal(task))


def covers(bolt_metres, required):
    """True exactly when the stored segment is at least the requirement."""
    return Decimal(str(bolt_metres)) >= required


def rank_candidates(conn, task, swatch, *, limit=20):
    """Return ``(candidates, required_decimal)`` in documented rank order."""
    required = required_decimal(task)
    sql_floor = float(required - SQL_LENGTH_EPS)
    found = rows(
        conn,
        CANDIDATE_SQL,
        (
            task['studio'],
            task['grain'],
            int(task['width_mm']),
            sql_floor,
            task['standard'],
        ),
    )
    candidates = []
    for bolt in found:
        # Authoritative millimetre-exact length gate.
        if not covers(bolt['metres'], required):
            continue
        error = delta(swatch, bolt)
        # Authoritative colour gate; the SQL slack only admits boundary
        # neighbours whose float distance the Python check adjudicates.
        if error > swatch['tolerance']:
            continue
        leftover = Decimal(str(bolt['metres'])) - required
        candidates.append(
            {
                'bolt': bolt['bolt'],
                'delta': round(error, 4),
                'remnant': round(float(leftover), 4),
                'bolt_revision': bolt['bolt_revision'],
                'vat_revision': bolt['vat_revision'],
                'swatch_revision': swatch['version'],
            }
        )
    candidates.sort(key=lambda item: (item['delta'], item['remnant'], item['bolt']))
    return candidates[:limit], required
