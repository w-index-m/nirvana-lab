"""AI に JSON で答えさせる(Ollama / OpenAI 互換 API / Claude)。

プロバイダの選び方は engine/log_ai.provider_config と同じ環境変数:
  NIRVANA_AI_PROVIDER = ollama | openai | claude | auto
  NIRVANA_AI_MODEL, NIRVANA_AI_KEY, NIRVANA_AI_BASE_URL(OpenAI 互換: Groq・vLLM・LM Studio・OpenRouter など)
  GROQ_API_KEY / OPENAI_API_KEY, OLLAMA_URL, OLLAMA_MODEL
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from engine import log_ai  # noqa: E402


class LLMError(RuntimeError):
    pass


class ChatLLM:
    def __init__(self, cfg=None, env=None, temperature=0.2):
        self.cfg = cfg or log_ai.provider_config(env)
        self.temperature = temperature
        self.calls = 0

    @property
    def available(self):
        return self.cfg['provider'] != 'rules'

    def name(self):
        return f"{self.cfg['provider']}:{self.cfg.get('model')}"

    def ask(self, system, messages, schema=None):
        """messages: [{'role': 'user'|'assistant', 'content': str}]。戻り値は dict"""
        p = self.cfg['provider']
        self.calls += 1
        sys_text = system
        if schema:
            sys_text += '\n出力は次の JSON スキーマに従う JSON オブジェクトだけ(説明文やコードブロックは付けない): ' + \
                json.dumps(schema, ensure_ascii=False)
        try:
            if p == 'openai':
                d = log_ai._post_json(self.cfg['base_url'] + '/chat/completions', {
                    'model': self.cfg['model'], 'temperature': self.temperature,
                    'response_format': {'type': 'json_object'},
                    'messages': [{'role': 'system', 'content': sys_text}, *messages]},
                    {'Authorization': f'Bearer {self.cfg.get("key", "")}'}, timeout=180)
                return log_ai._loose_json(d['choices'][0]['message']['content'])
            if p == 'ollama':
                body = {'model': self.cfg['model'], 'stream': False,
                        'options': {'temperature': self.temperature},
                        'messages': [{'role': 'system', 'content': sys_text}, *messages]}
                body['format'] = schema or 'json'
                d = log_ai._post_json(self.cfg['base_url'] + '/api/chat', body, {}, timeout=600)
                return log_ai._loose_json(d['message']['content'])
            if p == 'claude':
                import anthropic
                kw = dict(model=self.cfg['model'], max_tokens=4000, system=sys_text, messages=messages)
                if schema:
                    kw['output_config'] = {'format': {'type': 'json_schema', 'schema': schema}}
                r = anthropic.Anthropic().messages.create(**kw)
                if r.stop_reason == 'refusal':
                    raise LLMError('AI が回答を断りました')
                return log_ai._loose_json(next((b.text for b in r.content if b.type == 'text'), ''))
        except LLMError:
            raise
        except Exception as e:  # noqa: BLE001
            raise LLMError(f'{p}: {e}') from None
        raise LLMError('AI のプロバイダがありません(NIRVANA_AI_PROVIDER / OLLAMA_URL / NIRVANA_AI_KEY を設定してください)')
