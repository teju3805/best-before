"""End-to-end test in Chrome. usage: python3 browser_test.py"""
import json,http.server,threading,functools,re,csv,io,random,math,sys,os
from playwright.sync_api import sync_playwright
ROOT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','site'); OUT=os.environ.get('SHOTS',os.path.join(__import__('tempfile').gettempdir(),'best-before-shots')); os.makedirs(OUT,exist_ok=True)
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(s,*a):pass
    def end_headers(s): [s.send_header(h['key'],h['value']) for h in json.load(open(os.path.join(ROOT,'..','..','vercel.json')))['headers'][1]['headers']];super().end_headers()
srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(H,directory=ROOT)); threading.Thread(target=srv.serve_forever,daemon=True).start(); URL=f'http://127.0.0.1:{srv.server_port}/index.html#play'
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
    import time
    setv=lambda g,i,v:g.locator(i).evaluate("(e,v)=>{e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}))}",str(v))
    room=lambda g,v:(g.click(f'nav a[href="#{v}"]'),g.wait_for_timeout(250))
    g=new(init=FAKE); t=time.time(); g.goto(URL); idle(g); T('shop opens on real loans, game first',g.locator('#stamp').is_visible() and '$' in g.locator('#say').inner_text(),f'{time.time()-t:.1f}s')
    T('shop fonts load from the app itself',g.evaluate("document.fonts.ready.then(()=>['Bowlby One','VT323','Figtree'].every(f=>[...document.fonts].some(x=>x.family.replace(/['\"]/g,'')===f&&x.status==='loaded')))"))
    T('stamp button is on the first screen',g.locator('#stamp').bounding_box()['y']+60<900,str(round(g.locator('#stamp').bounding_box()['y'])))
    g.screenshot(path=OUT+'/play.png',full_page=True)
    g.click('#more'); T('dial and carton agree','4 updates' in g.locator('#dv').inner_text() and '4 UPDATES' in g.locator('#big').text_content())
    setv(g,'#dial',0); T('zero means no date','No date' in g.locator('#dv').inner_text())
    you=sl=0; import itertools
    num=lambda s:int(s.replace('\u2212','-').replace('+',''))
    for r,L in enumerate([0,10,3,5,1,7,2,10]):
        setv(g,'#dial',L); g.click('#stamp'); T0=g.locator('#less').is_disabled(); 
        if r==2: g.wait_for_timeout(1500); g.screenshot(path=OUT+'/run.png',full_page=True)
        g.locator('#skip').count() and g.locator('#onward').count()==0 and g.evaluate("document.getElementById('skip')?.click()"); g.wait_for_selector('#onward',timeout=20000); w=g.locator('#talk p').inner_text()
        k=g.locator('#track .ok').count()-1; sour=g.locator('#track .no').count(); exp=0 if not L else (L if k>=L else -20); you+=exp
        ok=num(g.locator('#sy').inner_text())==you and (sour==1 or k==10) and T0 and (g.locator('#big .is-sour').count()==1)==(sour==1)
        m=re.search(r'ShelfLife said (\d+)',w); s=int(m[1]) if m else 0; sl+=0 if not s else (s if k>=s else -20); ok=ok and num(g.locator('#ss').inner_text())==sl
        T(f'round {r+1} scored correctly',ok,w)
        if r==1: g.screenshot(path=OUT+'/done.png',full_page=True)
        g.click('#onward')
    T('shift ends with a ranking',g.locator('#end .rank div').count()==3 and num(g.locator('#end .me span').nth(1).inner_text())==you,g.locator('#ph').inner_text()); g.screenshot(path=OUT+'/end.png',full_page=True)
    g.context.grant_permissions(['clipboard-read','clipboard-write']); g.click('#brag'); g.wait_for_timeout(200); T('score copies','stamping expiry dates' in g.evaluate('navigator.clipboard.readText()') and 'https://best-before-pied.vercel.app' in g.evaluate('navigator.clipboard.readText()'),g.evaluate('navigator.clipboard.readText()'))
    g.click('#again'); g.wait_for_selector('#stamp'); T('new shift starts at zero',g.locator('#sy').inner_text()=='0')
    g.click('#stamp'); room(g,'check'); g.wait_for_timeout(5500); room(g,'play'); T('leaving mid-round does not break it',g.locator('#onward').count()==1)
    g.click('#snd'); T('sound switches off',g.locator('#snd').inner_text()=='Sound off'); g.reload(); idle(g); T('sound choice is remembered',g.locator('#snd').inner_text()=='Sound off')
    # mix your own
    room(g,'check'); lab=g.locator('.label .big').inner_text(); T('opening person has a mid-length date',bool(re.match(r'[3-6] updates',lab)),lab); g.screenshot(path=OUT+'/mix.png',full_page=True)
    setv(g,'#age',9); T('ageing the carton turns it sour',g.locator('#mc .is-sour').count()==1 and 'sour' in g.locator('#agesay').inner_text(),g.locator('#agesay').inner_text())
    before=g.locator('.gauge').get_attribute('aria-label'); setv(g,'#r4',5); g.wait_for_timeout(250); T('a slider rescoring live',g.locator('.gauge').get_attribute('aria-label')!=before and g.input_value('#x4')=='5')
    T('number box and slider stay together',(g.fill('#x4','50'),g.input_value('#r4'))[1]=='50')
    seen=set()
    for i in range(25):
        w=g.locator('#who').inner_text(); g.click('#next'); g.wait_for_timeout(90); s=g.locator('#out').inner_text(); seen.add(g.locator('.label .big').inner_text())
        if 'NaN' in s or 'undefined' in s: T('no broken text',False,s)
    T('25 real people step through',len(seen)>3,str(sorted(seen)))
    g.fill('#x2',''); T('empty box explained','valid number' in g.locator('#out').inner_text()); g.fill('#x2','-5'); T('negative income refused','valid number' in g.locator('#out').inner_text())
    def put(v,term):
        for i,q in enumerate(v):
            if q is not None: g.fill(f'#x{i}',q)
        g.select_option('#x1',term); g.wait_for_timeout(300); return g.locator('#out').inner_text()
    T('strong applicant accepted','Accepted' in put(['2000',None,'150000','2','5','0','0','0','9','10'],'36')); T('hopeless applicant gets an honest no','No realistic advice' in put(['35000',None,'12000','30','99','8','5','3','9','0'],'60'))
    setv(g,'#t',127); g.wait_for_timeout(300); T('newest day keeps typed values',g.input_value('#x2')=='12000' and '128 of 128' in g.locator('#tw').inner_text())
    g.reload(); idle(g); room(g,'check'); g.click('#next'); n=g.locator('#copy'); g.wait_for_timeout(200); g.context.grant_permissions(['clipboard-read','clipboard-write']); n.click(); g.wait_for_timeout(200); s=g.evaluate('navigator.clipboard.readText()'); T('note copies','not accepted' in s and '\n- ' in s)
    setv(g,'#t',127); g.wait_for_timeout(400); s=g.locator('#out').inner_text(); T('newest AI says future is unknown','nobody knows' in s or 'No realistic' in s)
    # fridge
    room(g,'record'); T('fridge has three shelves of 100',g.locator('.milk i').count()==300 and g.locator('#decay circle').count()==11)
    g.click('#save'); g.wait_for_timeout(200); R=list(csv.DictReader(io.StringIO(g.evaluate('saved[0].data')))); k=sum(int(r['shelflife_broken']) for r in R)/sum(int(r['shelflife_dates']) for r in R)
    g.click('#kc button[data-v=dates]'); T('downloaded CSV adds up to the shelf',f'{100*k:.1f}% broken' in g.locator('#fridge').inner_text(),f'{len(R)} updates, {100*k:.1f}%'); g.click('#kc button[data-v=all]')
    t=time.time(); g.click('#km button[data-v="0"]'); g.wait_for_timeout(120); s=g.locator('#rh').inner_text(); T('changing the buffer answers at once','9.7%' in s,f'{s}'); q=g.locator('#fridge').inner_text(); idle(g); T('live replay agrees with the instant answer',g.locator('#fridge').inner_text()==q,f'{time.time()-t:.1f}s'); g.screenshot(path=OUT+'/fridge-all.png',full_page=True)
    g.click('#kc button[data-v=dates]'); s=g.locator('#rh').inner_text(); T('switching the count reveals the hidden breakage','21.2%' in s and g.locator('.shelf').first.locator('.s').count()==21,s); g.screenshot(path=OUT+'/fridge-dates.png',full_page=True)
    g.click('#kl button[data-v="0.2"]'); idle(g); T('changing the limit works','20%' in g.locator('#rs').inner_text())
    room(g,'play'); T('game restocks with the new settings',g.locator('#stamp').is_visible())
    # own data
    room(g,'data')
    up=lambda n,d:(g.set_input_files('#file',dict(name=n,mimeType='text/csv',buffer=d)),g.wait_for_timeout(300),idle(g))
    for n,d,want in [('empty.csv',b'','no data rows'),('ragged.csv',b'a,b\n1,2\n3','Row 3'),('quote.csv',b'a,b\n"1,2','never closed'),('dup.csv',b'a,a\n1,2','own name'),('wide.csv',b'a,b\n'+b'\n'.join(b'%d,%d'%(i,i) for i in range(50)),'none can be the outcome')]:
        up(n,d); s=g.locator('#err').inner_text() if g.locator('#err').is_visible() else ''; T('bad file explained: '+n,want in s,s)
    up('short.csv',syn(500)); g.select_option('[data-c=income]','up'); g.click('#go'); idle(g); T('too few rows explained','at least 3,240' in g.locator('#err').inner_text())
    up('mine.csv',syn()); T('outcome and good value guessed',g.input_value('#oc')=='paid' and g.input_value('#ov')=='yes'); g.click('#go'); idle(g); T('needs a changeable column','can change' in g.locator('#err').inner_text())
    g.screenshot(path=OUT+'/data.png',full_page=True)
    g.select_option('[data-c=income]','up'); g.select_option('[data-c=debt]','down'); g.select_option('[data-c=when]','skip'); g.click('#go'); idle(g); g.wait_for_timeout(400); s=g.locator('#say').inner_text(); T('game runs on your own data','income' in s and g.locator('#stamp').is_visible(),s.split('\n')[2] if s.count('\n')>1 else s)
    g.click('#stamp'); g.wait_for_selector('#onward',timeout=20000); room(g,'check'); T('sliders follow the new columns',g.locator('#fields .kn').count()==3); room(g,'record'); T('fridge names your file','mine.csv' in g.locator('#rs').inner_text())
    room(g,'data'); up('html.csv',syn(html=True)); T('column names are never run as HTML',g.locator('#cols b').count()==0 and '<b>x</b>' in g.locator('#cols').inner_text())
    g.click('#back'); idle(g); g.wait_for_timeout(300); T('returns to the loans',g.locator('#fields .kn').count()==10 and 'LendingClub' in g.locator('#src').inner_text() and "300 more loans" in g.locator('#pp').inner_text())
    T('no page errors',not g.errs,str(g.errs[:3]))
    g=new(); g.goto(URL); idle(g); g.wait_for_timeout(7000); room(g,'check'); g.select_option('#margin','0.2'); idle(g); T('still works after sitting idle',g.input_value('#margin')=='0.2' and not g.locator('#err').is_visible())
    g=new(reduced_motion='reduce'); g.goto(URL); idle(g); g.click('#stamp'); g.wait_for_selector('#onward',timeout=5000); T('reduced motion respected',g.evaluate("getComputedStyle(document.querySelector('#big .body')).animationName")=='none')
    g=new(init="Object.defineProperty(window,'localStorage',{get(){throw Error('no')}})"); g.goto(URL); idle(g); T('works with storage blocked',g.locator('#stamp').is_visible() and not g.errs)
    g=new(accept_downloads=True); g.goto(URL); idle(g); room(g,'record')
    with g.expect_download() as dl: g.click('#save')
    T('plain browser download works outside Claude',dl.value.suggested_filename=='best-before-track-record.csv' and open(dl.value.path()).read().startswith('update,label') and not g.errs)
    # the story at the front
    HOME=URL.replace('#play',''); g=new(); g.goto(HOME); idle(g); T('site opens on the story',g.locator('.cap.on').inner_text().startswith('AI advice goes bad') and g.evaluate('scrollY')==0)
    heads=[]
    for i in range(9):
        g.wait_for_timeout(1100); heads.append(g.locator('.cap.on').first.locator('h1,h2').inner_text()); g.screenshot(path=f'{OUT}/s{i}.png'); g.click('#nx0')
    g.wait_for_timeout(1300); T('Next walks through every scene to the shop',len(set(heads))==9 and abs(g.evaluate("document.getElementById('shop').getBoundingClientRect().top"))<3,' | '.join(heads))
    T('one caption at a time',g.locator('.cap.on').count()==1)
    g.goto('about:blank'); g.goto(HOME); idle(g); g.click('#go0'); g.wait_for_timeout(1500); T('Skip goes to the game',abs(g.evaluate("document.getElementById('shop').getBoundingClientRect().top"))<3); g.click('#stamp'); g.wait_for_selector('#onward',timeout=20000); T('game plays after the story',True)
    room(g,'record'); T('story leaves other rooms',g.locator('#story').is_hidden()); room(g,'story'); T('Story link replays it',g.evaluate('scrollY')==0 and g.locator('#story').is_visible())
    g.evaluate("scrollTo(0,document.getElementById('story').offsetHeight*.5)"); g.wait_for_timeout(200); g.evaluate('scrollTo(0,0)'); g.wait_for_timeout(200); T('scrolling back rewinds',g.locator('.cap.on').inner_text().startswith('AI advice'))
    T('story has no page errors',not g.errs,str(g.errs[:2]))
    for w,h in ((360,640),(390,844),(844,390)):
        g=new(w,h); g.goto(HOME); idle(g); bad=[]
        for i in range(9):
            g.wait_for_timeout(1000); c=g.locator('.cap.on').first.locator('p').bounding_box(); a=[x for x in (e.bounding_box() for q in ('#a1 svg','#a2 svg','#a3 svg','.pop0.on') for e in g.locator(q).all()) if x and x['width']>30 and 0<=x['x']<w]
            if g.locator('#g0.on').count(): a.append(g.locator('#g0').bounding_box())
            if any(x['y']<c['y']+c['height']-2 for x in a): bad.append((i,round(c['y']+c['height']),[round(x['y']) for x in a]))
            if w==390: g.screenshot(path=f'{OUT}/sm{i}.png')
            g.click('#nx0')
        T(f'story text and drawings never overlap at {w}x{h}',not bad and g.evaluate('document.documentElement.scrollWidth-innerWidth')<=0,str(bad))
    # workers blocked
    g=new(init='delete window.Worker;window.Worker=undefined'); g.goto(URL); idle(g); T('works with background workers blocked',g.locator('#stamp').is_visible() and not g.errs,str(g.errs[:2]))
    # data missing
    g=new(); g.route('**/loans.csv',lambda r:r.fulfill(status=500,body='')); g.goto(URL); g.wait_for_timeout(1500); T('failed download explained','Could not load' in g.locator('#err').inner_text())
    # sizes and themes
    for w in (360,400,720,1280):
        g=new(w,800); g.goto(URL); idle(g)
        for v in ('play','check','record','data','about'):
            g.evaluate(f"location.hash='{v}'"); g.wait_for_timeout(150); o=g.evaluate('document.documentElement.scrollWidth-innerWidth'); 
            if o>0: T(f'no sideways scroll {w} {v}',False,str(o))
            if w==360: g.screenshot(path=f'{OUT}/m-{v}.png',full_page=True)
        T(f'fits {w}px on all five rooms',True)
    g=new(1000,900,color_scheme='dark'); g.goto(URL); idle(g); g.screenshot(path=OUT+'/dark.png',full_page=True); room(g,'record'); g.screenshot(path=OUT+'/dark-fridge.png',full_page=True)
    g=new(); g.goto(URL); idle(g); T('every field has a label',g.evaluate("[...document.querySelectorAll('input,select')].every(e=>e.labels?.length||e.ariaLabel)")); g.keyboard.press('Tab'); T('keyboard reaches the menu',g.evaluate('document.activeElement.tagName')=='A')
    b.close()
print(sum(res),'of',len(res),'passed'); sys.exit(not all(res))
