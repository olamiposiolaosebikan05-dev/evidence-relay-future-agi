"""Local visual judge console. No external services or real data."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import argparse,json
from evidence_relay.__main__ import run
from evidence_relay.world import LEVELS
from evidence_relay.agents import POLICIES
ROOT=Path(__file__).resolve().parent

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path!="/":self.send_error(404);return
        body=(ROOT/"dashboard.html").read_bytes()
        self.send_response(200);self.send_header("Content-Type","text/html; charset=utf-8")
        self.send_header("Content-Length",str(len(body)));self.send_header("Cache-Control","no-store")
        self.end_headers();self.wfile.write(body)
    def do_POST(self):
        if self.path!="/api/run": self.send_error(404);return
        try:
            if self.headers.get("Content-Type","").split(";")[0]!="application/json":
                raise ValueError("application/json required")
            n=int(self.headers.get("Content-Length","0"))
            if not 1<=n<=4096:raise ValueError("invalid request size")
            q=json.loads(self.rfile.read(n))
            if set(q)!={"seed","level","agent"}: raise ValueError("unexpected fields")
            if type(q["seed"]) is not int or not -2**31<=q["seed"]<2**31:
                raise ValueError("seed must be a signed 32-bit integer")
            if q["level"] not in LEVELS or q["agent"] not in POLICIES:
                raise ValueError("unknown level or agent")
            result=run(q["seed"],q["level"],q["agent"])
            status=200
        except (ValueError,TypeError,KeyError) as e:
            result={"error":str(e)};status=400
        body=json.dumps(result).encode()
        self.send_response(status);self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(body)));self.send_header("Cache-Control","no-store")
        self.end_headers();self.wfile.write(body)

def main():
    p=argparse.ArgumentParser();p.add_argument("--port",type=int,default=8765)
    args=p.parse_args()
    httpd=ThreadingHTTPServer(("127.0.0.1",args.port),Handler)
    print(f"Evidence Relay local console: http://127.0.0.1:{args.port}",flush=True)
    httpd.serve_forever()
if __name__=="__main__":main()
