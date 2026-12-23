import builtins
import json
import logging
import unittest
from unittest.mock import patch

with patch.object(builtins, 'default_log', logging.getLogger(__name__), create=True), \
        patch.object(builtins, '_', lambda text: text, create=True):
    from ebook_translator.engines.chatgpt import AzureChatgptTranslate, ChatgptTranslate


def sent_model(translator):
    translator.set_source_code('en')
    translator.set_target_code('es')
    with patch.object(translator, 'get_result') as get_result:
        translator.translate('Hello')
    return json.loads(get_result.call_args.args[1]).get('model')


class ChatgptTranslatorModelTest(unittest.TestCase):
    def test_default_model_is_listed(self):
        translator = ChatgptTranslate({'api_keys': ['test-key']})
        self.assertEqual(sent_model(translator), 'gpt-5.6-terra')
        self.assertIn(translator.model, translator.models)

    def test_configured_model_is_used(self):
        translator = ChatgptTranslate({'api_keys': ['test-key'], 'model': 'other-model'})
        self.assertEqual(sent_model(translator), 'other-model')

    def test_empty_model_falls_back_to_default(self):
        translator = ChatgptTranslate({'api_keys': ['test-key'], 'model': ''})
        self.assertEqual(sent_model(translator), 'gpt-5.6-terra')

    def test_azure_sends_no_model_unless_configured(self):
        self.assertIsNone(sent_model(AzureChatgptTranslate({'api_keys': ['test-key']})))


if __name__ == '__main__':
    unittest.main()
