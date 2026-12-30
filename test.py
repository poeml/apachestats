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
