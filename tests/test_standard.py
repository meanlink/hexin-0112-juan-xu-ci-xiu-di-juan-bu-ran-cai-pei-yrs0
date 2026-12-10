from tests.base import ScenarioCase


class BusinessTests(ScenarioCase):
    def test_read_installed_business_record(self):
        response = self.call('swatch-record', {'standard': 'T-17'}, role='viewer')
        self.assertEqual(response['found'], True)

    def test_reject_nonconforming_field(self):
        self.rejected(400, 'publish-swatch', {'standard': 'T-17', 'lightness': 48, 'a_coord': 8, 'b_coord': -6, 'tolerance': None, 'folio': 'Book-9'}, role='admin', code='invalid_input')

    def test_reject_writer_with_insufficient_role(self):
        self.rejected(403, 'publish-swatch', {'standard': 'T-17', 'lightness': 48, 'a_coord': 8, 'b_coord': -6, 'tolerance': 2.5, 'folio': 'Book-9'}, role='viewer', code='forbidden')

    def test_reject_missing_reference(self):
        self.rejected(404, 'swatch-record', {'standard': 'no'}, role='viewer', code='missing_record')

    def test_reject_duplicate_business_key(self):
        self.rejected(409, 'publish-swatch', {'standard': 'T-17', 'lightness': 48, 'a_coord': 8, 'b_coord': -6, 'tolerance': 2.5, 'folio': 'Book-9'}, role='admin', code='constraint')

    def test_reject_open_batch_before_retire(self):
        self.rejected(409, 'retire-swatch', {'standard': 'T-17', 'revision': 1}, role='admin', code='open_dyes')

    def test_tighten_tolerance(self):
        response = self.call('apply-tolerance', {'standard': 'T-17', 'version': 1, 'tolerance': 1}, role='operator')
        self.assertEqual(response['version'], 2)

    def test_match_current_lightness_band(self):
        response = self.call('similar-swatch', {'lightness': 48, 'span': 2}, role='operator')
        self.assertEqual(response['count'], 1)

    def test_reject_swatch_widening(self):
        start = self.call('swatch-record', {'standard': 'T-17'}, 'viewer')

        self.assertEqual(start['tolerance'], 2.5)
        self.rejected(409, 'apply-tolerance', {'standard': 'T-17', 'version': 1, 'tolerance': 3}, role='operator', code='weak_limit')
        end = self.call('swatch-record', {'standard': 'T-17'}, 'viewer')
        self.assertEqual(start, end)
