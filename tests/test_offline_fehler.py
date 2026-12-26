"""Warteschlange bei schlechter Verbindung und Konflikten: HA noch nicht bereit, Abriss beim Senden, fremde Änderungen,
Löschen eines gerade gesendeten Eintrags, anderer Kalender, abgelaufene Anmeldung, zweites Fenster.
Dazu: Abbrechen bei der Rückfrage im Rezeptformular behält die Eingaben. Heute ist Samstag, 14.11.2026."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import start


def patch(js):
    js = js.replace('class FW{', 'window.__R=R;class FW{', 1)
    # __calMode: 'verloren' = HA führt aus, aber die Verbindung reißt vor der Antwort ab. 'fehler' = HA lehnt ab.
    a = "if(m.type==='calendar/event/create'){R.events.push("
    assert a in js
    js = js.replace(a, "if(m.type.indexOf('calendar/event/')===0&&window.__calMode==='fehler'){r({id:m.id,type:'result',success:false,error:{code:window.__calCode||'not_found',message:'Entity not found'}});return}\n" + a, 1)
    b = "r({id:m.id,type:'result',success:true,result:null})}\nclose()"
    assert b in js
    js = js.replace(b, "if(m.type.indexOf('calendar/event/')===0&&window.__calMode==='verloren'){window.__calMode='';setTimeout(()=>this.close(),3);return}\n" + b, 1)
    c = "if(m.type==='auth'){"
    js = js.replace(c, "if(m.type==='auth'&&window.__authBad){r({type:'auth_invalid'});return}\n" + c, 1)
    d = "if(u.indexOf('/api/calendars/')>=0)return Promise.resolve("
    assert d in js
    return js.replace(d, "if(u.indexOf('/api/calendars/')>=0){(window.__cals=window.__cals||[]).push(u)}if(u.indexOf('/api/calendars/')>=0&&window.__calDown)return Promise.resolve(new Response('{}',{status:404}));" + d, 1)


OFF = "localStorage.setItem('__fake_offline','1'); window.__ws.close()"
ON = "localStorage.removeItem('__fake_offline'); window.dispatchEvent(new Event('online'))"
QUEUE = "JSON.parse(localStorage.getItem('essensplaner_queue')||'[]')"


def helpers(pg):
    J = lambda js: pg.evaluate(js)

    def wait(js, ms=6000):
        # Eigene Schleife: wait_for_function braucht eval, das verbietet die CSP der App
        for _ in range(ms // 50):
            if J('!!(%s)' % js):
                return True
            pg.wait_for_timeout(50)
        return False

    def offline():
        J(OFF); wait("!document.getElementById('banner').hidden")

    def online():
        J(ON)

    def plan(day, name):
        J("document.querySelector('.slotbtn[data-d=\"%s\"][data-slot=abend]').click()" % day)
        pg.fill('#pq', name); pg.wait_for_timeout(100); pg.keyboard.press('Enter')
        wait("[...document.querySelectorAll('.ecard h2')].some(h=>h.textContent===%s)" % json.dumps(name))

    empty = lambda: wait("!localStorage.getItem('essensplaner_queue')")
    in_ha = lambda name: J("window.__R.events.filter(e=>e.summary===%s).length" % json.dumps(name))
    shown = lambda name: J("[...document.querySelectorAll('.ecard h2')].filter(h=>h.textContent===%s).length" % json.dumps(name))
    return J, wait, offline, online, plan, empty, in_ha, shown


with start(patch=patch) as T:
    pg, ok, U = T.pg, T.ok, T.U
    J, wait, offline, online, plan, empty, in_ha, shown = helpers(pg)
    ready = "document.querySelectorAll('.daycal').length===5 && !!document.querySelector('.swipe[data-uid=w1]')"

    def buy(uid):
        # Solange die vorige Aktion läuft (bis der Kalender neu geladen ist), nimmt die App keinen Tipp an.
        # Einen angenommenen Knopf sperrt sie sofort, daran erkennt der Test, dass der Tipp gezählt hat.
        assert wait("(()=>{const b=document.querySelector('.swipe[data-uid=\"%s\"] .buybox');b.click();return b.disabled})()" % uid)

    pg.goto(U + '#woche'); wait(ready)

    # 1) HA startet gerade neu: Verbindung da, Kalender noch nicht
    offline(); plan('2026-11-16', 'Eins')
    J("window.__calDown=true"); online(); pg.wait_for_timeout(1200)
    ok('HA nicht bereit: Auftrag bleibt', len(J(QUEUE)) == 1 and shown('Eins') == 1, J(QUEUE))
    ok('Hinweis auf wartende Änderung', wait("document.getElementById('banner').textContent.includes('1 Änderung wartet auf Home Assistant')"), J("document.getElementById('banner').textContent"))
    J("window.__calDown=false; window.__calMode='fehler'"); offline(); online(); pg.wait_for_timeout(1000)
    ok('HA lehnt vorübergehend ab: Auftrag bleibt', len(J(QUEUE)) == 1, J(QUEUE))
    J("window.__calMode=''"); offline(); online()
    ok('Danach übertragen', empty() and in_ha('Eins') == 1)

    # 5) Abriss nach dem Anlegen: kein doppelter Eintrag
    offline(); plan('2026-11-17', 'Xaver zwei')
    J("window.__calMode='verloren'"); online()
    ok('Nach Abriss nicht doppelt', empty() and in_ha('Xaver zwei') == 1 and wait("[...document.querySelectorAll('.ecard h2')].filter(h=>h.textContent==='Xaver zwei').length===1"), in_ha('Xaver zwei'))

    # 4) Abriss beim Antippen mit Verbindung: Änderung wird eingereiht
    J("window.__calMode='verloren'; window.__R.events.find(e=>e.uid==='w1')"); buy('w1')
    ok('Abriss beim Antippen: kommt an', wait("JSON.parse(window.__R.events.find(e=>e.uid==='w1').description).eingekauft===true") and empty())
    ok('Bleibt sichtbar markiert', wait("!!document.querySelector('.swipe[data-uid=w1] .buybox.on')"))

    # 6) Jemand anderes ändert denselben Eintrag
    offline(); buy('w1')
    J("(()=>{const e=window.__R.events.find(x=>x.uid==='w1');const m=JSON.parse(e.description);m.notiz='von Anna';m.eingekauft=true;e.description=JSON.stringify(m);e.start='2026-11-18T18:00:00';e.end='2026-11-18T19:00:00'})()")
    online(); empty()
    w1 = J("window.__R.events.find(e=>e.uid==='w1')"); m = json.loads(w1['description'])
    ok('Fremde Änderung bleibt, eigene kommt dazu', w1['start'].startswith('2026-11-18') and m.get('notiz') == 'von Anna' and m.get('eingekauft') is False, w1)

    # 7) Offline angelegt, gelöscht, Verbindung kommt innerhalb der Rückgängig-Zeit
    wait("!!document.querySelector('.daysec[data-day=\"2026-11-15\"] .slotbtn[data-slot=abend]')")  # w1 liegt nach dem Neuladen am 18.
    offline()
    J("document.querySelector('.daysec[data-day=\"2026-11-15\"] .slotbtn[data-slot=abend]').click()")
    pg.fill('#pq', 'Drei'); pg.wait_for_timeout(100); pg.keyboard.press('Enter'); wait("[...document.querySelectorAll('.ecard h2')].some(h=>h.textContent==='Drei')")
    J("[...document.querySelectorAll('.ecard')].find(c=>c.textContent.includes('Drei')).querySelector('.ctext').click()")
    J("document.querySelector('[data-a=entrydel]').click()"); pg.wait_for_timeout(200)
    online(); empty(); pg.wait_for_timeout(300)
    ok('Gelöschter Eintrag taucht nicht auf', shown('Drei') == 0)
    ok('Und ist danach auch in HA weg', wait("!window.__R.events.some(e=>e.summary==='Drei')", 9000) and shown('Drei') == 0, in_ha('Drei'))

    # Offenes Fenster mit vorläufiger ID: Speichern wirkt nach der Übertragung
    offline()
    J("document.querySelector('.daysec[data-day=\"2026-11-15\"] .slotbtn[data-slot=abend]').click()")
    pg.fill('#pq', 'Vier'); pg.wait_for_timeout(100); pg.keyboard.press('Enter'); wait("[...document.querySelectorAll('.ecard h2')].some(h=>h.textContent==='Vier')")
    J("[...document.querySelectorAll('.ecard')].find(c=>c.textContent.includes('Vier')).querySelector('.ctext').click()"); pg.wait_for_timeout(200)
    online(); empty(); pg.wait_for_timeout(300)
    pg.fill('#e_note', 'nachgetragen'); J("document.querySelector('[data-a=entrysave]').click()")
    ok('Offenes Fenster speichert in den echten Eintrag', wait("window.__R.events.filter(e=>e.summary==='Vier').length===1 && JSON.parse(window.__R.events.find(e=>e.summary==='Vier').description).notiz==='nachgetragen'"))

    # 8) Übertragen, aber das Neuladen danach scheitert
    offline(); buy('w0')
    J("(()=>{const s=window.__ws;const o=WebSocket.prototype.send;WebSocket.prototype.send=function(x){if(x.indexOf('calendar/event/update')>=0)window.__calDown=true;return o.call(this,x)}})()")
    online(); empty(); pg.wait_for_timeout(500)
    ok('Gesendete Änderung bleibt sichtbar', J("!!document.querySelector('.swipe[data-uid=w0] .buybox.on')"))
    J("window.__calDown=false")

    # In HA gelöschter Eintrag: wird gemeldet, blockiert nichts
    offline(); buy('w0'); J("window.__R.events=window.__R.events.filter(e=>e.uid!=='w0'); window.__calDown=false"); online(); empty()
    ok('Gelöschter Termin wird gemeldet', wait("document.getElementById('toast').textContent.includes('1 Änderung ging nicht')"), J("document.getElementById('toast').textContent"))

    # 3) Auftrag für einen anderen Kalender wird dorthin gesendet
    offline(); plan_q = "(()=>{const q=[{id:'x1',op:'create',cal:'calendar.alt',localUid:'local-alt1',event:{summary:'Alt',dtstart:'2026-11-16T12:00:00+01:00',dtend:'2026-11-16T13:00:00+01:00',description:'{\"cid\":\"local-alt1\"}'}}];localStorage.setItem('essensplaner_queue',JSON.stringify(q))})()"
    J(plan_q); J("window.__calDown=false"); online()
    ok('Alter Kalender: gesendet statt verworfen', empty() and J("(window.__sent||[]).some(m=>m.type==='calendar/event/create'&&m.entity_id==='calendar.alt')"))
    ok('Keine JS-Fehler', not [e for e in T.errs if '404' not in e], T.errs[:5])

# 5b) Zwei Fenster mit derselben Warteschlange
with start(patch=patch) as T:
    pg, ok, U = T.pg, T.ok, T.U
    J, wait, offline, online, plan, empty, in_ha, shown = helpers(pg)
    pg.goto(U + '#woche'); wait("!!document.querySelector('.swipe[data-uid=w1]')")
    offline(); plan('2026-11-16', 'Fenster')
    wait("(localStorage.getItem('essensplaner_snapshot')||'').includes('w1')")  # wird leicht verzögert gespeichert
    p2 = T.ctx.new_page(); p2.clock.install(time='2026-11-14T12:00:00'); p2.goto(U + '#woche')
    ok('Zweites Fenster zeigt die wartende Änderung', helpers(p2)[1]("[...document.querySelectorAll('.ecard h2')].some(h=>h.textContent==='Fenster')"))
    J("localStorage.removeItem('__fake_offline')")
    for p in (pg, p2):
        p.evaluate("window.dispatchEvent(new Event('online'))")
    empty(); pg.wait_for_timeout(1500)
    n = [p.evaluate("(window.__sent||[]).filter(m=>m.type==='calendar/event/create').length") for p in (pg, p2)]
    ok('Zwei Fenster: nur einmal gesendet', sum(n) == 1, n)
    p2.close()

    # 2) Anmeldung läuft ab: Warteschlange bleibt
    pg.route('**/auth/token', lambda r: r.fulfill(status=400, body='{}'))
    offline(); plan('2026-11-17', 'Bleibt')
    J("window.__authBad=true"); online()
    ok('Anmeldung abgelaufen: Anmeldeseite', wait("!!document.querySelector('[data-a=login]')", 9000))
    ok('Änderung bleibt gespeichert', len(J(QUEUE)) == 1 and 'bleiben gespeichert' in J("document.getElementById('toast').textContent"), J(QUEUE))

# 9) Rezeptformular: Rückfrage abbrechen behält die Eingaben
with start(patch=patch) as T:
    pg, ok, U = T.pg, T.ok, T.U
    J, wait, *_ = helpers(pg)
    pg.goto(U + '#rezepte'); wait("document.querySelectorAll('#rlist [data-a=rdetail]').length>10")
    J("document.querySelector('#rlist [data-uid=g4]').click()"); J("document.querySelector('[data-a=editrecipe]').click()")
    pg.fill('#f_note', 'viel getippt'); J("document.querySelector('[data-a=zadd]').click()"); pg.locator('#zlist .zn').last.fill('Neue Zutat')
    J("""(()=>{const r=window.__R.recipes.find(x=>x.uid==='g4');const d=JSON.parse(r.description);d.bewertung=5;r.description=JSON.stringify(d);
      const id=window.__sent.filter(m=>m.type==='todo/item/subscribe').pop().id;window.__ws.onmessage({data:JSON.stringify({id:id,type:'event',event:{items:window.__R.recipes}})})})()""")
    save = lambda: (J("document.querySelector('[data-a=saverecipe]').click()"), wait("!!document.querySelector('[data-a=confirmyes]')"))[1]
    kept = lambda: J("(document.getElementById('f_note')||{}).value") == 'viel getippt' and J("[...document.querySelectorAll('#zlist .zn')].pop().value") == 'Neue Zutat'
    ok('Rückfrage erscheint', save())
    J("document.querySelector('[data-a=confirmno]').click()"); pg.wait_for_timeout(200)
    ok('Abbrechen: Formular mit Eingaben zurück', kept())
    save(); pg.go_back(); pg.wait_for_timeout(300)
    ok('Zurück-Geste: ebenso', kept())
    save(); J("document.querySelector('[data-a=confirmyes]').click()")
    ok('Überschreiben speichert', wait("JSON.parse(window.__R.recipes.find(x=>x.uid==='g4').description).notiz==='viel getippt'") and wait("document.getElementById('sheet').hidden"))
    ok('Keine JS-Fehler im Formular', not T.errs, T.errs[:5])
