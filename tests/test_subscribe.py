#!/usr/bin/env python3
# -*- coding:utf-8 -*-
import io
from test_base import *
from application.back_end.db_models import *
from recipe_helper import GenerateRecipeSource

class SubscribeTestCase(BaseTestCase):
    login_required = 'admin'

    def setUp(self):
        super().setUp()
        #测试数据库跨次运行会保留数据，先清理本模块用到的数据，保证用例可重复运行
        Recipe.delete().execute()
        BookedRecipe.delete().execute()
        LastDelivered.delete().execute()

    def test_my_page(self):
        resp = self.client.get('/my')
        self.assertEqual(resp.status_code, 200)
        data = resp.text
        self.assertTrue(('Custom RSS' in data) and ('Subscribed' in data))

    def test_web_custom_rss(self):
        resp = self.client.post('/my', data={'rss_title': 'bbc', 'url': '', 'fulltext': False})
        self.assertEqual(resp.status_code, 302)
        
        resp = self.client.post('/my', data={'rss_title': 'bbc', 'url': 'www.g.com', 'fulltext': False}, follow_redirects=True)
        self.assertEqual(resp.status_code, 200)
        data = resp.text
        self.assertTrue(('bbc' in data) and ('www.g.com' in data))

    def test_ajax_custom_rss(self):
        data = {'title': 'bbc', 'url': 'www.gg.com', 'fulltext': False, 'recipeId': '', 'fromsharedlibrary': ''}
        resp = self.client.post('/customrss/add', data=data)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json['status'], 'ok')
        self.assertEqual(resp.json['url'], 'https://www.gg.com')
        bbc_id = resp.json['id']
        self.assertIsNotNone(bbc_id)

        data = {'title': 'bbc', 'url': 'www.gg.com', 'fulltext': False, 'recipeId': '', 'fromsharedlibrary': '1'}
        resp = self.client.post('/customrss/add', data=data)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json['status'], 'Duplicated subscription!')

        data = {'title': 'bbc', 'url': 'www.gg.com', 'fulltext': False, 'recipeId': '', 'fromsharedlibrary': '1'}
        resp = self.client.post('/customrss/add', data=data)
        self.assertEqual(resp.status_code, 200)

        data = {'title': 'bbc', 'url': '', 'fulltext': False, 'recipeId': 'builtin:am730', 'fromsharedlibrary': ''}
        resp = self.client.post('/customrss/add', data=data)
        self.assertEqual(resp.status_code, 200)
        #depends if local server is executing or not
        self.assertTrue(resp.json['status'] in ['The recipe does not exist.', 'Failed to fetch the recipe.'])

        resp = self.client.post('/customrss/delete', data={'id': bbc_id})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json['status'], 'ok')

        resp = self.client.post('/customrss/delete', data={'id': bbc_id})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json['status'], 'The Rss does not exist.')

    def test_ajax_recipe(self):
        resp = self.client.post('/recipe/subscribe', data={'id': 'builtin:111am730', 'separated': False})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json['status'], 'The recipe does not exist.')
        resp = self.client.post('/recipe/subscribe', data={'id': 'upload:111am730', 'separated': False})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json['status'], 'The recipe does not exist.')
        
        resp = self.client.post('/recipe/subscribe', data={'id': 'builtin:am730', 'separated': False})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json['status'], 'ok')
        self.assertEqual(resp.json['title'], 'AM730')
        recipe = BookedRecipe.get_or_none(BookedRecipe.recipe_id=='builtin:am730')
        self.assertEqual(recipe.title, 'AM730')

        resp = self.client.post('/recipe/subscribe', data={'id': 'builtin:am730', 'separated': True})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json['status'], 'ok')
        self.assertEqual(resp.json['title'], 'AM730')
        recipe = BookedRecipe.get_or_none(BookedRecipe.recipe_id=='builtin:am730')
        self.assertEqual(recipe.separated, True)

        resp = self.client.post('/recipe/schedule', data={'id': 'builtin:am730', 'type': 'weekday', 'days': '2,3', 'times': '5,15'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json['status'], 'ok')
        self.assertEqual(resp.json['send_days'], {'type': 'weekday', 'days': [2, 3]})
        self.assertEqual(resp.json['send_times'], [5, 15])
        recipe = BookedRecipe.get_or_none(BookedRecipe.recipe_id=='builtin:am730')
        self.assertEqual(recipe.send_days, {'type': 'weekday', 'days': [2, 3]})
        self.assertEqual(recipe.send_times, [5, 15])

        resp = self.client.post('/recipe/unsubscribe', data={'id': 'builtin:am730'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json['status'], 'ok')
        self.assertEqual(resp.json['title'], 'AM730')
        recipe = BookedRecipe.get_or_none(BookedRecipe.recipe_id=='builtin:am730')
        self.assertEqual(recipe, None)

        resp = self.client.post('/recipe/schedule', data={'id': 'builtin:am730', 'Wednesday': 1, 'Thursday': 1, '5': 1, '15': 1})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json['status'], 'This recipe has not been subscribed to yet.')
        
        resp = self.client.post('/recipe/delete', data={'id': 'builtin:am730'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json['status'], 'You can only delete the uploaded recipe.')
        
        resp = self.client.post('/recipe/unknown', data={'id': 'builtin:am730'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json['status'], 'Unknown command: unknown')

    def test_upload_recipe(self):
        data = {'file': (io.BytesIO(b'sldfsdfjlksx'), 'test.recipe')}
        resp = self.client.post('/recipe/upload', data=data, follow_redirects=True, content_type='multipart/form-data')
        self.assertIn('Can not read uploaded file, Error:', resp.json['status'])

        data = {'recipe_file': (io.BytesIO('非法'.encode('gbk')), 'test.recipe')}
        resp = self.client.post('/recipe/upload', data=data, follow_redirects=True, content_type='multipart/form-data')
        self.assertIn('Failed to decode the recipe.', resp.json['status'])

        data = {'recipe_file': (io.BytesIO(b'dfljdflsdjfljsdfdsfdf'), 'test.recipe')}
        resp = self.client.post('/recipe/upload', data=data, follow_redirects=True, content_type='multipart/form-data')
        self.assertIn('Failed to save the recipe.', resp.json['status'])

        feeds = ['http://www.g.com', 'https://www.x.com']
        user = KeUser.get_or_none(KeUser.name == 'admin')
        src = GenerateRecipeSource('mytest', feeds, user)
        data = {'recipe_file': (io.BytesIO(src.encode('utf-8')), 'test.recipe')}
        resp = self.client.post('/recipe/upload', data=data, follow_redirects=True, content_type='multipart/form-data')
        self.assertEqual(resp.json['status'], 'ok')
        self.assertEqual(resp.json['title'], 'mytest')
        upload_id = resp.json['id']
        self.assertIsNotNone(upload_id)

        resp = self.client.get('/viewsrc/{}'.format(upload_id.replace(':', '__')))
        self.assertEqual(resp.status_code, 200)
        self.assertIn('class UserRecipe', resp.text)

        resp = self.client.post('/recipe/delete', data={'id': upload_id})
        self.assertEqual(resp.json['status'], 'ok')
    
    def test_recipe_login_info(self):
        resp = self.client.post('/recipelogininfo', data={'id': 'builtin:am730', 'account': '', 'password': ''})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json['status'], 'The recipe does not exist.')

        resp = self.client.post('/recipe/subscribe', data={'id': 'builtin:am730', 'separated': False})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json['status'], 'ok')
        
        resp = self.client.post('/recipelogininfo', data={'id': 'builtin:am730', 'account': '1', 'password': '1'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json['status'], 'ok')
        
        resp = self.client.post('/recipelogininfo', data={'id': 'builtin:am730', 'account': '', 'password': ''})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json['status'], 'ok')
    
    def test_recipe_viewsrc(self):
        resp = self.client.get('/viewsrc/builtin__am730')
        self.assertEqual(resp.status_code, 200)
        self.assertIn('class AM730(BasicNewsRecipe):', resp.text)

    def test_summarizer_custom_model_and_endpoint(self):
        from simple_ai_provider import SimpleAiProvider, AI_LIST
        self.assertIn('deepseek', AI_LIST)
        self.assertEqual(AI_LIST['deepseek']['models'][0]['name'], 'deepseek-flash')
        self.assertEqual(SimpleAiProvider.build_api_url('https://api.deepseek.com'), 'https://api.deepseek.com/v1/chat/completions')
        self.assertEqual(SimpleAiProvider.build_api_url('https://api.siliconflow.cn/v1'), 'https://api.siliconflow.cn/v1/chat/completions')
        self.assertEqual(SimpleAiProvider.build_api_url('https://api.perplexity.ai/chat/completions'), 'https://api.perplexity.ai/chat/completions')
        self.assertEqual(SimpleAiProvider.build_api_url('https://xxx.openai.azure.com/openai/deployments/{model}/chat/completions?api-version=2024-02-15', model='gpt-4o'), 'https://xxx.openai.azure.com/openai/deployments/gpt-4o/chat/completions?api-version=2024-02-15')

        user = KeUser.get_or_none(KeUser.name == 'admin')
        recipe = Recipe.create(user=user.name, title='TestRecipe', type_='custom', url='https://test.com', is_active=True)
        resp = self.client.get(f'/summarizer/custom__{recipe.id}')
        self.assertEqual(resp.status_code, 200)
        self.assertIn('summarizer_custom_model', resp.text)
        self.assertIn('Endpoint', resp.text)

        post_data = {
            'enable': '1', 'engine': 'openai', 'model': '__custom__', 'custom_model': 'deepseek-chat',
            'api_host': 'https://api.deepseek.com', 'api_key': 'sk-test'
        }
        resp = self.client.post(f'/summarizer/custom__{recipe.id}', data=post_data)
        self.assertEqual(resp.status_code, 200)
        saved_recipe = Recipe.get_by_id(recipe.id)
        self.assertEqual(saved_recipe.summarizer.get('model'), 'deepseek-chat')
        self.assertEqual(saved_recipe.summarizer.get('api_host'), 'https://api.deepseek.com')

    def test_cross_user_isolation(self):
        from application.view.login import CreateAccountIfNotExist
        with self.app.app_context():
            CreateAccountIfNotExist('alice', 'alice123')
            CreateAccountIfNotExist('bob', 'bob123')
        user_alice = KeUser.get_or_none(KeUser.name == 'alice')
        user_bob = KeUser.get_or_none(KeUser.name == 'bob')

        alice_rss = Recipe.create(user='alice', title='AliceRSS', type_='custom', url='https://alice.com')
        alice_recipe = Recipe.create(user='alice', title='AliceRecipe', type_='upload', src='ALICE_SECRET_CODE')
        alice_booked = BookedRecipe.create(user='alice', recipe_id='builtin:economist', title='The Economist', 
            description='Economic news', account='alice_acc', password='alice_pwd', separated=False)

        # Log in as bob (ordinary user)
        self.client.post('/login', data={'username': 'bob', 'password': 'bob123'})

        # 1. Bob attempts to view Alice's uploaded recipe source
        resp = self.client.get(f'/viewsrc/upload__{alice_recipe.id}')
        self.assertNotIn('ALICE_SECRET_CODE', resp.text)
        self.assertIn('The recipe does not exist', resp.text)

        # 2. Bob attempts to delete Alice's custom RSS
        resp = self.client.post('/customrss/delete', data={'id': f'custom:{alice_rss.id}'})
        self.assertIn('does not exist', resp.json.get('status', ''))
        self.assertIsNotNone(Recipe.get_by_id_or_none(alice_rss.id))

        # 3. Bob attempts to delete Alice's uploaded recipe
        resp = self.client.post('/recipe/delete', data={'id': f'upload:{alice_recipe.id}', 'force': '1'})
        self.assertIn('does not exist', resp.json.get('status', ''))
        self.assertIsNotNone(Recipe.get_by_id_or_none(alice_recipe.id))

        # 4. Bob attempts to subscribe to Alice's uploaded recipe
        resp = self.client.post('/recipe/subscribe', data={'id': f'upload:{alice_recipe.id}'})
        self.assertIn('does not exist', resp.json.get('status', ''))

        # 5. Bob attempts to overwrite Alice's recipe login info
        resp = self.client.post('/recipelogininfo', data={'id': 'builtin:economist', 'account': 'bob_acc', 'password': 'bob_pwd'})
        refreshed_alice_booked = BookedRecipe.get_by_id(alice_booked.id)
        self.assertEqual(refreshed_alice_booked.account, 'alice_acc')

        # 6. Bob attempts to share Alice's recipe to shared library
        resp = self.client.post('/library', data={'id': f'upload:{alice_recipe.id}', 'category': 'News'})
        self.assertIn('does not exist', resp.json.get('status', ''))

        # 7. Bob attempts to modify Alice's custom RSS translator settings
        resp = self.client.post(f'/translator/custom__{alice_rss.id}', data={'engine': 'google'})
        self.assertIn('The recipe does not exist', resp.text)

        # Clean up
        alice_rss.delete_instance()
        alice_recipe.delete_instance()
        alice_booked.delete_instance()
        user_alice.delete_instance()
        user_bob.delete_instance()
        self.client.post('/login', data={'username': 'admin', 'password': 'admin'})

    def test_recipe_upload_permission(self):
        from application.view.login import CreateAccountIfNotExist
        # 创建普通用户 testuser
        KeUser.delete().where(KeUser.name == 'testuser').execute()
        with self.app.app_context():
            CreateAccountIfNotExist('testuser', 'testuser123', 'test@example.com', allow_recipe_upload=False)
        user_test = KeUser.get_or_none(KeUser.name == 'testuser')
        self.assertIsNotNone(user_test)
        self.assertFalse(user_test.can_upload_recipe())

        # 切换到普通用户登录
        self.client.post('/login', data={'username': 'testuser', 'password': 'testuser123'})

        # 尝试上传 recipe，应当被权限拦截
        feeds = ['http://www.g.com']
        src = GenerateRecipeSource('non_admin_test', feeds, user_test)
        data = {'recipe_file': (io.BytesIO(src.encode('utf-8')), 'test.recipe')}
        resp = self.client.post('/recipe/upload', data=data, follow_redirects=True, content_type='multipart/form-data')
        self.assertEqual(resp.json.get('status'), 'You do not have sufficient privileges.')

        # 管理员为 testuser 开启上传权限
        user_test.set_cfg('allow_recipe_upload', True)
        user_test.save()

        # 重新上传，此时应当成功
        data = {'recipe_file': (io.BytesIO(src.encode('utf-8')), 'test.recipe')}
        resp = self.client.post('/recipe/upload', data=data, follow_redirects=True, content_type='multipart/form-data')
        self.assertEqual(resp.json.get('status'), 'ok')
        upload_id = resp.json.get('id')
        self.assertIsNotNone(upload_id)

        # 清理
        Recipe.delete().where(Recipe.user == 'testuser').execute()
        user_test.delete_instance()
        self.client.post('/login', data={'username': 'admin', 'password': 'admin'})

    def test_translator_unified_ai_provider_and_single_api_key(self):
        from unittest.mock import patch
        from simple_ai_provider import AI_LIST, SimpleAiProvider
        from ebook_translator import get_trans_engines, normalize_translator_params, HtmlTranslator

        # 1. 所有 simple_ai_provider.AI_LIST 服务商与模型均同步到翻译引擎列表
        engines = get_trans_engines()
        for provider_name, info in AI_LIST.items():
            self.assertIn(provider_name, engines)
            self.assertTrue(engines[provider_name]['is_ai'])
            self.assertTrue(engines[provider_name]['need_api_key'])
            self.assertEqual(engines[provider_name]['default_api_host'], info['host'])
            self.assertEqual(engines[provider_name]['models'], [m['name'] for m in info['models']])
        self.assertFalse(engines['MicrosoftEdge(Free)']['is_ai'])
        self.assertEqual(engines['MicrosoftEdge(Free)']['models'], [])
        self.assertNotIn('ChatGPT', engines)
        self.assertNotIn('GeminiPro', engines)

        # 2. 旧配置兼容（ChatGPT/GeminiPro 与 api_keys 列表）
        legacy = normalize_translator_params({'engine': 'ChatGPT', 'api_keys': ['sk-old-1', 'sk-old-2']})
        self.assertEqual(legacy['engine'], 'openai')
        self.assertEqual(legacy['api_key'], 'sk-old-1')
        legacy_gemini = normalize_translator_params({'engine': 'GeminiPro', 'api_keys': ['gm-key']})
        self.assertEqual(legacy_gemini['engine'], 'google')
        self.assertEqual(legacy_gemini['api_key'], 'gm-key')

        # 3. HtmlTranslator 通过 SimpleAiProvider 执行翻译并尊重选定 model 和自定义 endpoint
        with patch.object(SimpleAiProvider, 'chat', return_value='你好，世界') as mock_chat:
            tr = HtmlTranslator({
                'engine': 'openai',
                'model': 'gpt-5.4',
                'api_host': 'https://proxy.example/v1',
                'api_key': 'sk-single',
                'src_lang': 'en',
                'dst_lang': 'zh-CN',
                'request_interval': 0,
            })
            self.assertEqual(tr.translator.model, 'gpt-5.4')
            self.assertEqual(tr.translator.aiAgent.model, 'gpt-5.4')
            self.assertEqual(tr.translator.aiAgent.apiKey, 'sk-single')
            res = tr.translate_text('Hello, world')
            self.assertEqual(res['error'], '')
            self.assertEqual(res['translated'], '你好，世界')
            mock_chat.assert_called_once()
            sent_messages = mock_chat.call_args.args[0]
            self.assertEqual(sent_messages[0]['role'], 'system')
            self.assertIn('English', sent_messages[0]['content'])
            self.assertIn('Chinese (Simplified)', sent_messages[0]['content'])
            self.assertEqual(sent_messages[1], {'role': 'user', 'content': 'Hello, world'})

        # 4. Web 界面与保存/测试路由验证（单行 api_key、模型下拉、自定义模型）
        user = KeUser.get_or_none(KeUser.name == 'admin')
        recipe = Recipe.create(user=user.name, title='TransTestRecipe', type_='custom', url='https://trans.test', is_active=True)
        try:
            resp = self.client.get(f'/translator/custom__{recipe.id}')
            self.assertEqual(resp.status_code, 200)
            self.assertIn('id="translator_model"', resp.text)
            self.assertIn('id="translator_custom_model"', resp.text)
            self.assertIn('name="api_key"', resp.text)
            self.assertNotIn('name="api_keys"', resp.text)
            self.assertNotIn('api_keys_textarea', resp.text)

            # 缺少 api_key 时提示错误
            resp = self.client.post(f'/translator/custom__{recipe.id}', data={
                'enable': '1', 'engine': 'openai', 'model': 'gpt-5.4', 'api_key': '',
                'src_lang': '', 'dst_lang': 'zh-CN', 'position': 'below',
            })
            self.assertEqual(resp.status_code, 200)
            self.assertIn('The api key is required.', resp.text)

            # 保存自定义模型与单个 api_key
            resp = self.client.post(f'/translator/custom__{recipe.id}', data={
                'enable': '1', 'engine': 'deepseek', 'model': '__custom__', 'custom_model': 'deepseek-chat',
                'api_host': 'https://api.deepseek.com', 'api_key': 'sk-ds-key',
                'src_lang': 'en', 'dst_lang': 'zh-CN', 'position': 'below',
            })
            self.assertEqual(resp.status_code, 200)
            saved = Recipe.get_by_id(recipe.id).translator
            self.assertEqual(saved.get('engine'), 'deepseek')
            self.assertEqual(saved.get('model'), 'deepseek-chat')
            self.assertEqual(saved.get('api_key'), 'sk-ds-key')
            self.assertNotIn('api_keys', saved)

            # 测试翻译路由
            with patch.object(SimpleAiProvider, 'chat', return_value='测试译文'):
                resp = self.client.post(f'/translator/test/custom__{recipe.id}', data={'text': 'Test text'})
                self.assertEqual(resp.status_code, 200)
                self.assertEqual(resp.json.get('status'), 'ok')
                self.assertEqual(resp.json.get('text'), '测试译文')

            # 切换为免费非 AI 引擎时清空 model 与 api_key
            resp = self.client.post(f'/translator/custom__{recipe.id}', data={
                'enable': '1', 'engine': 'MicrosoftEdge(Free)', 'model': 'deepseek-chat',
                'api_host': 'https://api.deepseek.com', 'api_key': 'sk-ds-key',
                'src_lang': '', 'dst_lang': 'zh-Hans', 'position': 'below',
            })
            self.assertEqual(resp.status_code, 200)
            saved = Recipe.get_by_id(recipe.id).translator
            self.assertEqual(saved.get('engine'), 'MicrosoftEdge(Free)')
            self.assertEqual(saved.get('model'), '')
            self.assertEqual(saved.get('api_key'), '')
            self.assertEqual(saved.get('api_host'), '')
        finally:
            recipe.delete_instance()

    def test_translator_batch_context_fullwidth_and_fallback(self):
        import json
        from unittest.mock import patch
        from bs4 import BeautifulSoup
        from simple_ai_provider import SimpleAiProvider
        from ebook_translator import HtmlTranslator
        from ebook_translator.engines import (
            parse_seg_batch_response, normalize_ai_html_tags,
            MicrosoftEdgeTranslate, DeeplTranslate, GoogleFreeTranslate,
        )

        # 1. 全角尖括号/引号/数字/缺闭合标签/代码块/回显context 解析
        messy_resp = (
            "```xml\n"
            "＜context＞Article title: Ignore me＜／context＞\n"
            "好的，以下是翻译：\n"
            "＜seg id=“１”＞第一段包含＜u＞下划线＜／u＞和 x ＜ 5 且 y ＞ 3\n"
            "＜seg id＝2＞第二段译文＜／seg＞\n"
            "<seg id='3'>＜p＞第三段＜/p＞</seg>\n"
            "希望有帮助！\n"
            "```"
        )
        parsed = parse_seg_batch_response(messy_resp, 3)
        self.assertEqual(parsed[0], '第一段包含<u>下划线</u>和 x ＜ 5 且 y ＞ 3')
        self.assertEqual(parsed[1], '第二段译文')
        self.assertEqual(parsed[2], '<p>第三段</p>')
        self.assertEqual(normalize_ai_html_tags('＜a href=“https://a.com”＞链接＜／a＞'), '<a href="https://a.com">链接</a>')

        # 2. AI translate_soup：分批 + 滑动上下文 + 缺段局部补救
        html = (
            '<html><head><title>Space Mission</title></head><body>'
            '<p>Alice launched the rocket.</p>'
            '<p>She monitored the orbit.</p>'
            '<p>It reached Mars safely.</p>'
            '<p>They celebrated the success.</p>'
            '</body></html>'
        )
        soup = BeautifulSoup(html, 'html.parser')
        tr = HtmlTranslator({
            'engine': 'openai', 'model': 'gpt-6-luna', 'api_key': 'sk-test',
            'src_lang': 'en', 'dst_lang': 'zh-CN', 'request_interval': 0,
        })
        tr.translator.batch_max_items = 2  # 强制拆成 2 批（每批 2 段）

        calls = []
        def fake_chat(messages):
            calls.append(messages)
            user_msg = messages[-1]['content']
            if '<seg id="1">Alice' in user_msg:
                # 第 1 批故意漏掉 id=2，验证只补译第 2 段
                return '＜seg id="1"＞爱丽丝发射了火箭。＜/seg＞'
            if '<target>' in user_msg and 'She monitored' in user_msg:
                return '她监测了轨道。'
            if '<seg id="1">It reached' in user_msg:
                return '<seg id="1">它安全抵达了火星。</seg>\n<seg id="2">他们庆祝了成功。</seg>'
            return ''

        with patch.object(SimpleAiProvider, 'chat', side_effect=fake_chat):
            ok, fail = tr.translate_soup(soup)

        self.assertEqual((ok, fail), (4, 0))
        self.assertEqual(len(calls), 3)  # 批1 + 补译段2 + 批2
        # 批1 包含标题上下文
        self.assertIn('Article title: Space Mission', calls[0][-1]['content'])
        # 补译段2 包含段1历史译文
        self.assertIn('爱丽丝发射了火箭。', calls[1][-1]['content'])
        # 批2 包含前文滑动窗口历史
        self.assertIn('她监测了轨道。', calls[2][-1]['content'])
        body_text = soup.get_text()
        for expected in ('爱丽丝发射了火箭。', '她监测了轨道。', '它安全抵达了火星。', '他们庆祝了成功。'):
            self.assertIn(expected, body_text)

        # 3. 连续 2 批格式失败触发熔断，第 3 批直接走单段带上下文翻译
        soup2 = BeautifulSoup(
            '<html><body><p>P1</p><p>P2</p><p>P3</p><p>P4</p><p>P5</p><p>P6</p></body></html>',
            'html.parser',
        )
        tr2 = HtmlTranslator({
            'engine': 'openai', 'model': 'gpt-6-luna', 'api_key': 'sk-test',
            'src_lang': 'en', 'dst_lang': 'zh-CN', 'request_interval': 0,
        })
        tr2.translator.batch_max_items = 2
        batch_attempts = []

        def fake_chat_breaker(messages):
            u = messages[-1]['content']
            if '<seg id="1">' in u:
                batch_attempts.append(u)
                return 'completely broken output without tags'
            return '单段译文:' + u.splitlines()[-2] if '<target>' in u else '单段译文:' + u

        with patch.object(SimpleAiProvider, 'chat', side_effect=fake_chat_breaker):
            ok2, fail2 = tr2.translate_soup(soup2)
        self.assertEqual((ok2, fail2), (6, 0))
        self.assertEqual(len(batch_attempts), 2)  # 第 3 批未再尝试 batch

        # 4. 传统引擎：Edge / DeepL 原生数组批量，Google Free 保持逐段
        self.assertTrue(MicrosoftEdgeTranslate.supports_batch)
        self.assertTrue(DeeplTranslate.supports_batch)
        self.assertFalse(GoogleFreeTranslate.supports_batch)

        edge = MicrosoftEdgeTranslate({'src_lang': 'en', 'dst_lang': 'zh-Hans'})
        edge.set_source_code('en')
        edge.set_target_code('zh-Hans')
        with patch.object(edge, 'get_result', side_effect=lambda url, data, headers, method, callback: callback(
            json.dumps([{'translations': [{'text': '你好'}]}, {'translations': [{'text': '世界'}]}])
        )) as mock_edge:
            self.assertEqual(edge.translate_batch(['Hello', 'World']), {0: '你好', 1: '世界'})
            self.assertEqual(mock_edge.call_args.args[0],
                'https://edge.microsoft.com/translate/translatetext?to=zh-Hans&from=en')
            self.assertEqual(json.loads(mock_edge.call_args.args[1]), ['Hello', 'World'])

            #自动检测源语种时不能传递 from 参数
            edge.set_source_code('')
            self.assertEqual(edge.translate('Hello'), '你好')
            self.assertEqual(mock_edge.call_args.args[0],
                'https://edge.microsoft.com/translate/translatetext?to=zh-Hans')
            self.assertEqual(json.loads(mock_edge.call_args.args[1]), ['Hello'])

        dl = DeeplTranslate({'api_key': 'dl-key'})
        dl.set_source_code('EN')
        dl.set_target_code('ZH')
        with patch.object(dl, 'get_result', side_effect=lambda url, data, headers, method, callback: callback(
            json.dumps({'translations': [{'text': '她笑了'}, {'text': '它起飞了'}]})
        )) as mock_dl:
            res = dl.translate_batch(['She smiled', 'It took off'], context={'title': 'Story', 'history': [('Alice', '爱丽丝')]})
            self.assertEqual(res, {0: '她笑了', 1: '它起飞了'})
            sent_payload = json.loads(mock_dl.call_args.args[1])
            self.assertEqual(sent_payload['text'], ['She smiled', 'It took off'])
            self.assertIn('Story', sent_payload['context'])
            self.assertIn('Alice', sent_payload['context'])


