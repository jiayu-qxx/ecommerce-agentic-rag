"""本地 ASGI 冒烟：Mock 模式登录、问答 SSE、引用与完成事件。"""
import json
import sys

import qa


def main():
    sys.argv = ['qa.py', '--mode', 'mock', '--prepare-only']
    qa.main()
    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app) as client:
        login = client.post('/api/v1/auth/login', json={'username': 'admin', 'password': '123456'})
        login.raise_for_status()
        headers = {'Authorization': 'Bearer ' + login.json()['access_token']}
        response = client.post('/api/v1/chat/stream', headers=headers,
                               json={'query': '电池保修期是多久？'})
        response.raise_for_status()
        body = response.text.replace('\r\n', '\n')
        events = []
        for block in body.split('\n\n'):
            event, data = None, None
            for line in block.splitlines():
                if line.startswith('event: '):
                    event = line[7:]
                if line.startswith('data: '):
                    data = json.loads(line[6:])
            if event:
                events.append({'event': event, 'data': data})
        names = [item['event'] for item in events]
        assert 'error' not in names, events
        assert 'citation' in names and 'token' in names and 'done' in names, events
        meta = next(item['data'] for item in events if item['event'] == 'meta')
        assert meta.get('agent_enabled') is not True, meta
        report = {'mode': 'mock_pure_rag', 'login_status': login.status_code,
                  'chat_status': response.status_code, 'events': events,
                  'scope': '验证接口与引用事件，不证明真实模型回答质量'}
        out = qa.ROOT / 'reports/api-smoke.json'
        out.parent.mkdir(exist_ok=True)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print(f'API smoke passed: {names}; report={out}')


if __name__ == '__main__':
    main()
