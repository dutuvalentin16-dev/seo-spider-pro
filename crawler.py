"""Independent, bounded HTTP SEO crawler; standard library only."""
from collections import deque, Counter
from dataclasses import dataclass, field, asdict
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request
from urllib.error import HTTPError, URLError
from urllib.robotparser import RobotFileParser
import re, time, threading

FREE_LIMIT = 2000
AGENT = 'IndependentSEOSpider/0.1'

def normalize(url, base=''):
    try:
        p = urlsplit(urljoin(base, url.strip()))
        if p.scheme.lower() not in ('http','https') or not p.hostname or p.username or p.password: return None
        host=p.hostname.lower(); host=f'[{host}]' if ':' in host else host
        port=p.port
        if port and (p.scheme,port) not in [('http',80),('https',443)]: host+=f':{port}'
        return urlunsplit((p.scheme.lower(),host,p.path or '/',p.query,''))
    except (ValueError,TypeError): return None

def origin(url): return urlsplit(url).netloc, urlsplit(url).scheme

class Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True); self.title=[]; self.h1=[]; self.h2=[]; self.meta={}; self.canonicals=[]; self.links=[]; self.images=[]; self.text=[]; self.active=None; self.skip=0; self.lang=''; self.base=''; self.hreflang=[]; self.has_viewport=False
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag in ('script','style'): self.skip+=1
        if tag in ('title','h1','h2'): self.active=tag; getattr(self,tag).append('')
        if tag=='html': self.lang=a.get('lang') or ''
        if tag=='meta':
            name=(a.get('name') or '').lower(); self.meta[name]=a.get('content') or ''
        if tag=='base' and not self.base: self.base=a.get('href') or ''
        if tag=='link':
            rel=(a.get('rel') or '').lower().split()
            if 'canonical' in rel: self.canonicals.append(a.get('href') or '')
            if 'alternate' in rel and a.get('hreflang'): self.hreflang.append((a['hreflang'],a.get('href') or ''))
        if tag=='a' and a.get('href'): self.links.append((a['href'],'nofollow' in (a.get('rel') or '').lower().split()))
        if tag=='img': self.images.append((a.get('src') or '',a.get('alt')))
    def handle_endtag(self, tag):
        if tag in ('script','style'): self.skip=max(0,self.skip-1)
        if tag==self.active: self.active=None
    def handle_data(self,data):
        if self.skip: return
        if self.active: getattr(self,self.active)[-1]+=data
        if self.active!='title': self.text.append(data)

@dataclass
class Page:
    url:str; depth:int=0; status:int=0; content_type:str=''; title:str=''; description:str=''; h1:str=''; h1_count:int=0; h2:str=''; canonical:str=''; indexability:str='Unknown'; words:int=0; bytes:int=0; ms:int=0; redirect:str=''; robots:str=''; lang:str=''; missing_alt:int=0; links:list=field(default_factory=list); external:list=field(default_factory=list); issues:list=field(default_factory=list); error:str=''
    def flag(self, key):
        if key not in self.issues: self.issues.append(key)

RULES={
 'HTTP 4xx/5xx':('High','Response Codes','Review the failing URL and links to it.'), 'Network error':('High','Response Codes','Check connectivity, DNS, TLS and timeout.'), 'Redirect':('Info','Response Codes','Review redirect destination and necessity.'), 'Blocked by robots.txt':('Warning','Directives','Verify that the restriction is intentional.'), 'Missing title':('High','Page Titles','Add a descriptive unique title.'), 'Duplicate title':('Warning','Page Titles','Review duplicate titles on indexable pages.'), 'Long title':('Opportunity','Page Titles','Review title length; this is a heuristic.'), 'Missing description':('Opportunity','Meta Description','Write a relevant description.'), 'Duplicate description':('Opportunity','Meta Description','Review duplicated descriptions.'), 'Long description':('Opportunity','Meta Description','Review snippet length; this is a heuristic.'), 'Missing H1':('Warning','H1','Review the main visible heading.'), 'Multiple H1':('Info','H1','Review heading hierarchy; multiple H1s may be intentional.'), 'Missing image alt':('Warning','Images','Provide appropriate alt attributes; decorative images may use empty alt.'), 'Noindex':('Info','Directives','Confirm this indexing directive is intentional.'), 'Non-self canonical':('Info','Canonicals','Verify the intended canonical URL.'), 'Multiple canonicals':('Warning','Canonicals','Review conflicting canonical declarations.'), 'Broken canonical':('High','Canonicals','Canonical target returned an observed HTTP error.'), 'Missing language':('Opportunity','Content','Declare the document language.'), 'Thin content':('Opportunity','Content','Review content usefulness; word count alone is not quality.'), 'Broken internal link':('High','Links','Review links to observed 4xx or 5xx targets.'), 'Redirect loop':('High','Response Codes','Fix the observed redirect cycle.'), 'Redirect chain':('Warning','Response Codes','Review chains longer than five observed hops.'), 'Truncated response':('Warning','Content','Response exceeded the configured size limit.'), 'Insecure internal link':('Warning','Links','Review HTTP links on HTTPS pages.')}

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

class Crawler:
    def __init__(self, start, limit=FREE_LIMIT, delay=.5, stop=None, pause=None, callback=None):
        self.start=normalize(start)
        if not self.start: raise ValueError('Enter an absolute HTTP(S) URL.')
        self.limit=min(FREE_LIMIT,max(1,int(limit))); self.delay=max(.25,float(delay)); self.stop=stop or threading.Event(); self.pause=pause or threading.Event(); self.callback=callback or (lambda p:None); self.opener=build_opener(NoRedirect()); self.pages=[]; self.last_request=0; self.robots=RobotFileParser(); self.robots_ok=False; self.termination=''; self.robots_warning=''
    def request(self,url):
        remaining=self.delay-(time.monotonic()-self.last_request)
        if remaining>0: self.stop.wait(remaining)
        if self.stop.is_set(): raise InterruptedError('Stopped')
        self.last_request=time.monotonic(); begin=self.last_request
        try: r=self.opener.open(Request(url,headers={'User-Agent':AGENT,'Accept-Encoding':'identity'}),timeout=10)
        except HTTPError as e: r=e
        with r:
            data=r.read(3_000_001); return r.status,r.headers,data,int((time.monotonic()-begin)*1000)
    def read_robots(self):
        try:
            s,h,b,ms=self.request(urljoin(self.start,'/robots.txt'))
            if s in (404,410): self.robots.parse([]); self.robots_ok=True
            elif s==200 and len(b)<=3_000_000: self.robots.parse(b.decode('utf-8','replace').splitlines()); self.robots_ok=True
            else: self.robots_warning=f'robots.txt returned {s}; crawl conservatively blocked.'
            self.delay=max(self.delay,self.robots.crawl_delay(AGENT) or 0)
            rate=self.robots.request_rate(AGENT)
            if rate and rate.requests: self.delay=max(self.delay,rate.seconds/rate.requests)
        except Exception as e: self.robots_warning=f'robots.txt unavailable: {e}'
    def crawl(self):
        self.read_robots(); queue=deque([(self.start,0)]); seen={self.start}
        while queue and len(self.pages)<self.limit and not self.stop.is_set():
            while self.pause.is_set() and not self.stop.wait(.1): pass
            if self.stop.is_set(): break
            url,depth=queue.popleft(); p=Page(url,depth)
            if not self.robots_ok or not self.robots.can_fetch(AGENT,url): p.indexability='Blocked'; p.flag('Blocked by robots.txt'); p.error=self.robots_warning
            else:
                try:
                    p.status,h,b,p.ms=self.request(url); p.bytes=len(b); p.content_type=h.get('Content-Type',''); p.robots=h.get('X-Robots-Tag','')
                    if len(b)>3_000_000: p.flag('Truncated response'); p.indexability='Unknown'
                    elif p.status in (301,302,303,307,308): p.redirect=normalize(h.get('Location',''),url) if h.get('Location') else ''; p.indexability='Redirect'; p.flag('Redirect')
                    elif p.status>=400: p.indexability='Error'; p.flag('HTTP 4xx/5xx')
                    elif 200<=p.status<300 and ('html' in p.content_type.lower()): self.parse(p,b,h)
                    else: p.indexability='Non-HTML or other status'
                except InterruptedError: break
                except Exception as e: p.error=str(e); p.flag('Network error')
            self.pages.append(p); self.callback(p)
            if p.status in (429,503): self.termination='Server requested backoff; stopped.'; break
            for u in p.links+([p.redirect] if p.redirect else []):
                if u and origin(u)==origin(self.start) and u not in seen and len(seen)<self.limit: seen.add(u); queue.append((u,depth+1))
        if not self.termination: self.termination='Stopped by user' if self.stop.is_set() else ('URL limit reached' if len(self.pages)>=self.limit else 'Discovery complete')
        self.finalize(); return self.pages
    def parse(self,p,b,h):
        parser=Parser(); parser.feed(b.decode(h.get_content_charset() or 'utf-8',errors='replace')); base=normalize(parser.base,p.url) if parser.base else p.url; base=base or p.url
        p.title=' '.join(parser.title).strip(); p.description=parser.meta.get('description',''); p.h1=' | '.join(x.strip() for x in parser.h1); p.h1_count=len(parser.h1); p.h2=' | '.join(x.strip() for x in parser.h2); p.lang=parser.lang; p.words=len(re.findall(r'\b\w+\b',' '.join(parser.text))); p.missing_alt=sum(alt is None for _,alt in parser.images); p.robots='; '.join(filter(None,[p.robots,parser.meta.get('robots','')])); p.canonical=normalize(parser.canonicals[0],base) or '' if parser.canonicals else ''
        p.indexability='Indexable candidate'
        if re.search(r'\bnoindex\b',p.robots,re.I): p.indexability='Noindex'; p.flag('Noindex')
        if p.canonical and p.canonical!=p.url: p.flag('Non-self canonical'); p.indexability='Canonicalized' if p.indexability=='Indexable candidate' else p.indexability
        checks=[(not p.title,'Missing title'),(len(p.title)>65,'Long title'),(not p.description,'Missing description'),(len(p.description)>160,'Long description'),(not p.h1_count,'Missing H1'),(p.h1_count>1,'Multiple H1'),(p.missing_alt,'Missing image alt'),(len(parser.canonicals)>1,'Multiple canonicals'),(not p.lang,'Missing language'),(p.words<50,'Thin content')]
        for cond,key in checks:
            if cond: p.flag(key)
        for raw,nofollow in parser.links:
            u=normalize(raw,base)
            if not u: continue
            if origin(u)==origin(self.start):
                if not nofollow and not re.search(r'\bnofollow\b',p.robots,re.I) and u not in p.links: p.links.append(u)
            elif u not in p.external: p.external.append(u)
            if p.url.startswith('https:') and u.startswith('http:') and urlsplit(u).hostname==urlsplit(p.url).hostname: p.flag('Insecure internal link')
    def finalize(self):
        by_url={p.url:p for p in self.pages}; candidates=[p for p in self.pages if p.indexability=='Indexable candidate']; titles=Counter(p.title.casefold() for p in candidates if p.title); descs=Counter(p.description.casefold() for p in candidates if p.description)
        for p in self.pages:
            if p in candidates:
                if p.title and titles[p.title.casefold()]>1: p.flag('Duplicate title')
                if p.description and descs[p.description.casefold()]>1: p.flag('Duplicate description')
            if any(u in by_url and by_url[u].status>=400 for u in p.links): p.flag('Broken internal link')
            if p.canonical in by_url and by_url[p.canonical].status>=400: p.flag('Broken canonical')
            visited={p.url}; current=p; hops=0
            while current.redirect in by_url:
                target=current.redirect; hops+=1
                if target in visited: p.flag('Redirect loop'); break
                visited.add(target); current=by_url[target]
                if hops>5: p.flag('Redirect chain'); break
