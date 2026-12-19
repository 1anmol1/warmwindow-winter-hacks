import json, os, logging, base64
from pathlib import Path
from .engine import reserve,cancel,seed
from .store import Store

STATIC=Path(__file__).parent/'static'

def route(store,method,path,body=None):
    if method=='GET' and path in ('/','/index.html','/style.css','/app.js'):
        file=STATIC/('index.html' if path=='/' else path[1:]); return 200,{'Content-Type':{'.html':'text/html; charset=utf-8','.css':'text/css','.js':'application/javascript'}[file.suffix]},file.read_text()
    def response(code,obj): return code,{'Content-Type':'application/json','Cache-Control':'no-store'},json.dumps(obj)
    try:
        if method=='GET' and path=='/api/state':
            v,s=store.get(); return response(200,{'state':s,'version':v,'mode':'AWS DynamoDB' if os.getenv('TABLE_NAME') else 'Local SDK + SQLite adapter'})
        if method=='POST' and path=='/api/reserve':
            p=json.loads(body or '{}'); b,s=store.mutate(lambda s:reserve(s,p.get('earliest'),p.get('accessible'))); return response(201,{'booking':b,'state':s})
        if method=='POST' and path=='/api/cancel':
            p=json.loads(body or '{}'); b,s=store.mutate(lambda s:cancel(s,p.get('token'))); return response(200,{'booking':b,'state':s})
        if method=='POST' and path=='/api/reset':
            def reset(s): s.clear(); s.update(seed())
            _,s=store.mutate(reset); return response(200,{'state':s})
        return response(404,{'error':'Not found'})
    except (ValueError,TypeError,AttributeError): return response(400,{'error':'Invalid request or inactive token.'})
    except RuntimeError: return response(409,{'error':'Concurrent updates. Try again.'})
    except Exception: logging.exception('Request failed'); return response(503,{'error':'Storage unavailable. Please retry.'})

_store=None
def handler(event,context):
    global _store
    if _store is None: _store=Store()
    method=event['requestContext']['http']['method']; path=event.get('rawPath','/')
    body=event.get('body')
    if event.get('isBase64Encoded') and body: body=base64.b64decode(body).decode('utf-8')
    if body and len(body.encode())>4096: return {'statusCode':413,'headers':{'Content-Type':'application/json'},'body':'{"error":"Payload too large"}'}
    code,headers,body=route(_store,method,path,body)
    return {'statusCode':code,'headers':headers,'body':body}
