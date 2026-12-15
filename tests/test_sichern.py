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
    ok('Noch keine Sicherung', J("document.getElementById('bk_last').textContent") == 'Noch keine Sicherung')

    J("localStorage.setItem('essensplaner_theme','dark'); localStorage.setItem('essensplaner_font','inter')")
    J("document.querySelector('[data-a=bksave]').click()"); pg.wait_for_timeout(900)
    adds = J("(window.__sent||[]).filter(m=>m.service==='add_item'&&m.target.entity_id==='todo.essensplaner_config')")
    d = json.loads(adds[0]['service_data']['description']) if adds else {}
    ok('In die Config-Liste gesichert', len(adds) == 1 and adds[0]['service_data']['item'].startswith('Einstellungen vom'), adds[:1])
    ok('Geräte-Einstellungen drin', d.get('settings', {}).get('essensplaner_theme') == 'dark' and d['settings'].get('essensplaner_font') == 'inter' and 'essensplaner_auth' not in d['settings'], d.get('settings'))
    ok('Gemeinsame Einstellungen ohne Ablage', 'kategorien' in d.get('gemeinsam', {}) and 'slots' in d['gemeinsam'] and 'ablage' not in d['gemeinsam'], list(d.get('gemeinsam', {})))
    ok('Anzeige letzte Sicherung', J("document.getElementById('bk_last').textContent").startswith('Letzte Sicherung:'))
    ok('Config-Eintrag unberührt', J("window.__R.cfgItems.length") == 1 and J("!!window.__R.config.kategorien"))

    for _ in range(6):
        J("document.querySelector('[data-a=bksave]').click()"); pg.wait_for_timeout(500)
    ok('Höchstens 5 Sicherungen', J("window.__R.cfgItems.length") == 5, J("window.__R.cfgItems.length"))

    # Gemeinsame Einstellungen ändern, Ablage füllen, dann mit gemeinsamen laden
    J("(()=>{const c=window.__R.config; c.kategorien=[{key:'neu',label:'Neu'}]; c.ablage=[{id:'a1',name:'Bleibt',gericht_uid:null,portionen:2,eingekauft:true}];})()")
    J("localStorage.setItem('essensplaner_theme','light')")
    J("document.querySelector('[data-a=bkload]').click()"); pg.wait_for_timeout(500)
    ok('Liste mit 5 Sicherungen', J("document.querySelectorAll('.sheet [data-a=bkpick]').length") == 5)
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

# Abfrage beim Start: neuere Sicherung in HA
st = load_state()
bk = {'app': 'essensplaner', 'version': '1.0', 'exported': '2026-11-13T10:00:00.000Z', 'settings': {'essensplaner_theme': 'dark'}, 'gemeinsam': {}}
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
