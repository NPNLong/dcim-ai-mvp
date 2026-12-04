"""Run with python server.py. Standard library only. Synthetic demo, loopback only."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json, argparse
from assistant_dcim import ROOT, ask, DATA

class Handler(BaseHTTPRequestHandler):
    def send(self, value, code=200, mime="application/json; charset=utf-8"):
        body=value if isinstance(value,bytes) else json.dumps(value,ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Security-Policy","default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path=="/":
            self.send((ROOT/"index.html").read_bytes(),mime="text/html; charset=utf-8")
        else:
            self.send({},404)

    def do_POST(self):
        if self.path!="/ask":
            return self.send({},404)
        try:
            size=int(self.headers.get("Content-Length","0"))
            if not 0<size<=4096: raise ValueError
            arg=json.loads(self.rfile.read(size))
            q,role,scenario=arg["q"],arg["role"],arg["scenario"]
            if not isinstance(q,str) or not 1<=len(q.strip())<=300 or role not in DATA["roles"] or scenario not in DATA["scenarios"]: raise ValueError
        except (ValueError,KeyError,TypeError):
            return self.send({"message":"Kiểm tra câu hỏi và phạm vi đọc."},400)
        self.send(ask(q,role,scenario))

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--port",type=int,default=8765)
    port=parser.parse_args().port
    with ThreadingHTTPServer(("127.0.0.1",port),Handler) as server:
        print(f"http://127.0.0.1:{port}/",flush=True)
        try: server.serve_forever()
        except KeyboardInterrupt: pass
