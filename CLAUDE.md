# Essensplaner – Hinweise für Claude Code

PWA für die Essensplanung, die komplett in Home Assistant lebt. Kein eigenes Backend, kein Build-Schritt, Vanilla JS.
Ausgeliefert wird der Ordner `www/essensplaner/` nach `/config/www/essensplaner/` in Home Assistant, aufgerufen über `https://<ha>/local/essensplaner/index.html`.

Der Nutzer liest Code gut, programmiert aber selbst wenig. Er testet auf einem Pixel 9 Pro (Android, Chrome, als installierte PWA).

## Arbeitsweise und Stil

- Antworten auf Deutsch, knapp. Typische KI-Marker vermeiden: Semikolons, Gedankenstriche, Floskeln, Buzzwords ("nahtlos", "robust" usw.), "Es geht nicht um X, sondern um Y".
- Sagt er "nur Screenshots" oder "nur Mockup", wird kein Code geändert.
- Design-Wünsche betreffen meist den Stil, nicht das Layout. Im Zweifel erst Screenshots zeigen.
- Nach jeder Änderung: Tests laufen lassen, bei sichtbaren Änderungen Screenshot ansehen.
- Screenshots vom Wochenplan immer mit gemischten Tagen: Tage mit einem Gericht, mit zwei Gerichten und ganz leere Tage. Immer hell und dunkel.
- Wenn alle Tests grün sind: committen und direkt nach `main` pushen, ohne Rückfrage (wie bei Merker). Screenshots trotzdem zeigen. Entwürfe und Mockups ändern keinen Code und gehen nirgends hin.

## Pflicht bei jeder Änderung an App-Dateien

1. Version an **zwei** Stellen gleich erhöhen: `APP_VERSION` in `www/essensplaner/version.js` und `CACHE_VERSION` in `www/essensplaner/sw.js`. Sonst bleibt das Handy auf dem alten Cache.
2. Neuen Abschnitt `### Version x.y.z` direkt unter `## Änderungen` in `www/essensplaner/README.md` (neueste oben, kurz, in Nutzersprache).
3. Neue Dateien in `ASSETS` in `sw.js` eintragen. Der App-Ordner bleibt flach (keine Unterordner).
4. `python3 tests/run_all.py` muss grün sein.

## Aufbau `www/essensplaner/`

| Datei | Inhalt |
| --- | --- |
| `index.html` | Gerüst, CSP-Meta, lädt die Skripte |
| `boot.js` | Startschutz: räumt bei kaputtem Start Service Worker und Cache auf |
| `theme.js` | Hell/Dunkel, Akzentfarbe (nur Farbton gespeichert, Rest abgeleitet), Schriftwahl (Figtree Standard) |
| `ha.js` | WebSocket-Client für Home Assistant (`callService`, `request`, Abos) |
| `app.js` | Hauptlogik: Zustand `S`, Ansichten Woche/Rezepte/Auswertung, Sheets, Aktionen |
| `settings.js` | Einstellungsseiten (verbindung, planung, rezeptdaten, einkauf, daten, darstellung) |
| `transfer.js` | Export und Import (Rezepte, Plan) als JSON |
| `swipe.js` | Wischgesten auf Karten |
| `styles.css` | Basis plus angehängte Override-Blöcke je Version. Spätere Blöcke gewinnen |
| `sw.js` | Service Worker, Cache `essensplaner-<CACHE_VERSION>` |
| `diag.html` | Diagnoseseite, läuft auch wenn die App leer bleibt |
| `font-*.woff2`, `icon-*.png` | Schriften lokal (Lizenz in `Fonts-LICENSE.txt`), Hummer-Icon |

### app.js in Kürze

- Klicks laufen über Delegation: `data-a="<aktion>"` ruft `A[<aktion>]` auf. Schreibende Aktionen stehen in `MUTATING` und laufen nacheinander (`S.busy`). Tipps auf Tasche und Kochmütze anderer Einträge warten so lange (`WAITING`), alles andere wird währenddessen ignoriert.
- `confirmSheet({…, keep: true})` fragt über einem offenen Formular, das danach mit allen Eingaben zurückkommt.
- `render()` baut die aktuelle Ansicht neu, `showSheet(titel, html)` öffnet ein Fenster von unten, `S.sheet.type` sagt welches.
- Alle Texte aus HA gehen durch `esc()`. Kein `innerHTML` mit ungeprüften Daten. Links nur über `safeUrl()`.
- Abschnitte sind mit `/* ---------- Titel ---------- */` markiert (Ablage, Woche füllen, Freie Einträge, Einkaufsliste …).

## Datenmodell in Home Assistant

- **Rezepte:** Local To-do (Standard `todo.gerichte`). Titel = Name, Beschreibung = JSON `{v, kategorie, kueche, aufwand 1-3, portionen, dauer_min, zutaten:[{name, menge, einheit}], tags, bewertung, favorit, notiz, rezept_url, erstellt}`.
- **Plan:** Local Calendar (Standard `calendar.essensplan`). Titel = Gerichtname, Beschreibung = JSON `{v:1, gericht_uid, slot, status:'geplant'|'gekocht', portionen, notiz, eingekauft?, auto?, reste?, cid?}`. `gericht_uid` fehlt bei freien Einträgen. `auto` = Lauf-ID von "Woche füllen" (für Rückgängig). `reste` = Reste-Eintrag, zählt nicht als gekocht (Auswertung, zuletzt gekocht).
- **Gemeinsame Config:** Eintrag `config` in `todo.essensplaner_config`, JSON. Wichtige Schlüssel: `kategorien`, `kuechen`, `einheiten`, `slots` (Mahlzeiten mit Zeiten und `aktiv`), `standard_portionen`, `vorrat_nie`, `vorrat_opt` (Grundvorrat), `ablage` (`[{id, name, gericht_uid, portionen, eingekauft, notiz, reste?}]`), `frei_ignoriert` (kleingeschriebene Namen). Schreiben nur über `patchConfig(fn, quiet)`, das serialisiert.
- **Einkaufsliste:** beliebige HA-To-do-Liste (z. B. eine Bring-Liste), Einträge per `todo.add_item`.
- **Pro Gerät (localStorage):** `essensplaner_settings` (Entitäten), `essensplaner_auth` (OAuth-Token), `essensplaner_theme`, `essensplaner_accent`, `essensplaner_font`.
- **Offline (seit 1.15, umgebaut in 1.15.2):** Warteschlange `essensplaner_queue` in `app.js` (Abschnitt Offline-Warteschlange), nur für den Kalender. Alle Plan-Schreibzugriffe laufen über `calWrite`. `flushQueue` lädt vor dem Senden den Kalender frisch (`fetchCalendar`), legt nur die geänderten Felder (`set`) auf den aktuellen Termin und läuft über `navigator.locks` nur in einem Fenster. Neue Einträge haben eine Kennung `local-…`, die als `cid` in der Beschreibung bleibt: daran erkennt die App schon angekommene Einträge und findet die echte ID. Einträge deshalb immer mit `evById(uid)` suchen. Verworfen wird nur mit Meldung. Verbindungsfehler tragen `e.conn` (`ha.js`). Plan-Aktionen prüfen `needPlan()`, alles andere `needOnline()`. Aktionen, die auch die Ablage ändern, schreiben mit `noQueue`. Nur bewusstes Abmelden leert die Warteschlange.
- **Sicherungen (seit 1.12):** Einträge "Einstellungen vom …" in derselben Config-Liste wie `config`, JSON `{app:'essensplaner', version, exported, settings:{…}, gemeinsam:{…}}`. Logik in `settings.js` (`BACKUP_KEYS`, `SHARED_KEYS`). Neue Geräte-Einstellung = in `BACKUP_KEYS` eintragen. Die Ablage wird nie zurückgeschrieben. Seit 1.13 mit `user:{id,name}` aus `auth/current_user`: die letzten 5 je Benutzer bleiben, beim Start fragt die App einmal je neuerer eigener Sicherung (`essensplaner_config_seen`). Sicherungen ohne `user` (1.12) gelten für jeden.

Anmeldung per OAuth2 über die HA-Login-Seite (wie das HA-Frontend), kein Long-Lived-Token. Plan wird von heute minus 365 bis plus 60 Tage geladen.

## Design (festgelegt)

- Stil "Notiz": Hintergrund `#FBFAF7`, weiße Karten, Rand `#E5E0D6`, Kategorie als Textmarker hinter dem Namen (`--m-fleisch` usw.). Dunkelmodus vorhanden.
- Akzentfarbe aus `theme.js` (`--accent`, `--accent-text`, `--accent-soft`, `--accent-border`, `--on-accent`). "Heute" in Akzentfarbe.
- Gekochte Gerichte: durchgestrichen, nur Titel. Kochmütze = gekocht, Tasche = eingekauft.
- Wochenplan (seit 1.10): links je Tag ein Kalenderblatt (Wochentag groß, Datum klein, heute in Akzentfarbe, Wochenende getönt). Karte einzeilig: Tasche links, Name (einzeilig mit …), Kochmütze rechts, Tipp auf die Karte öffnet das Menü. Leere Tage zeigen große Mittag/Abend-Knöpfe, belegte Tage ein + unter dem Datum (auch für ein zweites Gericht).
- Ablage (seit 1.14): Knopf „+ Ablage“ in der Zeile mit Füllen und 5 Tage (gestrichelt, Akzentfarbe). Gerichte ohne Tag darunter als kleine Chips ohne Kasten, nur wenn welche da sind.

## Tests

```
pip install playwright aiohttp   # Chromium: python3 -m playwright install chromium
python3 tests/run_all.py
```

- `tests/harness.py` startet einen lokalen Server und ersetzt Home Assistant im Browser (`tests/fake_ha.js`, Daten aus `tests/fixtures/ha_state.json`). Das Fake merkt sich Änderungen an Kalender, Config und Rezepten.
- Die Uhr im Browser steht auf Samstag, 14.11.2026, 12:00, passend zu den Testdaten.
- Screenshots landen in `tests/out/` (nicht eingecheckt).
- `test_csp_echt.py` braucht aiohttp und Port 8765.
- Neue Funktion = neuer Test nach dem Muster der vorhandenen.

Was die Tests nicht abdecken: echtes HA (Kalender-UIDs, REST), Tastatur auf dem Handy, echtes Wischen, Bring. Offline simuliert das Fake mit `localStorage.__fake_offline = '1'`.

## Ausrollen

- Normalfall: HA meldet jeden neuen Commit auf `main` aufs Handy (GitHub-Integration), installiert wird erst per Tipp auf "Installieren" oder über den Knopf `script.essensplaner_aktualisieren`. Beide starten `ha/essensplaner_update.sh` per `shell_command.essensplaner_update`. Nie von selbst installieren (Sicherheit). Einrichtung in `ha/EINRICHTEN.md`, gleicher Aufbau wie bei Merker. Das Skript bricht ab, wenn `version.js` und `sw.js` nicht übereinstimmen.
- `scripts/build_zip.sh` baut `dist/essensplaner-pwa-v<version>.zip` (Ordner `essensplaner` darin).
- `scripts/deploy.sh` kopiert per `rsync` über SSH nach `/config/www/essensplaner` (Ziel per Umgebungsvariable, siehe Skript).

## Offene Ideen

Assist-Sprachabfrage ("Was gibt's heute?"), Erinnerung am Vortag, Dashboard-Kachel, offline auch für Rezepte und Ablage (Plan geht seit 1.15).
Erledigt in 1.9.6: Bewertung nach dem Kochen und Reste einplanen (Popup `#rate` nach dem Abhaken, 8 Sekunden).
Entschieden: Beim Planen und beim Import gelten immer die Standard-Portionen (nicht die des Rezepts). Die Ansicht startet immer mit "5 Tage" (wird nicht gespeichert).
Auf echtem HA noch ungeprüft: "Woche füllen" (1.8.x), freie Einträge (1.9.x).
