"""同作坊跨纸样的布段分配决策。

基础 ``pick-bolts`` 只按本单的色差、裁余、卷码排序。值班场景还要求在
同作坊的开放纸样之间识别“某布段是另一张纸样唯一够长且颜色合格的材料”：
该布段对他单是关键料（``critical`` / ``reserved_for``），当前订单应改选
自己候选中不被他单独占的最优段——例如三片一米的订单恰好用尽三米短段，
而六米大件保留唯一的六米长段。

决策是纯读模型，不扣布、不改状态；真正裁配仍走 ``cut-panels`` 的同一
事务与修订号校验。
"""
from domain.inputs import rows
from domain.matching import rank_candidates, required_float
from domain import standard as swatches


def _displayed_swatch(conn, standard):
    return conn.execute(
        "SELECT * FROM swatches WHERE standard=? AND status='displayed'",
        (standard,),
    ).fetchone()


def allocation_plan(conn, task, candidates):
    """Annotate ``candidates`` with cross-order reservation protection."""
    others = rows(
        conn,
        "SELECT pattern, standard, grain, width_mm, panels, per_panel, "
        "studio, revision, state FROM patterns "
        "WHERE studio=? AND state='open' AND pattern<>? ORDER BY pattern",
        (task['studio'], task['pattern']),
    )

    blocks = []
    unique_owners = {}
    for other in others:
        sample = _displayed_swatch(conn, other['standard'])
        if sample is None:
            continue
        feasible, _required = rank_candidates(conn, other, sample, limit=100000)
        block = {
            'pattern': other['pattern'],
            'required': required_float(other),
            'candidate_count': len(feasible),
            'candidates': [item['bolt'] for item in feasible],
            'unique_bolt': feasible[0]['bolt'] if len(feasible) == 1 else None,
        }
        blocks.append(block)
        if len(feasible) == 1:
            unique_owners.setdefault(feasible[0]['bolt'], []).append(other['pattern'])

    annotated = []
    for candidate in candidates:
        reserved_for = unique_owners.get(candidate['bolt'], [])
        item = dict(candidate)
        item['reserved_for'] = reserved_for
        item['critical'] = bool(reserved_for)
        annotated.append(item)

    free = [item for item in annotated if not item['reserved_for']]
    chosen = free[0] if free else (annotated[0] if annotated else None)
    contested = bool(chosen is not None and chosen['reserved_for'])

    if chosen is None:
        reason = 'no_colour_or_width_match'
    elif contested:
        reason = 'all_candidates_reserved'
    else:
        reason = 'allocated'

    return {
        'pattern': task['pattern'],
        'cut': required_float(task),
        'selected': chosen['bolt'] if chosen else None,
        'bolt': chosen['bolt'] if chosen else None,
        'choice': chosen['bolt'] if chosen else None,
        'reason': reason,
        'contested': contested,
        'candidates': annotated,
        'blocks': blocks,
    }


def decide_bolt(conn, body, role):
    """Command handler: decide which segment the current order should cut."""
    from domain.pattern import pattern_record

    task = pattern_record(conn, body, role)
    if task['state'] != 'open':
        return {
            'pattern': task['pattern'],
            'found': True,
            'candidates': [],
            'selected': None,
            'bolt': None,
            'choice': None,
            'reason': 'already_cut',
            'contested': False,
            'blocks': [],
        }

    sample = swatches.live(conn, task['standard'])
    candidates, _required = rank_candidates(conn, task, sample)
    plan = allocation_plan(conn, task, candidates)
    plan['found'] = True
    plan['pattern_revision'] = task['revision']
    plan['swatch_revision'] = sample['version']
    return plan
