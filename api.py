"""API protocol adapted from omarchy-makerworld 0.3.0, David Reed (MIT)."""
import math
import logging
import re
from decimal import Decimal, InvalidOperation
from urllib.parse import urlencode
import aiohttp

_LOGGER = logging.getLogger(__name__)
BASE = 'https://api.bambulab.com'
WEB_BASE = 'https://bambulab.com'
CSRF = '/api/csrf'
TFA_LOGIN = '/api/sign-in/tfa'
EMAIL_CODE = '/v1/user-service/user/sendemail/code'
LOGIN = '/v1/user-service/user/login'
PROFILE = '/v1/design-user-service/my/profile'
REFRESH = '/v1/user-service/user/refreshtoken'
MAKERWORLD_WEB = 'https://makerworld.com'
GIFT_CARD_STATUS = '/v1/point-service/giftcard/selfBuiltStatus'
GIFT_CARD_FIELDS = ('gift_card_balance', 'unspent_gift_cards', 'gift_cards_redeemed')

# Only accept redemption references, never checkout/redeemable gift card codes.
REDEMPTION_REF = re.compile(r"PR-[0-9]{14}-[A-Za-z0-9]{4}", re.ASCII)
CURRENCY_SYMBOLS = {'GBP': '£', 'EUR': '€', 'USD': '$', 'CAD': '$', 'AUD': '$'}

def redemption_refs(value):
    if not isinstance(value, str):
        raise ValueError('Invalid redemption references')
    refs = value.split()
    if len(refs) > 500 or len(set(refs)) != len(refs) or any(
        not REDEMPTION_REF.fullmatch(ref) for ref in refs
    ):
        raise ValueError('Invalid or duplicate redemption references')
    return refs

class AuthError(Exception): pass
class ApiError(Exception): pass
class CsrfError(ApiError): pass

def unwrap(obj):
    for _ in range(4):
        if isinstance(obj, dict) and isinstance(obj.get('data'), dict): obj = obj['data']
        else: break
    return obj if isinstance(obj, dict) else {}

def tokens(obj):
    for d in (obj, unwrap(obj)):
        a = d.get('accessToken') or d.get('access_token')
        if a: return {'access_token': a, 'refresh_token': d.get('refreshToken') or d.get('refresh_token') or ''}
    return None

FIELDS = {'points': ('point','points','availablePoint','availablePoints'), 'downloads': ('downloadCount','downloadsCount','totalDownload','totalDownloads'), 'likes': ('likeCount','likesCount','totalLike','totalLikes'), 'collections': ('collectionCount','collectionsCount','totalCollection','favoritedCount'), 'followers': ('fanCount','fansCount','followerCount','followersCount'), 'boost_tokens': ('boost','boostCount','boostToken','boostTokens','boostAvailable','availableBoost'), 'boosts_received': ('boostGained',)}
def parse(obj):
    d = unwrap(obj)
    result = {}
    for key, aliases in FIELDS.items():
        for alias in aliases:
            try:
                value = d[alias]
                if isinstance(value, bool): continue
                n = float(value)
                if math.isfinite(n) and n >= 0:
                    result[key] = int(n) if n.is_integer() else n
                    break
            except (KeyError, ValueError, TypeError, OverflowError): pass
    if 'points' not in result: raise ApiError('Points field missing')
    return result

class Client:
    def __init__(self, session): self.session = session
    async def request(self, method, path, payload=None, token=None, base=BASE, *, extra_headers=None, cookies=None, cookie_name='token'):
        headers = {'User-Agent':'bambu_network_agent/01.09.05.01','Accept':'application/json'}
        if token: headers['Authorization'] = 'Bearer '+token
        if extra_headers: headers.update(extra_headers)
        async with self.session.request(method, base+path, json=payload, headers=headers, cookies=cookies, timeout=aiohttp.ClientTimeout(total=20), allow_redirects=False) as r:
            try: obj = await r.json(content_type=None)
            except (ValueError, aiohttp.ClientError): obj = {}
            if not isinstance(obj, dict): obj = {}
            return r.status, obj, r.cookies.get(cookie_name)

    async def verify_tfa(self, tfa_key, code):
        """Obtain the website's CSRF cookie before submitting an authenticator code."""
        status, _, csrf = await self.request(
            'GET', CSRF, base=WEB_BASE, cookie_name='bbl_csrf_token'
        )
        _LOGGER.debug('MakerWorld CSRF request: HTTP %s, cookie present: %s', status, bool(csrf))
        if status == 429 or status >= 500:
            raise ApiError(f'CSRF HTTP {status}')
        if status not in (200, 204) or not csrf or not csrf.value:
            raise CsrfError('Unable to obtain CSRF cookie')
        status, obj, cookie = await self.request(
            'POST', TFA_LOGIN, {'tfaKey': tfa_key, 'tfaCode': code},
            base=WEB_BASE,
            extra_headers={'x-bbl-csrf-token': csrf.value},
            cookies={'bbl_csrf_token': csrf.value},
        )
        _LOGGER.debug('MakerWorld authenticator verification: HTTP %s', status)
        error = ' '.join(str(obj.get(k, '')) for k in ('error', 'reason', 'message')).lower()
        if status == 403 and ('csrf' in error or 'missing_cookie' in error):
            raise CsrfError('Authenticator endpoint rejected CSRF credentials')
        if status == 429 or status >= 500 or status in (403, 404):
            raise ApiError(f'TFA HTTP {status}')
        t = tokens(obj)
        if status == 200:
            if t:
                return t
            if cookie and cookie.value:
                return {'access_token': cookie.value, 'refresh_token': ''}
        raise AuthError()

    async def request_email_code(self, account):
        """Ask Bambu to send a verification code using its supported email login."""
        status, obj, _ = await self.request(
            'POST', EMAIL_CODE, {'email': account, 'type': 'codeLogin'}
        )
        _LOGGER.debug('MakerWorld email verification request: HTTP %s', status)
        if status != 200 or obj.get('error') or obj.get('code') not in (None, 0, '0'):
            raise ApiError(f'Email verification request failed (HTTP {status})')

    async def profile(self, token):
        status, obj, _ = await self.request('GET', PROFILE, token=token)
        if status in (401,403): raise AuthError()
        if status != 200: raise ApiError(f'HTTP {status}')
        return parse(obj)
    async def gift_cards(self, token, references, currency):
        """Only call the balance endpoint; never download redemption history."""
        try:
            refs = redemption_refs(references)
        except ValueError:
            raise ApiError('Invalid gift card references') from None
        if not refs:
            return {}  # Opt-in only; no gift-card network requests by default.
        if currency not in CURRENCY_SYMBOLS:
            raise ApiError('Unsupported gift card currency')
        balance = Decimal(0)
        unspent = 0
        for number in refs:
            path = '/api' + GIFT_CARD_STATUS + '?' + urlencode({'redeemNo': number})
            status, obj, _ = await self.request(
                'GET', path, base=MAKERWORLD_WEB, cookies={'token': token},
                extra_headers={
                    'X-BBL-Client-Type': 'web',
                    'X-BBL-Client-Version': '00.00.00.01',
                    'X-BBL-App-Source': 'makerworld',
                    'X-BBL-Client-Name': 'MakerWorld',
                    'Referer': MAKERWORLD_WEB + '/en/points?type=RedeemHistory',
                },
            )
            if status != 200:
                raise ApiError(f'Gift card request HTTP {status}')
            # The captured response contains only status, balance and balanceType.
            # Fail closed on an unexpected schema; never forward or log raw JSON.
            if set(obj) != {'status', 'balance', 'balanceType'}:
                raise ApiError('Unexpected gift card response schema')
            if type(obj['status']) is not int or obj['status'] != 0:
                raise ApiError('Unsupported gift card status')
            if obj['balanceType'] not in (currency, CURRENCY_SYMBOLS[currency]):
                raise ApiError('Gift card currency mismatch')
            raw = obj['balance']
            if type(raw) not in (int, float):
                raise ApiError('Invalid gift card balance')
            try:
                amount = Decimal(str(raw))
            except InvalidOperation:
                raise ApiError('Invalid gift card balance') from None
            if not amount.is_finite() or amount < 0:
                raise ApiError('Invalid gift card balance')
            balance += amount
            unspent += amount > 0
        return {'gift_cards_redeemed': len(refs), 'unspent_gift_cards': unspent,
                'gift_card_currency': currency, 'gift_card_balance': balance}

    async def refresh(self, data):
        refresh = data.get('refresh_token')
        if not refresh: raise AuthError()
        for key in ('refreshToken','refresh_token'):
            status,obj,_ = await self.request('POST', REFRESH, {key:refresh}, data['access_token'])
            t = tokens(obj)
            if status == 200 and t:
                t['refresh_token'] = t['refresh_token'] or refresh
                return t
            if status == 429 or status >= 500: raise ApiError(f'HTTP {status}')
        raise AuthError()
