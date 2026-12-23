#!/usr/bin/env python3
# -*- coding:utf-8 -*-
import os
from urlopener import UrlOpener

class Base:
    name = None
    alias = None
    is_ai = False
    models = []
    supports_batch = False
    batch_max_items = 10
    batch_max_chars = 3000
    lang_codes = {}
    endpoint = None
    need_api_key = True
    default_api_host = ''
    api_key_hint = _('API Key')
    api_key_pattern = r'^[^\s]+$'
    separator = '\n\n'
    placeholder = ('{{{{id_{}}}}}', r'({{\s*)+id\s*_\s*{}\s*(\s*}})+')
    using_tip = None

    concurrency_limit = 0
    request_interval = 0.0
    request_attempt = 3
    request_timeout = 10.0
    max_error_count = 10
    max_len_per_request = 3000

    def __init__(self, config=None):
        self.source_lang = None #语种显示的名字
        self.target_lang = None
        self.source_code = None #语种代码
        self.target_code = None
        self.proxy_uri = None
        self.search_paths = []

        self.merge_enabled = False

        self.set_config(config)

    @classmethod
    def load_lang_codes(cls, codes):
        if not ('source' in codes or 'target' in codes):
            codes = {'source': codes, 'target': codes}
        return codes

    @classmethod
    def get_source_code(cls, lang):
        source_codes = cls.lang_codes.get('source', {}).values()
        return lang if lang in source_codes else 'auto'

    @classmethod
    def get_target_code(cls, lang):
        target_codes = cls.lang_codes.get('target', {}).values()
        return lang if lang in target_codes else 'en'

    #设置源语种代码
    def set_source_code(self, code):
        for name, scode in self.lang_codes.get('source', {}).items():
            if scode == code:
                self.source_code = scode
                self.source_lang = name
                break
        else:
            self.source_code = 'auto'
            self.source_lang = ''

    def set_target_code(self, code):
        for name, tcode in self.lang_codes.get('target', {}).items():
            if tcode == code:
                self.target_code = tcode
                self.target_lang = name
                break
        else:
            self.target_code = 'en'
            self.target_lang = 'English'

    @staticmethod
    def _extract_api_key(config):
        if not config:
            return ''
        key = config.get('api_key', '')
        if key:
            return str(key).strip()
        # 兼容旧版本数据库中以列表保存的 api_keys，仅取首个非空值
        old_keys = config.get('api_keys')
        if isinstance(old_keys, list):
            for item in old_keys:
                if item and str(item).strip():
                    return str(item).strip()
        elif isinstance(old_keys, str):
            return old_keys.strip()
        return ''

    def set_config(self, config=None):
        self.config = config or {}
        self.api_key = self._extract_api_key(self.config) if self.need_api_key else ''
        self.api_host = self.config.get('api_host', '') or self.default_api_host
        self.model = self.config.get('model', '')

        concurrency_limit = self.config.get('concurrency_limit')
        if concurrency_limit is not None:
            self.concurrency_limit = int(concurrency_limit)
        request_interval = self.config.get('request_interval')
        if request_interval is not None:
            self.request_interval = request_interval
        request_attempt = self.config.get('request_attempt')
        if request_attempt is not None:
            self.request_attempt = int(request_attempt)
        request_timeout = self.config.get('request_timeout')
        if request_timeout is not None:
            self.request_timeout = request_timeout
        max_error_count = self.config.get('max_error_count')
        if max_error_count is not None:
            self.max_error_count = max_error_count

    @classmethod
    def api_key_error_message(cls):
        return _('A correct key format "{}" is required.') \
            .format(cls.api_key_hint)

    def set_search_paths(self, paths):
        self.search_paths = paths

    def get_external_program(self, name, paths=[]):
        for path in paths + self.search_paths:
            if not path.endswith('%s%s' % (os.path.sep, name)):
                path = os.path.join(path, name)
            if os.path.isfile(path):
                return path
        return None

    def set_endpoint(self, endpoint):
        self.endpoint = endpoint

    def set_merge_enabled(self, enable):
        self.merge_enabled = enable

    def set_source_lang(self, source_lang):
        self.source_lang = source_lang or ''

    def set_target_lang(self, target_lang):
        self.target_lang = target_lang or ''

    def get_target_lang(self):
        return self.target_lang

    def set_proxy(self, proxy):
        if isinstance(proxy, list) and len(proxy) == 2:
            self.proxy_uri = '%s:%s' % tuple(proxy)
            if not self.proxy_uri.startswith('http'):
                self.proxy_uri = 'http://%s' % self.proxy_uri

    def set_concurrency_limit(self, limit):
        self.concurrency_limit = limit

    def set_request_attempt(self, limit):
        self.request_attempt = limit

    def set_request_interval(self, seconds):
        self.request_interval = seconds

    def set_request_timeout(self, seconds):
        self.request_timeout = seconds

    def _get_source_code(self):
        return self.source_code

    def _get_target_code(self):
        return self.target_code

    def _is_auto_lang(self):
        return self._get_source_code() in ('auto', '')

    def get_result(self, url, data=None, headers=None, method='GET',
                   stream=False, silence=False, callback=None):
        br = UrlOpener(headers=headers, timeout=self.request_timeout)
        resp = br.open(url, data=data, method=method, stream=stream)
        if resp.status_code == 200:
            text = []
            if stream:
                for line in resp.iter_content(chunk_size=None):
                    text.append(line if isinstance(line, str) else line.decode('utf-8'))
                text = ''.join(text)
            else:
                text = resp.text

            try:
                return callback(text) if callback else text
            finally:
                resp.close()
        elif silence:
            return None
        else:
            raise Exception(f'get translation result failed: {UrlOpener.CodeMap(resp.status_code)}')

    def get_usage(self):
        return None

    def translate(self, text):
        raise NotImplementedError()

    def translate_with_context(self, text, context=None):
        return self.translate(text)

    def translate_batch(self, texts, context=None):
        raise NotImplementedError()
