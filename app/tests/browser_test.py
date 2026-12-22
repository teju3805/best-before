"""End-to-end test in Chrome. usage: python3 browser_test.py"""
import http.server,threading,functools,re,csv,io,random,math,sys,os
from playwright.sync_api import sync_playwright
ROOT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','site'); OUT=os.environ.get('SHOTS',os.path.join(__import__('tempfile').gettempdir(),'best-before-shots')); os.makedirs(OUT,exist_ok=True)
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(s,*a):pass
    def end_headers(s): s.send_header('Content-Security-Policy',"default-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://fonts.gstatic.com data: blob:");super().end_headers()
srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(H,directory=ROOT)); threading.Thread(target=srv.serve_forever,daemon=True).start(); URL=f'http://127.0.0.1:{srv.server_port}/index.html'
res=[]
def T(n,ok,info=''): res.append(ok); print(('PASS ' if ok else 'FAIL ')+n,info,flush=True)
def syn(n=5000,seed=1,bad=None,html=False):
    r=random.Random(seed);L=['when,income,debt,age,"<b>x</b>",paid' if html else 'when,income,debt,age,paid']
    for i in range(n):
        a,b,c=r.gauss(50,10),r.gauss(20,5),r.randint(20,70);p=1/(1+math.exp(-(.12*(a-50)-.2*(b-20)+.5)));y='yes' if r.random()<p else 'no'
        L.append(f'{2000+i//500},{a:.2f},{b:.2f},{c},'+('1,' if html else '')+(y if bad!='same' else 'yes'))
    return '\n'.join(L).encode()
with sync_playwright() as p:
    b=p.chromium.launch(channel='chrome',args=['--no-sandbox'] if sys.platform=='linux' else [])
    def new(w=1280,h=900,init=None,**k):
        c=b.new_context(viewport=dict(width=w,height=h),**k); g=c.new_page(); g.errs=[]
        g.on('response',lambda r:g.errs.append(f'{r.status} {r.url}') if r.status>=400 else None); g.on('pageerror',lambda e:g.errs.append(str(e))); g.on('console',lambda m:g.errs.append(m.text) if m.type=='error' and 'fonts.g' not in m.text and 'ERR_' not in m.text else None)
        if init: g.add_init_script(init)
        return g
    idle=lambda g,t=90000:g.wait_for_selector('#busy',state='hidden',timeout=t)
    FAKE="window.saved=[];window.claude={use:async n=>n==='downloads'?{save:async o=>{window.saved.push(o)}}:null}"
    g=new(init=FAKE); import time; t=time.time(); g.goto(URL); idle(g); T('opens on real loans',g.locator('.label strong').count()==1,f'{time.time()-t:.1f}s')
    g.screenshot(path=OUT+'/check.png',full_page=True)
    lab=g.locator('.label strong').inner_text(); T('opening person has a mid-length date that held',bool(re.match(r'[3-6] updates',lab)) and 'promise held' in g.locator('#out').inner_text(),lab)
    T('strip shows ten updates',g.locator('#strip>div').count()==10); L=int(lab.split()[0]); T('yellow bars equal the date',g.locator('#strip .in').count()==L)
    seen=set()
    for i in range(25):
        w=g.locator('#who').inner_text(); g.click('#next'); g.wait_for_timeout(90); assert g.locator('#who').inner_text()!=w; s=g.locator('#out').inner_text(); seen.add(s.split('\n')[1]); 
        if 'NaN' in s or 'undefined' in s: T('no broken text',False,s)
    T('25 test people step through',True,str(sorted(seen)))
    g.click('#prev'); g.wait_for_timeout(200)
    g.fill('#x2',''); T('empty field explained','valid number' in g.locator('#out').inner_text()); g.fill('#x2','-5'); T('negative income refused','valid number' in g.locator('#out').inner_text())
    for i,v in enumerate(['2000',None,'150000','2','5','0','0','0','9','10']):
        if v: g.fill(f'#x{i}',v)
    g.select_option('#x1','36'); g.wait_for_timeout(300); T('strong applicant accepted','Accepted' in g.locator('#out').inner_text())
    for i,v in enumerate(['35000',None,'12000','30','99','8','5','3','9','0']):
        if v: g.fill(f'#x{i}',v)
    g.select_option('#x1','60'); g.wait_for_timeout(300); s=g.locator('#out').inner_text(); T('hopeless applicant gets an honest no','No realistic advice' in s,s.split('\n')[1])
    g.locator('#t').evaluate("e=>{e.value=e.max;e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}))}"); g.wait_for_timeout(300); T('newest update keeps typed values',g.input_value('#x2')=='12000' and '128 of 128' in g.locator('#tw').inner_text())
    g.reload(); idle(g); g.locator('#t').evaluate("e=>{e.value=e.max;e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}))}"); g.wait_for_timeout(400); s=g.locator('#out').inner_text(); T('newest model says future is unknown','not known yet' in s or 'No realistic' in s)
    g.context.grant_permissions(['clipboard-read','clipboard-write']); 
    if g.locator('#copy').count(): g.click('#copy'); g.wait_for_timeout(200); n=g.evaluate('navigator.clipboard.readText()'); T('note copies','not accepted' in n and 'from' in n); print('---\n'+n+'\n---')
    else: T('note copies',False,'no button')
    g.click('text=Track record'); g.wait_for_timeout(300); a=g.locator('#rh').inner_text(); T('track record headline',"broke" in a,a); g.screenshot(path=OUT+'/record.png',full_page=True)
    T('charts drawn',g.locator('#decay circle').count()==11 and g.locator('#time rect').count()>3)
    g.click('#save'); g.wait_for_timeout(200); d=g.evaluate('saved[0].data'); R=list(csv.DictReader(io.StringIO(d))); k=sum(int(r['shelflife_broken']) for r in R)/sum(int(r['shelflife_dates']) for r in R); T('downloaded CSV adds up to the headline',f'{100*k:.1f}%' in a,f'{len(R)} periods, {100*k:.1f}%')
    g.click('text=Check a person'); t=time.time(); g.select_option('#level','0.2'); idle(g); x=time.time()-t; g.click('text=Track record'); T('changing the limit recalculates','20%' in g.locator('#rh').inner_text(),f'{x:.1f}s '+g.locator('#rh').inner_text())
    g.click('text=Check a person'); g.select_option('#level','0.1'); idle(g); t=time.time(); g.select_option('#margin','0'); idle(g); x=time.time()-t; g.click('text=Track record'); s=g.locator('#rs').inner_text(); T('changing the buffer recalculates and shows the hidden breakage','buffer: none' in s and '21.2%' in s and 'looks fine counted over everyone' in s,f'{x:.1f}s'); print(s); g.screenshot(path=OUT+'/record0.png',full_page=True)
    g.click('text=Your data'); g.wait_for_timeout(200)
    up=lambda n,d:(g.set_input_files('#file',dict(name=n,mimeType='text/csv',buffer=d)),g.wait_for_timeout(300),idle(g))
    for n,d,want in [('empty.csv',b'','no data rows'),('ragged.csv',b'a,b\n1,2\n3','Row 3'),('quote.csv',b'a,b\n"1,2','never closed'),('dup.csv',b'a,a\n1,2','own name'),('wide.csv',b'a,b\n'+b'\n'.join(b'%d,%d'%(i,i) for i in range(50)),'none can be the outcome')]:
        up(n,d); s=g.locator('#err').inner_text() if g.locator('#err').is_visible() else ''; T('bad file explained: '+n,want in s,s)
    up('short.csv',syn(500)); g.select_option('[data-c=income]','up'); g.click('#go'); idle(g); s=g.locator('#err').inner_text(); T('too few rows explained','at least 3,240' in s,s)
    up('mine.csv',syn()); T('outcome and good value guessed',g.input_value('#oc')=='paid' and g.input_value('#ov')=='yes'); g.click('#go'); idle(g); T('needs a changeable column','can change' in g.locator('#err').inner_text())
    g.screenshot(path=OUT+'/data.png',full_page=True)
    g.select_option('[data-c=income]','up'); g.select_option('[data-c=debt]','down'); g.select_option('[data-c=when]','skip'); g.click('#go'); idle(g); g.wait_for_timeout(300); s=g.locator('#rs').inner_text(); T('own data runs end to end','mine.csv' in s,g.locator('#rh').inner_text())
    g.click('text=Check a person'); g.wait_for_timeout(200); T('form follows the new columns',g.locator('#fields label').count()==3 and 'income' in g.locator('#fields').inner_text()); g.screenshot(path=OUT+'/own.png',full_page=True)
    g.click('text=Your data'); up('html.csv',syn(html=True)); T('column names are never run as HTML',g.locator('#cols b').count()==0 and '<b>x</b>' in g.locator('#cols').inner_text())
    g.click('#back'); idle(g); g.wait_for_timeout(300); g.click('text=Check a person'); T('returns to the loans','lending model' in g.locator('#lead').inner_text() and g.locator('#fields label').count()==10 and 'LendingClub' in g.locator('#src').inner_text())
    T('no page errors',not g.errs,str(g.errs[:3]))
    g=new(); g.goto(URL); idle(g); g.wait_for_timeout(7000); g.select_option('#margin','0.2'); idle(g); T('still works after sitting idle',g.input_value('#margin')=='0.2' and not g.locator('#err').is_visible())
    # workers blocked
    g=new(init='delete window.Worker;window.Worker=undefined'); g.goto(URL); idle(g); T('works with background workers blocked',g.locator('.label strong').count()==1 and not g.errs,str(g.errs[:2]))
    # data missing
    g=new(); g.route('**/loans.csv',lambda r:r.fulfill(status=500,body='')); g.goto(URL); g.wait_for_timeout(1500); T('failed download explained','Could not load' in g.locator('#err').inner_text())
    # sizes and themes
    for w in (360,400,720,1280):
        g=new(w,800); g.goto(URL); idle(g)
        for v in ('check','record','data','about'):
            g.evaluate(f"location.hash='{v}'"); g.wait_for_timeout(150); o=g.evaluate('document.documentElement.scrollWidth-innerWidth'); 
            if o>0: T(f'no sideways scroll {w} {v}',False,str(o))
            if w==360: g.screenshot(path=f'{OUT}/m-{v}.png',full_page=True)
        T(f'fits {w}px on all four views',True)
    g=new(720,900,color_scheme='dark'); g.goto(URL); idle(g); g.screenshot(path=OUT+'/dark.png',full_page=True)
    g=new(); g.goto(URL); idle(g); T('every field has a label',g.evaluate("[...document.querySelectorAll('input,select')].every(e=>e.labels?.length||e.ariaLabel)")); g.keyboard.press('Tab'); T('keyboard reaches the menu',g.evaluate('document.activeElement.tagName')=='A')
    b.close()
print(sum(res),'of',len(res),'passed'); sys.exit(not all(res))
