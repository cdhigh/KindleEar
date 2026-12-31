import json
from urllib.parse import urljoin, urlencode
from .languages import microsoft
from .base import Base

#Edge浏览器内置翻译使用的接口，不需要token，请求体为字符串数组
class MicrosoftEdgeTranslate(Base):
    name = 'MicrosoftEdge(Free)'
    alias = 'Microsoft Edge (Free)'
    supports_batch = True
    batch_max_items = 25
    batch_max_chars = 4000
    lang_codes = Base.load_lang_codes(microsoft)
    default_api_host = 'https://edge.microsoft.com'
    endpoint = '/translate/translatetext'
    need_api_key = False

    def _normalized_endpoint(self):
        query = {'to': self._get_target_code()}
        if not self._is_auto_lang():
            query['from'] = self._get_source_code()
        endpoint = urljoin(self.default_api_host, self.endpoint)
        return f'{endpoint}?{urlencode(query)}'

    def translate(self, text):
        headers = {'Content-Type': 'application/json'}
        data = json.dumps([text])

        return self.get_result(
            self._normalized_endpoint(), data, headers, method='POST',
            callback=lambda r: json.loads(r)[0]['translations'][0]['text'])

    def translate_batch(self, texts, context=None):
        if not texts:
            return {}
        headers = {'Content-Type': 'application/json'}
        data = json.dumps(texts)

        def _parse_batch(resp_text):
            items = json.loads(resp_text)
            if not isinstance(items, list) or len(items) != len(texts):
                return {}
            return {i: items[i]['translations'][0]['text'] for i in range(len(texts))}

        return self.get_result(
            self._normalized_endpoint(), data, headers, method='POST',
            callback=_parse_batch)
