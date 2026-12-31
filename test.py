import socket
import json, tempfile, threading, time, runpy
from http.server import HTTPServer, BaseHTTPRequestHandler, SimpleHTTPRequestHandler
from pathlib import Path
from functools import partial
from shutil import copy

class Status(BaseHTTPRequestHandler):
    def do_GET(self):
        assert self.path=='/server-status?auto'
        self.send_response(200)
        self.end_headers()
        self.wfile.write(f'Total Accesses: {i+100}\nUptime: {age}\nBusyWorkers: 3\nIdleWorkers: 7\nTotal Duration: {i*55}\nTotal kBytes: {i*60}\nScoreboard: W____\nReqPerSec: 0.5\n'.encode())
    def log_message(self,*a): pass

def serve(handler):
    server=HTTPServer(('127.0.0.1',0),handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    return server.server_port

m=runpy.run_path('apachestats-log')
port=serve(Status)
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    end=int(time.time())//60*60
    for i in range(21):
        age=1000+i*60 if i<20 else 10
        m['collect'](root,port,end+(i-20)*60)
    m['export'](root,root,end)
    assert json.loads((root/'current.json').read_text())['hostname']==socket.gethostname()
    rows=json.loads((root/'day.json').read_text())['rows']
    assert rows[-2][1]==0.01667 and rows[-1][1] is None, rows[-2:]
    data=json.loads((root/'day.json').read_text())
    row=dict(zip(data['columns'],rows[-2]))
    assert row['duration_ms']==55 and row['bytes_s']==1024 and row['score_writing']==1
    assert rows[-1][data['columns'].index('duration_ms')] is None
    stamps=[(root/f).stat().st_mtime_ns for f in ('month.json','year.json')]
    m['export'](root,root,end+1)
    assert stamps==[(root/f).stat().st_mtime_ns for f in ('month.json','year.json')]
    for pid in ('1','2'):
        proc=root/pid
        proc.mkdir()
        (proc/'comm').write_text('apache2')
        (proc/'cmdline').write_text('(wsgi:belegung) -k start')
        (proc/'status').write_text('VmRSS: 1024 kB')
    (proc/'smaps_rollup').write_text('header\nPss: 512 kB')
    groups=m['memory'](root)
    assert groups['all']['pss'] is None
    assert groups['wsgi-belegung']==dict(rss=2,processes=2,pss=None)
    print('RRD, counters, cache and WSGI OK')
    # Existing lines are intentionally skipped. Simulate a partial write and
    # two rotations across collector invocations, with the same timestamp.
    log=root/'access.log'
    config=root/'logs.json'
    config.write_text(json.dumps({'demo':{'path':str(log),'format':'combinedio_duration'}}))
    line=b'192.0.2.1 - - [31/Dec/2026:00:40:00 +0100] TLSv1.3 AES "PROPFIND /private HTTP/1.1" 207 12 "-" "agent" 60 120 4000\n'
    assert m['decode_log'](line,3)[1:]==(b'PROPFIND',2,[60,120,4000])
    simple=line.replace(b'TLSv1.3 AES ',b'').split(b' 60 120')[0]
    assert m['decode_log'](b'host '+simple,0)[-1]==[]
    assert m['decode_log'](simple+b' 60 120',2)[-1]==[60,120]
    log.write_bytes(line)
    def scan(minutes):
        return m['access'](root,config,end-minutes*60)
    assert 'Start' in scan(5)['demo']['note']
    with log.open('ab') as out:
        out.write(line+line[:25])
    scan(4)
    state=root/'access-demo.json'
    def sample():
        return json.loads(state.read_text())
    assert sample()['totals'][0]==1
    with log.open('ab') as out:
        out.write(line[25:]+line.replace(b'207 12',b'503 12').replace(b'4000\n',b'1550000\n'))
    log.rename(root/'access.log.1')
    log.write_bytes(line+b'bad\n')
    assert 'Rotation' in scan(3)['demo']['note']
    assert sample()['totals'][:11]==[3,0,2,0,0,1,180,360,1,3,1]
    assert sample()['peak']==3
    assert '/private' not in state.read_text()
    scan(2)
    assert sample()['totals'][0]==0
    log.write_bytes(b'bad\n')
    assert 'gekürzt' in scan(1)['demo']['note']
    with log.open('ab') as out:
        out.write(line)
    sources=scan(0)
    (root/'sources.json').write_text(json.dumps(sources))
    m['export'](root,root,end)
    logs=json.loads((root/'day.json').read_text())['logs']
    stats=dict(zip(logs['columns'],logs['sources']['demo'][1][1:]))
    assert stats['incoming']==3 and stats['outgoing']==6 and stats['p95']==2000, stats
    assert stats['p50']==4 and stats['peak']==3
    a,b=root/'a',root/'b'
    a.write_bytes(line)
    b.write_bytes(line)
    link=root/'current'
    link.symlink_to(a)
    cfg=dict(path=str(link),format='combinedio_duration')
    first=m['batch'](cfg,{})
    with a.open('ab') as out:
        out.write(line)
    link.unlink()
    link.symlink_to(b)
    assert m['batch'](cfg,first)['totals'][0]==2
    link.unlink()
    config.write_text(json.dumps({'missing':cfg}))
    assert scan(0)['missing']['format']=='error'
    print('Access log rotation, offsets, histogram, missing source and export OK')
    # cronolog: calendar rollover, missing/dangling/stale links, late writes,
    # migration from an inode cursor, compressed archive and missed days.
    import bz2, datetime
    def when(day):
        return int(datetime.datetime.fromisoformat(day).timestamp())
    daily=m['daily_batch']
    template=str(root/'%Y/%m/site-%Y%m%d-access.log')
    def dayfile(day):
        p=Path(datetime.datetime.fromisoformat(day).strftime(template))
        p.parent.mkdir(parents=True,exist_ok=True)
        return p
    dec=dayfile('2026-12-31')
    dec.write_bytes(line)
    link.symlink_to(dec)
    daily_cfg=dict(cfg,template=template)
    old=m['batch'](cfg,{})
    old['time']=when('2026-12-31T23:58')
    fresh=daily(daily_cfg,{},old['time'])
    assert fresh['days']['2026-12-31']['offset']==len(line)
    with dec.open('ab') as out:
        out.write(line)
    midnight=when('2027-01-01')
    pending=daily(daily_cfg,old,midnight)
    assert pending['totals'][0]==1 and 'Warte' in pending['note']
    jan=dayfile('2027-01-01')
    jan.write_bytes(line*2)
    new=daily(daily_cfg,pending,midnight+60)
    assert new['totals'][0]==2 and 'abweichend' in new['note']
    dec.with_suffix('.log.bz2').write_bytes(bz2.compress(line*3))
    dec.unlink()
    after=daily(daily_cfg,new,midnight+120)
    assert after['totals'][0]==1 and 'nicht erreichbar' in after['note']
    link.unlink()
    link.symlink_to(jan)
    done=daily(daily_cfg,after,midnight+180)
    assert done['totals'][0]==0 and not done['note']
    jan.unlink()
    jan.with_suffix('.log.bz2').write_bytes(bz2.compress(line*4))
    dayfile('2027-01-02').with_suffix('.log.bz2').write_bytes(bz2.compress(line*5))
    dayfile('2027-01-03').write_bytes(line*3)
    recovered=daily(daily_cfg,done,when('2027-01-03'))
    assert recovered['totals'][0]==10
    assert daily(daily_cfg,recovered,when('2027-01-03T00:01'))['totals'][0]==0
    config.write_text(json.dumps({'calendar':daily_cfg}))
    assert m['access'](root,config,when('2027-01-03'))['calendar']['format']=='combinedio_duration'
    assert 'Warte' in m['access'](root,config,when('2027-01-04'))['calendar']['note']
    print('Calendar, cursor migration, broken symlink, .bz2 and year rollover OK')
    # Apache GlobalLog includes virtual hosts with independent CustomLogs.
    shared=root/'compact.log'
    one=b'one.test 1798678094 GET 200 92 210 311\n'
    two=b'two.test 1798678094 PROPFIND 404 79 397 1500000\n'
    shared.write_bytes(one)
    global_access=m['global_access']
    global_access(root,end-180,shared)
    with shared.open('ab') as out:
        out.write(one+one+two+b'broken\n')
    global_access(root,end-120,shared)
    with shared.open('ab') as out:
        out.write(two)
    shared.rename(root/'compact.log.1')
    shared.write_bytes(one)
    global_access(root,end-60,shared)
    global_access(root,end-60,shared)
    with shared.open('ab') as out:
        out.write(two)
    shared_sources=global_access(root,end,shared)
    (root/'sources.json').write_text(json.dumps({**sources,**shared_sources}))
    m['export'](root,root,end)
    logs=json.loads((root/'day.json').read_text())['logs']
    all_hosts,host1,host2=shared_sources
    assert host1.endswith('one.test') and host2.endswith('two.test')
    def logged(label,index):
        return dict(zip(logs['columns'],logs['sources'][label][index][1:]))
    assert logged(all_hosts,0)['peak']==3
    assert logged(all_hosts,0)['invalid']>0
    assert logged(host1,0)['peak']==2 and logged(host1,0)['mean']==0.311
    assert logged(host2,0)['four']>0 and logged(host2,0)['dav']>0
    assert logged(host2,0)['p95']==2000
    assert logged(all_hosts,1)['peak']==2
    assert logged(host1,2)['req']==0 and logged(host2,2)['peak']==1
    print('GlobalLog aggregation, host selection and rotation OK')
    import sys
    if '--browser' in sys.argv:
        from playwright.sync_api import sync_playwright
        copy('web/index.html',root)
        port=serve(partial(SimpleHTTPRequestHandler,directory=tmp))
        with sync_playwright() as pw:
            import os
            browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'))
            page=browser.new_page()
            page.goto(f'http://127.0.0.1:{port}/')
            page.wait_for_function('view.length>5',timeout=3000)
            assert page.locator('#host').text_content()==socket.gethostname()
            assert page.title()==socket.gethostname()+' · apachestats'
            assert page.locator('#source').input_value()=='demo'
            assert 'p95' in page.locator('main').inner_text()
            page.select_option('#source',label=host2)
            assert 'p95' in page.locator('main').inner_text()
            assert 'Log-Traffic' in page.locator('main').inner_text()
            box=page.locator('canvas').first.bounding_box()
            page.mouse.move(box['x']+20,box['y']+30)
            page.mouse.down()
            page.mouse.move(box['x']+400,box['y']+30)
            page.mouse.up()
            assert page.evaluate('view.length<rows.length && charts.length>=12')
            page.click('#reset'); page.wait_for_function('view.length===rows.length')
            assert page.evaluate('view.length===rows.length')
            assert page.evaluate("axis(251,true).gap===50")
            assert page.evaluate("elapsed(270764)==='3 d 3 h 12 min 44 s'")
            page.evaluate("""() => {
              const group={processes:2,rss:116.09,pss:null};
              statusPanel({time:Date.now()/1000,metrics:{},groups:{all:group,wsgi:group}});
            }""")
            assert 'PSS' not in page.locator('#memory').text_content()
            assert '116,1 MiB' in page.locator('#memory').text_content()
            page.evaluate("""() => {
              statusPanel({time:Date.now()/1000,metrics:{},groups:{httpd:{processes:1,rss:10,pss:6}}});
            }""")
            assert 'PSS' in page.locator('#memory').text_content()
            print('Zoom and dashboard formatting OK')
