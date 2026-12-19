"""Tiny local-only DynamoDB protocol subset backed by SQLite. NOT AWS DynamoDB.
Supports exactly the signed SDK GetItem and conditional PutItem calls used by WarmWindow.
"""
import json, sqlite3, threading
from contextlib import closing
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

def start(path):
    with closing(sqlite3.connect(path)) as c, c: c.execute('CREATE TABLE IF NOT EXISTS state (pk TEXT PRIMARY KEY, version INTEGER, item TEXT)')
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def reply(self,code,obj):
            data=json.dumps(obj).encode(); self.send_response(code); self.send_header('Content-Type','application/x-amz-json-1.0'); self.send_header('Content-Length',str(len(data))); self.end_headers(); self.wfile.write(data)
        def do_POST(self):
            try:
                op=self.headers.get('X-Amz-Target','').split('.')[-1]
                p=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                if op=='GetItem':
                    with closing(sqlite3.connect(path,timeout=10)) as c, c: r=c.execute('SELECT item FROM state WHERE pk=?',(p['Key']['pk']['S'],)).fetchone()
                    return self.reply(200,{'Item':json.loads(r[0])} if r else {})
                if op=='PutItem':
                    item=p['Item']; key=item['pk']['S']; v=int(item['version']['N'])
                    with closing(sqlite3.connect(path,timeout=10)) as c, c:
                        c.execute('BEGIN IMMEDIATE'); r=c.execute('SELECT version FROM state WHERE pk=?',(key,)).fetchone()
                        ok=(r is None) if p['ConditionExpression']=='attribute_not_exists(pk)' else (r is not None and r[0]==int(p['ExpressionAttributeValues'][':v']['N']))
                        if not ok: return self.reply(400,{'__type':'com.amazonaws.dynamodb.v20120810#ConditionalCheckFailedException','message':'Version changed'})
                        c.execute('INSERT OR REPLACE INTO state VALUES (?,?,?)',(key,v,json.dumps(item)))
                    return self.reply(200,{})
                return self.reply(400,{'__type':'UnknownOperationException','message':'Unsupported local operation'})
            except Exception as e: return self.reply(500,{'__type':'InternalServerError','message':str(e)})
    srv=ThreadingHTTPServer(('127.0.0.1',0),Handler); threading.Thread(target=srv.serve_forever,daemon=True).start(); return srv
