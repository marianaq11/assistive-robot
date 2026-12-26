import re, sqlite3, subprocess, sys, tempfile, urllib.parse, urllib.request, urllib.error
from contextlib import closing
from pathlib import Path
from datetime import datetime, timezone
from html import unescape
ROOT=Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from robot_memory import Observation
LOCAL_OPENER=urllib.request.build_opener(urllib.request.ProxyHandler({}))
passed=[]
def check(name, condition):
    assert condition, name
    passed.append(name)
    print('PASS', name, flush=True)
def start(db):
    p=subprocess.Popen([sys.executable,'-B',str(ROOT/'demo_app.py'),'--db',str(db),'--port','0'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf-8',cwd=str(Path(db).parent))
    line=p.stdout.readline()
    match=re.search(r'http://127\.0\.0\.1:\d+',line)
    if not match:
        if p.poll() is None:
            p.terminate()
        try:
            _, err=p.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            p.kill()
            _, err=p.communicate()
        raise RuntimeError(f'App startup failed: {line} {err}')
    return p, match[0]
def stop(p):
    try:
        if p.poll() is None:
            p.terminate()
        try:
            p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait(timeout=10)
    finally:
        p.stdout.close()
        p.stderr.close()
def fetch(base,data=None,headers=None,path='/'):
    body=urllib.parse.urlencode(data).encode() if data is not None else None
    req=urllib.request.Request(base+path,body,headers=headers or {})
    try:
        r=LOCAL_OPENER.open(req,timeout=4)
    except urllib.error.HTTPError as e:
        r=e
    with r: return r.code,r.read().decode(),r.headers
def token(html,field):
    return unescape(re.search(fr'name="{field}" value="([^"]+)"',html)[1])
def rows(db):
    with closing(sqlite3.connect(db)) as c:
        return c.execute('select name_key,label,location,confidence,observed_at,source,confirmed_at from confirmed_items order by name_key').fetchall()
with tempfile.TemporaryDirectory(prefix='phase1-qa-') as temp:
    db=Path(temp)/'qa.db'
    p,base=start(db)
    try:
        status,home,headers=fetch(base)
        check('Actual startup at loopback and home 200',status==200 and base.startswith('http://127.0.0.1:'))
        check('Simulation and no live camera/microphone/motors/recognition explicitly disclosed',all(x in home for x in ['Software simulation','no camera, microphone, motors, or live AI recognition','does not know where an item currently is']))
        check('No external script/resource links, no cache, restrictive CSP',not re.search(r'(?:src|href)="https?://',home) and headers.get('Cache-Control')=='no-store' and "default-src 'none'" in headers['Content-Security-Policy'])
        csrf=token(home,'csrf')
        def form(action,expected=200,**kw):
            status,html,_=fetch(base,dict(csrf=csrf,action=action,**kw))
            assert status==expected,(action,status,html[:200])
            return html
        h=form('lookup',label='missing')
        check('Unknown item explicit', 'No confirmed location recorded for <strong>missing' in h)
        old=rows(db)
        h=form('simulate',scene='keys')
        c=token(h,'candidate')
        check('Candidate visible and unsaved', 'Nothing has been saved.' in h and rows(db)==old and '95%' in h)
        h=form('confirm',candidate=c,label='House Keys',location='desk drawer')
        check('Edit then confirm updates DB only after explicit confirmation', len(rows(db))==1 and rows(db)[0][0:4]==('house keys','House Keys','desk drawer',0.95) and rows(db)[0][5]=='corrected simulation')
        check('Confirmed record includes valid UTC observation and confirmation timestamps', all(datetime.fromisoformat(rows(db)[0][i]).utcoffset()==timezone.utc.utcoffset(None) for i in [4,6]))
        h=form('lookup',label='  HOUSE KEYS ')
        check('Lookup casefolds/trims, says last confirmed and may have moved', 'desk drawer' in h and 'was last confirmed seen' in h and 'It may have moved since then' in h)
        h=form('confirm',expected=400,candidate=c,label='house keys',location='replay')
        check('Replay rejected',rows(db)[0][2]=='desk drawer')
        h=form('simulate',scene='keys')
        c=token(h,'candidate')
        form('reject',candidate=c)
        h=form('confirm',expected=400,candidate=c,label='house keys',location='rejected')
        check('Rejected observation cannot persist or replay',rows(db)[0][2]=='desk drawer')
        h=form('simulate',scene='uncertain')
        c=token(h,'candidate')
        check('Low confidence shown and confirm hidden','Too uncertain to save' in h and 'Confirm and save sample' not in h)
        form('confirm',expected=400,candidate=c,label='house keys',location='uncertain override')
        check('Forged low-confidence confirm blocked server-side',rows(db)[0][2]=='desk drawer')
        form('simulate',scene='none')
        check('No detection never saves',rows(db)[0][2]=='desk drawer')
        form('simulate',scene='bogus',expected=400)
        form('manual',expected=400,label='   ',location='bed')
        form('manual',expected=400,label='keys',location='\x00bad')
        form('manual',expected=400,label='x'*121,location='bed')
        check('Malformed scene/blank/control/overlong input rejected with no mutation',len(rows(db))==1)
        h=form('manual',label='WALLET',location='pocket')
        check('Manual add is labeled manual, no confidence fabricated',rows(db)[1][0:4]==('wallet','WALLET','pocket',None) and rows(db)[1][5]=='manual')
        h=form('simulate',scene='wallet')
        c=token(h,'candidate')
        form('manual',label='wallet',location='newer bag')
        form('confirm',expected=400,candidate=c,label='wallet',location='older scene')
        check('Older pending observation cannot overwrite more recent confirmation',rows(db)[1][2]=='newer bag')
        h=form('manual',label='<script>alert(1)</script>',location='"><img src=x onerror=alert(1)>')
        check('HTML escaped, no executable injection','<script>alert(1)</script>' not in h and '&lt;script&gt;alert(1)&lt;/script&gt;' in h and '<img src=x onerror=alert(1)>' not in h)
        form('forget',label='<script>alert(1)</script>')
        check('Forget removes specified local record',len(rows(db))==2)
        status,_,_=fetch(base,dict(csrf='wrong',action='manual',label='bad',location='bad'))
        check('Invalid CSRF rejected',status==403 and len(rows(db))==2)
        status,_,_=fetch(base,dict(csrf=csrf,action='manual',label='bad',location='bad'),headers={'Origin':'https://malicious.invalid'})
        check('Cross-origin POST rejected',status==403 and len(rows(db))==2)
        status,_,_=fetch(base,headers={'Host':'malicious.invalid'})
        check('Unapproved Host rejected',status==403)
        status,_,_=fetch(base,path='/unapproved')
        check('Unsupported route rejected',status==404)
    finally:
        stop(p)
    p,base=start(db)
    try:
        status,home,_=fetch(base)
        csrf=token(home,'csrf')
        status,h,_=fetch(base,dict(csrf=csrf,action='lookup',label='WALLET'))
        check('Restart persistence via actual HTTP entrypoint',status==200 and 'newer bag' in h and len(rows(db))==2)
        form('forget',label=' wallet ')
        check('Forget after restart works case-insensitively',len(rows(db))==1 and rows(db)[0][0]=='house keys')
    finally:
        stop(p)
    for i,bad in enumerate([float('nan'),float('inf'),-0.01,1.01,True,'0.5']):
        try:
            Observation('x','y',bad,datetime.now(timezone.utc),'simulated')
            raise AssertionError(f'Confidence accepted: {bad!r}')
        except ValueError: pass
    check('Observation rejects nonfinite/out-of-range/non-numeric/boolean confidence',True)
print('TOTAL',len(passed),'independent checks passed')
