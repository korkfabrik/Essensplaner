"""Kleinkram 1.12.1: Enter im Gericht-Auswahlfenster nimmt das einzige passende Rezept, Einheiten groß,
Häkchen-Kästchen eigen gestaltet (Schalter bleiben), Portionen beim Planen = Standard."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import start

with start() as T:
    pg, J, ok, errs, U = T.pg, T.J, T.ok, T.errs, T.U
    last = lambda: J("(window.__sent||[]).filter(m=>m.type==='calendar/event/create').slice(-1)[0]")
    pg.goto(U + '#woche'); pg.wait_for_timeout(1000)

    J("document.querySelector('.slotbtn[data-d=\"2026-11-16\"][data-slot=abend]').click()"); pg.wait_for_timeout(400)
    pg.fill('#pq', 'risotto'); pg.wait_for_timeout(200); pg.keyboard.press('Enter'); pg.wait_for_timeout(900)
    c = last(); m = json.loads(c['event']['description'])
    ok('Enter nimmt das einzige passende Rezept', c['event']['summary'] == 'Kürbisrisotto' and m.get('gericht_uid') == 'g37', c['event']['summary'])
    ok('Portionen = Standard, nicht Rezept', m.get('portionen') == 4, m.get('portionen'))

    J("document.querySelector('.slotbtn[data-d=\"2026-11-17\"][data-slot=abend]').click()"); pg.wait_for_timeout(400)
    pg.fill('#pq', 'Kürbis'); pg.wait_for_timeout(200); pg.keyboard.press('Enter'); pg.wait_for_timeout(900)
    c = last(); m = json.loads(c['event']['description'])
    ok('Mehrere Treffer: freier Eintrag mit dem Text', c['event']['summary'] == 'Kürbis' and m.get('gericht_uid') is None, c['event']['summary'])

    pg.goto(U + '#rezepte'); pg.wait_for_timeout(600)
    pg.fill('#rq', 'chili con carne'); pg.wait_for_timeout(300)
    J("document.querySelector('[data-a=rdetail]').click()"); pg.wait_for_timeout(400)
    txt = J("document.querySelector('.sheet .ing').innerText")
    ok('Einheiten groß geschrieben', '1 Dose' in txt and '500 g' in txt, txt)
    J("document.querySelector('[data-a=closesheet]').click()"); pg.wait_for_timeout(300)

    ok('Häkchen-Kästchen eigen gestaltet', J("getComputedStyle(document.getElementById('flt_fav')).appearance") == 'none')
    pg.goto(U + '#einstellungen/planung'); pg.wait_for_timeout(600)
    sw = J("(()=>{const s=document.querySelector('input.switch');return s?getComputedStyle(s).width:''})()")
    ok('Schalter unverändert', sw and sw != '22px', sw)
    ok('Keine JS-Fehler', not errs, errs[:5])
