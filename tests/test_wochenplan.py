"""Wochenplan 1.10: Kalenderblatt je Tag, schlanke Karte (Tasche links, Kochmütze rechts, kein "…"),
Tipp auf die Karte öffnet das Menü, + unter dem Datum nur an belegten Tagen, zweites Gericht in derselben Mahlzeit.
Heute ist Samstag, 14.11.2026. w0 = Brotzeit heute Abend, w1 = Chili con Carne morgen Abend."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import start

with start() as T:
    pg, J, ok, errs, U, sent = T.pg, T.J, T.ok, T.errs, T.U, T.sent
    pg.goto(U + '#woche'); pg.wait_for_timeout(1000)

    cal = J("[...document.querySelectorAll('.daycal')].map(c=>c.querySelector('.cw').textContent+' / '+c.querySelector('.cn').textContent)")
    ok('Kalenderblätter: Wochentag groß, Datum klein', cal == ['Sa / 14. Nov', 'So / 15. Nov', 'Mo / 16. Nov', 'Di / 17. Nov', 'Mi / 18. Nov'], cal)
    ok('Heute hervorgehoben', J("document.querySelector('.daycal.today .cn').textContent") == '14. Nov' and J("document.querySelector('.daycal.today .cl').textContent") == 'Heute')
    ok('Wochenende markiert', J("document.querySelectorAll('.daycal.we').length") == 2)

    order = J("[...document.querySelector('.swipe[data-uid=w0] .crow').children].map(c=>c.className.split(' ')[0])")
    ok('Karte: Tasche links, Text, Kochmütze rechts', order == ['buybox', 'ctext', 'chkbox'], order)
    ok('Kein "…"-Knopf mehr', not J("!!document.querySelector('.ecard .iconbtn.plain')"))
    meta = J("document.querySelector('.swipe[data-uid=w1] .ecard').innerText")
    ok('Morgen ohne Kategorie, Dauer, Standard-Portionen', 'Fleisch' not in meta and 'min' not in meta and 'Portionen' not in meta, meta)
    ok('Heute mit Dauer', '10 min' in J("document.querySelector('.swipe[data-uid=w0] .ecard').innerText"))

    J("document.querySelector('.swipe[data-uid=w1] .ctext').click()"); pg.wait_for_timeout(400)
    ok('Tipp auf die Karte öffnet das Menü', J("!!document.getElementById('e_date')") and J("!!document.querySelector('.sheet [data-a=rdetail]')"))
    J("document.querySelector('[data-a=closesheet]').click()"); pg.wait_for_timeout(300)

    ok('+ nur an Tagen mit Gericht', J("[...document.querySelectorAll('.dayadd')].map(b=>b.dataset.d)") == ['2026-11-14', '2026-11-15'])
    ok('Belegte Tage ohne leere Mahlzeit-Knöpfe', not J("!!document.querySelector('.daysec[data-day=\"2026-11-15\"] .slotbtn')"))
    ok('Leere Tage mit großen Knöpfen', J("document.querySelectorAll('.daysec[data-day=\"2026-11-16\"] .slotbtn').length") == 2)

    # Zweites Gericht am Sonntagabend
    J("document.querySelector('.daysec[data-day=\"2026-11-15\"] .dayadd').click()"); pg.wait_for_timeout(400)
    rows = J("[...document.querySelectorAll('.sheet-dayadd [data-a=pick]')].map(b=>b.dataset.slot+': '+b.innerText.replace(/\\n/g,' | '))")
    ok('Fenster bietet Mittag und Abend', len(rows) == 2 and rows[0].startswith('mittag') and rows[1].startswith('abend'), rows)
    ok('Abend als weiteres Gericht mit Hinweis', 'weiteres Gericht' in rows[1] and 'Chili con Carne' in rows[1], rows)
    J("document.querySelector('.sheet-dayadd [data-a=pick][data-slot=abend]').click()"); pg.wait_for_timeout(400)
    ok('Gericht-Auswahl für Sonntagabend', J("document.querySelector('.sheet h2').textContent").startswith('So 15. Nov · Abend'))
    pg.fill('#pq', 'Kürbissuppe'); pg.wait_for_timeout(200)
    J("document.querySelector('#plist [data-a=pickrecipe]').click()"); pg.wait_for_timeout(900)
    cr = J("(window.__sent||[]).filter(m=>m.type==='calendar/event/create').slice(-1)[0]")
    ok('Zweites Gericht am Abend angelegt', cr and cr['event']['summary'] == 'Kürbissuppe' and cr['event']['dtstart'].startswith('2026-11-15T18:00'), cr and cr['event'])
    names = J("[...document.querySelectorAll('.daysec[data-day=\"2026-11-15\"] .ecard h2')].map(h=>h.textContent)")
    ok('Beide Gerichte am Sonntag sichtbar', sorted(names) == ['Chili con Carne', 'Kürbissuppe'], names)

    # Bereiche je Mahlzeit: nur Mahlzeiten mit Gerichten, keine Mahlzeit-Zeile mehr auf der Karte
    lanes = J("[...document.querySelectorAll('.daysec')].map(s=>s.dataset.day.slice(-2)+':'+[...s.querySelectorAll('.lane-h .ln')].map(l=>l.textContent).join('+'))")
    ok('Bereiche nur für belegte Mahlzeiten', lanes == ['14:Abend', '15:Abend', '16:', '17:', '18:'], lanes)
    ok('Keine Mahlzeit-Zeile auf der Karte', not J("!!document.querySelector('.ecard .eyebrow')"))
    ok('Abend mit Mond', J("!!document.querySelector('.daysec[data-day=\"2026-11-14\"] .lane-h.moon')"))
    # Nur Mittag geplant: Abend-Zeile erscheint als frei, ohne eigenen Knopf
    J("document.querySelector('.slotbtn[data-d=\"2026-11-16\"][data-slot=mittag]').click()"); pg.wait_for_timeout(400)
    pg.fill('#pq', 'Kürbissuppe'); pg.wait_for_timeout(200)
    J("document.querySelector('#plist [data-a=pickrecipe]').click()"); pg.wait_for_timeout(900)
    mo = J("[...document.querySelectorAll('.daysec[data-day=\"2026-11-16\"] .lane-h')].map(l=>l.className.replace('lane-h ','')+':'+l.textContent.trim())")
    ok('Nur Mittag: Abend-Zeile als frei', len(mo) == 2 and mo[0] == 'sun:Mittag' and mo[1].startswith('moon free:Abend') and mo[1].endswith('frei'), mo)
    btns = J("[...document.querySelectorAll('.daysec[data-day=\"2026-11-16\"] .slotbtn')].map(b=>b.dataset.slot+':'+b.textContent.trim())")
    ok('Freier Abend mit Knopf „Abend planen“, + links bleibt', btns == ['abend:Abend planen'] and J("!!document.querySelector('.daysec[data-day=\"2026-11-16\"] .dayadd')"), btns)
    J("document.querySelector('.daysec[data-day=\"2026-11-16\"] .lane-add').click()"); pg.wait_for_timeout(400)
    ok('Knopf öffnet Auswahl für Montagabend', J("document.querySelector('.sheet h2').textContent").startswith('Mo 16. Nov · Abend'))
    J("document.querySelector('[data-a=closesheet]').click()"); pg.wait_for_timeout(300)

    # Gekocht: Tasche verschwindet, Kochmütze bleibt rechts
    J("document.querySelector('.swipe[data-uid=w0] .chkbox').click()"); pg.wait_for_timeout(700)
    order = J("[...document.querySelector('.swipe[data-uid=w0] .crow').children].map(c=>c.className.split(' ')[0])")
    ok('Gekocht: nur Text und Kochmütze', order == ['ctext', 'chkbox'], order)
    ok('Keine JS-Fehler', not errs, errs[:5])
