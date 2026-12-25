"""Fehler aus dem Review, behoben in 1.15.3: Enter nur bei Treffer im Namen, Bewertungs-Popup beim Zurücknehmen,
Reste über Ablage und Export/Import, Import mit fehlenden Feldern, Sicherung ohne bekannten Benutzer.
Heute ist Samstag, 14.11.2026. w0 = Brotzeit heute Abend, w1 = Chili con Carne morgen Abend."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import start, load_state

st = load_state()
st['events'].append({'uid': 'r1', 'summary': 'Kürbissuppe', 'start': '2026-11-16T12:00:00', 'end': '2026-11-16T13:00:00',
                     'description': json.dumps({'v': 1, 'slot': 'mittag', 'status': 'geplant', 'portionen': 2, 'gericht_uid': 'g22', 'eingekauft': True, 'reste': True, 'notiz': 'im Kühlschrank'})})
st['config']['ablage'] = [{'id': 'a1', 'name': 'Kürbisrisotto', 'gericht_uid': 'g37', 'portionen': 2, 'eingekauft': False, 'notiz': 'erst Reis kaufen'}]
bk = lambda i, uid: {'uid': 'k%s%d' % (uid, i), 'summary': 'x', 'status': 'needs_action', 'description': json.dumps(
    {'app': 'essensplaner', 'version': '1.13.0', 'exported': '2026-11-0%dT10:00:00.000Z' % i, 'settings': {}, 'gemeinsam': {}, 'user': {'id': uid, 'name': uid}})}
st['cfgItems'] = [bk(i, u) for u in ('u1', 'u2') for i in range(1, 6)]


def patch(js):
    js = js.replace('class FW{', 'window.__R=R;class FW{', 1)
    a = "if(m.type==='auth/current_user'){"
    assert a in js
    return js.replace(a, "if(m.type==='auth/current_user'&&!window.__userOk){r({id:m.id,type:'result',success:false,error:{code:'unknown_error',message:'weg'}});return}" + a, 1)


with start(state=st, patch=patch) as T:
    pg, J, ok, U = T.pg, T.J, T.ok, T.U

    def wait(js, ms=5000):
        for _ in range(ms // 50):
            if J('!!(%s)' % js):
                return True
            pg.wait_for_timeout(50)
        return False
    ev = lambda f: J("window.__R.events.filter(e=>%s).map(e=>Object.assign(JSON.parse(e.description),{uid:e.uid,summary:e.summary,start:e.start}))" % f)
    card = "document.querySelector('.swipe[data-uid=%s]')"
    pg.goto(U + '#woche'); wait(card % 'r1')
    ok('Ohne bekannten Benutzer keine Startfrage', J("document.getElementById('sheet').hidden"))

    # 10) Enter
    def enter(text):
        J("document.querySelector('.slotbtn[data-d=\"2026-11-17\"],.daysec[data-day=\"2026-11-17\"] .dayadd').click()"); pg.wait_for_timeout(150)
        J("document.querySelector('.sheet-dayadd [data-a=pick]')&&document.querySelector('.sheet-dayadd [data-a=pick]').click()"); pg.wait_for_timeout(150)
        n = J("window.__R.events.length")
        pg.fill('#pq', text); pg.wait_for_timeout(100); pg.keyboard.press('Enter'); wait("window.__R.events.length>%d" % n); pg.wait_for_timeout(150)
        return J("window.__R.events[window.__R.events.length-1].summary")
    e1 = enter('Zwei'); ok('Enter: Treffer nur in Zutaten gibt freien Eintrag', e1 == 'Zwei', e1)
    e2 = enter('risotto'); ok('Enter: einziger Treffer im Namen', e2 == 'Kürbisrisotto', e2)
    e3 = enter('brotzeit'); ok('Enter: gleicher Name', e3 == 'Brotzeit', e3)

    # 11) Popup
    hat = "document.querySelector('.swipe[data-uid=w0] .chkbox').click()"
    J(hat); wait("!document.getElementById('rate').hidden"); J(hat)
    ok('Zurücknehmen schließt das Popup', wait("document.getElementById('rate').hidden") and wait("JSON.parse(window.__R.events.find(e=>e.uid==='w0').description).status==='geplant'"))

    # 12) Reste über die Ablage
    pg.wait_for_timeout(400)
    b = J("(()=>{const c=document.querySelector('.swipe[data-uid=r1] .ecard');c.scrollIntoView({block:'center'});const r=c.getBoundingClientRect();return [r.x+r.width*.7,r.y+r.height/2]})()")
    pg.mouse.move(*b); pg.mouse.down()
    for k in range(1, 16):
        pg.mouse.move(b[0] - k * 9, b[1]); pg.wait_for_timeout(16)
    pg.mouse.up(); wait("document.querySelector('[data-a=moveablage]')"); pg.wait_for_timeout(200)  # nach einem Wisch sind Klicks 80 ms gesperrt
    J("document.querySelector('[data-a=moveablage]').click()"); wait("!window.__R.events.some(e=>e.uid==='r1')")
    ok('Ablage kennt Reste', J("window.__R.config.ablage.find(a=>a.name==='Kürbissuppe').reste") is True)
    wait("document.querySelectorAll('.abl-chip').length===2 && document.getElementById('sheet').hidden")
    J("[...document.querySelectorAll('.abl-chip')].find(c=>c.textContent.includes('Kürbissuppe')).click()"); pg.wait_for_timeout(200)
    J("document.querySelector('[data-a=abto][data-d=\"2026-11-18\"][data-slot=mittag]').click()"); wait("window.__R.events.some(e=>e.summary==='Kürbissuppe')")
    r = ev("e.summary==='Kürbissuppe'&&e.start.startsWith('2026-11-18')")
    ok('Wieder eingeplant: weiter Reste', len(r) == 1 and r[0].get('reste') is True and r[0].get('notiz') == 'im Kühlschrank', r)
    pg.wait_for_timeout(300)

    # 12) Export, 14) Import mit fehlenden Feldern
    pg.goto(U + '#einstellungen/daten'); wait("document.querySelector('[data-a=expplan]')")
    J("document.querySelector('[data-a=expplan]').click()"); pg.wait_for_timeout(200)
    exp = json.loads(J("document.querySelector('.sheet textarea').value"))
    x = [t for t in exp['termine'] if t['gericht'] == 'Kürbissuppe' and t['datum'] == '2026-11-18']
    ok('Export enthält Reste', len(x) == 1 and x[0].get('reste') is True, x)
    J("document.querySelector('[data-a=closesheet]').click()"); pg.wait_for_timeout(200)

    def imp(data):
        J("document.querySelector('[data-a=impplan]').click()"); pg.wait_for_timeout(150)
        pg.fill('#imp_text', json.dumps(data, ensure_ascii=False)); J("document.querySelector('[data-a=impcheck]').click()"); pg.wait_for_timeout(200)
        t = J("document.querySelector('.sheet').innerText")
        if not J("document.querySelector('[data-a=impapply]').disabled"):
            J("document.querySelector('[data-a=impapply]').click()"); wait("document.getElementById('sheet').hidden")
        else:
            J("document.querySelector('[data-a=closesheet]').click()")
        pg.wait_for_timeout(200)
        return t
    t = imp(exp); ok('Eigener Export: alles unverändert', '0 neu · 0 geändert' in t, t[:200])
    t = imp({'termine': [], 'ablage': [{'gericht': 'Kürbisrisotto'}]})
    ok('Ablage: fehlende Felder ändern nichts', '1 unverändert' in t and J("window.__R.config.ablage.find(a=>a.id==='a1')").get('notiz') == 'erst Reis kaufen', t[:200])
    imp({'termine': [], 'ablage': [{'gericht': 'Kürbisrisotto', 'portionen': 3}]})
    a = J("window.__R.config.ablage.find(a=>a.id==='a1')")
    ok('Ablage: nur Portionen geändert', (a['portionen'], a['eingekauft'], a['notiz']) == (3, False, 'erst Reis kaufen'), a)
    uid = r[0]['uid']
    imp({'termine': [{'id': uid, 'datum': '2026-11-17', 'gericht': 'Kürbissuppe'}]})
    m = ev("e.uid===%s" % json.dumps(uid))[0]
    ok('Termin: nur Datum geändert', m['start'].startswith('2026-11-17T12') and m.get('notiz') == 'im Kühlschrank' and m.get('portionen') == 2 and m.get('reste') is True and m.get('eingekauft') is True, m)
    imp({'termine': [{'id': uid, 'datum': '2026-11-17', 'gericht': 'Kürbissuppe', 'eingekauft': False}]})
    ok('Termin: nur eingekauft geändert', ev("e.uid===%s" % json.dumps(uid))[0].get('eingekauft') is False)

    # 15) Sicherung
    n = lambda u: J("window.__R.cfgItems.filter(i=>(JSON.parse(i.description).user||{}).id==='%s').length" % u)
    J("document.querySelector('[data-a=bksave]').click()"); wait("document.getElementById('toast').textContent.includes('Benutzer nicht genannt')")
    ok('Benutzer unbekannt: Meldung, nichts gelöscht', 'Nicht gesichert' in J("document.getElementById('toast').textContent") and (n('u1'), n('u2'), J("window.__R.cfgItems.length")) == (5, 5, 10))
    J("window.__userOk=true"); J("document.querySelector('[data-a=bksave]').click()"); wait("document.getElementById('toast').textContent==='Einstellungen gesichert'")
    ok('Danach nur eigene aufgeräumt', (n('u1'), n('u2'), J("window.__R.cfgItems.length")) == (5, 5, 10))
    ok('Keine JS-Fehler', not T.errs, T.errs[:5])
