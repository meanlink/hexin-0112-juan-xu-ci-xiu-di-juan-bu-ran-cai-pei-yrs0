"""裁配和撤销。"""
import sqlite3

from domain.pattern import pick_bolts
from domain.bolt import consume
from domain.inspection import (
    candidate_cuts as candidate_cuts,
    choose_winner as choose_winner,
    dispatch_inspection as dispatch_inspection,
    ensure_dispatch as ensure_dispatch,
    inspection_by_vat as inspection_by_vat,
    list_dispatches as list_dispatches,
)


from domain.inputs import fail, integer, one, rows, text


def cut_panels(conn,body,role):
    reservation=text(body,'reservation')
    pattern=text(body,'pattern')
    bolt=text(body,'bolt')
    # 裁单号是裁配的持久身份。回执丢失后的重试、或两坊/两操作员同时签署
    # 同一裁单时，写事务串行化后这里能读到已提交的原裁单，直接回放原
    # 收据（布号与实裁长度），不再扣布、不再改纸样状态。
    existing = conn.execute(
        'SELECT * FROM cuts WHERE reservation=?', (reservation,)
    ).fetchone()
    if existing is not None:
        return cut_record(conn, body, role)
    current=pick_bolts(conn,{'pattern':pattern},role)
    selected=next((b for b in current['candidates'] if b['bolt']==bolt),None)
    if selected is None:
        fail('Fabric is unavailable under current material checks',code='lost_match')
    expected_pattern=integer(body,'pattern_revision',1)
    expected_bolt=integer(body,'bolt_revision',1)
    expected_vat=integer(body,'vat_revision',1)
    if (expected_pattern,expected_bolt,expected_vat)!=(current['pattern_revision'],selected['bolt_revision'],selected['vat_revision']):
        fail('Inspect the live cloth and pattern revisions',code='changed_measurement')
    consume(conn,bolt,current['cut'])
    conn.execute("UPDATE patterns SET state='cut' WHERE pattern=?",(pattern,))
    try:
        conn.execute(
            'INSERT INTO cuts(reservation,pattern,bolt,metres,pattern_revision,bolt_revision,vat_revision,swatch_revision) '
            'VALUES (?,?,?,?,?,?,?,?)',
            (reservation,pattern,bolt,current['cut'],expected_pattern,expected_bolt,expected_vat,selected['swatch_revision']))
    except sqlite3.IntegrityError:
        # 并发签署者已提交同一裁单（或该纸样已有裁配）：回滚本事务的
        # 扣布，回放获胜事务留下的原裁单收据。
        conn.rollback()
        return cut_record(conn, body, role)
    return cut_record(conn,body,role)


def flag_material_changes(conn):
    changed=rows(conn,
        "SELECT c.reservation FROM cuts c JOIN bolts b USING(bolt) JOIN dye_vats d USING(vat) "
        "JOIN patterns p USING(pattern) JOIN swatches s ON s.standard=p.standard WHERE c.warning IS NULL "
        "AND (d.state!='usable' OR d.revision!=c.vat_revision OR s.version!=c.swatch_revision) ORDER BY c.reservation")
    for item in changed:
        conn.execute("UPDATE cuts SET warning='colour_review' WHERE reservation=?",(item['reservation'],))
    return [item['reservation'] for item in changed]


def inspect_dyed_cuts(conn,body,role):
    return {'flagged':flag_material_changes(conn)}


def cut_record(conn, body, role):
    reservation = text(body, 'reservation')
    item = one(
        conn,
        'SELECT * FROM cuts WHERE reservation=?',
        (reservation,),
        'Unknown cuts reference',
    )

    return {
        **dict(item),
        'found': True,
    }



def cuts_by_material(conn, body, role):
    bolt = text(body, 'bolt')
    one(
                                 conn,
                                 'SELECT 1 FROM bolts WHERE bolt=?',
                                 (bolt,),
                              )

    data = rows(
        conn,
        'SELECT reservation,pattern,metres,warning FROM cuts WHERE bolt=? ORDER BY reservation LIMIT 100',
        (bolt,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }



def hold_cuts(conn, body, role):

    data = rows(
        conn,
        "SELECT reservation,pattern,bolt,warning FROM cuts WHERE warning='colour_review' ORDER BY reservation LIMIT 100",
        (),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }




def certify_rework(conn,body,role):
    item=cut_record(conn,body,role)
    reason=text(body,'reason')
    if item['warning']!='colour_review' or item['returned_at']:
        fail('Select an unacknowledged flagged garment cut',code='no_open_rework')
    conn.execute("UPDATE cuts SET returned_at=CURRENT_TIMESTAMP,warning=? WHERE reservation=?",('rework:'+reason,item['reservation']))
    return cut_record(conn,body,role)


def workshop_cuts(conn, body, role):
    studio = text(body, 'studio')

    data = rows(
        conn,
        'SELECT c.reservation,c.pattern,c.bolt,c.metres,c.warning FROM cuts c JOIN patterns p USING(pattern) WHERE p.studio=? ORDER BY c.reservation LIMIT 100',
        (studio,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }



def pending_dye_alerts(conn, body, role):
    vat = text(body, 'vat')
    one(
                                 conn,
                                 'SELECT 1 FROM dye_vats WHERE vat=?',
                                 (vat,),
                              )

    data = rows(
        conn,
        'SELECT c.reservation,d.vat,c.vat_revision,d.revision FROM cuts c JOIN bolts b USING(bolt) JOIN dye_vats d USING(vat) WHERE d.vat=? AND c.returned_at IS NULL ORDER BY c.reservation LIMIT 100',
        (vat,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }



def piece_rework(conn, body, role):
    studio = text(body, 'studio')

    data = rows(
        conn,
        'SELECT c.reservation,c.pattern,c.warning,c.returned_at FROM cuts c JOIN patterns p USING(pattern) WHERE p.studio=? AND c.returned_at IS NOT NULL ORDER BY c.returned_at,c.reservation LIMIT 100',
        (studio,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }
