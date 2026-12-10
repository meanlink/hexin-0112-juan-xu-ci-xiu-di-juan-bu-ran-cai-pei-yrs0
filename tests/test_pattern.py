from tests.base import ScenarioCase


class BusinessTests(ScenarioCase):
    def test_read_installed_business_record(self):
        response = self.call('pattern-record', {'pattern': 'Jacket42'}, role='viewer')
        self.assertEqual(response['found'], True)

    def test_reject_nonconforming_field(self):
        self.rejected(400, 'request-panels', {'pattern': 'Jacket42', 'standard': 'T-17', 'grain': 'warp', 'width_mm': 680, 'panels': None, 'per_panel': 2, 'studio': 'STUDIO-N'}, role='operator', code='invalid_input')

    def test_reject_missing_reference(self):
        self.rejected(404, 'pattern-record', {'pattern': 'no'}, role='viewer', code='missing_record')

    def test_reject_duplicate_business_key(self):
        self.rejected(409, 'request-panels', {'pattern': 'Jacket42', 'standard': 'T-17', 'grain': 'warp', 'width_mm': 680, 'panels': 2, 'per_panel': 2, 'studio': 'STUDIO-N'}, role='operator', code='constraint')

    def test_pick_matching_stock(self):
        response = self.call('pick-bolts', {'pattern': 'Jacket42'}, role='operator')
        self.assertEqual(response['cut'], 4)
        self.assertEqual(response['reason'], 'matched')

    def test_degrade_after_vat_quarantine(self):
        response = self.call('quarantine-vat', {'vat': 'K052', 'revision': 1}, role='admin')

        response = self.call('pick-bolts', {'pattern': 'Jacket42'}, role='operator')
        self.assertEqual(response['reason'], 'no_colour_or_width_match')

    def test_quarantine_lists_waiting_patterns_at_risk(self):
        response = self.call('quarantine-vat', {'vat': 'K052', 'revision': 1}, role='admin')

        response = self.call('live-patterns-at-risk', {'standard': 'T-17'}, role='operator')
        self.assertEqual(response['count'], 1)

    def test_reject_stale_pattern_keeps_cut_length(self):
        start = self.call('pattern-record', {'pattern': 'Jacket42'}, 'viewer')

        self.assertEqual(start['revision'], 1)
        self.rejected(409, 'revise-panel-count', {'pattern': 'Jacket42', 'revision': 2, 'panels': 4}, role='operator', code='pattern_changed')
        end = self.call('pattern-record', {'pattern': 'Jacket42'}, 'viewer')
        self.assertEqual(start, end)
