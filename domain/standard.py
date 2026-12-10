"""底绢标样。"""
from decimal import Decimal

from domain.inputs import fail, integer, number, one, rows, text

# 复测登记的允许色差边界（CIELAB 欧氏距离，单位“点”）。
# 恰好三点必须放行；只有十进制裁决严格大于三点才隔离。
REPEAT_DELTA_LIMIT = Decimal('3')
COLOUR_AXES = ('lightness', 'a_coord', 'b_coord')


def decimal_reading(value):
    """Recover the decimal reading a JSON client entered.

    JSON numbers arrive as binary floats; ``Decimal(9.8)`` would carry the
    binary approximation, while ``Decimal(str(9.8))`` is exactly ``9.8``.
    Integer readings and ``Decimal`` values pass through unchanged.
    """
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def colour_distance_exact(original, reading):
    """Exact CIELAB Euclidean distance over the three Lab coordinates."""
    total = Decimal(0)
    for axis in COLOUR_AXES:
        difference = decimal_reading(original[axis]) - decimal_reading(reading[axis])
        total += difference * difference
    return total.sqrt()


def within_repeat_limit(original, reading, limit=REPEAT_DELTA_LIMIT):
    """True when the repeat distance is at most the three-point boundary."""
    return colour_distance_exact(original, reading) <= Decimal(str(limit))


def publish_swatch(conn, body, role):
    standard = text(body, 'standard')
    lightness = number(body, 'lightness', 0,100)
    a_coord = number(body, 'a_coord', -128,127)
    b_coord = number(body, 'b_coord', -128,127)
    tolerance = number(body, 'tolerance', .2,10)
    folio = text(body, 'folio')
    if tolerance > 4 and lightness > 80:
        fail('Pale silk needs a tighter visible colour threshold',400,'liminal_swatch')

    row_id = conn.execute(
        'INSERT INTO swatches (standard, lightness, a_coord, b_coord, tolerance, folio) VALUES (?, ?, ?, ?, ?, ?)',
        (standard, lightness, a_coord, b_coord, tolerance, folio,),
    ).lastrowid

    recorded = one(
        conn,
        'SELECT standard, lightness, a_coord, b_coord, tolerance, folio FROM swatches WHERE rowid=?',
        (row_id,),
    )
    return {**dict(recorded), 'row_id': row_id}



def swatch_record(conn, body, role):
    standard = text(body, 'standard')
    item = one(
        conn,
        'SELECT * FROM swatches WHERE standard=?',
        (standard,),
        'Unknown swatches reference',
    )

    return {
        **dict(item),
        'found': True,
    }



def folio_swatches(conn, body, role):
    folio = text(body, 'folio')

    data = rows(
        conn,
        "SELECT standard,tolerance,version FROM swatches WHERE folio=? AND status='displayed' ORDER BY standard LIMIT 100",
        (folio,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }



def retire_swatch(conn, body, role):
    standard = text(body, 'standard')
    expected_revision = integer(body, 'revision', 1)
    previous = one(
        conn,
        'SELECT * FROM swatches WHERE standard=?',
        (standard,),
    )
    if previous['status'] != 'displayed':
        fail('Current business state does not support this change', code='wrong_state')
    if previous['version'] != expected_revision:
        fail('A newer business revision is already present', code='stale_revision')
    if conn.execute("SELECT 1 FROM dye_vats WHERE standard=? AND state='usable'",(standard,)).fetchone():
        fail('Retire the usable vat references before the material standard',code='open_dyes')
    conn.execute(
        'UPDATE swatches SET status=?, version=version+1 WHERE standard=?',
        ('retired', standard),
    )

    return dict(one(
        conn,
        'SELECT standard, status, version FROM swatches WHERE standard=?',
        (standard,),
    ))




def apply_tolerance(conn,body,role):
    standard=text(body,'standard')
    expected=integer(body,'version',1)
    limit=number(body,'tolerance',0.2,10)
    sample=live(conn,standard)
    if expected != sample['version']:
        fail('Swatch has a newer revision',code='stale_swatch')
    if limit>=sample['tolerance']:
        fail('Inspect an independent pale swatch before weakening tolerance',code='weak_limit')
    conn.execute('UPDATE swatches SET tolerance=?,version=version+1 WHERE standard=?',(limit,standard))
    return swatch_record(conn,body,role)


def live(conn,standard):
    sample=one(conn,'SELECT * FROM swatches WHERE standard=?',(standard,))
    if sample['status']!='displayed':
        fail('Swatch is unavailable for cut decisions',code='retired_swatch')
    return sample


def delta(a,b):
    shades=('lightness','a_coord','b_coord')
    return sum((a[axis]-b[axis])**2 for axis in shades)**0.5


def similar_swatch(conn, body, role):
    lightness = number(body, 'lightness', 0,100)
    span = number(body, 'span', 0,100)

    data = rows(
        conn,
        "SELECT standard,folio,version,tolerance FROM swatches WHERE status='displayed' AND abs(lightness-?)<=? ORDER BY abs(lightness-?),standard LIMIT 30",
        (lightness, span, lightness,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 30,
    }



def swatch_hypotheses(conn, body, role):
    folio = text(body, 'folio')

    data = rows(
        conn,
        'SELECT standard,lightness,a_coord,b_coord,tolerance,status FROM swatches WHERE folio=? ORDER BY tolerance,standard LIMIT 100',
        (folio,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }
