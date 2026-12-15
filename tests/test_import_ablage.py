"""Ablage im Plan-Export und -Import: Export enthält die ganze Ablage, Import ergänzt und ändert, löscht nichts,
erkennt über ID oder Namen, überspringt Ungültiges und Doppeltes."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import start, load_state

st = load_state()
st['config']['ablage'] = [
    {'id': 'a1', 'name': 'Fertigpizza', 'gericht_uid': None, 'portionen': 2, 'eingekauft': True},
    {'id': 'a2', 'name': 'Bleibt liegen', 'gericht_uid': None, 'portionen': 4, 'eingekauft': False},
]
patch = lambda js: js.replace('class FW{', 'window.__R=R;class FW{', 1)

with start(state=st, patch=patch) as T:
    pg, J, ok, errs, U = T.pg, T.J, T.ok, T.errs, T.U
    pg.goto(U + '#einstellungen/daten'); pg.wait_for_timeout(1200)
    J("document.querySelector('#exp_scope').value='zukunft'")
    J("document.querySelector('[data-a=expplan]').click()"); pg.wait_for_timeout(400)
    exp = json.loads(J("document.querySelector('.sheet textarea').value"))
    ok('Export enthält die ganze Ablage', [a['id'] for a in exp.get('ablage', [])] == ['a1', 'a2'] and exp['ablage'][0]['gericht'] == 'Fertigpizza', exp.get('ablage'))
    J("document.querySelector('[data-a=closesheet]').click()"); pg.wait_for_timeout(300)

    payload = {'format': 'essensplaner-plan', 'termine': [], 'ablage': [
        {'id': 'a1', 'gericht': 'Fertigpizza', 'portionen': 3, 'eingekauft': True},
        {'gericht': 'Kürbisrisotto'},
        {'gericht': ''},
        {'gericht': 'kürbisrisotto'},
    ]}
    J("document.querySelector('[data-a=impplan]').click()"); pg.wait_for_timeout(300)
    pg.fill('#imp_text', json.dumps(payload, ensure_ascii=False))
    J("document.querySelector('[data-a=impcheck]').click()"); pg.wait_for_timeout(400)
    pv = J("document.querySelector('.sheet').innerText")
    ok('Vorschau zählt Ablage', '1 neu · 1 geändert · 0 unverändert · 2 übersprungen' in pv, pv[:300])
    ok('Vorschau zeigt Ablage', 'Ablage (ohne Tag)' in pv, pv[:500])
    J("document.querySelector('[data-a=impapply]').click()"); pg.wait_for_timeout(1500)
    abl = J("window.__R.config.ablage")
    byname = {a['name']: a for a in abl}
    ok('Nichts gelöscht', 'Bleibt liegen' in byname and len(abl) == 3, [a['name'] for a in abl])
    ok('Vorhandener Eintrag geändert', byname.get('Fertigpizza', {}).get('portionen') == 3 and byname['Fertigpizza']['id'] == 'a1', byname.get('Fertigpizza'))
    k = byname.get('Kürbisrisotto', {})
    ok('Neuer Eintrag verknüpft und eingekauft', k.get('gericht_uid') == 'g37' and k.get('eingekauft') is True and str(k.get('id', '')).startswith('a'), k)
    pg.goto(U + '#woche'); pg.wait_for_timeout(900)
    ok('Ablage-Leiste zeigt drei Gerichte', J("document.querySelectorAll('.abl-chip:not(.add)').length") == 3)
    ok('Keine JS-Fehler', not errs, errs[:5])
