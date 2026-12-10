"""Hexin-0112 故事回归（二）：隔离缸拆验派工。

甲坊用本缸绢裁一件六米大件，乙坊裁三件一米同款小件；每缸当班只拆验
一件，派给用绢最多的六米裁单；两坊同时提交、回执丢失重试都按缸号取回
同一张获派原裁单，其余三件保持待复核。
"""
from contextlib import closing
from threading import Thread

from runtime import dispatch as dispatch_runtime
from runtime import storage
from tests.base import ScenarioCase


class FourPieceDispatchTests(ScenarioCase):
    VAT = 'V-JUAN'
    BIG = 'RES-BIG'
    SMALL = ['RES-S1', 'RES-S2', 'RES-S3']

    def build_four_pieces(self):
        self.call('publish-swatch', {
            'standard': 'S-STORY', 'lightness': 49, 'a_coord': 8, 'b_coord': 8,
            'tolerance': 10, 'folio': 'FOLIO',
        }, role='admin')
        self.call('read-vat', {
            'vat': self.VAT, 'standard': 'S-STORY', 'inspector': 'Pia',
            'lightness': 49, 'a_coord': 8, 'b_coord': 8, 'method': 'd65',
        })
        self.call('stock-bolt', {
            'bolt': 'B-JIA', 'vat': self.VAT, 'studio': 'STUDIO-JIA',
            'metres': 6, 'grain': 'warp', 'width_mm': 950,
        })
        self.call('stock-bolt', {
            'bolt': 'B-YI', 'vat': self.VAT, 'studio': 'STUDIO-YI',
            'metres': 3, 'grain': 'warp', 'width_mm': 950,
        })
        self.call('request-panels', {
            'pattern': 'P-BIG', 'standard': 'S-STORY', 'grain': 'warp',
            'width_mm': 900, 'panels': 2, 'per_panel': 3, 'studio': 'STUDIO-JIA',
        })
        for i in (1, 2, 3):
            self.call('request-panels', {
                'pattern': f'P-S{i}', 'standard': 'S-STORY', 'grain': 'warp',
                'width_mm': 900, 'panels': 1, 'per_panel': 1,
                'studio': 'STUDIO-YI',
            })
        self.call('cut-panels', {
            'reservation': self.BIG, 'pattern': 'P-BIG', 'bolt': 'B-JIA',
            'pattern_revision': 1, 'bolt_revision': 1, 'vat_revision': 1,
        }, role='admin')
        for i, bolt_rev in ((1, 1), (2, 2), (3, 3)):
            self.call('cut-panels', {
                'reservation': f'RES-S{i}', 'pattern': f'P-S{i}', 'bolt': 'B-YI',
                'pattern_revision': 1, 'bolt_revision': bolt_rev, 'vat_revision': 1,
            }, role='admin')

    def register_over_retest(self, b_coord=10.41, label='retest'):
        return self.call('repeat-colour-check', {
            'vat': self.VAT, 'label': label,
            'lightness': 49, 'a_coord': 9.8, 'b_coord': b_coord, 'method': 'd65',
        })

    def test_retest_over_three_creates_dispatch_on_largest_order(self):
        self.build_four_pieces()
        response = self.register_over_retest()

        self.assertEqual(response['state'], 'quarantined')
        self.assertEqual(response['revision'], 2)
        assignment = response['dispatch']
        self.assertIsNotNone(assignment)
        self.assertEqual(assignment['reservation'], self.BIG)
        self.assertEqual(assignment['cut'], self.BIG)
        self.assertEqual(assignment['order_no'], self.BIG)
        self.assertEqual(assignment['bolt'], 'B-JIA')
        self.assertEqual(assignment['studio'], 'STUDIO-JIA')
        self.assertEqual(assignment['metres'], 6.0)
        self.assertEqual(assignment['status'], 'assigned')

        lookup = self.call('inspection-by-vat', {'vat': self.VAT}, role='viewer')
        self.assertTrue(lookup['found'])
        self.assertEqual(lookup['reservation'], self.BIG)
        self.assertEqual(lookup['pending'], self.SMALL)
        self.assertEqual(lookup['pending_count'], 3)
        self.assertEqual(len(lookup['records']), 4)
        selected = [r for r in lookup['records'] if r['selected']]
        self.assertEqual([r['reservation'] for r in selected], [self.BIG])
        for reservation in self.SMALL:
            row = next(r for r in lookup['records'] if r['reservation'] == reservation)
            self.assertEqual(row['review_state'], 'pending')
            self.assertIsNone(row['reference_reservation'])

    def test_both_workshops_querying_by_vat_get_same_original_order(self):
        self.build_four_pieces()
        self.register_over_retest()
        first = self.call('dispatch-by-vat', {'vat': self.VAT}, role='operator')
        second = self.call('vat-dispatch', {'vat': self.VAT}, role='operator')
        viewer = self.call('dispatch-result', {'vat': self.VAT}, role='viewer')
        self.assertEqual(first['reservation'], self.BIG)
        self.assertEqual(second['reservation'], self.BIG)
        self.assertEqual(viewer['reservation'], self.BIG)
        self.assertEqual(first['dispatch']['dispatch_no'], second['dispatch']['dispatch_no'])

    def test_concurrent_dispatch_submissions_create_one_assignment(self):
        self.build_four_pieces()
        # 隔离由管理员登记，派工由两坊同时发起——首次创建存在竞争。
        self.call('quarantine-vat', {'vat': self.VAT, 'revision': 1}, role='admin')

        outcomes, errors = [], []

        def submit():
            try:
                outcomes.append(self.call('dispatch-inspection', {'vat': self.VAT}, role='operator'))
            except Exception as error:  # noqa: BLE001
                errors.append(error)

        threads = [Thread(target=submit) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(15)

        self.assertEqual(errors, [])
        self.assertEqual(len(outcomes), 2)
        self.assertTrue(all(o['reservation'] == self.BIG for o in outcomes))
        self.assertEqual({o['dispatch_no'] for o in outcomes}, {'DSP-V-JUAN'})
        with closing(storage.connect(self.db)) as conn:
            count = conn.execute(
                'SELECT count(*) FROM inspection_dispatches WHERE vat=?', (self.VAT,)
            ).fetchone()[0]
        self.assertEqual(count, 1)

    def test_lost_receipt_retry_with_and_without_key_keeps_one_dispatch(self):
        self.build_four_pieces()
        self.register_over_retest()

        bare = self.call('dispatch-inspection', {'vat': self.VAT}, role='operator')
        self.assertTrue(bare['replayed'])
        keyed_first = self.call('dispatch-inspection', {'vat': self.VAT},
                                 role='operator', key='dsp-receipt-lost')
        keyed_retry = self.call('dispatch-inspection', {'vat': self.VAT},
                                role='operator', key='dsp-receipt-lost')
        self.assertEqual(keyed_first['reservation'], self.BIG)
        self.assertEqual(keyed_retry['reservation'], self.BIG)
        self.assertEqual(keyed_first['dispatch_no'], keyed_retry['dispatch_no'])

        with closing(storage.connect(self.db)) as conn:
            count = conn.execute(
                'SELECT count(*) FROM inspection_dispatches WHERE vat=?', (self.VAT,)
            ).fetchone()[0]
            reservation_count = conn.execute(
                'SELECT count(*) FROM inspection_dispatches WHERE reservation=?', (self.BIG,)
            ).fetchone()[0]
        self.assertEqual(count, 1)
        self.assertEqual(reservation_count, 1)

    def test_same_retest_replay_does_not_bump_revision_or_duplicate_satellite(self):
        self.build_four_pieces()
        first = self.register_over_retest(label='same-retest')
        second = self.register_over_retest(label='same-retest')
        self.assertEqual(second['row_id'], first['row_id'])
        self.assertEqual(first['revision'], 2)
        self.assertEqual(second['revision'], 2)
        with closing(storage.connect(self.db)) as conn:
            satellites = conn.execute(
                "SELECT count(*) FROM satellites WHERE vat=? AND label='same-retest'",
                (self.VAT,),
            ).fetchone()[0]
            revisions = conn.execute(
                'SELECT revision FROM dye_vats WHERE vat=?', (self.VAT,)
            ).fetchone()[0]
        self.assertEqual(satellites, 1)
        self.assertEqual(revisions, 2)

    def test_role_visibility(self):
        self.build_four_pieces()
        self.register_over_retest()
        viewer_commands = set(dispatch_runtime.list_for('viewer'))
        operator_commands = set(dispatch_runtime.list_for('operator'))
        self.assertIn('inspection-by-vat', viewer_commands)
        self.assertIn('dispatch-by-vat', viewer_commands)
        self.assertNotIn('dispatch-inspection', viewer_commands)
        self.assertIn('dispatch-inspection', operator_commands)
        self.assertIn('register-retest', operator_commands)
        # 观众可以按缸查到派工结果，但不能发起派工。
        self.call('inspection-by-vat', {'vat': self.VAT}, role='viewer')
        self.rejected(403, 'dispatch-inspection', {'vat': self.VAT},
                      role='viewer', code='forbidden')

    def test_unknown_vat_is_missing_record(self):
        self.rejected(404, 'inspection-by-vat', {'vat': 'NOPE'},
                      role='viewer', code='missing_record')
        self.rejected(404, 'dispatch-inspection', {'vat': 'NOPE'},
                      role='operator', code='missing_record')

    def test_dispatch_without_cut_orders_is_conflict(self):
        self.call('publish-swatch', {
            'standard': 'S-EMPTY', 'lightness': 50, 'a_coord': 0, 'b_coord': 0,
            'tolerance': 5, 'folio': 'F',
        }, role='admin')
        self.call('read-vat', {
            'vat': 'V-EMPTY', 'standard': 'S-EMPTY', 'inspector': 'I',
            'lightness': 50, 'a_coord': 0, 'b_coord': 0, 'method': 'd65',
        })
        self.rejected(409, 'dispatch-inspection', {'vat': 'V-EMPTY'},
                      role='operator', code='no_cut_orders')


class SmallGroupReferenceTests(ScenarioCase):
    def test_one_small_piece_represents_two_same_workshop_siblings(self):
        self.call('publish-swatch', {
            'standard': 'S-G', 'lightness': 50, 'a_coord': 0, 'b_coord': 0,
            'tolerance': 5, 'folio': 'F',
        }, role='admin')
        self.call('read-vat', {
            'vat': 'V-G', 'standard': 'S-G', 'inspector': 'I',
            'lightness': 50, 'a_coord': 0, 'b_coord': 0, 'method': 'd65',
        })
        self.call('stock-bolt', {
            'bolt': 'B-G', 'vat': 'V-G', 'studio': 'STUDIO-YI',
            'metres': 3, 'grain': 'warp', 'width_mm': 950,
        })
        for i, rev in ((1, 1), (2, 2), (3, 3)):
            self.call('request-panels', {
                'pattern': f'PG{i}', 'standard': 'S-G', 'grain': 'warp',
                'width_mm': 900, 'panels': 1, 'per_panel': 1,
                'studio': 'STUDIO-YI',
            })
            self.call('cut-panels', {
                'reservation': f'RES-G{i}', 'pattern': f'PG{i}', 'bolt': 'B-G',
                'pattern_revision': 1, 'bolt_revision': rev, 'vat_revision': 1,
            }, role='admin')

        decision = self.call('dispatch-inspection', {'vat': 'V-G'}, role='operator')
        # 三件同为一米同款，米数并列时按裁单号确定性派第一件。
        self.assertEqual(decision['reservation'], 'RES-G1')
        self.assertEqual(decision['selection_reason'], 'largest_silk_group_representative')
        self.assertEqual(set(decision['reference_group_mates']), {'RES-G2', 'RES-G3'})
        for name in ('RES-G2', 'RES-G3'):
            row = next(r for r in decision['records'] if r['reservation'] == name)
            self.assertEqual(row['review_state'], 'pending')
            self.assertEqual(row['reference_reservation'], 'RES-G1')

        lookup = self.call('vat-inspection', {'vat': 'V-G'}, role='viewer')
        self.assertEqual(lookup['reservation'], 'RES-G1')
        self.assertEqual(lookup['pending_count'], 2)
