"""Kein Zoom (für iPad/iPhone): Viewport verbietet Zoom, Doppeltipp-Zoom per touch-action aus,
die iOS-Geste (gesturestart/gesturechange) wird abgefangen. Echtes Safari-Verhalten prüft der Test nicht,
der Testbrowser ist Chromium."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import start

with start() as T:
    pg, J, ok, errs, U = T.pg, T.J, T.ok, T.errs, T.U
    pg.goto(U + '#woche'); pg.wait_for_timeout(1000)
    vp = J("document.querySelector('meta[name=viewport]').content")
    ok('Viewport verbietet Zoom', 'maximum-scale=1' in vp and 'user-scalable=no' in vp, vp)
    ok('Doppeltipp-Zoom aus', J("getComputedStyle(document.documentElement).touchAction") == 'manipulation')
    for t in ('gesturestart', 'gesturechange', 'gestureend'):
        ok('Geste abgefangen: ' + t, J("(()=>{const e=new Event('%s',{cancelable:true,bubbles:true}); document.body.dispatchEvent(e); return e.defaultPrevented})()" % t))
    ok('Wischen auf Karten weiter möglich', J("getComputedStyle(document.querySelector('.swipe')).touchAction") == 'pan-y')
    ok('Keine JS-Fehler', not errs, errs[:5])
