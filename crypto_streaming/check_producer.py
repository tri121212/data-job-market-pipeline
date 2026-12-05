import json
import unittest

from producer import parse_trade


class TradeTest(unittest.TestCase):
    def test_trade(self):
        event = {
            "e": "trade",
            "s": "BTCUSDT",
            "t": 42,
            "E": 123,
            "T": 122,
            "p": "1.2",
            "q": "0.5",
            "m": True,
        }
        result = parse_trade(json.dumps(event))
        self.assertEqual(result["symbol"], "BTCUSDT")
        self.assertEqual(result["event_time_ms"], 123)
        self.assertEqual(result["price"], "1.2")
        self.assertEqual(result["trade_id"], 42)

    def test_non_trade(self):
        self.assertIsNone(parse_trade('{"e":"other"}'))


if __name__ == "__main__":
    unittest.main()
