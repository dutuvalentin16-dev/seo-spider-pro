import unittest, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from crawler import Crawler, normalize, FREE_LIMIT
class Fixture(BaseHTTPRequestHandler):
    def do_GET(self):
        pages={'/robots.txt':(200,'text/plain','User-agent: *\nDisallow: /blocked\n'),'/':(200,'text/html','<html lang="en"><title>Same</title><h1>Home</h1><a href="/other">Other</a><a href="/bad">Bad</a><a href="/blocked">Blocked</a><a href="/r">Redirect</a><img src="x.png"></html>'),'/other':(200,'text/html','<title>Same</title><h1>Other</h1>'),'/bad':(404,'text/html','Missing'),'/r':(301,'text/plain',''),'/r2':(302,'text/plain','')}
        code,typ,body=pages.get(self.path,(404,'text/plain','Not found')); self.send_response(code); self.send_header('Content-Type',typ)
        if self.path=='/r': self.send_header('Location','/r2')
        if self.path=='/r2': self.send_header('Location','/r')
        self.end_headers(); self.wfile.write(body.encode())
    def log_message(self,*a): pass
class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=ThreadingHTTPServer(('127.0.0.1',0),Fixture); threading.Thread(target=cls.server.serve_forever,daemon=True).start(); cls.url=f'http://127.0.0.1:{cls.server.server_port}'
    @classmethod
    def tearDownClass(cls): cls.server.shutdown(); cls.server.server_close()
    def test_normalize(self): self.assertEqual(normalize('https://EXAMPLE.COM:443/a#x'),'https://example.com/a'); self.assertIsNone(normalize('javascript:alert(1)'))
    def test_crawl(self):
        c=Crawler(self.url,limit=20); rows={p.url:p for p in c.crawl()}; self.assertEqual(len(rows),6); self.assertIn('Duplicate title',rows[self.url+'/'].issues); self.assertIn('Broken internal link',rows[self.url+'/'].issues); self.assertIn('Missing image alt',rows[self.url+'/'].issues); self.assertEqual(rows[self.url+'/bad'].status,404); self.assertEqual(rows[self.url+'/blocked'].indexability,'Blocked'); self.assertIn('Redirect loop',rows[self.url+'/r'].issues)
    def test_limit(self): self.assertEqual(len(Crawler(self.url,limit=2).crawl()),2); self.assertEqual(Crawler(self.url,limit=9000).limit,FREE_LIMIT)
if __name__=='__main__': unittest.main()
