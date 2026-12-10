"""业务命令和角色边界。"""
from domain import standard, dyepot, bolt, pattern, cutting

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
}

# Business decisions must be recomputed against current revisions and controls.
NO_REPLAY = frozenset(OPERATIONS)


def worker_once(conn):
    cutting.flag_material_changes(conn)
