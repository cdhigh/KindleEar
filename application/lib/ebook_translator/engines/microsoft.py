import json
import base64
from datetime import datetime
from urllib.parse import urljoin, urlencode
from .languages import microsoft
from .base import Base

class MicrosoftEdgeTranslate(Base):
    name = 'MicrosoftEdge(Free)'
    alias = 'Microsoft Edge (Free)'
    supports_batch = True
    batch_max_items = 25
    batch_max_chars = 4000
    lang_codes = Base.load_lang_codes(microsoft)
    default_api_host = 'https://api-edge.cognitive.microsofttranslator.com'
    endpoint = '/translate'
    need_api_key = False
    access_info = None

    def _normalized_endpoint(self):
        query = {
            'to': self._get_target_code(),
            'api-version': '3.0',
            'includeSentenceLength': True,
        }
        if not self._is_auto_lang():
            query['from'] = self._get_source_code()
        endpoint = urljoin(self.default_api_host, self.endpoint)
        return f'{endpoint}?{urlencode(query)}'

    def _parse_jwt(self, token):
        parts = token.split(".")
        if len(parts) <= 1:
            raise Exception(_('Failed get APP key due to an invalid Token.'))
        base64_url = parts[1]
        if not base64_url:
            raise Exception(
                _('Failed get APP key due to and invalid Base64 URL.'))
        base64_url = base64_url.replace('-', '+').replace('_', '/')
        json_payload = base64.b64decode(base64_url + '===').decode('utf-8')
        parsed = json.loads(json_payload)
        expired_date = datetime.fromtimestamp(parsed['exp'])
        return {'Token': token, 'Expire': expired_date}

    def _get_app_key(self):
        if not self.access_info or datetime.now() > self.access_info['Expire']:
            auth_url = 'https://edge.microsoft.com/translate/auth'
            app_key = self.get_result(auth_url, method='GET')
            self.access_info = self._parse_jwt(app_key)
        else:
            app_key = self.access_info['Token']
        return app_key

    def translate(self, text):
        headers = {
            'Content-Type': 'application/json',
            'authorization': 'Bearer %s' % self._get_app_key()
        }
        data = json.dumps([{'text': text}])

        return self.get_result(
            self._normalized_endpoint(), data, headers, method='POST',
            callback=lambda r: json.loads(r)[0]['translations'][0]['text'])

    def translate_batch(self, texts, context=None):
        if not texts:
            return {}
        headers = {
            'Content-Type': 'application/json',
            'authorization': 'Bearer %s' % self._get_app_key()
        }
        data = json.dumps([{'text': t} for t in texts])

        def _parse_batch(resp_text):
            items = json.loads(resp_text)
            if not isinstance(items, list) or len(items) != len(texts):
                return {}
            return {i: items[i]['translations'][0]['text'] for i in range(len(texts))}

        return self.get_result(
            self._normalized_endpoint(), data, headers, method='POST',
            callback=_parse_batch)
