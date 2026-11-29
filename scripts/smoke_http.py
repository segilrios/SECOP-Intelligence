"""Smoke de contrato chat: ejecutar sólo contra el sistema construido y publicado."""
import argparse
import json
import os
import urllib.request
import uuid


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--url', default=os.getenv('N8N_CHAT_URL', 'http://n8n:5678/webhook/v1/chat'))
    p.add_argument('--message', default='Consulta oportunidades de electrónica y electricidad con evidencia.')
    p.add_argument('--session-id', default=str(uuid.uuid4()))
    args = p.parse_args()
    headers = {'Content-Type': 'application/json'}
    token = os.getenv('INTERNAL_WEBHOOK_TOKEN')
    if token:
        headers['Authorization'] = 'Bearer ' + token
    data = json.dumps({'sessionId': args.session_id, 'chatInput': args.message}).encode()
    request = urllib.request.Request(args.url, data=data, headers=headers, method='POST')
    with urllib.request.urlopen(request, timeout=120) as res:
        body = json.load(res)
        if res.status != 200 or not isinstance(body, dict) or not isinstance(body.get('output'), str):
            raise SystemExit('Contrato canónico inválido')
        print('HTTP', res.status, 'sessionId', args.session_id)
        print(json.dumps(body, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
