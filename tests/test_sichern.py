"""Einstellungen sichern (wie Merker): in die Config-Liste in HA und als Datei, höchstens 5 Sicherungen,
laden nur für dieses Gerät oder mit gemeinsamen Einstellungen (Ablage bleibt), Datei laden, Abfrage beim Start."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import start, load_state

patch = lambda js: js.replace('class FW{', 'window.__R=R;class FW{', 1)
DATEN = '#einstellungen/daten'

with start(patch=patch) as T:
    pg, J, ok, errs, U = T.pg, T.J, T.ok, T.errs, T.U
    pg.goto(U + DATEN); pg.wait_for_timeout(1200)
    ok('Abschnitt Einstellungen sichern', 'Einstellungen sichern' in J("document.querySelector('#main').textContent"))
    ok('Noch keine Sicherung', J("document.getElementById('bk_last').textContent") == 'Noch keine eigene Sicherung')
    # Zwei fremde Sicherungen eines anderen Benutzers, die beim Aufräumen bleiben müssen
    J("(()=>{const mk=(i)=>({uid:'f'+i,summary:'Einstellungen von Anna',status:'needs_action',description:JSON.stringify({app:'essensplaner',version:'1.12.1',exported:'2026-11-0'+i+'T10:00:00.000Z',settings:{essensplaner_theme:'light'},gemeinsam:{},user:{id:'u2',name:'Anna'}})}); window.__R.cfgItems=[mk(1),mk(2)];})()")

    J("localStorage.setItem('essensplaner_theme','dark'); localStorage.setItem('essensplaner_font','inter')")
    J("document.querySelector('[data-a=bksave]').click()"); pg.wait_for_timeout(900)
    adds = J("(window.__sent||[]).filter(m=>m.service==='add_item'&&m.target.entity_id==='todo.essensplaner_config')")
    d = json.loads(adds[0]['service_data']['description']) if adds else {}
    ok('In die Config-Liste gesichert, mit Benutzername', len(adds) == 1 and adds[0]['service_data']['item'].startswith('Einstellungen von Testnutzer vom'), adds[:1])
    ok('Sicherung gehört zum Benutzer', d.get('user') == {'id': 'u1', 'name': 'Testnutzer'}, d.get('user'))
    ok('Geräte-Einstellungen drin', d.get('settings', {}).get('essensplaner_theme') == 'dark' and d['settings'].get('essensplaner_font') == 'inter' and 'essensplaner_auth' not in d['settings'], d.get('settings'))
    ok('Gemeinsame Einstellungen ohne Ablage', 'kategorien' in d.get('gemeinsam', {}) and 'slots' in d['gemeinsam'] and 'ablage' not in d['gemeinsam'], list(d.get('gemeinsam', {})))
    ok('Anzeige letzte eigene Sicherung', J("document.getElementById('bk_last').textContent").startswith('Letzte Sicherung von Testnutzer:'))
    ok('Config-Eintrag unberührt', J("window.__R.cfgItems.length") == 3 and J("!!window.__R.config.kategorien"))

    for _ in range(6):
        J("document.querySelector('[data-a=bksave]').click()"); pg.wait_for_timeout(500)
    own = J("window.__R.cfgItems.filter(i=>JSON.parse(i.description).user.id==='u1').length")
    ok('Höchstens 5 eigene Sicherungen, fremde bleiben', own == 5 and J("window.__R.cfgItems.length") == 7, (own, J("window.__R.cfgItems.length")))

    # Gemeinsame Einstellungen ändern, Ablage füllen, dann mit gemeinsamen laden
    J("(()=>{const c=window.__R.config; c.kategorien=[{key:'neu',label:'Neu'}]; c.ablage=[{id:'a1',name:'Bleibt',gericht_uid:null,portionen:2,eingekauft:true}];})()")
    J("localStorage.setItem('essensplaner_theme','light')")
    J("document.querySelector('[data-a=bkload]').click()"); pg.wait_for_timeout(500)
    rows = J("[...document.querySelectorAll('.sheet [data-a=bkpick]')].map(b=>b.innerText)")
    ok('Liste: 5 eigene oben, dann 2 fremde mit Namen', len(rows) == 7 and all('Deine Sicherung' in r for r in rows[:5]) and all('Anna' in r for r in rows[5:]), rows)
    J("document.querySelector('.sheet [data-a=bkpick]').click()"); pg.wait_for_timeout(300)
    ok('Auswahl: nur Gerät oder mit gemeinsamen', J("document.querySelectorAll('.sheet [data-a=bkapply]').length") == 2)
    T.shot('sichern-auswahl.png')
    J("document.querySelector('.sheet [data-a=bkapply][data-m=all]').click()"); pg.wait_for_timeout(500)
    cfg = J("window.__R.config")
    ok('Gemeinsame Einstellungen zurück', [k['key'] for k in cfg['kategorien']] == ['fleisch', 'vegetarisch', 'fisch'], cfg['kategorien'])
    ok('Ablage bleibt', [a['name'] for a in cfg.get('ablage', [])] == ['Bleibt'], cfg.get('ablage'))
    pg.wait_for_timeout(1200)
    ok('Nach Neustart Gerät zurück', J("localStorage.getItem('essensplaner_theme')") == 'dark')

    # Datei speichern und laden
    pg.goto(U + DATEN); pg.wait_for_timeout(1200)
    with pg.expect_download() as dl:
        J("document.querySelector('[data-a=bkfile]').click()")
    path = dl.value.path()
    data = json.load(open(path, encoding='utf-8'))
    ok('Datei mit Sicherung', data.get('app') == 'essensplaner' and data['settings'].get('essensplaner_theme') == 'dark' and dl.value.suggested_filename.startswith('essensplaner-einstellungen-'), dl.value.suggested_filename)
    pg.set_input_files('#bk_file', files=[{'name': 'x.json', 'mimeType': 'application/json', 'buffer': b'{"app":"merker","settings":{}}'}]); pg.wait_for_timeout(400)
    ok('Fremde Datei abgelehnt', 'Keine Essensplaner-Sicherung' in J("document.getElementById('toast').textContent"))
    data['settings']['essensplaner_theme'] = 'light'
    pg.set_input_files('#bk_file', files=[{'name': 'e.json', 'mimeType': 'application/json', 'buffer': json.dumps(data).encode()}]); pg.wait_for_timeout(400)
    ok('Datei laden fragt nach', J("document.querySelectorAll('.sheet [data-a=bkapply]').length") == 2)
    J("document.querySelector('.sheet [data-a=bkapply][data-m=dev]').click()"); pg.wait_for_timeout(1800)
    ok('Aus Datei übernommen', J("localStorage.getItem('essensplaner_theme')") == 'light')
    ok('Keine JS-Fehler', not errs, errs[:5])

# Fremde neuere Sicherung: beim Start keine Frage
st0 = load_state()
bk0 = {'app': 'essensplaner', 'version': '1.0', 'exported': '2026-11-13T10:00:00.000Z', 'settings': {'essensplaner_theme': 'dark'}, 'gemeinsam': {}, 'user': {'id': 'u2', 'name': 'Anna'}}
st0['cfgItems'] = [{'uid': 'k1', 'summary': 'Einstellungen von Anna', 'description': json.dumps(bk0), 'status': 'needs_action'}]
with start(state=st0) as T:
    pg, J, ok, errs, U = T.pg, T.J, T.ok, T.errs, T.U
    pg.goto(U + '#woche'); pg.wait_for_timeout(1500)
    ok('Fremde Sicherung: keine Startfrage', J("document.getElementById('sheet').hidden"))

# Abfrage beim Start: neuere eigene Sicherung in HA
st = load_state()
bk = {'app': 'essensplaner', 'version': '1.0', 'exported': '2026-11-13T10:00:00.000Z', 'settings': {'essensplaner_theme': 'dark'}, 'gemeinsam': {}, 'user': {'id': 'u1', 'name': 'Testnutzer'}}
st['cfgItems'] = [{'uid': 'k1', 'summary': 'Einstellungen vom 13.11.2026', 'description': json.dumps(bk), 'status': 'needs_action'}]
with start(state=st) as T:
    pg, J, ok, errs, U = T.pg, T.J, T.ok, T.errs, T.U
    pg.goto(U + '#woche'); pg.wait_for_timeout(1500)
    ok('Start: fragt nach neuerer Sicherung', 'Gesicherte Einstellungen gefunden' in J("(document.querySelector('.sheet h2')||{}).textContent||''"))
    J("document.querySelector('[data-a=confirmno]').click()"); pg.wait_for_timeout(300)
    pg.reload(); pg.wait_for_timeout(1500)
    ok('Nach Ablehnen keine erneute Frage', J("document.getElementById('sheet').hidden"))
    ok('Theme unverändert', J("localStorage.getItem('essensplaner_theme')") != 'dark')
    ok('Keine JS-Fehler beim Start', not errs, errs[:5])
