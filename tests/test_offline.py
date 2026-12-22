"""Offline weiterarbeiten (Plan): ohne Verbindung abhaken, eintragen, bearbeiten, löschen. Die Änderungen
erscheinen sofort, überstehen einen Neustart und werden nach der Rückkehr der Verbindung gesendet.
Rezepte bleiben offline gesperrt. Heute ist Samstag, 14.11.2026. w0 = Brotzeit heute Abend, w1 = Chili morgen Abend."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import start

with start() as T:
    pg, J, ok, errs, U, sent = T.pg, T.J, T.ok, T.errs, T.U, T.sent
    queue = lambda: J("JSON.parse(localStorage.getItem('essensplaner_queue')||'[]')")
    banner = lambda: J("document.getElementById('banner').hidden ? '' : document.getElementById('banner').textContent")
    pg.goto(U + '#woche'); pg.wait_for_timeout(1200)

    J("localStorage.setItem('__fake_offline','1'); window.__ws.close()"); pg.wait_for_timeout(400)
    ok('Banner: offline, Plan änderbar', 'Keine Verbindung' in banner() and 'Den Plan kannst du weiter ändern' in banner(), banner())

    # Abhaken offline
    J("document.querySelector('.swipe[data-uid=w0] .chkbox').click()"); pg.wait_for_timeout(600)
    ok('Gekocht sofort sichtbar', J("document.querySelector('.swipe[data-uid=w0]').dataset.cooked") == 'true')
    ok('Popup ohne Sterne offline', not J("document.getElementById('rate').hidden") and J("document.querySelectorAll('#rate .rate-star').length") == 0)
    J("document.querySelector('#rate [data-a=ratehide]').click()"); pg.wait_for_timeout(200)
    ok('Nichts gesendet, 1 Auftrag', sent('calendar/event/update') == 0 and len(queue()) == 1, queue())
    ok('Banner zählt wartende Änderung', '1 Änderung wartet' in banner(), banner())

    # Eintragen offline
    J("document.querySelector('.slotbtn[data-d=\"2026-11-16\"][data-slot=abend]').click()"); pg.wait_for_timeout(400)
    pg.fill('#pq', 'risotto'); pg.keyboard.press('Enter'); pg.wait_for_timeout(700)
    luid = J("[...document.querySelectorAll('.swipe')].find(s=>s.textContent.includes('Kürbisrisotto'))?.dataset.uid || ''")
    ok('Neuer Eintrag mit vorläufiger ID', luid.startswith('local-'), luid)
    ok('2 Aufträge', len(queue()) == 2)

    # Neuen Eintrag offline bearbeiten: wird ins Anlegen eingerechnet
    J("document.querySelector('.swipe[data-uid=\"%s\"] .ctext').click()" % luid); pg.wait_for_timeout(400)
    pg.fill('#e_note', 'offline notiert'); J("document.querySelector('[data-a=entrysave]').click()"); pg.wait_for_timeout(600)
    q = queue()
    ok('Bearbeiten eingerechnet, weiter 2 Aufträge', len(q) == 2 and json.loads(q[1]['event']['description']).get('notiz') == 'offline notiert', q)

    # Löschen offline (nach der Rückgängig-Zeit)
    J("document.querySelector('.swipe[data-uid=w1] .ctext').click()"); pg.wait_for_timeout(400)
    J("document.querySelector('[data-a=entrydel]').click()"); pg.wait_for_timeout(6800)
    ok('Löschen als dritter Auftrag', len(queue()) == 3 and queue()[2]['op'] == 'delete', queue())
    ok('Gelöschter Eintrag weg', not J("!!document.querySelector('.swipe[data-uid=w1]')"))

    # Rezepte bleiben offline gesperrt
    pg.goto(U + '#rezepte'); pg.wait_for_timeout(600)
    J("document.querySelector('[data-a=newrecipe]').click()"); pg.wait_for_timeout(300)
    ok('Rezept anlegen offline gesperrt', 'Ohne Verbindung' in J("document.getElementById('toast').textContent") and not J("!!document.getElementById('f_name')"))

    # Neustart offline: Stand plus Warteschlange
    pg.goto(U + '#woche'); pg.reload(); pg.wait_for_timeout(1500)
    ok('Nach Neustart: gekocht', J("(document.querySelector('.swipe[data-uid=w0]')||{dataset:{}}).dataset.cooked") == 'true')
    ok('Nach Neustart: neuer Eintrag da', J("[...document.querySelectorAll('.ecard h2')].some(h=>h.textContent==='Kürbisrisotto')"))
    ok('Nach Neustart: gelöschter weg', not J("!!document.querySelector('.swipe[data-uid=w1]')"))
    T.shot('offline-woche.png')

    # Verbindung zurück: Aufträge der Reihe nach senden
    J("localStorage.removeItem('__fake_offline'); window.dispatchEvent(new Event('online'))"); pg.wait_for_timeout(3000)
    ups = J("(window.__sent||[]).filter(m=>m.type==='calendar/event/update').map(m=>[m.uid, JSON.parse(m.event.description).status])")
    crs = J("(window.__sent||[]).filter(m=>m.type==='calendar/event/create').map(m=>[m.event.summary, JSON.parse(m.event.description).notiz])")
    dels = J("(window.__sent||[]).filter(m=>m.type==='calendar/event/delete').map(m=>m.uid)")
    ok('Gesendet: gekocht', ['w0', 'gekocht'] in ups, ups)
    ok('Gesendet: neuer Eintrag mit Notiz', crs == [['Kürbisrisotto', 'offline notiert']], crs)
    ok('Gesendet: Löschen', dels == ['w1'], dels)
    ok('Warteschlange leer', queue() == [] and J("localStorage.getItem('essensplaner_queue')") is None)
    ok('Rückmeldung', '3 Änderungen übertragen' in J("document.getElementById('toast').textContent"), J("document.getElementById('toast').textContent"))
    uid2 = J("[...document.querySelectorAll('.swipe')].find(s=>s.textContent.includes('Kürbisrisotto'))?.dataset.uid || ''")
    ok('Eintrag jetzt mit echter ID aus HA', uid2 and not uid2.startswith('local-'), uid2)
    ok('Banner weg', banner() == '')
    ok('Keine JS-Fehler', not [e for e in errs if 'Failed to fetch' not in e and 'WebSocket' not in e], errs[:5])
