"""染缸留样。"""
from domain import standard as swatches
from domain import inspection

from domain.inputs import fail, integer, number, one, optional_text, rows, text


def read_vat(conn, body, role):
    vat = text(body, 'vat')
    standard = text(body, 'standard')
    inspector = text(body, 'inspector')
    lightness = number(body, 'lightness', 0,100)
    a_coord = number(body, 'a_coord', -128,127)
    b_coord = number(body, 'b_coord', -128,127)
    method = text(body, 'method')
    if method != 'd65':
        fail('D65 is required for a repeatable swatch reading',code='bad_illuminant')
    swatches.live(conn,standard)

    row_id = conn.execute(
        'INSERT INTO dye_vats (vat, standard, inspector, lightness, a_coord, b_coord, method) VALUES (?, ?, ?, ?, ?, ?, ?)',
        (vat, standard, inspector, lightness, a_coord, b_coord, method,),
    ).lastrowid

    recorded = one(
        conn,
        'SELECT vat, standard, inspector, lightness, a_coord, b_coord, method FROM dye_vats WHERE rowid=?',
        (row_id,),
    )
    return {**dict(recorded), 'row_id': row_id}



def vat_record(conn, body, role):
    vat = text(body, 'vat')
    item = one(
        conn,
        'SELECT * FROM dye_vats WHERE vat=?',
        (vat,),
        'Unknown dye vats reference',
    )

    return {
        **dict(item),
        'found': True,
    }



def quarantine_vat(conn, body, role):
    vat = text(body, 'vat')
    expected_revision = integer(body, 'revision', 1)
    previous = one(
        conn,
        'SELECT * FROM dye_vats WHERE vat=?',
        (vat,),
    )
    if previous['state'] != 'usable':
        fail('Current business state does not support this change', code='wrong_state')
    if previous['revision'] != expected_revision:
        fail('A newer business revision is already present', code='stale_revision')

    conn.execute(
        'UPDATE dye_vats SET state=?, revision=revision+1 WHERE vat=?',
        ('quarantined', vat),
    )

    return dict(one(
        conn,
        'SELECT vat, state, revision FROM dye_vats WHERE vat=?',
        (vat,),
    ))



def repeat_colour_check(conn, body, role):
    vat = text(body, 'vat')
    label = optional_text(body, 'label', 'retest')
    lightness = number(body, 'lightness', 0,100)
    a_coord = number(body, 'a_coord', -128,127)
    b_coord = number(body, 'b_coord', -128,127)
    method = text(body, 'method')
    production = live(conn,vat)
    reading = {'lightness': lightness, 'a_coord': a_coord, 'b_coord': b_coord}
    drift = swatches.delta(production,reading)
    # 边界按十进制精确裁决：(49,8,8) 对 (49,9.8,10.4) 的欧氏距离在二进制
    # 浮点下是 3.0000000000000004，会把“正好三点”误封；精确值恰为 3。
    exact_drift = swatches.colour_distance_exact(production, reading)
    beyond_limit = exact_drift > swatches.REPEAT_DELTA_LIMIT
    quarantined = method != 'd65' or beyond_limit

    # 同缸同标签且读数相同的“同一张复测”只登记一次：两坊同时提交或丢
    # 回执重试时，后到请求取回原复测记录，不重复写卫星读数、不重复升版。
    # 同标签承载不同读数时仍遵守 (vat,label) 唯一约束（插入报冲突）。
    stored = conn.execute(
        'SELECT rowid AS row_id, vat, label, lightness, a_coord, b_coord, method '
        'FROM satellites WHERE vat=? AND label=?',
        (vat, label),
    ).fetchone()
    identical = stored is not None and stored['method'] == method and all(
        float(stored[axis]) == float(reading[axis]) for axis in swatches.COLOUR_AXES
    )
    if identical:
        recorded = dict(stored)
    else:
        if quarantined:
            conn.execute("UPDATE dye_vats SET state='quarantined',revision=revision+1 WHERE vat=?",(vat,))

        row_id = conn.execute(
            'INSERT INTO satellites (vat, label, lightness, a_coord, b_coord, method) VALUES (?, ?, ?, ?, ?, ?)',
            (vat, label, lightness, a_coord, b_coord, method,),
        ).lastrowid

        recorded = one(
            conn,
            'SELECT vat, label, lightness, a_coord, b_coord, method FROM satellites WHERE rowid=?',
            (row_id,),
        )
        recorded = {**dict(recorded), 'row_id': row_id}

    current = live(conn, vat)
    dispatch_summary = None
    if current['state'] == 'quarantined':
        # 隔离缸的绣片扣住并生成唯一拆验派工；无裁单时不产生派工。
        dispatch_summary = inspection.ensure_dispatch(conn, vat)

    return {
        **recorded,
        'quarantined': current['state'] == 'quarantined',
        'state': current['state'],
        'revision': current['revision'],
        'delta': round(drift, 6),
        'delta_exact': float(exact_drift),
        'boundary': 'exact_decimal',
        'limit': float(swatches.REPEAT_DELTA_LIMIT),
        'dispatch': dispatch_summary,
    }



def vat_repeats(conn, body, role):
    vat = text(body, 'vat')
    one(
                                 conn,
                                 'SELECT 1 FROM dye_vats WHERE vat=?',
                                 (vat,),
                              )

    data = rows(
        conn,
        'SELECT label,lightness,a_coord,b_coord,method FROM satellites WHERE vat=? ORDER BY label LIMIT 100',
        (vat,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }




def live(conn,vat):
    return one(conn,'SELECT * FROM dye_vats WHERE vat=?',(vat,))


def vat_release_inventory(conn, body, role):
    standard = text(body, 'standard')
    one(
                                 conn,
                                 'SELECT 1 FROM swatches WHERE standard=?',
                                 (standard,),
                              )

    data = rows(
        conn,
        'SELECT d.vat,d.revision,d.state,coalesce(sum(b.metres),0) AS metres FROM dye_vats d LEFT JOIN bolts b USING(vat) WHERE d.standard=? GROUP BY d.vat ORDER BY d.vat LIMIT 100',
        (standard,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }
