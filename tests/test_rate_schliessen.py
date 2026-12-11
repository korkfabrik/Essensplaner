"""Bewertungs-Popup schließen: ✕-Knopf, Wischen nach unten, Wischen zur Seite. Kurzes Wackeln schließt nicht,
ein Tipp auf einen Stern bewertet weiter. Während der Finger drauf ist, läuft die Zeit nicht ab.
Heute ist Samstag, 14.11.2026. w0 = Brotzeit heute Abend."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import start

with start() as T:
    pg, J, ok, errs, U = T.pg, T.J, T.ok, T.errs, T.U
    rate_open = lambda: J("!document.getElementById('rate').hidden")

    def cook_again():
        # Gekocht umschalten, bis das Popup offen ist (geplant -> gekocht)
        for _ in range(2):
            J("document.querySelector('.swipe[data-uid=w0] .chkbox').click()"); pg.wait_for_timeout(700)
            if rate_open():
                return True
        return False

    def drag(dx, dy, steps=12):
        b = J("(()=>{const r=document.querySelector('#rate .rate-h').getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]})()")
        pg.mouse.move(b[0], b[1]); pg.mouse.down()
        for k in range(1, steps + 1):
            pg.mouse.move(b[0] + dx * k / steps, b[1] + dy * k / steps); pg.wait_for_timeout(16)
        pg.mouse.up(); pg.wait_for_timeout(400)

    pg.goto(U + '#woche'); pg.wait_for_timeout(1000)
    ok('Popup offen', cook_again())
    ok('✕-Knopf vorhanden', J("!!document.querySelector('#rate [data-a=ratehide]')"))
    J("document.querySelector('#rate [data-a=ratehide]').click()"); pg.wait_for_timeout(300)
    ok('✕ schließt', not rate_open())

    ok('Wieder offen', cook_again())
    drag(0, 120)
    ok('Wischen nach unten schließt', not rate_open())

    ok('Wieder offen 2', cook_again())
    drag(-180, 0)
    ok('Wischen zur Seite schließt', not rate_open())

    ok('Wieder offen 3', cook_again())
    drag(20, 10, steps=4)
    ok('Kurzes Wackeln schließt nicht', rate_open())
    ok('Popup springt zurück', J("document.getElementById('rate').style.transform") == '')

    # Finger liegt länger als 8 Sekunden drauf: bleibt offen
    b = J("(()=>{const r=document.querySelector('#rate .rate-h').getBoundingClientRect();return [r.x+5,r.y+5]})()")
    pg.mouse.move(b[0], b[1]); pg.mouse.down(); pg.wait_for_timeout(8600)
    ok('Mit Finger drauf nach 8 Sekunden noch offen', rate_open())
    pg.mouse.up(); pg.wait_for_timeout(300)

    J("document.querySelector('#rate .rate-star[data-n=\"5\"]').click()"); pg.wait_for_timeout(900)
    ok('Stern antippen bewertet weiter', not rate_open() and 'Bewertet' in J("document.getElementById('toast').textContent"))
    ok('Keine JS-Fehler', not errs, errs[:5])
