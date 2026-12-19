from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from urllib.parse import urlsplit
import argparse
from app.local_dynamo import start
from app.store import Store
from app.web import route

p=argparse.ArgumentParser(); p.add_argument('--port',type=int,default=8000); p.add_argument('--db',default='warmwindow.sqlite'); a=p.parse_args()
db=start(a.db); store=Store(endpoint=f'http://127.0.0.1:{db.server_port}')
class Handler(BaseHTTPRequestHandler):
    def handle_request(self):
        size=int(self.headers.get('Content-Length','0'))
        if size>4096: self.send_error(413); return
        code,headers,body=route(store,self.command,urlsplit(self.path).path,self.rfile.read(size).decode() if size else None)
        data=body.encode(); self.send_response(code)
        for k,v in headers.items(): self.send_header(k,v)
        self.send_header('Content-Length',str(len(data))); self.end_headers(); self.wfile.write(data)
    do_GET=do_POST=handle_request
server=ThreadingHTTPServer(('127.0.0.1',a.port),Handler)
print(f'WarmWindow: http://127.0.0.1:{a.port} — real boto3 SDK, local SQLite adapter; no AWS account needed.',flush=True)
try: server.serve_forever()
finally: server.server_close(); db.shutdown(); db.server_close()
