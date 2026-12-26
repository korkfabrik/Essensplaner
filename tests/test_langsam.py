"""Langsamer Kalender (Antwort nach 400 ms): schnelle Tipps auf verschiedene Einträge gehen nicht verloren,
und nach einem kurzen Abriss wird sofort gesendet statt erst nach 30 Sekunden."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import start


def patch(js):
    a = "return Promise.resolve(new Response(JSON.stringify(R.events),{status:200}))"
    assert a in js
    js = js.replace(a, "return new Promise(z=>setTimeout(()=>z(new Response(JSON.stringify(R.events),{status:200})),400))", 1)
    b = "if(u.indexOf('/api/calendars/')>=0)return new Promise("
    assert b in js
    js = js.replace(b, "if(u.indexOf('/api/calendars/')>=0&&window.__calDown)return Promise.reject(new TypeError('Failed to fetch'));" + b, 1)
    return js.replace('class FW{', 'window.__R=R;class FW{', 1)


BOUGHT = "['w0','w1'].map(u=>!!JSON.parse(window.__R.events.find(e=>e.uid===u).description).eingekauft)"

with start(patch=patch) as T:
    pg, J, ok, U = T.pg, T.J, T.ok, T.U

    def wait(js, ms=6000):
        for _ in range(ms // 50):
            if J('!!(%s)' % js):
                return True
            pg.wait_for_timeout(50)
        return False

    tap = lambda uid: J("document.querySelector('.swipe[data-uid=\"%s\"] .buybox').click()" % uid)
    idle = lambda: pg.wait_for_timeout(1500)
    pg.goto(U + '#woche'); wait("document.querySelectorAll('.swipe[data-uid=w0],.swipe[data-uid=w1]').length===2"); idle()

    # Zwei Einträge kurz nacheinander
    before = J(BOUGHT)
    tap('w0'); pg.wait_for_timeout(100); tap('w1'); idle()
    ok('Zwei schnelle Tipps: beide kommen an', J(BOUGHT) == [not b for b in before], J(BOUGHT))
    ok('Und jeder genau einmal', T.sent('calendar/event/update') == 2, T.sent('calendar/event/update'))

    # Doppeltipp auf denselben Eintrag löst weiter nur einmal aus
    before = J(BOUGHT)
    tap('w0'); pg.wait_for_timeout(100); tap('w0'); idle()
    ok('Doppeltipp zählt einmal', J(BOUGHT) == [not before[0], before[1]] and T.sent('calendar/event/update') == 3, J(BOUGHT))

    # Abriss, während die vorige Übertragung noch den Kalender nachlädt
    off = lambda: (J("localStorage.setItem('__fake_offline','1'); window.__ws.close()"), wait("!document.getElementById('banner').hidden"))
    on = lambda: J("localStorage.removeItem('__fake_offline'); window.dispatchEvent(new Event('online'))")
    empty = "!localStorage.getItem('essensplaner_queue')"
    before = J(BOUGHT)
    off(); tap('w0'); wait("localStorage.getItem('essensplaner_queue')"); on(); wait(empty)
    off(); tap('w1'); wait("localStorage.getItem('essensplaner_queue')"); on()
    ok('Nach dem zweiten Abriss gleich gesendet', wait(empty, 5000) and J(BOUGHT) == [not b for b in before], J(BOUGHT))

    # Nur der Kalenderabruf scheitert kurz, die Verbindung zu HA steht: "online" vom Browser sendet gleich
    idle(); before = J(BOUGHT)
    off(); tap('w0'); wait("localStorage.getItem('essensplaner_queue')")
    J("window.__calDown=true"); on(); idle()
    ok('Abruf scheitert: Änderung wartet', not J(empty))
    J("window.__calDown=false; window.dispatchEvent(new Event('online'))")
    ok('Netz wieder da: gleich gesendet', wait(empty, 5000) and J(BOUGHT) == [not before[0], before[1]], J(BOUGHT))
    ok('Keine JS-Fehler', not T.errs, T.errs[:5])
