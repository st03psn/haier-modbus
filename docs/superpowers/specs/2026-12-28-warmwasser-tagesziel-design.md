# Konzept: Tägliches Warmwasser-Ziel mit Frist

Stand: 28.12.2026 (3. Fassung) · Basis: v2.2.1 · Ziel-Version: 2.3.0 · **Status: freigegeben**

## Worum es geht

Das Wasser soll **einmal am Tag die eingestellten 50 °C erreichen**, mit möglichst wenig
Netzstrom. Warmwasser ist dabei wichtiger als der Akku: **erst 50 °C, dann Akku, dann 65 °C.**

Anlass: Am 28.12. blieb der Speicher bei 44 °C. Das ECO-Programm des Geräts startete nicht,
weil der Speicher oben noch über 50 °C hatte. Der Akku-Vorrang sperrte den PV-Start. Danach
brach die Regelung zwei Läufe bei 43 und 44 °C ab, weil der Überschuss wegfiel. Denselben
Abbruch meldet Issue #41 (Normal 50, Erhöht 54, Abbruch bei 48 °C).

### Vom Nutzer entschieden
- Einmal täglich 50 °C, wenig Netzstrom, keine zu niedrige Temperatur.
- Warmwasser vor Akku, bis das Tagesziel erreicht ist.
- Frist **15 Uhr**.
- Das Tagesziel ist einstellbar, Startwert 50 °C.
- Der **Selbststart des Geräts** im ECO-Programm bleibt erlaubt. Erreicht er 50 °C, ist das
  Tagesziel erfüllt und es folgt kein weiterer Start zur Frist.
- Die **Notheizung** richtet sich nach dem oberen Fühler, Schwelle **40 °C**. Damit wartet
  sie länger als heute.

Alles Übrige sind Vorschläge; die wichtigsten stehen unter „Meine Festlegungen“.

### Nicht Teil dieser Änderung
- Kein gelernter Wochenplan: Die Entnahmen schwanken je Wochentag zu stark.
- Keine PV-Prognose. Sie kann später den Startzeitpunkt verfeinern.
- Legionellen-Schutz, Executor-Modus und Heizstab-Regeln bleiben unverändert.

### Was nicht passieren darf
- Ein Lauf endet durch die Regelung, bevor das Tagesziel erreicht ist.
- Das Gerät bleibt auf 65 °C/AUTO hängen.
- Eine Störung der PV- oder Akku-Sensoren verhindert den Lauf zur Frist.

## Was die Messdaten zeigen

### Selbststart im ECO-Programm (Rohdaten 14.–28.12., Soll 50 °C)
- **Maßgeblich ist der obere Fühler (Reg 8). Schwelle: 45 °C, also 5 K unter Soll.**
- Belege:
  - 21.12.: ab 10 Uhr 3 h 39 min Stillstand bei oben 46 °C. Start etwa 4 min, nachdem oben
    auf 45 °C fiel.
  - 20.12.: 49 min Stillstand bei oben 46 °C, obwohl das Wasser nur 41–42 °C und der untere
    Fühler 38 °C hatte. Start 3 min nach dem Wechsel oben auf 45 °C. Wasser, unten und der
    Mittelwert scheiden damit als Auslöser aus.
  - 14., 16., 17. und 25.12.: oben schon vor 10 Uhr ≤ 45 °C, Start zwischen 10:00 und 10:02.
- Eine Ausnahme: Am 20.12. um 13:05 lief es bei angezeigten 46 °C an, 3,5 min nach dem Wechsel
  auf diesen Wert. Der Fühler liefert nur ganze Grad.
- Alle ECO-Läufe, die niemand umgestellt hat, endeten bei 50 °C an allen drei Fühlern.
- Vor 10 Uhr blieb es trotz ≤ 45 °C aus. Spätester beobachteter Selbststart: 14:52 Uhr. Das
  Ende des Zeitfensters ist unbekannt.
- Ob der Abstand bei anderen Sollwerten ebenfalls 5 K beträgt, ist nicht gemessen.

### Übrige Befunde
- **Entnahme** (Stundenwerte seit 22.06.): größere Entnahmen meist werktags 7–9 Uhr, am
  Wochenende 8–12 Uhr.
- **PV** (58 Tage ab 1.11.): an 17 Tagen keine Stunde mit mehr als 350 W Überschuss.
- **Zurückschalten** von 65/AUTO auf 50/ECO stoppt den Verdichter binnen etwa einer Minute,
  auch weit unter 50 °C.
- **Start mit 65/AUTO** gelingt nach etwa 3–3,5 min.
- **Aufheizrate unter 50 °C** (50 Laufstunden): Median 3,5 K/h, unteres Viertel bis 2,8 K/h.

## Geprüfte Wege

Nachrechnung 1.11.–28.12. aus Stundenwerten, vereinfachtes Speichermodell:

| Weg | Tage mit 50 °C | Netzstrom | Bewertung |
|---|---|---|---|
| Bisher (gemessen) | 48 von 58 | 37 kWh | enthält auch Läufe über 50 °C |
| **A: Selbststart erlaubt, PV und Frist ergänzen** (gewählt) | 57 von 58 | 27 kWh | einfach, Wasser meist mittags warm |
| B: Selbststart sperren (Warte-Sollwert 40 °C) | 57 von 58 | 20 kWh | sparsamer, aber mehr Eingriffe und bei HA-Ausfall kaltes Wasser |
| C: Nur PV | 38 von 58 | 23 kWh | Ziel zu oft verfehlt |

Der fehlende Tag bei A und B ist der 28.12.; dessen Daten enden um 15 Uhr. Der Unterschied
zwischen A und B ist grob geschätzt. In der Nachrechnung von A kam der Start zur Frist nie
zum Einsatz. Er ist die Absicherung für Tage wie den 28.12.: oben noch warm, unten kalt,
keine Sonne.

## Ablauf eines Tages

```
10:00  Tagesziel offen
       ├─ oben ≤ 45 °C             → Gerät startet selbst (ECO)
       ├─ PV-Überschuss reicht     → Start 65 °C / AUTO, auch wenn der Akku lädt
       └─ spätester Startzeitpunkt → Start 65 °C / AUTO
         läuft durch bis 50 °C
50 °C  Tagesziel erreicht → bisherige Regelung mit Akku-Vorrang
```

### 1. Tagesziel offen oder erreicht
- Zieltemperatur ist die vorhandene Normal-Zieltemperatur (`pv_temp_base`). Es gibt keine
  zweite Einstellung dafür.
- Erreicht ist das Ziel, sobald der Wasserfühler (Reg 7) **ab der Morgen-Uhrzeit**
  (`pv_morning_time`, 10 Uhr) mindestens die Zieltemperatur zeigt.
- Jede Wärmequelle zählt: Selbststart, PV, Notheizung, Legionellen-Lauf. Die Prüfung steht
  deshalb **vor** den frühen Rücksprüngen in `async_evaluate`.
- Das Datum wird gespeichert und übersteht Neustart und Reload.

### 2. Selbststart
- Die Regelung verändert dafür nichts: Sollwert 50 °C/ECO bleibt wie heute stehen.
- Läuft der Verdichter schon, gibt es keinen zweiten Start.
- Endet ein Selbststart vor 50 °C, bleibt das Ziel offen und PV oder Frist greifen.

### 3. Start durch die Regelung
Möglich ab der Morgen-Uhrzeit bis 3 Stunden nach der Frist, nur bei stehendem Verdichter und
offenem Ziel. Danach gilt das Ziel für diesen Tag als verpasst.

**Mit PV:** roher Überschuss ≥ `pv_coldstart` für die Entprellzeit und Wasser mindestens 3 K
unter dem Ziel. Der Akku-Vorrang zählt hier nicht. Die Vorrang-Sperre (`pv_priority_lock`,
z. B. Auto) blockiert den PV-Start weiterhin.

**Zur Frist:** Wasser mindestens 2 K unter dem Ziel, unabhängig von PV, Akku und
Vorrang-Sperre.

```
spätester Start = Frist − (Ziel − Wasser) / Aufheizrate
Beispiel: 15:00 − (50 − 44) / 2,5 K/h = 12:36 Uhr
```

- Der Zeitpunkt wird je Poll neu berechnet und liegt nie vor der Morgen-Uhrzeit.
- Nach der Frist wird sofort gestartet, solange das Startfenster offen ist, etwa wenn HA
  vorher aus war.
- Er funktioniert auch bei fehlendem PV-Sensor. Heute endet die Auswertung dann vorzeitig.
- Liegt Erhöht nicht über Normal, startet der Lauf mit der Zieltemperatur in AUTO.
- Der Mindest-Stillstand gilt weiter. `pv_max_starts` blockiert Starts für das Tagesziel
  nicht, sie werden aber mitgezählt.
- Läuft der Verdichter nach 10 Minuten nicht an, folgt nach dem Mindest-Stillstand ein neuer
  Versuch. Die 2-K-Sperre nach einem Leerlauf-Start gilt hier nicht.

### 4. Lauf
- Unter der Zieltemperatur schaltet die Leiter einen laufenden Verdichter **nie** zurück.
  Das gilt für jeden Erhöht-Lauf, auch nach erreichtem Ziel und bei abgeschaltetem Tagesziel.
  Auch ein Selbststart, den PV auf Erhöht anhebt, ist damit geschützt.
- Dass ein Lauf dem Tagesziel dient, wird gespeichert. Sonst hielte `_hold_run` nach einem
  Neustart 65 °C bis zum Laufende, auch mit Netzstrom.
- Bei Erreichen des Ziels entscheidet der **effektive** Überschuss: Reicht er, läuft die
  Wärmepumpe Richtung 65 °C weiter, sonst zurück auf 50 °C/ECO (nach der Entprellzeit).

### 5. Danach
- Es gilt die bisherige Regelung: Akku-Vorrang, Kaltstart ab effektivem Überschuss, Boost.
- Fällt der obere Fühler wieder auf 45 °C, darf das Gerät selbst nachheizen.
- Der Akku-Vorrang bekommt eine Hysterese: aufgehoben ab `pv_battery_soc_limit`, wieder aktiv
  erst 5 Prozentpunkte darunter.

### 6. Notheizung
- Neue Option: Auslöser ist wahlweise die Wassertemperatur (Reg 7, Vorgabe wie heute) oder
  der **obere Fühler (Reg 8)**. Reg 7 ist in den Messdaten der Mittelwert aus oben und unten.
- Hintergrund: Bei Mittel 38 °C hatte der Speicher oben noch 43–44 °C (15., 18. und 22.12.).
- Die Schwelle bleibt die vorhandene Einstellung `emergency_critical` (35–75 °C).
- Das Ende ist unverändert: Wassertemperatur ≥ `max(recover, Sollwert)`, also voller Speicher.
- Fehlt der Wert des oberen Fühlers, gilt die Wassertemperatur.
- Einordnung der Schwelle: Oben ≤ 40 °C kam seit 22.06. an 6 Tagen vor, ≤ 36 °C an 2 Tagen.
  Noch tiefer wäre kein duschwarmes Wasser mehr da, und das Aufheizen schafft nur etwa
  3 K/h. Ab 10 Uhr startet das Gerät ohnehin selbst.
- Der Fühler und die 40 °C werden nach dem Update in Home Assistant eingestellt.

### 7. Eingriff von Hand
- Ein von Hand geänderter Sollwert hat wie bisher Vorrang. Starts für das Tagesziel pausieren
  dann, der Status zeigt „Manuell“. Der Schutz endet wie heute zur Morgen-Uhrzeit oder am
  Tageswechsel.

## Einstellungen und Anzeige

| Einstellung | Schlüssel | Vorgabe | Bedienung |
|---|---|---|---|
| Tagesziel aktiv | `pv_goal_enabled` | aus | Dialog, Schalter |
| Fertig bis | `pv_goal_deadline` | 15:00 | Dialog, Uhrzeit |
| Aufheizrate | `pv_goal_rate` | 2,5 K/h (1–10) | Dialog, Number |
| Fühler der Notheizung | `emergency_sensor` | Wassertemperatur | Dialog, Auswahl |

- Alle vier kommen in `LIVE_OPTION_KEYS`. Die ersten drei wirken nur im Coordinator-Modus.
- Die Vorgabe ist „aus“, damit andere Installationen nach dem Update weitgehend unverändert
  laufen.
- Bei aktivem Tagesziel ersetzt es den Morgen-Start. Dessen Uhrzeit bleibt der Tagesbeginn.
- Status neu: „Tagesziel: offen“ und „Tagesziel: heizt“. Attribute: spätester Start, Grund
  des Laufs (Gerät, PV oder Frist), Ziel heute erreicht.

## Meine Festlegungen

1. **Aufheizrate 2,5 K/h.** Vorsichtiger als das untere Viertel der Messung, passt aber nur zu
   diesem Gerät. Deshalb ist sie einstellbar.
2. **Kein Start zur Frist bei nur 1 K Abstand.** 49 °C lohnen keinen eigenen Verdichterstart.
3. **Vorrang-Sperre** blockiert nur den PV-Start, nicht die Frist.
4. **Start mit 65 °C/AUTO** auch für 50 °C, weil dieser Start belegt zuverlässig ist und nicht
   vom oberen Fühler abhängt.
5. **Abbruch-Schutz und Akku-Hysterese gelten für alle**, da sie Fehler beheben.
6. **Die Schwelle 45 °C oben steht nicht im Code.** Das Gerät entscheidet selbst; die Regelung
   erkennt nur, ob der Verdichter läuft.
7. **Die Notheizung heizt weiter bis zum Sollwert.** Die Kürzung auf 45 °C aus der ersten
   Fassung entfällt: Sie spart nur rund 0,6 kWh je Einsatz, danach könnte das Gerät um 10 Uhr
   ohnehin starten.

## Risiken

- **Mehr Netzstrom als nötig:** Der Selbststart achtet nicht auf PV. Geschätzt sind es gut
  3 kWh im Monat gegenüber einem gesperrten Selbststart.
- **HA fällt während eines Erhöht-Laufs aus:** Das Gerät heizt bis 65 °C weiter, wie heute.
- **HA fällt sonst aus:** Das Gerät läuft mit 50 °C/ECO selbstständig weiter.

## Umsetzung

Betroffen: `pv.py` (Kern), `emergency.py`, `const.py`, `config_flow.py`, `number.py`,
`switch.py`, `select.py`, `time.py`, `sensor.py`, `strings.json`, `translations/de.json`, `translations/en.json`, `README.md`,
`docs/geraete-grenzen.md` (Startschwelle ECO), `CHANGELOG.md`, `manifest.json`.

Die Rangfolge `legionella > emergency > pv` bleibt.

### Prüfung per Simulation mit der echten Logik
1. 28.12. nachgestellt: Start trotz ladendem Akku, kein Abbruch unter 50 °C.
2. Selbststart um 10 Uhr erreicht 50 °C: kein weiterer Start zur Frist.
3. Oben 52, Wasser 44, keine PV: Start zur Frist, 50 °C bis etwa 15 Uhr.
4. PV fällt mitten im Lauf weg: Lauf geht bis 50 °C, dann zurück auf ECO.
5. Selbststart wird durch PV angehoben, PV fällt weg: kein Abbruch unter 50 °C.
6. 50 °C erreicht, Akku unter der Grenze: Rückfall. Akku voll: weiter Richtung 65 °C.
7. Neustart mitten im Lauf: gleicher Ausgang wie ohne Neustart.
8. PV- oder Akku-Sensor fehlt: Start zur Frist kommt trotzdem.
9. Eingriff von Hand vor und während eines Laufs: wird nicht überschrieben.
10. Notheizung nach oberem Fühler: Mittel 38/oben 44 löst nicht aus, oben an der Schwelle
    löst aus, Ende erst beim Sollwert.
11. Funktion aus: bis auf Abbruch-Schutz und Akku-Hysterese Verhalten wie v2.2.1.

### Prüfung am Gerät nach dem Update
- Nach zwei Wochen: Tage mit 50 °C, Netzstrom und Grund der Läufe auswerten.
