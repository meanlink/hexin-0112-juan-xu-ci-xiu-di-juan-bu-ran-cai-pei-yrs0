"""Hexin-0112 故事回归（一）：D65 复测的“正好三点”边界与 64 缸校样。

原留样 (49, 8, 8)、复测 (49, 9.8, 10.4) 的 CIELAB 欧氏距离在二进制浮点
下是 3.0000000000000004，旧逻辑 ``drift > 3`` 会把正好三点的缸误封。
业务规则是：恰好三点照常用绢，略超三点才隔离；64 缸校样逐缸相符。
"""
from contextlib import closing

from domain import standard as swatches
from runtime import storage
from tests.base import ScenarioCase


def insert_swatch(conn, standard='S3', lightness=49, a=8, b=8, tolerance=10):
    conn.execute(
        "INSERT INTO swatches(standard,lightness,a_coord,b_coord,tolerance,folio,version,status) "
        "VALUES(?,?,?,?,?,'FOLIO',1,'displayed')",
        (standard, lightness, a, b, tolerance),
    )


def insert_vat(conn, vat, standard='S3', lightness=49, a=8, b=8, state='usable', revision=1):
    conn.execute(
        "INSERT INTO dye_vats(vat,standard,inspector,lightness,a_coord,b_coord,method,revision,state) "
        "VALUES(?,?,'Pia',?,?,?,'d65',?,?)",
        (vat, standard, lightness, a, b, revision, state),
    )


class ExactBoundaryTests(ScenarioCase):
    def test_story_coordinates_have_float_artifact_but_decimal_distance_is_exactly_three(self):
        original = {'lightness': 49, 'a_coord': 8, 'b_coord': 8}
        reading = {'lightness': 49, 'a_coord': 9.8, 'b_coord': 10.4}
        # 复现误封根因：裸浮点欧氏距离略微越过 3。
        self.assertGreater(swatches.delta(original, reading), 3.0)
        exact = swatches.colour_distance_exact(original, reading)
        self.assertEqual(float(exact), 3.0)
        self.assertTrue(swatches.within_repeat_limit(original, reading))

    def test_exactly_three_points_keeps_vat_usable(self):
        self.call('publish-swatch', {
            'standard': 'S3', 'lightness': 49, 'a_coord': 8, 'b_coord': 8,
            'tolerance': 10, 'folio': 'FOLIO',
        }, role='admin')
        self.call('read-vat', {
            'vat': 'V-EXACT', 'standard': 'S3', 'inspector': 'Pia',
            'lightness': 49, 'a_coord': 8, 'b_coord': 8, 'method': 'd65',
        }, role='operator')

        response = self.call('repeat-colour-check', {
            'vat': 'V-EXACT', 'label': 'edge',
            'lightness': 49, 'a_coord': 9.8, 'b_coord': 10.4, 'method': 'd65',
        }, role='operator')

        self.assertEqual(response['delta_exact'], 3.0)
        self.assertFalse(response['quarantined'])
        self.assertEqual(response['state'], 'usable')
        self.assertEqual(response['revision'], 1)
        record = self.call('vat-record', {'vat': 'V-EXACT'}, role='viewer')
        self.assertEqual(record['state'], 'usable')
        self.assertEqual(record['revision'], 1)

    def test_slightly_over_three_points_quarantines(self):
        with closing(storage.connect(self.db)) as conn:
            insert_swatch(conn)
            insert_vat(conn, 'V-OVER')
            conn.commit()

        response = self.call('repeat-colour-check', {
            'vat': 'V-OVER', 'label': 'edge',
            'lightness': 49, 'a_coord': 9.8, 'b_coord': 10.41, 'method': 'd65',
        }, role='operator')
        self.assertGreater(response['delta_exact'], 3.0)
        self.assertTrue(response['quarantined'])
        self.assertEqual(response['state'], 'quarantined')
        self.assertEqual(response['revision'], 2)

    def test_non_d65_reading_still_quarantines(self):
        with closing(storage.connect(self.db)) as conn:
            insert_swatch(conn, standard='S-LIGHT')
            insert_vat(conn, 'V-LIGHT', standard='S-LIGHT')
            conn.commit()
        response = self.call('repeat-colour-check', {
            'vat': 'V-LIGHT', 'label': 'side',
            'lightness': 49, 'a_coord': 8, 'b_coord': 8, 'method': 'tungsten',
        }, role='operator')
        self.assertTrue(response['quarantined'])
        self.assertEqual(response['state'], 'quarantined')

    def test_same_label_different_reading_keeps_unique_conflict(self):
        with closing(storage.connect(self.db)) as conn:
            insert_swatch(conn, standard='S-DUP')
            insert_vat(conn, 'V-DUP', standard='S-DUP')
            conn.commit()
        body = {'vat': 'V-DUP', 'label': 'edge', 'lightness': 49,
                'a_coord': 9.8, 'b_coord': 10.4, 'method': 'd65'}
        first = self.call('repeat-colour-check', body, role='operator')
        self.assertEqual(first['state'], 'usable')
        changed = {**body, 'b_coord': 10.9}
        self.rejected(409, 'repeat-colour-check', changed,
                      role='operator', code='constraint')
        record = self.call('vat-record', {'vat': 'V-DUP'}, role='viewer')
        self.assertEqual(record['state'], 'usable')
        self.assertEqual(record['revision'], 1)


class SixtyFourProofsTests(ScenarioCase):
    def test_half_exactly_three_half_slightly_over_match_each_proof(self):
        with closing(storage.connect(self.db)) as conn:
            insert_swatch(conn, standard='S64')
            for i in range(64):
                insert_vat(conn, f'V64-{i:02d}', standard='S64')
            conn.commit()

        usable, quarantined = [], []
        for i in range(64):
            vat = f'V64-{i:02d}'
            if i < 32:
                body = {'vat': vat, 'label': 'proof', 'lightness': 49,
                        'a_coord': 9.8, 'b_coord': 10.4, 'method': 'd65'}
            else:
                # 每缸都只是“略超”：十进制偏移逐缸增大，但都远小于 0.1。
                body = {'vat': vat, 'label': 'proof', 'lightness': 49,
                        'a_coord': 9.8, 'b_coord': 10.4 + 0.001 * (i - 31),
                        'method': 'd65'}
            response = self.call('repeat-colour-check', body, role='operator')
            if i < 32:
                self.assertEqual(response['delta_exact'], 3.0, vat)
                self.assertEqual(response['state'], 'usable', vat)
                usable.append(vat)
            else:
                self.assertGreater(response['delta_exact'], 3.0, vat)
                self.assertEqual(response['state'], 'quarantined', vat)
                quarantined.append(vat)

        self.assertEqual(len(usable), 32)
        self.assertEqual(len(quarantined), 32)
        with closing(storage.connect(self.db)) as conn:
            states = dict(conn.execute(
                "SELECT vat, state FROM dye_vats WHERE vat LIKE 'V64-%'").fetchall())
        self.assertTrue(all(states[v] == 'usable' for v in usable))
        self.assertTrue(all(states[v] == 'quarantined' for v in quarantined))
