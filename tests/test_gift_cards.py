"""Offline API regression tests; all references and codes are fictional."""
import importlib.util
from pathlib import Path
import unittest
from decimal import Decimal
from urllib.parse import parse_qs, urlsplit

spec = importlib.util.spec_from_file_location('makerworld_api', Path(__file__).resolve().parents[1] / 'api.py')
api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(api)


def card(n, currency='GBP'):
    return {
        'redeemNo': f'PR-20000101000000-{n:04d}',
        'productTypeId': 6,
        'selfBuiltGiftCardInfo': {'selfBuiltGiftcard': {
            'shop': {'currency': currency},
            'code': 'SYNTHETIC-NOT-A-REAL-CODE',
        }},
    }


class FakeClient(api.Client):
    def __init__(self, rows):
        super().__init__(None)
        self.rows = rows
        self.calls = []
        self.balances = {}
        self.history_override = None
        self.status_override = None

    async def request(self, method, path, **kwargs):
        parsed = urlsplit(path)
        params = parse_qs(parsed.query)
        self.calls.append((method, parsed.path, params, kwargs))
        if parsed.path == '/api' + api.REDEMPTION_HISTORY:
            if self.history_override is not None:
                return 200, self.history_override, None
            offset = int(params['offset'][0])
            limit = int(params['limit'][0])
            return 200, {'total': len(self.rows), 'hits': self.rows[offset:offset + limit]}, None
        if parsed.path == '/api' + api.GIFT_CARD_STATUS:
            if self.status_override is not None:
                return self.status_override
            ref = params['redeemNo'][0]
            amount, symbol = self.balances.get(ref, (0, '£'))
            return 200, {'status': 0, 'balance': amount, 'balanceType': symbol}, None
        raise AssertionError('Unexpected endpoint')


class GiftCardTests(unittest.IsolatedAsyncioTestCase):
    async def test_pagination_and_automatic_new_card_discovery(self):
        c = FakeClient([card(i) for i in range(11)] + [{'productTypeId': 1}])
        c.balances[card(0)['redeemNo']] = (20.5, '£')
        first = await c.gift_cards('synthetic-token')
        self.assertEqual(first, {'gift_cards_redeemed': 11, 'unspent_gift_cards': 1,
                                 'gift_card_currency': 'GBP', 'gift_card_balance': Decimal('20.5')})
        c.rows.append(card(12))
        c.balances[card(12)['redeemNo']] = (5, '£')
        second = await c.gift_cards('synthetic-token')
        self.assertEqual(second['gift_cards_redeemed'], 12)
        self.assertEqual(second['unspent_gift_cards'], 2)
        self.assertEqual(second['gift_card_balance'], Decimal('25.5'))
        self.assertNotIn('SYNTHETIC-NOT-A-REAL-CODE', repr(c.calls) + repr(first) + repr(second))
        self.assertTrue(all(method == 'GET' and kw['base'] == api.MAKERWORLD_WEB
                            for method, _, _, kw in c.calls))

    async def test_empty_history(self):
        c = FakeClient([])
        self.assertEqual(await c.gift_cards('token'), {'gift_cards_redeemed': 0, 'unspent_gift_cards': 0})
        self.assertEqual(len(c.calls), 1)

    async def test_mixed_currencies_not_summed(self):
        c = FakeClient([card(1), card(2, 'EUR')])
        c.balances[card(1)['redeemNo']] = (1, '£')
        c.balances[card(2)['redeemNo']] = (2, '€')
        self.assertEqual(await c.gift_cards('token'), {'gift_cards_redeemed': 2, 'unspent_gift_cards': 2})

    async def test_reject_non_reference(self):
        row = card(1)
        row['redeemNo'] = 'SYNTHETIC-NOT-A-REAL-CODE'
        c = FakeClient([row])
        with self.assertRaises(api.ApiError):
            await c.gift_cards('token')
        self.assertEqual(len(c.calls), 1)

    async def test_duplicate_reference_across_pages(self):
        c = FakeClient([card(i) for i in range(10)] + [card(0)])
        with self.assertRaises(api.ApiError):
            await c.gift_cards('token')
        self.assertEqual(len(c.calls), 2)

    async def test_incomplete_history(self):
        c = FakeClient([])
        c.history_override = {'total': 2, 'hits': []}
        with self.assertRaises(api.ApiError):
            await c.gift_cards('token')

    async def test_bad_status_does_not_return_partial_total(self):
        c = FakeClient([card(1)])
        for response in ((503, {}, None), (200, {'status': 0, 'balance': -1, 'balanceType': '£'}, None),
                         (200, {'status': 0, 'balance': 10, 'balanceType': '$'}, None),
                         (200, {'status': 0, 'balance': 10, 'balanceType': '£', 'code': 'synthetic'}, None)):
            c.status_override = response
            with self.assertRaises(api.ApiError):
                await c.gift_cards('token')

    async def test_projection_does_not_return_code(self):
        c = FakeClient([card(1)])
        self.assertEqual(await c._gift_card_page('token', 0, 10), (1, 1, {card(1)['redeemNo']: 'GBP'}))

    async def test_missing_gift_card_info_fails_closed(self):
        c = FakeClient([{'productTypeId': 6}])
        with self.assertRaises(api.ApiError):
            await c.gift_cards('token')


if __name__ == '__main__':
    unittest.main()
