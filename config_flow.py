import logging
import aiohttp
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from .api import Client, LOGIN, tokens, unwrap, ApiError, AuthError, CsrfError, redemption_refs, CURRENCY_SYMBOLS
from . import DOMAIN

_LOGGER = logging.getLogger(__name__)

class MakerWorldFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return GiftCardOptions()

    account = ''
    tfa_key = ''
    reauth_entry = None
    @property
    def client(self): return Client(async_get_clientsession(self.hass))
    async def finish(self, t):
        await self.client.profile(t['access_token'])
        if self.reauth_entry:
            self.hass.config_entries.async_update_entry(self.reauth_entry, data={'account':self.account, **t})
            await self.hass.config_entries.async_reload(self.reauth_entry.entry_id)
            return self.async_abort(reason='reauth_successful')
        await self.async_set_unique_id(self.account.casefold())
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title=self.account, data={'account':self.account, **t})
    async def async_step_reauth(self, entry_data):
        self.reauth_entry = self.hass.config_entries.async_get_entry(self.context['entry_id'])
        self.account = entry_data['account']
        return await self.async_step_user()
    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input:
            account = user_input['account'].strip()
            if self.reauth_entry and account.casefold() != self.account.casefold():
                errors['base'] = 'wrong_account'
            else:
                self.account = account
                try:
                    status,obj,_ = await self.client.request('POST', LOGIN, {'account':account,'password':user_input['password'],'apiError':''})
                    t = tokens(obj)
                    if t and status == 200: return await self.finish(t)
                    challenge = unwrap(obj)
                    self.tfa_key = obj.get('tfaKey') or obj.get('tfa_key') or challenge.get('tfaKey') or challenge.get('tfa_key') or ''
                    if self.tfa_key: return await self.async_step_tfa()
                    if str(obj.get('loginType') or obj.get('login_type') or challenge.get('loginType') or challenge.get('login_type') or '').lower() in ('verifycode','verify_code','email','emailcode'):
                        return await self.async_step_email()
                    errors['base'] = 'invalid_auth' if status in (200,400,401,403) else 'cannot_connect'
                except (aiohttp.ClientError, TimeoutError, ApiError): errors['base']='cannot_connect'
                except AuthError: errors['base']='invalid_auth'
        return self.async_show_form(step_id='user', data_schema=vol.Schema({vol.Required('account',default=self.account):str,vol.Required('password'):TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))}), errors=errors)
    async def async_step_email(self, user_input=None): return await self.verify('email',user_input)
    async def async_step_tfa(self, user_input=None): return await self.verify('tfa',user_input)
    async def verify(self, step, user_input):
        errors = {}
        if user_input:
            try:
                code = ''.join(user_input['code'].split())
                if not (len(code) == 6 and code.isascii() and code.isdigit()):
                    raise AuthError()
                if step == 'tfa':
                    try:
                        t = await self.client.verify_tfa(self.tfa_key, code)
                    except CsrfError:
                        # Use Bambu's alternate verification flow, not the rejected TFA route.
                        if '@' not in self.account:
                            errors['base'] = 'tfa_email_required'
                        else:
                            _LOGGER.warning('MakerWorld authenticator endpoint blocked by CSRF; requesting email verification')
                            await self.client.request_email_code(self.account)
                            return self.verification_form('email', {'base': 'tfa_email_fallback'})
                    else:
                        return await self.finish(t)
                else:
                    status, obj, _ = await self.client.request('POST', LOGIN, {'account': self.account, 'code': code})
                    t = tokens(obj)
                    if status == 200 and t:
                        return await self.finish(t)
                    if status == 429 or status >= 500:
                        raise ApiError(f'Email verification HTTP {status}')
                    errors['base'] = 'invalid_auth'
            except (aiohttp.ClientError, TimeoutError, ApiError):
                errors['base'] = 'cannot_connect'
            except AuthError:
                errors['base'] = 'invalid_auth'
        return self.verification_form(step, errors)

    def verification_form(self, step, errors):
        return self.async_show_form(step_id=step, data_schema=vol.Schema({vol.Required('code'):str}), errors=errors)


class GiftCardOptions(config_entries.OptionsFlowWithReload):
    async def async_step_init(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                refs = redemption_refs(user_input.get('gift_card_references', ''))
            except ValueError:
                errors['gift_card_references'] = 'invalid_references'
            else:
                return self.async_create_entry(title='', data={
                    'gift_card_references': '\n'.join(refs),
                    'gift_card_currency': user_input['gift_card_currency'],
                })
        schema = vol.Schema({
            vol.Optional('gift_card_references', default=''): TextSelector(TextSelectorConfig(multiline=True)),
            vol.Required('gift_card_currency', default='GBP'): vol.In(list(CURRENCY_SYMBOLS)),
        })
        return self.async_show_form(step_id='init', errors=errors,
            data_schema=self.add_suggested_values_to_schema(schema, self.config_entry.options))
