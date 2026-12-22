import copy
import datetime
import sys
import threading
import tempfile
import json
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import fetch_rates as rates, import_goodreturns as history


class RateReliabilityTests(unittest.TestCase):
    def test_board_sources_run_concurrently_and_primary_wins_ties(self):
        barrier = threading.Barrier(3)
        today = datetime.datetime.now(rates.IST).date().isoformat()

        def parse(_):
            barrier.wait(timeout=3)
            return dict(date=today, g916=13515, g750=11065, s999=230)

        sources = [(name, name, parse, None) for name in ('AKGSMA Kerala', 'backup1', 'backup2')]
        with patch.object(rates, 'BOARD_SOURCES', sources), patch.object(rates, 'allowed_by_robots', return_value=True), patch.object(rates, 'get_text', return_value='board'):
            gold, silver = rates.board_rates([])
        self.assertIsNotNone(gold)
        self.assertEqual(gold['name'], 'AKGSMA Kerala')
        self.assertEqual(silver['name'], 'AKGSMA Kerala')

    def test_new_silver_only_board_does_not_discard_valid_gold(self):
        today = datetime.datetime.now(rates.IST).date()
        yesterday = (today-datetime.timedelta(days=1)).isoformat()
        sources = [('gold', 'gold', lambda _: dict(date=yesterday,g916=13515), None),
                   ('silver', 'silver', lambda _: dict(date=today.isoformat(),s999=230), None)]
        with patch.object(rates, 'BOARD_SOURCES', sources), patch.object(rates, 'get_text', return_value='board'):
            gold, silver = rates.board_rates([])
        self.assertEqual(gold['date'], yesterday)
        self.assertEqual(silver['date'], today.isoformat())

    def test_future_board_is_rejected(self):
        tomorrow = (datetime.datetime.now(rates.IST).date()+datetime.timedelta(days=1)).isoformat()
        with patch.object(rates, 'BOARD_SOURCES', [('future','url',lambda _:dict(date=tomorrow,g916=13515),None)]), patch.object(rates, 'get_text', return_value='board'):
            self.assertEqual(rates.board_rates([]), (None,None))

    def test_invalid_secondary_quotes_are_rejected(self):
        for key, value in [('s925', 99999), ('g750', float('nan')), ('s999', float('inf'))]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                rates.validate(dict(g916=13515, **{key:value}))

    def test_imported_history_fills_gaps_without_overwriting_observed_prices(self):
        data = {'series':{s:{'history':[{'date':'2026-10-27','rate':v}]} for s,v in [('gold22',13085),('gold24',14275)]},'history':{}}
        history.merge(data,[('2026-10-27',15000,14000),('2026-10-26',14200,13000),('2999-01-01',14000,13000)])
        self.assertEqual(data['series']['gold22']['history'],[{'date':'2026-10-26','rate':13000},{'date':'2026-10-27','rate':13085}])
        before = copy.deepcopy(data)
        history.merge(data,[('2026-10-27',15000,14000)])
        self.assertEqual(before,data)

    def test_total_source_failure_keeps_saved_file_unchanged(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / 'rates.json'
            original = (Path(rates.__file__).resolve().parents[1] / 'data/rates.json').read_text(encoding='utf-8')
            output.write_text(original, encoding='utf-8')
            with patch.object(rates, 'OUT', output), patch.object(rates, 'board_rates', return_value=(None,None)), patch.object(rates, 'FALLBACKS', []), patch.object(sys, 'argv', ['fetch_rates.py']):
                with self.assertRaises(SystemExit) as failure:
                    rates.main()
            self.assertEqual(failure.exception.code,1)
            self.assertEqual(output.read_text(encoding='utf-8'),original)

    def test_older_board_cannot_replace_newer_saved_quote(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / 'rates.json'
            data = json.loads((Path(rates.__file__).resolve().parents[1] / 'data/rates.json').read_text(encoding='utf-8'))
            today = datetime.datetime.now(rates.IST).date()
            data['gold']['22K · 916'] = dict(today=13515,date=today.isoformat(),yesterday=13400,source='AKGSMA Kerala')
            output.write_text(json.dumps(data),encoding='utf-8')
            older = dict(date=(today-datetime.timedelta(days=1)).isoformat(),g916=13400,name='AKGSMA Kerala')
            with patch.object(rates, 'OUT', output), patch.object(rates, 'board_rates', return_value=(older,None)), patch.object(rates, 'FALLBACKS', []), patch.object(rates, 'spot_reference', return_value=None), patch.object(sys, 'argv', ['fetch_rates.py']):
                rates.main()
            saved=json.loads(output.read_text(encoding='utf-8'))
            self.assertEqual(saved['gold']['22K · 916'],data['gold']['22K · 916'])


if __name__ == '__main__':
    unittest.main()
