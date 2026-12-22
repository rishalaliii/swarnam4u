import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import backfill_goodreturns as history


def response(status=200, day='21 October 2021'):
    result=MagicMock(status_code=status)
    result.text=json.dumps(dict(current_date=day,gold_price_22K='₹4,455',gold_price_24K='₹4,860'))
    result.raise_for_status.side_effect=None if status==200 else requests.HTTPError(response=result)
    return result


class BackfillTests(unittest.TestCase):
    def test_dated_prices_parse_and_wrong_day_is_rejected(self):
        self.assertEqual(history.parse_payload(response().text,'2021-10-21'),(4455,4860))
        with self.assertRaises(history.SourceUnavailable):
            history.parse_payload(response().text,'2021-10-22')
        self.assertIsNone(history.parse_payload('<html>blocked</html>','2021-10-21'))

    def test_access_denied_stops_without_repeating_for_other_dates(self):
        session=MagicMock()
        session.get.return_value=response(403)
        with self.assertRaisesRegex(history.SourceUnavailable,'HTTP 403'):
            history.fetch_day(session,'2021-10-21')
        self.assertEqual(session.get.call_count,1)

    def test_transient_failure_is_retried_but_not_misclassified_as_empty(self):
        session=MagicMock()
        session.get.side_effect=[requests.Timeout('slow'),response()]
        pause=MagicMock()
        self.assertEqual(history.fetch_day(session,'2021-10-21',sleep=pause),(4455,4860))
        pause.assert_called_once_with(1)

    def test_partial_progress_is_saved_atomically_when_later_day_is_blocked(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'rates.json'
            data={'series':{sid:{'history':[]} for sid in ('gold22','gold24')},'history':{}}
            path.write_text(json.dumps(data),encoding='utf-8')
            session=MagicMock()
            session.get.side_effect=[response(),response(),response(403)]
            session.__enter__.return_value=session
            with patch.object(history,'DATA',path), patch.object(history.requests,'Session',return_value=session), patch.object(history.time,'sleep'):
                self.assertEqual(history.main(['2021-10-21','2021-10-22']),1)
            saved=json.loads(path.read_text(encoding='utf-8'))
            self.assertEqual(saved['series']['gold22']['history'],[{'date':'2021-10-21','rate':4455}])
            self.assertEqual(saved['history']['gold'],saved['series']['gold22']['history'])
            self.assertFalse(path.with_suffix('.tmp').exists())

    def test_existing_gold22_does_not_prevent_filling_missing_gold24(self):
        data={'series':{'gold22':{'history':[{'date':'2021-10-21','rate':4400}]},'gold24':{'history':[]}}}
        self.assertEqual(history.put(data,'2021-10-21',4455,4860),1)
        self.assertEqual(data['series']['gold22']['history'][0]['rate'],4400)
        self.assertEqual(data['series']['gold24']['history'][0]['rate'],4860)

    def test_complete_range_is_successful_noop_without_network(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'rates.json'
            content=json.dumps({'series':{sid:{'history':[{'date':'2021-10-21','rate':4455}]} for sid in ('gold22','gold24')}})
            path.write_text(content,encoding='utf-8')
            with patch.object(history,'DATA',path),patch.object(history.requests,'Session') as session:
                self.assertEqual(history.main(['2021-10-21','2021-10-21']),0)
                session.assert_not_called()
            self.assertEqual(path.read_text(encoding='utf-8'),content)


if __name__=='__main__':
    unittest.main()
