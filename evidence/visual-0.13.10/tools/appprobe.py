# scratch (evidence only): loopback proxy in front of a dev ops-web; adds /static/probe1310.js to the page so the real
# Ops.app's --measure-out (it records document.title) reports the WKWebView geometry. Usage: appprobe.py <listen> <upstream>
import sys, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
LP, UP = int(sys.argv[1]), int(sys.argv[2])
JS = b"""(function(){setTimeout(function(){var c=[].slice.call(document.querySelectorAll('.cards article'));
var cb=0;c.forEach(function(e){cb=Math.max(cb,e.getBoundingClientRect().bottom);});var a=document.querySelector('aside.actions');
var r=a?a.getBoundingClientRect():null;var b=a?[].slice.call(a.querySelectorAll('button')):[];var bt=1e9,bb=-1;
b.forEach(function(x){var q=x.getBoundingClientRect();if(q.height>0){bt=Math.min(bt,q.top);bb=Math.max(bb,q.bottom);}});
document.title=JSON.stringify({ih:innerHeight,iw:innerWidth,cardsBottom:Math.round(cb),asideTop:r?Math.round(r.top):null,
asideH:a?a.offsetHeight:null,pos:a?getComputedStyle(a).position:null,pin:a?a.classList.contains('pin'):null,
btnTop:Math.round(bt),btnBottom:Math.round(bb),buttons:b.length,fit:typeof window.opsFitActions,cardsEl:Math.round(document.querySelector('.fleet .cards').getBoundingClientRect().bottom),sy:scrollY,vis:document.visibilityState});},1500);}());"""
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path.startswith('/static/probe1310.js'):
            self.send_response(200); self.send_header('Content-Type','text/javascript'); self.end_headers(); self.wfile.write(JS); return
        try:
            with urllib.request.urlopen(f'http://127.0.0.1:{UP}{self.path}') as r:
                body = r.read(); ct = r.headers.get('Content-Type',''); hdrs = r.headers
        except urllib.error.HTTPError as e:
            body = e.read(); ct = e.headers.get('Content-Type',''); hdrs = e.headers; self.send_response(e.code)
        else:
            self.send_response(200)
        if 'text/html' in ct:
            body = body.replace(b'</body>', b'<script src="/static/probe1310.js"></script></body>')
        for k, v in hdrs.items():
            if k.lower() not in ('content-length','transfer-encoding','connection','date','server'): self.send_header(k, v)
        self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
ThreadingHTTPServer(('127.0.0.1', LP), H).serve_forever()
