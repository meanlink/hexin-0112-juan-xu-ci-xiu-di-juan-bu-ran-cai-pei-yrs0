from tests.base import ScenarioCase


class BusinessTests(ScenarioCase):
    def test_read_installed_business_record(self):
        response = self.call('vat-record', {'vat': 'K052'}, role='viewer')
        self.assertEqual(response['found'], True)

    def test_reject_nonconforming_field(self):
        self.rejected(400, 'read-vat', {'vat': 'K052', 'standard': 'T-17', 'inspector': 'Pia', 'lightness': None, 'a_coord': 8, 'b_coord': -6, 'method': 'd65'}, role='operator', code='invalid_input')

    def test_reject_missing_reference(self):
        self.rejected(404, 'vat-record', {'vat': 'no'}, role='viewer', code='missing_record')

    def test_reject_duplicate_business_key(self):
        self.rejected(409, 'read-vat', {'vat': 'K052', 'standard': 'T-17', 'inspector': 'Pia', 'lightness': 49, 'a_coord': 8, 'b_coord': -6, 'method': 'd65'}, role='operator', code='constraint')

    def test_reject_other_illuminant(self):
        self.rejected(409, 'read-vat', {'vat': 'X', 'standard': 'T-17', 'inspector': 'Pia', 'lightness': 49, 'a_coord': 8, 'b_coord': -6, 'method': 'tungsten'}, role='operator', code='bad_illuminant')

    def test_degrade_after_sample_drift(self):
        response = self.call('repeat-colour-check', {'vat': 'K052', 'label': 'side', 'lightness': 60, 'a_coord': 8, 'b_coord': -6, 'method': 'd65'}, role='operator')

        response = self.call('vat-record', {'vat': 'K052'}, role='viewer')
        self.assertEqual(response['state'], 'quarantined')
        self.assertEqual(response['revision'], 2)

    def test_usable_vat_inventory_shows_bolts(self):
        response = self.call('vat-release-inventory', {'standard': 'T-17'}, role='operator')
        self.assertEqual(response['count'], 1)

    def test_reject_duplicate_vat_does_not_reduce_free_stock(self):
        start = self.call('vat-release-inventory', {'standard': 'T-17'}, 'operator')

        self.assertEqual(start['count'], 1)
        self.rejected(409, 'read-vat', {'vat': 'K052', 'standard': 'T-17', 'inspector': 'Pia', 'lightness': 49, 'a_coord': 8, 'b_coord': -6, 'method': 'd65'}, role='operator', code='constraint')
        end = self.call('vat-release-inventory', {'standard': 'T-17'}, 'operator')
        self.assertEqual(start, end)
