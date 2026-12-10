from tests.base import ScenarioCase


class BusinessTests(ScenarioCase):
    def test_reject_tourist_cut(self):
        self.rejected(403, 'cut-panels', {'reservation': 'RES-1', 'pattern': 'Jacket42', 'bolt': 'LOT-A', 'pattern_revision': 1, 'bolt_revision': 1, 'vat_revision': 1}, role='viewer', code='forbidden')

    def test_reject_stale_bolt_revision(self):
        self.rejected(409, 'cut-panels', {'reservation': 'RES-1', 'pattern': 'Jacket42', 'bolt': 'LOT-A', 'pattern_revision': 1, 'bolt_revision': 2, 'vat_revision': 1}, role='admin', code='changed_measurement')

    def test_reject_unknown_cut(self):
        self.rejected(404, 'cut-record', {'reservation': 'bad'}, role='operator', code='missing_record')

    def test_consume_and_pin_revisions(self):
        response = self.call('cut-panels', {'reservation': 'RES-1', 'pattern': 'Jacket42', 'bolt': 'LOT-A', 'pattern_revision': 1, 'bolt_revision': 1, 'vat_revision': 1}, role='admin')
        self.assertEqual(response['metres'], 4)
        self.assertEqual(response['vat_revision'], 1)
        response = self.call('bolt-record', {'bolt': 'LOT-A'}, role='viewer')
        self.assertEqual(response['metres'], 8)
        self.assertEqual(response['rev'], 2)
        response = self.call('pattern-record', {'pattern': 'Jacket42'}, role='viewer')
        self.assertEqual(response['state'], 'cut')

    def test_degrade_cut_after_tighter_limit(self):
        response = self.call('cut-panels', {'reservation': 'RES-1', 'pattern': 'Jacket42', 'bolt': 'LOT-A', 'pattern_revision': 1, 'bolt_revision': 1, 'vat_revision': 1}, role='admin')

        response = self.call('apply-tolerance', {'standard': 'T-17', 'version': 1, 'tolerance': 0.5}, role='operator')

        response = self.call('inspect-dyed-cuts', {}, role='admin')
        self.assertEqual(response['flagged'], ['RES-1'])

    def test_reject_cut_revision_before_any_stock_change(self):
        start = self.call('bolt-record', {'bolt': 'LOT-A'}, 'viewer')

        self.assertEqual(start['metres'], 12)
        self.assertEqual(start['rev'], 1)
        self.rejected(409, 'cut-panels', {'reservation': 'RES-1', 'pattern': 'Jacket42', 'bolt': 'LOT-A', 'pattern_revision': 1, 'bolt_revision': 1, 'vat_revision': 9}, role='admin', code='changed_measurement')
        end = self.call('bolt-record', {'bolt': 'LOT-A'}, 'viewer')
        self.assertEqual(start, end)

    def test_repair_keeps_original_cut_and_writes_rework(self):
        response = self.call('cut-panels', {'reservation': 'RES-1', 'pattern': 'Jacket42', 'bolt': 'LOT-A', 'pattern_revision': 1, 'bolt_revision': 1, 'vat_revision': 1}, role='admin')

        response = self.call('quarantine-vat', {'vat': 'K052', 'revision': 1}, role='admin')

        response = self.call('inspect-dyed-cuts', {}, role='admin')
        self.assertEqual(response['flagged'], ['RES-1'])
        response = self.call('certify-rework', {'reservation': 'RES-1', 'reason': 'recolour'}, role='operator')
        self.assertEqual(response['warning'], 'rework:recolour')
        response = self.call('piece-rework', {'studio': 'STUDIO-N'}, role='operator')
        self.assertEqual(response['count'], 1)
