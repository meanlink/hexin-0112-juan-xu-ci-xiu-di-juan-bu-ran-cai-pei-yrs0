"""纸样候选。"""
from domain.standard import live
from domain.matching import rank_candidates, required_float

from domain.inputs import fail, integer, number, one, rows, text


def request_panels(conn, body, role):
    pattern = text(body, 'pattern')
    standard = text(body, 'standard')
    grain = text(body, 'grain')
    width_mm = integer(body, 'width_mm', 50,5000)
    panels = integer(body, 'panels', 1,20)
    per_panel = number(body, 'per_panel', .05,5)
    studio = text(body, 'studio')
    live(conn,standard)
    if grain not in ('warp','weft') or per_panel*panels>50:
        fail('Unsupported pattern dimensions',400,'pattern_dimensions')

    row_id = conn.execute(
        'INSERT INTO patterns (pattern, standard, grain, width_mm, panels, per_panel, studio) VALUES (?, ?, ?, ?, ?, ?, ?)',
        (pattern, standard, grain, width_mm, panels, per_panel, studio,),
    ).lastrowid

    recorded = one(
        conn,
        'SELECT pattern, standard, grain, width_mm, panels, per_panel, studio FROM patterns WHERE rowid=?',
        (row_id,),
    )
    return {**dict(recorded), 'row_id': row_id}



def pattern_record(conn, body, role):
    pattern = text(body, 'pattern')
    item = one(
        conn,
        'SELECT * FROM patterns WHERE pattern=?',
        (pattern,),
        'Unknown patterns reference',
    )

    return {
        **dict(item),
        'found': True,
    }



def pending_panels(conn, body, role):
    studio = text(body, 'studio')

    data = rows(
        conn,
        "SELECT pattern,standard,width_mm,panels,revision FROM patterns WHERE studio=? AND state='open' ORDER BY pattern LIMIT 100",
        (studio,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }




def revise_panel_count(conn,body,role):
    task=pattern_record(conn,body,role)
    desired=integer(body,'panels',1,20)
    if task['state']!='open' or integer(body,'revision',1)!=task['revision']:
        fail('Reload the current open paper pattern',code='pattern_changed')
    if task['per_panel']*desired>50:
        fail('Pattern exceeds continuous table capacity',code='cut_table_capacity')
    conn.execute('UPDATE patterns SET panels=?,revision=revision+1 WHERE pattern=?',(desired,task['pattern']))
    return pattern_record(conn,body,role)


def pick_bolts(conn,body,role):
    task=pattern_record(conn,body,role)
    if task['state']!='open':
        return {'candidates':[],'reason':'already_cut'}
    swatch=live(conn,task['standard'])
    candidates, _required = rank_candidates(conn, task, swatch)
    cut=required_float(task)
    response={'candidates':candidates[:20],'cut':cut,'pattern_revision':task['revision'],
            'reason':'matched' if candidates else 'no_colour_or_width_match',
            'swatch_revision':swatch['version']}
    # 跨单分配视角：调用方显式请求时，附上“保护他单唯一长料、本单改派
    # 精确短段”的分配计划与首选布号；基础候选排序保持不变。
    if body.get('allocate') or body.get('decision') or body.get('assign'):
        from domain.allocation import allocation_plan
        plan = allocation_plan(conn, task, candidates)
        response['decision'] = plan
        response['selected'] = plan['selected']
        response['bolt'] = plan['bolt']
        response['allocated_bolt'] = plan['selected']
        response['recommended_bolt'] = plan['selected']
    return response


def patterns_by_folio(conn, body, role):
    folio = text(body, 'folio')

    data = rows(
        conn,
        'SELECT p.pattern,p.studio,p.state,p.revision,s.folio FROM patterns p JOIN swatches s USING(standard) WHERE s.folio=? ORDER BY p.pattern LIMIT 100',
        (folio,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }



def panel_dimensions(conn, body, role):
    studio = text(body, 'studio')
    grain = text(body, 'grain')

    data = rows(
        conn,
        'SELECT pattern,panels,width_mm,per_panel,panels*per_panel AS total FROM patterns WHERE studio=? AND grain=? ORDER BY total,pattern LIMIT 100',
        (studio, grain,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }



def live_patterns_at_risk(conn, body, role):
    standard = text(body, 'standard')
    one(
                                 conn,
                                 'SELECT 1 FROM swatches WHERE standard=?',
                                 (standard,),
                              )

    data = rows(
        conn,
        "SELECT p.pattern,p.studio,p.revision FROM patterns p WHERE p.standard=? AND p.state='open' AND NOT EXISTS(SELECT 1 FROM dye_vats v WHERE v.standard=p.standard AND state='usable') ORDER BY p.pattern LIMIT 100",
        (standard,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }
