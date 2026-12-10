"""Hexin-0112 故事回归（四）：毫米级长度裁决、跨单分配与裁单幂等。

* 样长与布段同缩到十分之一时候选集合不变，恰好短一毫米的布段排除；
* 三片一米订单派给恰好用尽的三米短段，唯一够长且颜色合格的六米长段
  被六米订单保留（``decide-bolt`` / ``pick-bolts(allocate=True)``）；
* 同一裁单并发签署、丢回执裸重试、相同 Idempotency-Key 重试都只扣一次料
  并回放原收据；同键不同体返回 409。
"""
from contextlib import closing
from threading import Thread

from domain.pattern import pick_bolts
from runtime import storage
from runtime.errors import BusinessError
from tests.base import ScenarioCase


def swatch(conn, standard, lightness, tolerance):
    conn.execute(
        "INSERT INTO swatches(standard,lightness,a_coord,b_coord,tolerance,folio,version,status) "
        "VALUES(?,?,0,0,?,'FOLIO',1,'displayed')",
        (standard, lightness, tolerance))


def vat(conn, vid, standard, lightness, a=0.0, b=0.0):
    conn.execute(
        "INSERT INTO dye_vats(vat,standard,inspector,lightness,a_coord,b_coord,method,revision,state) "
        "VALUES(?,?, 'I', ?, ?, ?, 'd65',1,'usable')",
        (vid, standard, lightness, a, b))


def bolt(conn, bid, vid, studio, metres, width=950):
    conn.execute(
        "INSERT INTO bolts(bolt,vat,studio,metres,grain,width_mm,rev,intake_metres) "
        "VALUES(?,?,?,?, 'warp', ?,1,?)",
        (bid, vid, studio, metres, width, metres))


def pattern(conn, pid, standard, panels, per_panel, studio, width=900):
    conn.execute(
        "INSERT INTO patterns(pattern,standard,grain,width_mm,panels,per_panel,studio,revision,state) "
        "VALUES(?,?,'warp',?,?,?, ?,1,'open')",
        (pid, standard, width, panels, per_panel, studio))


class ScaleInvarianceTests(ScenarioCase):
    def build_matrix(self):
        with closing(storage.connect(self.db)) as conn:
            swatch(conn, 'S-SCALE', 50, 5)
            vat(conn, 'V-SCALE', 'S-SCALE', 50)
            for studio, scale, tag in (('ST-S1', 1.0, '1'), ('ST-S01', 0.1, '01')):
                pattern(conn, f'P3-{tag}', 'S-SCALE', 3, 1.0 * scale, studio)
                bolt(conn, f'EXACT-{tag}', 'V-SCALE', studio, 3.0 * scale)
                bolt(conn, f'MM-{tag}', 'V-SCALE', studio, 3.0 * scale - 0.001 * scale)
                bolt(conn, f'LONG-{tag}', 'V-SCALE', studio, 6.0 * scale)
            conn.commit()

    def test_scaled_matrix_keeps_exact_fit_and_excludes_one_mm(self):
        self.build_matrix()
        with closing(storage.connect(self.db)) as conn:
            original = pick_bolts(conn, {'pattern': 'P3-1'}, 'operator')
            scaled = pick_bolts(conn, {'pattern': 'P3-01'}, 'operator')
        self.assertEqual(original['cut'], 3.0)
        self.assertEqual(scaled['cut'], 0.3)
        self.assertEqual({c['bolt'] for c in original['candidates']}, {'EXACT-1', 'LONG-1'})
        self.assertEqual({c['bolt'] for c in scaled['candidates']}, {'EXACT-01', 'LONG-01'})
        exact = next(c for c in scaled['candidates'] if c['bolt'] == 'EXACT-01')
        self.assertEqual(exact['remnant'], 0.0)


class AllocationProtectionTests(ScenarioCase):
    def build_pair(self, fillers=0):
        with closing(storage.connect(self.db)) as conn:
            swatch(conn, 'SILK3', 50, 3)
            vat(conn, 'V-SHORT', 'SILK3', 52, 1.0, 0.0)   # delta ~2.236，合格但较远
            vat(conn, 'V-LONG', 'SILK3', 50.2, 0.1, 0.0)   # delta ~0.224，更近
            for i in range(fillers):
                vid = f'V-FILL{i:04d}'
                vat(conn, vid, 'SILK3', 15 + (i % 70), 40 + (i % 20), 40.0)
                bolt(conn, f'FILL-{i:04d}', vid, 'STUDIO-X', 4.0 + (i % 12))
            bolt(conn, 'B-SHORT', 'V-SHORT', 'STUDIO-X', 3.0)
            bolt(conn, 'B-LONG', 'V-LONG', 'STUDIO-X', 6.0)
            pattern(conn, 'P3', 'SILK3', 3, 1.0, 'STUDIO-X')
            pattern(conn, 'P6', 'SILK3', 6, 1.0, 'STUDIO-X')
            conn.commit()

    def test_candidate_order_colour_then_length(self):
        self.build_pair(fillers=64)
        p3 = self.call('pick-bolts', {'pattern': 'P3'}, role='operator')
        self.assertEqual([c['bolt'] for c in p3['candidates']], ['B-LONG', 'B-SHORT'])
        p6 = self.call('pick-bolts', {'pattern': 'P6'}, role='operator')
        self.assertEqual([c['bolt'] for c in p6['candidates']], ['B-LONG'])

    def test_three_panel_takes_exact_short_and_long_protected_for_six(self):
        self.build_pair()
        decision = self.call('decide-bolt', {'pattern': 'P3'}, role='operator')
        self.assertEqual(decision['selected'], 'B-SHORT')
        self.assertEqual(decision['bolt'], 'B-SHORT')
        self.assertEqual(decision['reason'], 'allocated')
        self.assertFalse(decision['contested'])
        long = next(c for c in decision['candidates'] if c['bolt'] == 'B-LONG')
        short = next(c for c in decision['candidates'] if c['bolt'] == 'B-SHORT')
        self.assertEqual(long['reserved_for'], ['P6'])
        self.assertTrue(long['critical'])
        self.assertEqual(short['reserved_for'], [])
        block = next(b for b in decision['blocks'] if b['pattern'] == 'P6')
        self.assertEqual(block['unique_bolt'], 'B-LONG')

        flagged = self.call('pick-bolts', {'pattern': 'P3', 'allocate': True}, role='operator')
        self.assertEqual(flagged['selected'], 'B-SHORT')
        self.assertEqual(flagged['decision']['selected'], 'B-SHORT')

    def test_both_orders_can_be_cut(self):
        self.build_pair()
        three = self.call('cut-panels', {
            'reservation': 'RES-P3', 'pattern': 'P3', 'bolt': 'B-SHORT',
            'pattern_revision': 1, 'bolt_revision': 1, 'vat_revision': 1}, role='admin')
        self.assertEqual((three['bolt'], three['metres']), ('B-SHORT', 3.0))
        six = self.call('cut-panels', {
            'reservation': 'RES-P6', 'pattern': 'P6', 'bolt': 'B-LONG',
            'pattern_revision': 1, 'bolt_revision': 1, 'vat_revision': 1}, role='admin')
        self.assertEqual((six['bolt'], six['metres']), ('B-LONG', 6.0))
        with closing(storage.connect(self.db)) as conn:
            self.assertEqual(tuple(conn.execute(
                "SELECT metres,rev FROM bolts WHERE bolt='B-SHORT'").fetchone()), (0.0, 2))
            self.assertEqual(tuple(conn.execute(
                "SELECT metres,rev FROM bolts WHERE bolt='B-LONG'").fetchone()), (0.0, 2))


class CutOrderIdempotencyTests(ScenarioCase):
    BODY = {
        'reservation': 'RES-DUP', 'pattern': 'P3', 'bolt': 'B-SHORT',
        'pattern_revision': 1, 'bolt_revision': 1, 'vat_revision': 1,
    }

    def build_pair(self):
        with closing(storage.connect(self.db)) as conn:
            swatch(conn, 'SILK3', 50, 3)
            vat(conn, 'V-SHORT', 'SILK3', 52, 1.0, 0.0)
            vat(conn, 'V-LONG', 'SILK3', 50.2, 0.1, 0.0)
            bolt(conn, 'B-SHORT', 'V-SHORT', 'STUDIO-X', 3.0)
            bolt(conn, 'B-LONG', 'V-LONG', 'STUDIO-X', 6.0)
            pattern(conn, 'P3', 'SILK3', 3, 1.0, 'STUDIO-X')
            pattern(conn, 'P6', 'SILK3', 6, 1.0, 'STUDIO-X')
            conn.commit()

    def stock(self, bolt_id):
        with closing(storage.connect(self.db)) as conn:
            return tuple(conn.execute(
                'SELECT metres,rev FROM bolts WHERE bolt=?', (bolt_id,)).fetchone())

    def test_two_concurrent_signers_deduct_once_and_share_receipt(self):
        self.build_pair()
        outcomes, errors = [], []

        def sign():
            try:
                outcomes.append(self.call('cut-panels', dict(self.BODY), role='admin'))
            except Exception as error:  # noqa: BLE001
                errors.append(error)

        threads = [Thread(target=sign) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(15)

        self.assertEqual(errors, [])
        self.assertEqual(len(outcomes), 2)
        self.assertTrue(all(o['reservation'] == 'RES-DUP' and o['bolt'] == 'B-SHORT'
                            and o['metres'] == 3.0 for o in outcomes))
        self.assertEqual(self.stock('B-SHORT'), (0.0, 2))
        with closing(storage.connect(self.db)) as conn:
            self.assertEqual(conn.execute(
                'SELECT count(*) FROM cuts WHERE reservation=?', ('RES-DUP',)).fetchone()[0], 1)
            self.assertEqual(conn.execute('SELECT count(*) FROM cuts').fetchone()[0], 1)
            self.assertEqual(conn.execute(
                "SELECT state FROM patterns WHERE pattern='P3'").fetchone()[0], 'cut')

    def test_bare_retry_after_lost_receipt_returns_original(self):
        self.build_pair()
        first = self.call('cut-panels', dict(self.BODY), role='admin')
        retry = self.call('cut-panels', dict(self.BODY), role='admin')
        self.assertEqual(retry['reservation'], first['reservation'])
        self.assertEqual((retry['bolt'], retry['metres']), ('B-SHORT', 3.0))
        self.assertEqual(self.stock('B-SHORT'), (0.0, 2))
        with closing(storage.connect(self.db)) as conn:
            self.assertEqual(conn.execute(
                'SELECT count(*) FROM cuts WHERE reservation=?', ('RES-DUP',)).fetchone()[0], 1)

    def test_same_idempotency_key_replays_stored_receipt(self):
        self.build_pair()
        body = {'reservation': 'RES-KEY', 'pattern': 'P6', 'bolt': 'B-LONG',
                'pattern_revision': 1, 'bolt_revision': 1, 'vat_revision': 1}
        first = self.call('cut-panels', dict(body), role='admin', key='cut-key-1')
        retry = self.call('cut-panels', dict(body), role='admin', key='cut-key-1')
        self.assertEqual(first, retry)
        self.assertEqual((retry['bolt'], retry['metres']), ('B-LONG', 6.0))
        self.assertEqual(self.stock('B-LONG'), (0.0, 2))
        with closing(storage.connect(self.db)) as conn:
            self.assertEqual(conn.execute(
                "SELECT count(*) FROM service_replies WHERE operation='cut-panels' "
                "AND request_key=?", ('cut-key-1',)).fetchone()[0], 1)

    def test_key_with_different_body_is_rejected_without_deduction(self):
        self.build_pair()
        body = {'reservation': 'RES-KEY2', 'pattern': 'P6', 'bolt': 'B-LONG',
                'pattern_revision': 1, 'bolt_revision': 1, 'vat_revision': 1}
        self.call('cut-panels', dict(body), role='admin', key='cut-key-2')
        changed = {**body, 'bolt': 'B-SHORT'}
        with self.assertRaises(BusinessError) as caught:
            self.call('cut-panels', changed, role='admin', key='cut-key-2')
        self.assertEqual(caught.exception.status, 409)
        self.assertEqual(self.stock('B-LONG'), (0.0, 2))
        self.assertEqual(self.stock('B-SHORT'), (3.0, 1))
