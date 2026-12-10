"""整幅与布段。"""
from domain.dyepot import live

from domain.inputs import fail, integer, number, one, rows, text


def stock_bolt(conn, body, role):
    bolt = text(body, 'bolt')
    vat = text(body, 'vat')
    studio = text(body, 'studio')
    metres = number(body, 'metres', 0.1,200)
    grain = text(body, 'grain')
    width_mm = integer(body, 'width_mm', 100,5000)
    if grain not in ('warp','weft'):
        fail('Report measured thread direction',400,'unknown_grain')
    if live(conn,vat)['state']!='usable':
        fail('Cannot stock quarantined vat output',code='quarantined')

    row_id = conn.execute(
        'INSERT INTO bolts (bolt, vat, studio, metres, grain, width_mm) VALUES (?, ?, ?, ?, ?, ?)',
        (bolt, vat, studio, metres, grain, width_mm,),
    ).lastrowid
    conn.execute('UPDATE bolts SET intake_metres=? WHERE bolt=?',(metres,bolt))
    recorded = one(
        conn,
        'SELECT bolt, vat, studio, metres, grain, width_mm FROM bolts WHERE rowid=?',
        (row_id,),
    )
    return {**dict(recorded), 'row_id': row_id}



def bolt_record(conn, body, role):
    bolt = text(body, 'bolt')
    item = one(
        conn,
        'SELECT * FROM bolts WHERE bolt=?',
        (bolt,),
        'Unknown bolts reference',
    )

    return {
        **dict(item),
        'found': True,
    }



def mark_bolt_damage(conn, body, role):
    note = text(body, 'note')
    bolt = text(body, 'bolt')
    lost = number(body, 'lost', 0.1,200)
    original = bolt_record(conn,{'bolt':bolt},role)
    if lost > original['metres']:
        fail('Damage note exceeds free uncut fabric',code='overclaimed')

    row_id = conn.execute(
        'INSERT INTO damage_notes (note, bolt, lost) VALUES (?, ?, ?)',
        (note, bolt, lost,),
    ).lastrowid
    conn.execute('UPDATE bolts SET metres=metres-?,rev=rev+1 WHERE bolt=?',(lost,bolt))
    recorded = one(
        conn,
        'SELECT note, bolt, lost FROM damage_notes WHERE rowid=?',
        (row_id,),
    )
    return {**dict(recorded), 'row_id': row_id}



def studio_stock(conn, body, role):
    studio = text(body, 'studio')

    data = rows(
        conn,
        'SELECT bolt,vat,grain,width_mm,metres,rev FROM bolts WHERE studio=? AND metres>0 ORDER BY width_mm DESC,bolt LIMIT 100',
        (studio,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }



def damage_history(conn, body, role):
    bolt = text(body, 'bolt')
    one(
                                 conn,
                                 'SELECT 1 FROM bolts WHERE bolt=?',
                                 (bolt,),
                              )

    data = rows(
        conn,
        'SELECT note,lost,observed_at FROM damage_notes WHERE bolt=? ORDER BY observed_at,note LIMIT 100',
        (bolt,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }




def consume(conn,bolt,length):
    result=conn.execute(
        'UPDATE bolts SET metres=metres-?,rev=rev+1 WHERE bolt=? AND metres>=?',
        (length,bolt,length),
    )
    if result.rowcount != 1:
        fail('Insufficient continuous material remains',code='short_bolt')


def grain_stock(conn, body, role):
    studio = text(body, 'studio')
    grain = text(body, 'grain')
    minimum_width = integer(body, 'minimum_width', 10,5000)

    data = rows(
        conn,
        'SELECT bolt,vat,metres,width_mm FROM bolts WHERE studio=? AND grain=? AND width_mm>=? ORDER BY width_mm,bolt LIMIT 100',
        (studio, grain, minimum_width,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }



def stock_used(conn, body, role):
    studio = text(body, 'studio')

    data = rows(
        conn,
        'SELECT b.bolt,b.intake_metres,b.metres,b.intake_metres-b.metres AS used FROM bolts b WHERE b.studio=? ORDER BY used DESC,b.bolt LIMIT 100',
        (studio,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }
