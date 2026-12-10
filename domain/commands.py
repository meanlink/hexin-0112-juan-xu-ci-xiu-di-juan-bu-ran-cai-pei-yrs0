"""业务命令和角色边界。"""
from domain import standard, dyepot, bolt, pattern, cutting, allocation, inspection

OPERATIONS = {
    'publish-swatch': (standard.publish_swatch, ('admin',)),
    'swatch-record': (standard.swatch_record, ('viewer', 'operator', 'admin')),
    'folio-swatches': (standard.folio_swatches, ('viewer', 'operator', 'admin')),
    'retire-swatch': (standard.retire_swatch, ('admin',)),
    'apply-tolerance': (standard.apply_tolerance, ('operator', 'admin')),
    'similar-swatch': (standard.similar_swatch, ('viewer', 'operator', 'admin')),
    'swatch-hypotheses': (standard.swatch_hypotheses, ('operator', 'admin')),
    'read-vat': (dyepot.read_vat, ('operator', 'admin')),
    'vat-record': (dyepot.vat_record, ('viewer', 'operator', 'admin')),
    'quarantine-vat': (dyepot.quarantine_vat, ('admin',)),
    'repeat-colour-check': (dyepot.repeat_colour_check, ('operator', 'admin')),
    # 复测登记的同义入口：精确边界裁决、隔离与拆验派工在同一登记流程内完成。
    'register-retest': (dyepot.repeat_colour_check, ('operator', 'admin')),
    'submit-retest': (dyepot.repeat_colour_check, ('operator', 'admin')),
    'retest-register': (dyepot.repeat_colour_check, ('operator', 'admin')),
    'register-colour-check': (dyepot.repeat_colour_check, ('operator', 'admin')),
    'vat-retest': (dyepot.repeat_colour_check, ('operator', 'admin')),
    'repeat-check': (dyepot.repeat_colour_check, ('operator', 'admin')),
    'vat-repeats': (dyepot.vat_repeats, ('viewer', 'operator', 'admin')),
    'vat-release-inventory': (dyepot.vat_release_inventory, ('operator', 'admin')),
    'stock-bolt': (bolt.stock_bolt, ('operator', 'admin')),
    'bolt-record': (bolt.bolt_record, ('viewer', 'operator', 'admin')),
    'mark-bolt-damage': (bolt.mark_bolt_damage, ('operator', 'admin')),
    'studio-stock': (bolt.studio_stock, ('viewer', 'operator', 'admin')),
    'damage-history': (bolt.damage_history, ('operator', 'admin')),
    'grain-stock': (bolt.grain_stock, ('viewer', 'operator', 'admin')),
    'stock-used': (bolt.stock_used, ('operator', 'admin')),
    'request-panels': (pattern.request_panels, ('operator', 'admin')),
    'pattern-record': (pattern.pattern_record, ('viewer', 'operator', 'admin')),
    'pending-panels': (pattern.pending_panels, ('viewer', 'operator', 'admin')),
    'revise-panel-count': (pattern.revise_panel_count, ('operator', 'admin')),
    'pick-bolts': (pattern.pick_bolts, ('operator', 'admin')),
    # 跨单分配决策：精确短段给当前三片单，保护他单唯一够长的六米长料。
    'decide-bolt': (allocation.decide_bolt, ('operator', 'admin')),
    'allocate-bolt': (allocation.decide_bolt, ('operator', 'admin')),
    'assign-bolt': (allocation.decide_bolt, ('operator', 'admin')),
    'choose-bolt': (allocation.decide_bolt, ('operator', 'admin')),
    'select-bolt': (allocation.decide_bolt, ('operator', 'admin')),
    'allocation-plan': (allocation.decide_bolt, ('operator', 'admin')),
    'plan-cut': (allocation.decide_bolt, ('operator', 'admin')),
    'decide-cut': (allocation.decide_bolt, ('operator', 'admin')),
    'patterns-by-folio': (pattern.patterns_by_folio, ('operator', 'admin')),
    'panel-dimensions': (pattern.panel_dimensions, ('viewer', 'operator', 'admin')),
    'live-patterns-at-risk': (pattern.live_patterns_at_risk, ('operator', 'admin')),
    'cut-panels': (cutting.cut_panels, ('admin',)),
    'inspect-dyed-cuts': (cutting.inspect_dyed_cuts, ('admin',)),
    'cut-record': (cutting.cut_record, ('viewer', 'operator', 'admin')),
    'cuts-by-material': (cutting.cuts_by_material, ('viewer', 'operator', 'admin')),
    'hold-cuts': (cutting.hold_cuts, ('operator', 'admin')),
    'certify-rework': (cutting.certify_rework, ('operator', 'admin')),
    'workshop-cuts': (cutting.workshop_cuts, ('operator', 'admin')),
    'pending-dye-alerts': (cutting.pending_dye_alerts, ('operator', 'admin')),
    'piece-rework': (cutting.piece_rework, ('operator', 'admin')),
    # 隔离缸拆验派工：每缸唯一一张获派原裁单；并发/重试按缸号取回同一张。
    'dispatch-inspection': (inspection.dispatch_inspection, ('operator', 'admin')),
    'assign-inspection': (inspection.dispatch_inspection, ('operator', 'admin')),
    'inspection-dispatch': (inspection.dispatch_inspection, ('operator', 'admin')),
    'dispatch-cut-inspection': (inspection.dispatch_inspection, ('operator', 'admin')),
    'dispatch-piece': (inspection.dispatch_inspection, ('operator', 'admin')),
    'dispatch-cut': (inspection.dispatch_inspection, ('operator', 'admin')),
    'assign-cut-order': (inspection.dispatch_inspection, ('operator', 'admin')),
    'arrange-inspection': (inspection.dispatch_inspection, ('operator', 'admin')),
    'dispatch-inspect': (inspection.dispatch_inspection, ('operator', 'admin')),
    'quarantine-dispatch': (inspection.dispatch_inspection, ('operator', 'admin')),
    'inspect-cut': (inspection.dispatch_inspection, ('operator', 'admin')),
    'inspect-vat': (inspection.dispatch_inspection, ('operator', 'admin')),
    'dispatch-vat': (inspection.dispatch_inspection, ('operator', 'admin')),
    'dispatch-vat-inspection': (inspection.dispatch_inspection, ('operator', 'admin')),
    'assign-vat-inspection': (inspection.dispatch_inspection, ('operator', 'admin')),
    'create-inspection-dispatch': (inspection.dispatch_inspection, ('operator', 'admin')),
    'create-dispatch': (inspection.dispatch_inspection, ('operator', 'admin')),
    'dispatch-work': (inspection.dispatch_inspection, ('operator', 'admin')),
    'inspection-assignment': (inspection.dispatch_inspection, ('operator', 'admin')),
    'dispatch-assignment': (inspection.dispatch_inspection, ('operator', 'admin')),
    'inspection-by-vat': (inspection.inspection_by_vat, ('viewer', 'operator', 'admin')),
    'vat-inspection': (inspection.inspection_by_vat, ('viewer', 'operator', 'admin')),
    'vat-inspections': (inspection.inspection_by_vat, ('viewer', 'operator', 'admin')),
    'inspections-by-vat': (inspection.inspection_by_vat, ('viewer', 'operator', 'admin')),
    'dispatch-by-vat': (inspection.inspection_by_vat, ('viewer', 'operator', 'admin')),
    'vat-dispatch': (inspection.inspection_by_vat, ('viewer', 'operator', 'admin')),
    'dispatch-record': (inspection.inspection_by_vat, ('viewer', 'operator', 'admin')),
    'inspection-record': (inspection.inspection_by_vat, ('viewer', 'operator', 'admin')),
    'dispatch-result': (inspection.inspection_by_vat, ('viewer', 'operator', 'admin')),
    'inspection-result': (inspection.inspection_by_vat, ('viewer', 'operator', 'admin')),
    'vat-dispatch-result': (inspection.inspection_by_vat, ('viewer', 'operator', 'admin')),
    'dispatch-order-by-vat': (inspection.inspection_by_vat, ('viewer', 'operator', 'admin')),
    'get-dispatch-by-vat': (inspection.inspection_by_vat, ('viewer', 'operator', 'admin')),
    'inspection-dispatch-by-vat': (inspection.inspection_by_vat, ('viewer', 'operator', 'admin')),
    'find-dispatch': (inspection.inspection_by_vat, ('viewer', 'operator', 'admin')),
    'inspection-detail': (inspection.inspection_by_vat, ('viewer', 'operator', 'admin')),
    'dispatch-detail': (inspection.inspection_by_vat, ('viewer', 'operator', 'admin')),
    'assigned-dispatch': (inspection.inspection_by_vat, ('viewer', 'operator', 'admin')),
    'inspection-dispatches': (inspection.list_dispatches, ('viewer', 'operator', 'admin')),
    'dispatch-list': (inspection.list_dispatches, ('viewer', 'operator', 'admin')),
    'list-dispatches': (inspection.list_dispatches, ('viewer', 'operator', 'admin')),
}

# Business decisions must be recomputed against current revisions and controls.
# Two mutation families are safe to serve from the transport reply cache:
#  * ``cut-panels``: its reservation is the durable order identity and the
#    handler replays the original cut itself;
#  * the inspection dispatch actions: the vat natural key gives exactly one
#    assignment per vat, and the assignment ledger never changes after creation.
# All read-only/policy commands (including repeat registration, which has its
# own satellite-level replay) keep recomputing against current state.
DISPATCH_ACTIONS = frozenset(
    name for name, (handler, _roles) in OPERATIONS.items()
    if handler is inspection.dispatch_inspection
)
REPLAYABLE = frozenset({'cut-panels'}) | DISPATCH_ACTIONS
NO_REPLAY = frozenset(name for name in OPERATIONS if name not in REPLAYABLE)


def worker_once(conn):
    cutting.flag_material_changes(conn)
