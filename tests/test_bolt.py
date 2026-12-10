from tests.base import ScenarioCase


class BusinessTests(ScenarioCase):
    def test_read_installed_business_record(self):
        response = self.call('bolt-record', {'bolt': 'LOT-A'}, role='viewer')
        self.assertEqual(response['found'], True)

    def test_reject_nonconforming_field(self):
        self.rejected(400, 'stock-bolt', {'bolt': 'LOT-A', 'vat': 'K052', 'studio': 'STUDIO-N', 'metres': None, 'grain': 'warp', 'width_mm': 950}, role='operator', code='invalid_input')

    def test_reject_missing_reference(self):
        self.rejected(404, 'bolt-record', {'bolt': 'no'}, role='viewer', code='missing_record')

    def test_reject_duplicate_business_key(self):
        self.rejected(409, 'stock-bolt', {'bolt': 'LOT-A', 'vat': 'K052', 'studio': 'STUDIO-N', 'metres': 12, 'grain': 'warp', 'width_mm': 950}, role='operator', code='constraint')

    def test_reject_spurious_damage(self):
        self.rejected(409, 'mark-bolt-damage', {'note': 'bad', 'bolt': 'LOT-A', 'lost': 13}, role='operator', code='overclaimed')

    def test_damage_updates_available_length(self):
        response = self.call('mark-bolt-damage', {'note': 'side', 'bolt': 'LOT-A', 'lost': 1}, role='operator')

        response = self.call('bolt-record', {'bolt': 'LOT-A'}, role='viewer')
        self.assertEqual(response['metres'], 11)
        self.assertEqual(response['rev'], 2)

    def test_exclude_too_narrow_studio_stock(self):
        response = self.call('grain-stock', {'studio': 'STUDIO-N', 'grain': 'warp', 'minimum_width': 1000}, role='operator')
        self.assertEqual(response['count'], 0)

    def test_reject_damage_over_length_preserves_bolt(self):
        start = self.call('bolt-record', {'bolt': 'LOT-A'}, 'viewer')

        self.assertEqual(start['metres'], 12)
        self.assertEqual(start['rev'], 1)
        self.rejected(409, 'mark-bolt-damage', {'note': 'bad', 'bolt': 'LOT-A', 'lost': 13}, role='operator', code='overclaimed')
        end = self.call('bolt-record', {'bolt': 'LOT-A'}, 'viewer')
        self.assertEqual(start, end)
