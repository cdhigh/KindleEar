import json
import time
import random
from urllib.parse import urljoin
from .base import Base
from .languages import deepl

class DeeplTranslate(Base):
    name = 'DeepL'
    alias = 'DeepL'
    supports_batch = True
    batch_max_items = 25
    batch_max_chars = 4000
    lang_codes = Base.load_lang_codes(deepl)
    default_api_host = 'https://api-free.deepl.com'
    endpoint = {
        'translate': '/v2/translate',
        'usage': '/v2/usage',
    }
    # api_key_hint = 'xxx-xxx-xxx:fx'
    placeholder = ('<m id={} />', r'<m\s+id={}\s+/>')
    api_key_errors = ['403', '456']

    def get_usage(self):
        # See: https://www.deepl.com/docs-api/general/get-usage/
        headers = {'Authorization': 'DeepL-Auth-Key %s' % self.api_key}
        endpoint = urljoin(self.api_host or self.default_api_host, self.endpoint.get('usage'))
        usage = self.get_result(endpoint, headers=headers, silence=True,
            callback=lambda r: json.loads(r))
        if usage is None:
            return None
        total = usage.get('character_limit')
        used = usage.get('character_count')
        left = total - used

        return _('{} total, {} used, {} left').format(total, used, left)

    @staticmethod
    def _build_deepl_context(context):
        if not context:
            return ''
        parts = []
        title = (context.get('title') or '').strip()
        if title:
            parts.append(title[:200])
        for orig, _trans in (context.get('history') or [])[-2:]:
            if orig and orig.strip():
                parts.append(orig.strip()[:300])
        return '\n'.join(parts)

    def translate(self, text):
        headers = {'Authorization': 'DeepL-Auth-Key %s' % self.api_key}

        data = {
            'text': text,
            'target_lang': self._get_target_code()
        }

        if not self._is_auto_lang():
            data.update(source_lang=self._get_source_code())

        endpoint = urljoin(self.api_host or self.default_api_host, self.endpoint.get('translate'))
        return self.get_result(endpoint, data, headers, method='POST',
            callback=lambda r: json.loads(r)['translations'][0]['text'])

    def translate_with_context(self, text, context=None):
        ctx_str = self._build_deepl_context(context)
        if not ctx_str:
            return self.translate(text)
        res = self.translate_batch([text], context=context)
        return res.get(0, '')

    def translate_batch(self, texts, context=None):
        if not texts:
            return {}
        headers = {
            'Authorization': 'DeepL-Auth-Key %s' % self.api_key,
            'Content-Type': 'application/json',
        }
        payload = {
            'text': list(texts),
            'target_lang': self._get_target_code(),
        }
        if not self._is_auto_lang():
            payload['source_lang'] = self._get_source_code()
        ctx_str = self._build_deepl_context(context)
        if ctx_str:
            payload['context'] = ctx_str

        def _parse_batch(resp_text):
            items = json.loads(resp_text).get('translations', [])
            if not isinstance(items, list) or len(items) != len(texts):
                return {}
            return {i: items[i]['text'] for i in range(len(texts))}

        endpoint = urljoin(self.api_host or self.default_api_host, self.endpoint.get('translate'))
        return self.get_result(endpoint, json.dumps(payload), headers, method='POST',
            callback=_parse_batch)


class DeeplProTranslate(DeeplTranslate):
    name = 'DeepL(Pro)'
    alias = 'DeepL (Pro)'
    endpoint = {
        'translate': 'https://api.deepl.com/v2/translate',
        'usage': 'https://api.deepl.com/v2/usage',
    }


class DeeplFreeTranslate(Base):
    name = 'DeepL(Free)'
    alias = 'DeepL (Free)'
    lang_codes = Base.load_lang_codes(deepl)
    endpoint = 'https://www2.deepl.com/jsonrpc?client=chrome-extension,1.5.1'
    need_api_key = False
    placeholder = DeeplTranslate.placeholder

    concurrency_limit = 1
    request_interval = 1.0

    headers = {
        'Accept': '*/*',
        'Accept-Encoding': 'gzip, deflate',
        'Accept-Language': 'en-US,en;q=0.9',
        'Authorization': 'None',
        'Authority': 'www2.deepl.com',
        'Content-Type': 'application/json; charset=utf-8',
        'User-Agent': 'DeepLBrowserExtension/1.5.1 Mozilla/5.0 (Macintosh; '
                      'Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, '
                      'like Gecko) Chrome/114.0.0.0 Safari/537.36',
        'Origin': 'chrome-extension://cofdbpoegempjloogbagkncekinflcnj',
        'Referer': 'https://www.deepl.com/',
    }

    def _vars(self, text):
        # t.forEach((e => r += (e.match(/[i]/g) || []).length)),
        # a.timestamp = o - o % r + r;
        uid = random.randint(1000000000, 9999999999)
        count_i = text.count('i')
        ts = int(time.time() * 1000)
        if count_i > 0:
            count_i += 1
            ts = ts - ts % count_i + count_i
        return uid, ts

    def _data(self, text):
        regional_variant = {}
        target_lang = self._get_target_code()
        if '-' in target_lang:
            portions = target_lang.split('-')
            variant = '-'.join([portions[0].lower(), portions[1]])
            regional_variant['regionalVariant'] = variant
            target_lang = portions[0]
        uid, ts = self._vars(text)

        data = json.dumps({
            'jsonrpc': '2.0',
            'method': 'LMT_handle_texts',
            'params': {
                'commonJobParams': regional_variant,
                'texts': [{'text': text}],
                'splitting': 'newlines',
                'lang': {
                    'source_lang_user_selected': self._get_source_code(),
                    'target_lang': target_lang,
                },
                'timestamp': ts
            },
            'id': uid
        }, separators=',:')

        # ((e, t) => e = (t.id + 3) % 13 == 0 || (t.id + 5) % 29 == 0
        # ? e.replace('"method":"', '"method" : "')
        # : e.replace('"method":"', '"method": "'))
        if (uid + 3) % 13 == 0 or (uid + 5) % 29 == 0:
            return data.replace('"method":"', '"method" : "')
        return data.replace('"method":"', '"method": "')

    def translate(self, text):
        return self.get_result(
            self.endpoint, self._data(text), self.headers, method='POST',
            callback=lambda r: json.loads(r)['result']['texts'][0]['text'])
