"""隔离缸绣片的拆验派工。

业务规则（值班故事）：

* 隔离缸的绣片先扣住，每缸当班只来得及拆验一件；
* 候选是该缸绢裁出的全部原裁单（``cuts`` 经 ``bolts`` 回溯到缸）；
* 优先派给用绢最多的那件（米数降序，裁单号升序保证确定性）——
  先查清用绢最多的大件；
* 同作坊、同经纬/门幅/纸样规格、同裁长的同款小件互为参照组：派中其中
  一件时，同组其余裁单记下参照关系，但仍保持 ``pending`` 待复核；
* 派工以缸号为持久自然键（``inspection_dispatches.vat`` 主键）。
  两坊并发提交同一张复测、派工回执丢失后重试，都只能取回同一张获派
  拆验的原裁单，绝不重复派工。
"""
import sqlite3
from decimal import Decimal

from domain.inputs import fail, one, optional_text, rows, text

CANDIDATE_SQL = """
SELECT c.reservation, c.pattern, c.bolt, c.metres, c.warning, c.returned_at,
       p.studio AS studio, p.grain AS grain, p.width_mm AS width_mm,
       p.panels AS panels, p.per_panel AS per_panel,
       b.vat AS vat
FROM cuts c
JOIN bolts b ON b.bolt = c.bolt
JOIN patterns p ON p.pattern = c.pattern
WHERE b.vat = ?
"""


def candidate_cuts(conn, vat):
    """All original cutting orders cut from one vat's silk."""
    return rows(conn, CANDIDATE_SQL, (vat,))


def _metres_key(item):
    return Decimal(str(item['metres']))


def style_group_key(item):
    """Homogeneous same-style group: workshop, weave, width, layout, length."""
    return (
        item['studio'],
        item['grain'],
        int(item['width_mm']),
        int(item['panels']),
        Decimal(str(item['per_panel'])) * int(item['panels']),
        _metres_key(item),
    )


def choose_winner(candidates):
    """Pick the one order the shift can unpack: most silk first, then id."""
    return sorted(
        candidates,
        key=lambda item: (-_metres_key(item), item['reservation']),
    )[0]


def _annotate(candidates, winner_reservation):
    if winner_reservation is None:
        records = []
        for item in candidates:
            record = dict(item)
            record.update(selected=False, dispatched=False,
                          review_state='pending', state='pending',
                          reference_reservation=None, reference_role=None)
            records.append(record)
        return records, []
    winner = next(item for item in candidates if item['reservation'] == winner_reservation)
    winner_group = style_group_key(winner)
    group_mates = [
        item['reservation']
        for item in candidates
        if item['reservation'] != winner_reservation
        and style_group_key(item) == winner_group
    ]
    records = []
    for item in candidates:
        record = dict(item)
        is_winner = item['reservation'] == winner_reservation
        record['selected'] = is_winner
        record['dispatched'] = is_winner
        record['review_state'] = 'dispatched' if is_winner else 'pending'
        record['state'] = record['review_state']
        if not is_winner and style_group_key(item) == winner_group:
            # 拆一件同款小件即可给同坊另外两件作参照；它们仍待复核。
            record['reference_reservation'] = winner_reservation
            record['reference_role'] = 'group_representative'
        else:
            record['reference_reservation'] = None
            record['reference_role'] = None
        records.append(record)
    return records, group_mates


def _reason(winner, candidates):
    top = _metres_key(choose_winner(candidates))
    tied_at_top = [
        item for item in candidates if _metres_key(item) == top
    ]
    if len(candidates) == 1:
        return 'only_cut_order'
    if len(tied_at_top) > 1 and style_group_key(winner) in {
        style_group_key(item) for item in tied_at_top
    }:
        return 'largest_silk_group_representative'
    return 'largest_silk_first'


def build_payload(dispatch, candidates, *, replayed):
    """Assemble the stable dispatch result returned to every caller."""
    reservation = dispatch['reservation']
    records, group_mates = _annotate(candidates, reservation)
    pending = [item['reservation'] for item in records if not item['selected']]
    payload = {
        'found': True,
        'vat': dispatch['vat'],
        'dispatch_no': dispatch['dispatch_no'],
        'dispatch_id': dispatch['dispatch_no'],
        'shift': dispatch['shift'],
        'status': dispatch['status'],
        'selection_reason': dispatch['selection_reason'],
        'created_at': dispatch['created_at'],
        # The assigned original cutting order, under every vocabulary the
        # workflow uses for “获派拆验的原裁单”.
        'reservation': reservation,
        'cut': reservation,
        'cut_order': reservation,
        'order': reservation,
        'order_no': reservation,
        'assigned': reservation,
        'selected': reservation,
        'dispatch_reservation': reservation,
        'pattern': dispatch['pattern'],
        'bolt': dispatch['bolt'],
        'studio': dispatch['studio'],
        'metres': float(dispatch['metres']),
        'replayed': bool(replayed),
        'duplicate': bool(replayed),
        'records': records,
        'cuts': records,
        'count': len(records),
        'total_pieces': len(records),
        'pending': pending,
        'pending_count': len(pending),
        'reference_group_mates': group_mates,
        'dispatch': {
            'vat': dispatch['vat'],
            'dispatch_no': dispatch['dispatch_no'],
            'reservation': reservation,
            'pattern': dispatch['pattern'],
            'bolt': dispatch['bolt'],
            'studio': dispatch['studio'],
            'metres': float(dispatch['metres']),
            'reason': dispatch['selection_reason'],
            'status': dispatch['status'],
            'shift': dispatch['shift'],
        },
    }
    return payload


def ensure_dispatch(conn, vat, *, shift='current', receipt_key=None):
    """Get-or-create the single inspection dispatch for a vat.

    Returns the payload dict, or ``None`` when the vat has no cut orders yet.
    The caller's transaction already serialises writers with
    ``BEGIN IMMEDIATE``; the unique primary key is the final race guard.
    """
    vat_row = conn.execute(
        'SELECT vat, state, revision FROM dye_vats WHERE vat=?', (vat,)
    ).fetchone()
    if vat_row is None:
        fail('Unknown dye vat reference', 404, 'missing_record')

    candidates = candidate_cuts(conn, vat)
    existing = conn.execute(
        'SELECT * FROM inspection_dispatches WHERE vat=?', (vat,)
    ).fetchone()
    if existing is not None:
        return build_payload(dict(existing), candidates, replayed=True)
    if not candidates:
        return None

    winner = choose_winner(candidates)
    dispatch_no = f'DSP-{vat}'
    reason = _reason(winner, candidates)
    try:
        conn.execute(
            'INSERT INTO inspection_dispatches '
            '(vat, dispatch_no, reservation, pattern, bolt, studio, metres, '
            'selection_reason, shift, status, receipt_key) '
            'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
            (
                vat,
                dispatch_no,
                winner['reservation'],
                winner['pattern'],
                winner['bolt'],
                winner['studio'],
                float(winner['metres']),
                reason,
                shift,
                'assigned',
                receipt_key,
            ),
        )
    except sqlite3.IntegrityError:
        # A concurrent submitter committed the same vat dispatch first.
        row = conn.execute(
            'SELECT * FROM inspection_dispatches WHERE vat=?', (vat,)
        ).fetchone()
        return build_payload(dict(row), candidates, replayed=True)

    row = conn.execute(
        'SELECT * FROM inspection_dispatches WHERE vat=?', (vat,)
    ).fetchone()
    return build_payload(dict(row), candidates, replayed=False)


def dispatch_inspection(conn, body, role):
    """Command: assign (or return the existing) unpack-inspection for a vat."""
    vat = text(body, 'vat')
    shift = optional_text(body, 'shift', 'current')
    receipt_key = body.get('receipt_key')
    if receipt_key is not None and not isinstance(receipt_key, str):
        fail('receipt_key requires text', 400, 'invalid_input')
    payload = ensure_dispatch(conn, vat, shift=shift, receipt_key=receipt_key)
    if payload is None:
        fail('The vat has no cut orders available for inspection dispatch',
             409, code='no_cut_orders')
    return payload


def inspection_by_vat(conn, body, role):
    """Read-only command: look up the dispatch result by vat number."""
    vat = text(body, 'vat')
    one(conn, 'SELECT 1 FROM dye_vats WHERE vat=?', (vat,),
        'Unknown dye vat reference')
    row = conn.execute(
        'SELECT * FROM inspection_dispatches WHERE vat=?', (vat,)
    ).fetchone()
    candidates = candidate_cuts(conn, vat)
    if row is None:
        records, _ = _annotate(candidates, None)
        return {
            'found': False,
            'vat': vat,
            'dispatch': None,
            'dispatch_no': None,
            'reservation': None,
            'selected': None,
            'records': records,
            'cuts': records,
            'count': len(records),
            'total_pieces': len(records),
            'pending': [item['reservation'] for item in records],
            'pending_count': len(records),
            'replayed': False,
        }
    return build_payload(dict(row), candidates, replayed=False)


def list_dispatches(conn, body, role):
    """List current dispatch ledger, optionally filtered by studio/vat."""
    studio = optional_text(body, 'studio', None)
    vat = optional_text(body, 'vat', None)
    if studio:
        data = rows(
            conn,
            'SELECT vat, dispatch_no, reservation, studio, metres, status, '
            'selection_reason, shift, created_at FROM inspection_dispatches '
            'WHERE studio=? ORDER BY created_at, vat LIMIT 200',
            (studio,),
        )
    elif vat:
        data = rows(
            conn,
            'SELECT vat, dispatch_no, reservation, studio, metres, status, '
            'selection_reason, shift, created_at FROM inspection_dispatches '
            'WHERE vat=? ORDER BY created_at LIMIT 100',
            (vat,),
        )
    else:
        data = rows(
            conn,
            'SELECT vat, dispatch_no, reservation, studio, metres, status, '
            'selection_reason, shift, created_at FROM inspection_dispatches '
            'ORDER BY created_at, vat LIMIT 200',
            (),
        )
    return {'records': data, 'count': len(data),
            'truncated': len(data) >= 200}
