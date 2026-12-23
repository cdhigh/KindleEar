from .google import (
    GoogleFreeTranslate, GoogleBasicTranslate, GoogleBasicTranslateADC,
    GoogleAdvancedTranslate)
from .ai import (
    AiTranslate, LEGACY_ENGINE_MAP, get_ai_translate_engines,
    normalize_ai_html_tags, parse_seg_batch_response)
from .deepl import DeeplTranslate, DeeplProTranslate, DeeplFreeTranslate
from .youdao import YoudaoTranslate
from .baidu import BaiduTranslate
from .microsoft import MicrosoftEdgeTranslate

_free_translate_engines = (MicrosoftEdgeTranslate, GoogleFreeTranslate)
_other_translate_engines = (DeeplTranslate, DeeplProTranslate, DeeplFreeTranslate,
    YoudaoTranslate, BaiduTranslate)


def get_builtin_translate_engines():
    return _free_translate_engines + get_ai_translate_engines() + _other_translate_engines


builtin_translate_engines = get_builtin_translate_engines()
