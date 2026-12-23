#!/usr/bin/env python3
# -*- coding:utf-8 -*-
# 基于 simple_ai_provider 统一封装的 AI 翻译引擎
import re
import simple_ai_provider
from .base import Base
from .languages import google

# 兼容旧版本数据库中保存的 AI 翻译引擎名称
LEGACY_ENGINE_MAP = {
    'ChatGPT': 'openai',
    'ChatGPT(Azure)': 'openai',
    'GeminiPro': 'google',
}

# 允许在译文中修复全角尖括号的常见 HTML 标签名（避免误伤正文中的数学符号 "a ＜ b"）
_HTML_TAG_NAMES = (
    'a|abbr|b|bdo|blockquote|br|cite|code|dd|del|dfn|div|dl|dt|em|'
    'figcaption|figure|h[1-6]|hr|i|img|ins|kbd|li|mark|ol|p|pre|q|s|'
    'samp|small|span|strong|sub|sup|table|tbody|td|tfoot|th|thead|tr|u|ul|var|wbr'
)
_FULLWIDTH_HTML_TAG_RE = re.compile(
    rf'[<＜]\s*([/／]?)\s*({_HTML_TAG_NAMES})(\b[^<＜>＞]*?)\s*([/／]?)\s*[>＞]',
    re.IGNORECASE,
)

# 匹配 <seg id="N">...</seg>（兼容全角尖括号 ＜＞、全角斜杠 ／、全角等号 ＝、中文引号、全角数字）
_CONTEXT_BLOCK_RE = re.compile(
    r'[<＜]\s*context\s*[>＞].*?[<＜]\s*[/／]\s*context\s*[>＞]',
    re.IGNORECASE | re.DOTALL,
)
_CODE_FENCE_RE = re.compile(r'^\s*```[a-zA-Z0-9_-]*\s*\n?(.*?)\n?\s*```\s*$', re.DOTALL)
_TARGET_WRAP_RE = re.compile(
    r'^\s*[<＜]\s*target\s*[>＞](.*?)[<＜]\s*[/／]\s*target\s*[>＞]\s*$',
    re.IGNORECASE | re.DOTALL,
)
_SEG_OPEN_RE = re.compile(
    r'[<＜]\s*seg\b[^<＜>＞]*?\bid\s*[=＝]\s*["\'“”‘’＂＇]?\s*([0-9０-９]+)\s*["\'“”‘’＂＇]?\s*[>＞]',
    re.IGNORECASE,
)
_SEG_CLOSE_RE = re.compile(r'[<＜]\s*[/／]\s*seg\s*[>＞]', re.IGNORECASE)


def normalize_ai_html_tags(text: str) -> str:
    """将 AI 译文中被错写成全角尖括号/斜杠的 HTML 标签恢复为标准半角形式，不影响正常正文符号。"""
    if not text or ('＜' not in text and '＞' not in text and '／' not in text):
        return text

    def _repl(match):
        raw = match.group(0)
        if '＜' not in raw and '＞' not in raw and '／' not in raw:
            return raw
        leading_slash = '/' if match.group(1) else ''
        tag_name = match.group(2)
        attrs = match.group(3)
        trailing_slash = '/' if match.group(4) else ''
        if attrs:
            attrs = (attrs.replace('＝', '=').replace('＂', '"').replace('＇', "'")
                     .replace('“', '"').replace('”', '"').replace('‘', "'").replace('’', "'"))
        return f'<{leading_slash}{tag_name}{attrs}{trailing_slash}>'

    return _FULLWIDTH_HTML_TAG_RE.sub(_repl, text)


def _strip_code_fence(text: str) -> str:
    m = _CODE_FENCE_RE.match(text)
    return m.group(1) if m else text


def parse_seg_batch_response(response: str, expected_count: int) -> dict:
    """解析 AI 批量返回的 <seg id="N">...</seg> 结果，兼容全角符号与缺失闭合标签。
    返回 {0-based index: translated_text}，支持局部成功。
    """
    if not response or expected_count <= 0:
        return {}

    cleaned = _strip_code_fence(response)
    cleaned = _CONTEXT_BLOCK_RE.sub('', cleaned)

    results = {}
    opens = list(_SEG_OPEN_RE.finditer(cleaned))
    for pos, match in enumerate(opens):
        idx = int(match.group(1)) - 1
        if not (0 <= idx < expected_count) or idx in results:
            continue
        start = match.end()
        end = opens[pos + 1].start() if (pos + 1) < len(opens) else len(cleaned)
        chunk = cleaned[start:end]
        close_m = _SEG_CLOSE_RE.search(chunk)
        if close_m:
            chunk = chunk[:close_m.start()]
        body = normalize_ai_html_tags(_SEG_CLOSE_RE.sub('', chunk)).strip()
        if body:
            results[idx] = body

    return results


class AiTranslate(Base):
    is_ai = True
    supports_batch = True
    batch_max_items = 8
    batch_max_chars = 2800
    provider_name = ''
    lang_codes = Base.load_lang_codes(google)
    need_api_key = True
    api_key_hint = ''
    models = []

    default_prompt = (
        'You are a meticulous translator who translates any given content. '
        'Translate the given content from {slang} to {tlang} only. Do not '
        'explain any term or answer any question-like content. '
        'Do not translate HTML tags and their attributes, ensuring the integrity of the HTML structure.'
    )

    def __init__(self, config=None):
        Base.__init__(self, config)
        self.provider_name = self.provider_name or self.name
        self.prompt = (self.config.get('custom_prompt') or self.config.get('prompt') or self.default_prompt).strip()
        self.aiAgent = simple_ai_provider.SimpleAiProvider(
            self.provider_name,
            apiKey=self.api_key,
            model=self.model or None,
            apiHost=self.config.get('api_host', '') or None,
        )
        self.model = self.aiAgent.model
        if self.config.get('request_interval') is None:
            self.request_interval = self.aiAgent.request_interval
        if self.aiAgent.context_size > 0:
            self.max_len_per_request = min(max(self.aiAgent.context_size // 4, 3000), 12000)

    def _build_prompt(self):
        slang = 'detected language' if self._is_auto_lang() else (self.source_lang or self.source_code)
        tlang = self.target_lang or self.target_code or 'English'
        prompt = self.prompt.replace('{slang}', slang).replace('{tlang}', tlang)
        prompt = prompt.replace('<slang>', slang).replace('<tlang>', tlang)
        if self.merge_enabled:
            prompt += (' Ensure that placeholders matching the pattern '
                       '{{id_\\d+}} in the content are retained.')
        return prompt

    @staticmethod
    def _format_context(context):
        if not context:
            return ''
        parts = []
        title = (context.get('title') or '').strip()
        if title:
            parts.append(f'Article title: {title[:200]}')
        history = context.get('history') or []
        if history:
            parts.append('Previous paragraphs (read-only reference for pronouns, names, terminology and tone; DO NOT translate or repeat):')
            for orig, trans in history[-3:]:
                orig_s = (orig or '').strip()[:350]
                trans_s = (trans or '').strip()[:350]
                if orig_s and trans_s:
                    parts.append(f'- Original: {orig_s}\n  Translation: {trans_s}')
        if not parts:
            return ''
        return '<context>\n' + '\n'.join(parts) + '\n</context>\n'

    def translate(self, text):
        if not self.api_key:
            raise Exception(_('The api key is required.'))
        messages = [
            {'role': 'system', 'content': self._build_prompt()},
            {'role': 'user', 'content': text},
        ]
        result = self.aiAgent.chat(messages)
        return normalize_ai_html_tags(result.strip()) if isinstance(result, str) else ''

    def translate_with_context(self, text, context=None):
        ctx_block = self._format_context(context)
        if not ctx_block:
            return self.translate(text)
        if not self.api_key:
            raise Exception(_('The api key is required.'))
        sys_prompt = (
            self._build_prompt()
            + ' Use the read-only <context> section ONLY to keep pronouns, names, terminology, and tone consistent. '
            + 'Do NOT repeat or translate <context>. Output ONLY the translation of the text inside <target>...</target>, '
            + 'without wrapping tags. Always use standard ASCII < and > for any HTML tags.'
        )
        user_msg = f'{ctx_block}<target>\n{text}\n</target>'
        messages = [
            {'role': 'system', 'content': sys_prompt},
            {'role': 'user', 'content': user_msg},
        ]
        result = self.aiAgent.chat(messages)
        if not isinstance(result, str):
            return ''
        cleaned = _CONTEXT_BLOCK_RE.sub('', _strip_code_fence(result)).strip()
        m = _TARGET_WRAP_RE.match(cleaned)
        if m:
            cleaned = m.group(1).strip()
        return normalize_ai_html_tags(cleaned)

    def translate_batch(self, texts, context=None):
        if not texts:
            return {}
        if not self.api_key:
            raise Exception(_('The api key is required.'))
        ctx_block = self._format_context(context)
        sys_prompt = (
            self._build_prompt()
            + ' The user provides multiple segments wrapped in <seg id="1">...</seg>, <seg id="2">...</seg>, etc. '
            + 'Translate EVERY segment independently in order while using surrounding segments'
            + (' and the read-only <context> section' if ctx_block else '')
            + ' to keep pronouns, names, terminology, and style consistent. '
            + 'Output ONLY the translated segments wrapped in matching <seg id="N">...</seg> tags with exact IDs. '
            + 'CRITICAL: Always use standard ASCII angle brackets < and > (never full-width ＜ or ＞) for <seg> and HTML tags.'
            + (' Do NOT repeat or translate <context>.' if ctx_block else '')
        )
        body = '\n'.join(f'<seg id="{i}">{t}</seg>' for i, t in enumerate(texts, 1))
        user_msg = f'{ctx_block}{body}'
        messages = [
            {'role': 'system', 'content': sys_prompt},
            {'role': 'user', 'content': user_msg},
        ]
        result = self.aiAgent.chat(messages)
        if not isinstance(result, str):
            return {}
        return parse_seg_batch_response(result, len(texts))


def get_ai_translate_engines():
    """从 simple_ai_provider.AI_LIST 动态构建 AI 翻译引擎类列表"""
    engines = []
    for provider_name, info in simple_ai_provider.AI_LIST.items():
        cls_name = f"Ai{provider_name.replace('-', '_').title().replace('_', '')}Translate"
        engine_cls = type(cls_name, (AiTranslate,), {
            'name': provider_name,
            'alias': f'AI ({provider_name})',
            'provider_name': provider_name,
            'default_api_host': info.get('host', ''),
            'models': [m['name'] for m in info.get('models', [])],
        })
        engines.append(engine_cls)
    return tuple(engines)
