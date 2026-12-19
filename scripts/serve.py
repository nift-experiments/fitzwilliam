#!/usr/bin/env python3
"""Small local static server with clean-URL and trailing-slash behaviour for checks."""
from __future__ import annotations
import argparse, http.server, os, posixpath, urllib.parse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/'public'
class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw): super().__init__(*a,directory=str(ROOT),**kw)
    def log_message(self,fmt,*args): pass
    def do_GET(self):
        parsed=urllib.parse.urlsplit(self.path); path=urllib.parse.unquote(parsed.path)
        target=ROOT/path.lstrip('/')
        if path=='/': target=ROOT/'index.html'
        elif path.endswith('/'): target=target/'index.html'
        elif target.is_dir(): target=target/'index.html'
        elif not target.exists() and (ROOT/(path.lstrip('/')+'.html')).exists(): target=ROOT/(path.lstrip('/')+'.html')
        if target.is_file() and target.resolve().is_relative_to(ROOT.resolve()):
            data=target.read_bytes(); self.send_response(200)
            ctype=self.guess_type(str(target)); self.send_header('Content-Type',ctype); self.send_header('Content-Length',str(len(data))); self.end_headers(); self.wfile.write(data); return
        # clean URL redirect for extensionless existing html file
        html=ROOT/(path.lstrip('/')+'.html')
        if html.is_file():
            self.send_response(301); self.send_header('Location',path+'.html'); self.end_headers(); return
        self.send_error(404)
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--port',type=int,default=8080); ap.add_argument('--bind',default='127.0.0.1'); a=ap.parse_args()
    http.server.ThreadingHTTPServer((a.bind,a.port),Handler).serve_forever()
if __name__=='__main__': main()
