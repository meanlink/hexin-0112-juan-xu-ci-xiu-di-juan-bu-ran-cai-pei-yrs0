"""染缸留样。"""
from domain import standard as swatches

from domain.inputs import fail, integer, number, one, rows, text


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
    label = text(body, 'label')
    lightness = number(body, 'lightness', 0,100)
    a_coord = number(body, 'a_coord', -128,127)
    b_coord = number(body, 'b_coord', -128,127)
    method = text(body, 'method')
    production = live(conn,vat)
    drift=swatches.delta(production,locals())
    if method!='d65' or drift>3:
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
    return {**dict(recorded), 'row_id': row_id}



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
