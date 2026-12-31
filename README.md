# Haier Brauchwasserwärmepumpe (Modbus) · Haier Heat-Pump Water Heater (Modbus)

> 🇩🇪 **Deutsch zuerst** · 🇬🇧 [English version below](#-english)

Lokale Home-Assistant-Integration für die Haier Brauchwasserwärmepumpe der
**M7-Familie** (HP200/HP250 M7, auch mit Wärmetauscher …M7C-F9, R290; die M8 HP80/110/150M8-9 ist wählbar, aber ungetestet) über **Modbus RTU** – per TCP-Konverter
oder direkt seriell (USB/RS-485) – mit
**Schreibzugriff**, Energie-/COP-Auswertung und mitgeliefertem, editierbarem
Dashboard. Anzeigename je nach Systemsprache: **„Haier BWWP"** (Deutsch),
sonst **„Haier HWHP"** (Englisch).

Vollständig **lokal** über Modbus – kein hOn-Cloud-Konto nötig. Gegenüber der
Cloud bietet der lokale Weg **Schreibzugriff**, direkten Zugriff auf die
**Energieregister** und läuft **ohne Internet-/Cloud-Abhängigkeit**.

![Mitgeliefertes Dashboard (Aufnahme aus v2.2.0)](docs/images/dashboard.webp)

---

## ⚠️ Wichtig: Hat dein Gerät überhaupt Modbus?

**Nicht jede** Brauchwasserwärmepumpe dieser Serie besitzt die Modbus-Schnittstelle.
Inoffiziell ist sie **erst ab Produktionsdatum ~April 2025** verbaut. So prüfst du es:

- Im **Geräte-/Service-Menü** oder im **Handbuch** nachsehen, ob es einen Punkt
  zur **Modbus-/Slave-ID-Konfiguration** gibt. Ist dieser vorhanden, unterstützt
  dein Gerät Modbus; dort wird auch die **Slave-ID** (Standard `1`) eingestellt.

**Benötigte Hardware:**
- Die native Schnittstelle ist **Modbus RTU über RS485** (9600 Baud, 8N1).
- Entweder ein **Modbus-RTU→TCP-Konverter (Gateway)** im Netzwerk; Home
  Assistant verbindet sich mit dessen **IP-Adresse auf Port 502** (nicht mit der
  Wärmepumpe direkt).
- Oder **direkt per USB/RS485-Adapter** am Home-Assistant-Rechner (ab v1.23.0,
  Verbindungsart „Seriell“). Pfad möglichst als `/dev/serial/by-id/…` wählen.
  Denselben Adapter nicht zusätzlich per YAML-`modbus:` ansprechen.
- Oder der **USB/RS485-Adapter an einem ESPHome-Gerät** mit Serial Proxy, z. B. dem
  **Home Assistant Connect AUX-2** (ab v2.9.0 und Home Assistant 2026.5). Das Gerät zuerst
  in der ESPHome-Integration einrichten, dann „Seriell“ wählen; der Port steht in der Liste.
- Das **RS485-Kabel** von der Wärmepumpe (Klemmen A/B, ggf. GND) zum Konverter
  bzw. Adapter muss man sich i. d. R. **selbst konfektionieren**. Die genaue Klemmen-/
  Anschlussbelegung steht im Handbuch; praktische Hinweise und Erfahrungen im
  Community-Thread:
  [haustechnikdialog.de – Brauchwasserwärmepumpe Haier R290](https://www.haustechnikdialog.de/Forum/t/285616/Brauchwasserwaermepumpe-Haier-R290).

> Hinweis: Schreibbare Register akzeptieren nur FC `0x10` (Mehrfach-Write); ein
> einzelnes `0x06` lehnt das Gerät ab. Das erledigt die Integration intern.

---

## Funktionen

- **Einrichtungs-Assistent** (Verbindung + Modell → COP → optional PV-Überschuss);
  später alles unter **Konfigurieren** änderbar (inkl. Host/Port/Slave).
- **Zweisprachig** – Entitätsnamen folgen der Nutzersprache; Geräte-/Dashboard-Name
  der Systemsprache (DE „Haier BWWP", sonst „Haier HWHP").
- **Steuerung (RW):** Solltemperatur, Modus (AUTO/ECO/ELEC/VAC), Schalter
  Aktiv/Boost/Leise/Sterilisation.
- **Aktuelle Quelle:** kombinierte, dynamische Anzeige aus dem Statusregister
  (z. B. „Wärmepumpe", „Wärmepumpe + Heizstab", „Solar", „Externe Wärmequelle"),
  mit wechselndem Icon. Attribute `active_sources`/`status_register` für Automationen.
- **Sensoren:** Wasser-/Ziel-/Tank-/Umgebungstemperatur, Warmwasser %, Modus-Text,
  **Fehlercode** (mit Klartext, siehe unten).
- **Energie & COP:** gerätegemessene Register + **berechneter COP/JAZ** mit frei
  wählbaren Quellen (Modbus-intern oder externer Zähler wie Shelly).
- **Diagnose:** **Modbus-Status** (`OK` / `Konverter nicht erreichbar` /
  `Serieller Adapter nicht verfügbar` / `Gerät antwortet nicht`) und Binärsensor **Verbindung**; dazu **Uhr-Abweichung** der
  Geräteuhr gegenüber Home Assistant (Sekunden) und Problem-Sensor **„Geräteuhr weicht
  ab"** ab 5 min. Die Geräteuhr ist per Modbus nur lesbar – stellen lässt sie sich nur am
  Bedienteil.
- **PV-Überschuss-Steuerung** eingebaut (optional): Modi Aus / Coordinator / Executor (HEMS-Client).
- **Tagesziel Warmwasser** (optional, Coordinator, ab v2.3.0): einmal am Tag die
  Normal-Zieltemperatur bis zu einer Frist, möglichst mit PV und vor dem Hausakku.
- **[Besuchsmodus](#besuchsmodus)** (ab v2.6.0): für ein paar Tage einmal täglich auf 60 oder
  65 °C heizen, mit Nachricht aufs Telefon, wenn das Warmwasser knapp wird.
- **Schutzfunktionen** (optional): Notfall-Nachheizung bei kritischer Temperatur und
  Legionellen-Schutz.
- **Editierbares Dashboard** (Storage-Modus, eine Seite, zweisprachig) wird automatisch angelegt.
- **Ein Block-Read** (Register 1–90) je Intervall (Standard 5 s).

## Installation (HACS)

**Mit einem Klick** (über [My Home Assistant](https://my.home-assistant.io/)):

[![In HACS öffnen](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=st03psn&repository=haier-modbus&category=integration)
→ fügt das Repository in HACS hinzu und öffnet es; dort **Herunterladen**, dann Home
Assistant neu starten.

[![Integration einrichten](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=haier_modbus)
→ startet nach dem Neustart direkt den Einrichtungsassistenten.

Oder von Hand:

1. HACS → ⋮ → **Benutzerdefinierte Repositorys** → URL dieses Repos, Kategorie **Integration**.
2. Herunterladen, Home Assistant neu starten.
3. **Einstellungen → Geräte & Dienste → Integration hinzufügen** → „Haier".
4. **Verbindung:** Verbindungsart wählen. **TCP:** Host = **IP des
   Modbus-Konverters** (nicht der WP), Port `502`. **Seriell:** Port des
   USB/RS485-Adapters (auch an einem ESPHome-Gerät), Baudrate `9600`. Dann Slave `1` und Modell.
5. **Energie & COP:** Zähler wählen (leer = Geräteregister).
6. **Schutzfunktionen:** Notfall-Nachheizung (empfohlen) und Legionellen-Schutz.
7. **PV-Überschuss (optional):** Modus, danach Sensor, Zieltemperaturen und Tagesziel;
   Feineinstellungen in einklappbaren Abschnitten.

Später ändern: *Einstellungen → Geräte & Dienste → Haier → Konfigurieren* – ein Menü mit
*Verbindung & Gerät · Energie & COP · PV-Überschuss · Schutzfunktionen · Dashboard*.
Benötigt Home Assistant **ab 2025.1**.

Alternativ lokal: Ordner `custom_components/haier_modbus/` nach
`<config>/custom_components/` kopieren und neu starten.

## COP / JAZ

### System-COP vs. Geräte-COP (wichtig)
Der ausgewiesene COP/JAZ ist ein **System-COP**: bei externer Stromquelle (Shelly)
steckt die **real gemessene** Energie drin – **inkl. Standby, Steuerelektronik
und Lüfter**. Der **geräteinterne** Zähler bilanziert nur den
**Betriebsverbrauch** (ohne Nebenverbraucher/Standby), ist auf ganze kWh gerundet
und liegt erfahrungsgemäß **deutlich zu niedrig** → der Geräte-COP fällt zu
optimistisch aus. **Für eine belastbare JAZ einen externen Stromzähler nutzen.**
Details: [`docs/register-map.md`](docs/register-map.md).

> **Wärme ist ein Schätzwert (seit v2.4.0 korrigiert):** Ohne externen Wärmezähler stammt
> die erzeugte Wärme aus dem Geräteregister. Es misst keine Wärme, sondern zählt an einer
> HP200M7-F9 rund 2 kWh je Verdichterstunde; im Speicher kommen etwa 1,1–1,3 kWh an. Die
> Integration rechnet deshalb mit einem **Korrekturfaktor** (Vorgabe 0,6) und **ermittelt ihn
> im Betrieb selbst**: aus Speicherinhalt und Temperaturanstieg in Läufen ohne Zapfung, ab
> drei Messungen. Beides ist unter *Energie & COP* einstellbar, der wirksame Wert steht in
> `sensor.haier_hwhp_heat_factor`. Monats- und Jahreswerte werden auch rückwirkend korrigiert,
> `Wärmemenge (gesamt)` erst ab dem Update, damit die Langzeitstatistik nicht springt.

### Kalender-ausgerichtete Fenster
Die geräteinternen „dieses Jahr"-Register von Strom und Wärme resetten zu
*unterschiedlichen* Zeitpunkten. Die Integration zählt beide in **gemeinsame
Monats-/Jahres-Fenster** (utility_meter-Logik, reset-fest). Daraus: **`COP (Monat)`**,
**`JAZ (Jahr)`**, **`JAZ (Vorjahr)`** sowie monotone Gesamt-Zähler
**`Wärmemenge (gesamt)`** / **`Stromverbrauch (gesamt)`** (für Verbrauchskurven;
Attribut `seit` = Start der Erfassung). Jahreswerte werden beim Jahreswechsel
archiviert (Attribut `jaz_per_year`) und im Dashboard als **JAZ-Vergleich** gezeigt.

### Energie-Statistik zurücksetzen
Bei einem einmaligen Ausreißer in den Diagrammen: Dienst
**`haier_modbus.reset_energy_statistics`** (Entwicklerwerkzeuge → Aktionen) löscht
die Langzeitstatistik der Gesamt-Zähler und baut sie sauber neu auf. **Betrifft
beide Zähler** (Wärme + Strom); deren bisherige Tages-/Monatshistorie geht verloren.

## Fehlercodes
Register 18 liefert eine Zahl, die gruppenweise auf die Anzeige-Codes abbildet
(`1–15 E.., 16–31 L.., 32–47 F.., 48–63 P.., 64 PP`). Der **Fehlercode**-Sensor
dekodiert das automatisch und zeigt **Anzeige-Code + Klartext** als Attribute.
Volle Tabelle: [`docs/fault-codes.md`](docs/fault-codes.md).

## PV-Überschuss — Betriebsmodi

> **Voraussetzung – externe Leistungsmessung (W):** Die Modbus-Schnittstelle liefert
> nur kumulative **kWh**-Register, **keine Momentanleistung**. Der Coordinator-Modus
> braucht daher einen externen **Watt**-Sensor: den **PV-Überschuss-Sensor**
> (`sensor.pv_uberschuss_watt`, roh, kappt bei 0). Ohne ihn bleibt der Coordinator inaktiv;
> fällt der Sensor nur zeitweise aus, startet ein aktives Tagesziel trotzdem zur Frist.

> **Akku, Auto & Vorrang (ab v1.20.0):** Die Regelung erwartet einen
> **einspeisungsbasierten** Überschuss. Rechnet dein Sensor `PV − Hausverbrauch`, steckt bei
> Hybrid-Wechselrichtern (Fronius, SMA, Huawei …) die **Akku-Ladung** darin – der Akku ist
> ein eigener Zweig der Bilanz, kein Verbraucher – und die WP würde starten, während der
> Akku lädt. Dafür gibt es im PV-Schritt optional:
> - **Akku-Leistungssensor** (+ Vorzeichen): Regelung auf `Überschuss − Akku-Ladung`. Nicht
>   setzen, wenn der Sensor schon die Netzeinspeisung ist. Unlesbar → Überschuss gilt oberhalb
>   der Normal-Zieltemperatur als 0.
>   - **Nur über Normal (ab v2.3.1):** Unter der Normal-Zieltemperatur geht Warmwasser vor
>     Akku, der Heizstab wartet weiter auf echten Überschuss. Ein neuer Start braucht wie beim
>     Tagesziel einige Kelvin Abstand.
>   - **Netzladung zählt nicht (ab v2.3.1):** Lädt der Akku deutlich mehr, als PV-Überschuss da
>     ist (über 300 W bzw. 10 %, länger als die Entprellzeit), kommt der Strom aus dem Netz,
>     z. B. für eine Notstrom-Reserve. Das löst keinen Vorrang aus.
> - **Akku-Ladestand-Sensor + Grenze (%)**: ab dieser Grenze zählt die Akku-Ladung wieder, bis
>   der Ladestand 5 Punkte darunter fällt.
> - **Vorrang-Sperre** (binary_sensor/input_boolean/switch): `an` → kein Anheben, kein
>   Heizstab, nur der Morgen-Start auf Normal in ECO bzw. beim Tagesziel der Start zur Frist
>   (z. B. Auto wartet auf PV).
>
> Eine **ladende Wallbox** hinter dem Netzzähler ist schon im Hausverbrauch enthalten und
> braucht keine Option. Der Status-Sensor `PV-Regelung Status` zeigt den Vorrang direkt
> als Zustand („Vorrang: Akku lädt" / „Sperre aktiv" / „Akku-Sensor fehlt") und die
> Zerlegung als Attribute (`surplus_raw_w`, `battery_charge_w`, `battery_grid_charge`, `priority`).
>
> **PV-Modus „Aus"/„Executor":** Die Integration regelt dann nicht mehr nach PV
> (Notheizung, Legionellen-Schutz und die Bedien-Entitäten bleiben aktiv). Beim
> Umschalten wird ein von ihr gesetzter Erhöht-Zustand einmalig auf Normal/ECO
> zurückgestellt; ein manuell gesetzter Sollwert bleibt unberührt.

> **⚠️ Zieltemperaturen: Registergrenze ≠ Gerätegrenze.** Das Hersteller-Datenblatt der
> M7-Reihe nennt beides getrennt: **Einstellbereich *mit Heizstab* 35–75 °C** gegenüber
> **max. Temperaturausgabe *nur Wärmepumpe* 65 °C**. Der Bereich 65–75 °C ist also nur mit
> dem **1500-W-Heizstab** (COP ≈ 1) erreichbar. Die Integration setzt das um: **Normal**
> und **Erhöht** sind auf **65 °C** begrenzt (Verdichter allein), nur die
> **Boost-Zieltemperatur** darf bis **75 °C** (mit Heizstab) — allerdings nur noch im
> **Executor**-Programm „Boost"; im Coordinator-Modus ist Boost eine reine Leistungssenke
> ohne eigene Zieltemperatur und nutzt dieselbe Zieltemperatur wie Erhöht (≤ 65 °C).
> Empfohlen: **50 / 60 / 75 °C**. Belege, Feldmessungen und Hinweise zum
> Legionellen-Schutz: [`docs/geraete-grenzen.md`](docs/geraete-grenzen.md).

Statt eines Bool-Hakens gibt es ein **Dropdown „PV-Modus"** (Setup-Schritt 3 oder
„Konfigurieren"). Es regelt immer nur **ein** Gehirn — kein Doppelregler:

| Modus | Wer entscheidet | Was die Integration tut |
|---|---|---|
| **Aus** | niemand (nur Geräte-ECO/manuell) | nichts; nur die rohen Entitäten + 38-°C-Guard |
| **Coordinator** | die Integration | regelt selbst nach Überschuss + Morgen-Start bzw. Tagesziel |
| **Executor** | externes HEMS (z. B. evcc) | regelt nicht selbst; stellt das Programm-Select bereit, das HEMS triggert es |

Die **Stell-Entitäten** (`number.haier_hwhp_set_temp`, `select.haier_hwhp_mode`,
Boost-Switch) bleiben in jedem Modus beschreibbar. Der **38-°C-Guard** ist ein eigener,
separater Haken (Notheizung) und bleibt als lokales WW-Sicherheitsnetz aktiv. Schwelle
(Vorgabe 38 °C) und Fühler sind einstellbar.

### Coordinator (Integration regelt selbst)
Nach **rohem** Überschuss, in **zwei aufeinander abgestimmten Schichten** — bewusst so
gebaut, dass die Wärmepumpe nicht **taktet** (kurze Nachmittags-Kaltstarts) und dass der
**Verdichter immer Vorrang vor dem Heizstab** hat:

**Schicht 1 — WP-Zyklus, 2-stufig (Normal → Erhöht), auf dem *rohen* Überschuss:**
- **Morgen-Start (fix, 1×/Tag):** zur konfigurierten Uhrzeit (Default 10:00 =
  ECO-Fensterstart), wenn das Wasser noch unter der Normal-Temperatur liegt, Sollwert auf
  **Normal** in **ECO** — eine effiziente Grundladung. Bewusst *nicht* Erhöht/AUTO: der
  Morgen-Start ist der garantierte Tagesstart, keine Überschuss-Reaktion (sonst käme an
  trüben Tagen die volle Ladung aus dem Netz). Die Anhebung auf Erhöht folgt bei
  Überschuss über den Piggyback-Zweig unten — ohne neues Startkontingent.
- **Tagesziel mit Frist (ab v2.3.0, optional, Vorgabe aus):** Einmal am Tag soll der
  Speicher die **Normal-Zieltemperatur** erreichen; bis dahin geht Warmwasser **vor Akku**.
  - Startet das Gerät im ECO-Programm von selbst und erreicht das Ziel, zählt das – es folgt
    kein weiterer Start.
  - Sonst startet die WP bei PV-Überschuss ab `pv_coldstart`, auch während der Akku lädt.
  - Reicht die Sonne nicht, startet sie rechtzeitig zur Frist (`pv_goal_deadline`, Vorgabe
    15:00), notfalls mit Netzstrom. Den spätesten Zeitpunkt berechnet sie aus dem fehlenden
    Temperaturhub und der angenommenen Aufheizrate (`pv_goal_rate`, Vorgabe 2,5 K/h).
  - Ist der Speicher oben noch warm, steht der Sollwert während des Laufs auf **Erhöht** (z. B.
    65 °C), weil das Gerät sonst nicht startet. Liegt er oben schon 5 °C unter der
    Normal-Zieltemperatur, startet der Lauf direkt mit dieser (ab v2.8.1). Ohne Überschuss endet der Lauf trotzdem bei der
    Normal-Zieltemperatur; das Dashboard zeigt „Tagesziel: heizt bis 50 °C“.
  - **Nachheizen (ab v2.8.2):** Fällt die Wassertemperatur danach 6 °C unter die
    Normal-Zieltemperatur (z. B. auf 44 °C), heizt die WP noch einmal bis dorthin: vor der Frist
    möglichst mit Sonne, danach sofort, notfalls mit Netzstrom. Höchstens einmal am Tag, letzter
    Start vor Mitternacht. Das Gerät selbst startet in diesem Fall oft nicht, weil es nur den
    oberen Fühler beachtet; eine große Zapfung am nächsten Morgen würde dann kalt.
  - Danach gilt wieder die normale Regelung mit Akku-Vorrang. Das Tagesziel ersetzt den
    Morgen-Start; dessen Uhrzeit bleibt der Tagesbeginn. Wer den Sollwert von Hand ändert,
    setzt die Starts bis zum nächsten Tag aus.
- **Kein Abbruch unter Normal (ab v2.3.0):** Ein laufender Erhöht-Zyklus wird erst auf Normal
  zurückgestellt, wenn das Wasser die Normal-Zieltemperatur erreicht hat. Vorher stoppte das
  Umschalten den Verdichter mitten in der Grundladung.
- **Tages-Kaltstart:** überschussgetrieben, mit **Mindestdefizit** — Wasser liegt
  mindestens `pv_coldstart_delta` (Default 7 K) unter der Erhöht-Zieltemperatur, der voll
  entprellte Überschuss erreicht `pv_coldstart` (Default 600 W), Anti-Takt-Zeit
  (`pv_min_off`) ist erfüllt und das **Tageskontingent** (`pv_max_starts`, Default 3) ist
  noch nicht ausgeschöpft. Das Mindestdefizit verhindert Starts für wenige Grad; das
  Kontingent ist die Notbremse, die eigentliche Taktbremse ist `pv_min_off`. Soll ein
  unterbrochener Zyklus (z. B. bei 60 °C, weil Akku oder Auto Vorrang hatten) nachmittags
  fortgesetzt werden, Mindestdefizit auf ≈ 5 K senken und das Kontingent auf 3 lassen.
- **Leerlauf-Schutz (ab v1.21.0):** Läuft der Verdichter nach einem Start nicht innerhalb
  von 10 min an (Wasser lag noch in der Geräte-Hysterese), stellt die Leiter auf Normal/ECO
  zurück, zählt den Start nicht und versucht es heute erst wieder bei mindestens 2 K
  tieferem Wasser. Das Logbuch nennt Wasser und Sollwert – so lässt sich die echte
  Hysterese des Geräts ablesen.
- **Anheben Normal → Erhöht nur bei laufender WP** (Piggyback) über der **Halte-Schwelle**
  (Default 50 W) — kein zusätzlicher Kaltstart, kein Takten.
- **Mindestlaufzeit** (`pv_min_run`, Default 30 min): ein einmal gestarteter Zyklus wird
  so lange gehalten, unabhängig vom Überschuss — eine durchziehende Wolke darf ihn nicht
  abwürgen. Symmetrisch zu `pv_min_off` (Mindest-Stillstand vor dem nächsten Start).
- **Rückfall auf Normal + ECO, sobald ein Zyklus endet** — auch mitten am Tag, damit der
  Tagesplan hält. Ein erneutes Anheben muss Anti-Takt und Tageskontingent erneut passieren.
- **Keine separate Nachtabsenkung:** Der Rückfall auf Normal+ECO ist bereits das
  Nachtverhalten. Fällt die Temperatur nachts unter Normal, heizt das Gerät regulär nach;
  wird es kritisch, eskaliert die Notheizung (s. u.).

**Schicht 2 — Heizstab/Boost, auf dem *normalisierten* Überschuss ("verfügbar"):**
- Der Überschusssensor ist einspeisungsbasiert (Eigenaufnahme bereits abgezogen) — der
  Heizstab würde beim Einschalten seinen eigenen Messwert senken. Das normalisierte Signal
  `verfügbar = roher Überschuss + (Heizstab an ? Heizstableistung : 0)` macht die Schwelle
  invariant gegen die eigene Schalthandlung.
- **Boost** (WP + Heizstab, Reg 2 Bit 1) heißt, was der Name sagt: **beide gemeinsam**, nur
  bei bereits laufender WP. Boost ist eine **Leistungssenke, keine eigene Temperaturstufe**
  — die Zieltemperatur bleibt die der Erhöht-Stufe (≤ 65 °C).
- **Ein/Aus über eine einzige Schwelle** `pv_high` (Default **1600 W** = Heizstab-Nennwert
  1500 W + 100 W Reserve) auf `verfügbar`: **Ein** entprellt (volle Zeit, schützt gegen
  Sensor-Ausreißer), **Aus sofort** (ein Poll) — asymmetrisch, weil Netzbezug beim Heizstab
  strikt vermieden werden soll.
- **Optionaler Negativpreis-Sensor** als **Gate**, kein Schwellensenker: Ist
  `pv_boost_only_negative_price` gesetzt, feuert Boost nur, wenn der Sensor eine
  Negativpreis-Viertelstunde meldet — er verschiebt die Schwelle selbst nicht.
- Fällt der Überschuss unter die Schwelle: **nur der Heizstab** geht weg; die WP läuft
  unverändert weiter (Schicht 1 unberührt).

ELEC (nur Heizstab, WP steht) ist **keine PV-Eskalation mehr** — dafür gibt es die
Notheizung (`emergency.py`), die bei kritisch niedriger Temperatur wahlweise nach AUTO oder
ELEC eskaliert, unabhängig vom Überschuss. Auslöser ist die Wassertemperatur (Mittelwert aus
oben und unten) oder seit v2.3.0 wahlweise **Tank oben** (`emergency_sensor`). Bei 38 °C Mittel
hat der Speicher oben oft noch 43–44 °C; mit „Tank oben“ und 40 °C wartet die Notheizung länger.
Beendet wird sie in beiden Fällen erst, wenn die Wassertemperatur wieder hoch genug ist.

Den aktuellen Zustand zeigt der Diagnose-Sensor **„PV-Regelung Status"**
(`sensor.haier_hwhp_pv_status`: Aus / Normal / Erhöht / Boost, Tagesziel offen/heizt, dazu Manueller Eingriff und
„Laufender Zyklus gehalten", mit Überschuss/Sollwert/WP/Heizstab als Attributen,
beim Tagesziel dazu `goal_reached`, `goal_latest_start` und `goal_reason` = `device`/`pv`/`deadline`/`reserve`); das
mitgelieferte Dashboard hat dafür eine eigene **PV-Sektion** (Status-Kachel +
Logbuch-Verlauf).

Alle Schwellen, Zieltemperaturen und Zeiten sind im „Konfigurieren"-Dialog editierbar. Die
**Zieltemperaturen, Überschuss-Schwellen und Tagesplan-Kennzahlen** (Kaltstart-Schwelle/
-Defizit, Tageskontingent, Mindestlaufzeit, Tagesziel) stehen zusätzlich als eigene Entitäten direkt
auf der Geräteseite (`number.haier_hwhp_pv_*`, `switch.haier_hwhp_pv_boost_only_negative_price`,
`switch.haier_hwhp_pv_goal_enabled`, `time.haier_hwhp_pv_goal_deadline`,
Kategorie *Konfiguration*) — dieselbe Quelle, nur bequemer erreichbar; ein Ändern dort löst
**keinen** Reload aus und unterbricht damit
auch keinen laufenden Zyklus.

### Executor (HEMS-Client, z. B. evcc)
Die Integration regelt **nicht**, sondern stellt eine Auswahl-Entität
`select.haier_hwhp_pv_program` bereit, die ein HEMS (oder der Nutzer) setzt:

| Programm | Wirkung |
|---|---|
| `aus` | Sollwert wird nicht angefasst (manuell/Gerät) |
| `grund` | Sollwert = 50 °C, Modus ECO |
| `ueberschuss` | Sollwert = 65 °C, Modus AUTO (überwindet den ECO-Deadband sofort) |
| `boost` | Sollwert = 75 °C + Boost (WP + Heizstab) |

Das HEMS kann zum Steuern **entweder** die Hoch-Ebene (Programm-Select, empfohlen —
die Integration kapselt Sollwert/Modus/Boost) **oder** die Tief-Ebene
(`number.haier_hwhp_set_temp` direkt) nutzen — nicht mischen. Als Status liest es z. B.
`sensor.haier_hwhp_water_temp`, `binary_sensor.haier_hwhp_status_wp`, die Aufnahme
(Shelly) und `sensor.haier_hwhp_set_temp`.

**Effizienz-Strategie (Empfehlung fürs HEMS):** möglichst **ein tiefer Zyklus/Tag** bei
gutem Überschuss (bankt Solarwärme, überbrückt 1–2 Tage → wenige, lange Zyklen statt
vieler kurzer, besser für COP + Lebensdauer); **Kurztakten vermeiden** (Programmwechsel
entprellen, Mindest-Stillstand einhalten); **AUTO nur, wenn nötig** (sonst ECO);
**Boost/Heizstab nur bei wirklich hohem Überschuss**; **38-°C-Guard an lassen**.

evcc kennt die WP nicht nativ → Brücke über HA: *evcc-Entscheidung → MQTT/HA →
Programm-Select/Sollwert*, **nicht** gleichzeitig direkt per Modbus schreiben (kein
zweiter Bus-Master). Beispiel-Automation siehe [`docs/pv-executor-evcc.md`](docs/pv-executor-evcc.md).

## Besuchsmodus

Ab v2.6.0. Für Tage, an denen deutlich mehr Warmwasser gebraucht wird als sonst: Die Integration
heizt den Speicher im Besuchszeitraum einmal am Tag auf die Besuchstemperatur (Vorgabe
60 °C, höchstens 65 °C, mit PV-Modus nicht unter der Normal-Zieltemperatur), notfalls mit Netzstrom und in jedem PV-Modus.

**Einschalten** (Dashboard-Abschnitt „Besuch“ oder Geräteseite):
- **Ab sofort für x Tage:** *Dauer* einstellen, *Besuchsmodus* einschalten.
- **Von … bis:** *Beginn* und *Ende* eintragen, dann *Besuchsmodus* einschalten. Zu *Beginn* fängt
  das Aufheizen an; plane von 50 auf 60 °C etwa drei Stunden ein.

Beginn, Ende und Dauer lassen sich auch im laufenden Besuch ändern. Am Ende schaltet sich der Modus
selbst aus. Danach gilt mit PV-Regelung wieder Normal/ECO, sonst der Sollwert und Modus von vorher.

| | |
|---|---|
| **Tägliche Ladung** (ab v2.8.4) | zu Beginn des Besuchs sofort, danach einmal am Tag, wenn das Wasser mindestens 5 °C unter der Besuchstemperatur liegt: ab der Morgen-Uhrzeit (Vorgabe 10 Uhr) mit PV-Überschuss, sonst so, dass sie bis zur Frist des Tagesziels fertig wird (Vorgabe 15 Uhr). Die Uhrzeiten gelten auch bei ausgeschaltetem Tagesziel. |
| **Nachheizen** | außer der Reihe erst, wenn das Wasser auf 45 °C fällt, dann sofort und auch nachts, wieder bis zur Besuchstemperatur. |
| **Dazwischen** | gelten Sollwert und Modus wie ohne Besuch (mit PV-Regelung Normal/ECO). |
| **Start** | bestimmt das Gerät. Ist es oben noch wärmer als 5 °C unter der Besuchstemperatur, kann er sich verzögern; der Status zeigt so lange „Startet gleich“. |
| **Heizstab** | automatisch nur mit PV-Überschuss, siehe [unten](#heizstab-bei-pv-überschuss). Sonst entscheidest du: Der Schalter *Boost* (`switch.haier_hwhp_boost`) schaltet ihn jederzeit ein und bleibt an, bis du ihn ausschaltest. |
| **Nachricht** | wenn die Temperatur auf die *kritische Temperatur* der Notheizung fällt (am dort gewählten Fühler) und wenn sie wieder 5 °C darüber liegt. So kannst du bei Bedarf Boost einschalten. Ziel unter *Konfigurieren → Besuchsmodus*, z. B. die Companion-App. Ohne Auswahl erscheint sie in Home Assistant. |
| **Andere Funktionen** | PV-Regelung und Notheizung pausieren. Ein fälliger Legionellen-Lauf geht vor. Sollwert und Modus gehören so lange dem Besuchsmodus; von Hand geänderte Werte setzt er zurück. |

> **Verbrühgefahr:** Ab 60 °C ein thermostatisches Mischventil vorsehen, gerade mit Kindern im Haus.

### Heizstab bei PV-Überschuss
Ab v2.8.0, Vorgabe aus. Normalerweise bleibt der Heizstab aus. Mit dem Schalter *Heizstab bei
PV-Überschuss* (`switch.haier_hwhp_visit_heater`, auch unter *Konfigurieren → Besuchsmodus*) darf er
im Besuch und während einer Notheizung mithelfen:
- **An**, wenn gerade nachgeheizt wird und der Überschuss für die Entprellzeit über der
  Boost-Schwelle (`pv_high`, Vorgabe 1600 W) liegt. Die Wärmepumpe muss dafür nicht laufen.
- **Aus**, sobald der Überschuss nicht mehr reicht oder die Zieltemperatur erreicht ist.
- Hausakku, Vorrang-Sperre und Negativpreis-Einstellung gelten wie bei der PV-Regelung.

Nötig ist der PV-Modus *Coordinator* mit Überschuss-Sensor. Steht die *Eskalation bei hohem
Überschuss* auf *Boost*, gilt das auch ohne diesen Schalter.

Für Automationen: `switch.haier_hwhp_visit_enabled`, `number.haier_hwhp_visit_temp`,
`number.haier_hwhp_visit_days`, `datetime.haier_hwhp_visit_start`, `datetime.haier_hwhp_visit_end`
und `sensor.haier_hwhp_visit_status`.

## Dashboard
Beim Setup wird **einmalig** ein **editierbares Storage-Dashboard** „Haier BWWP"
(`/haier-hwhp`) angelegt – per Drag&Drop frei anpassbar, Änderungen bleiben bei
Updates erhalten. Seit v2.0.0 eine Seite in drei Spalten (Deutsch/Englisch je
nach Systemsprache):

- **Speicher:** Geräteabbild des gewählten Modells (seit v2.1.0; eigene Zeichnung, siehe
  [`docs/m7-modelle.md`](docs/m7-modelle.md)). Das Warmwasser liegt als Schicht oben
  (Füllstand = Anteil von oben), darunter die kalte Zone. Der Übergang ist sanft, wenn oben
  und unten fast gleich warm sind, und wird ab ~10 K Unterschied zur Kante. Farbe nach
  Temperatur: Blau (unter der kritischen Schwelle der Notheizung), Gelb (warm) bis Rot
  (Solltemperatur erreicht); Temperatur oben, Wasser und unten stehen in der Grafik.
  Der Heizstab leuchtet, solange er läuft. Daneben alle Betriebszustände
  (Wärmepumpe, Heizstab, Boost, Leise, Sterilisation, aktive Regelung, Legionellen,
  Umgebung), darunter eine Statusleiste (Modbus, Fehler, Geräteuhr, Notheizung).
  **Ein Tipp auf eine Anzeige öffnet deren Verlauf** (seit v2.1.2); ein Tipp daneben öffnet
  den Warmwasserbereiter.
  Varianten mit Wärmetauscher (…M7C-F9) zeigen die Rohrschlange, die bei Solar-/Kesselbetrieb
  leuchtet. Unter *Optionen → Dashboard* lässt sich das einstellen (Automatisch = nach Modell/Ja/Nein) und
  ein **eigenes Foto** hinterlegen (z. B. `/local/haier.png`); die Werte liegen dann darüber.
- **Betrieb:** Schalter, Solltemperatur und Modus, PV-Regelung (nur mit PV), Besuch, Regelverlauf (Sollwert, Modus,
  Boost, Legionellen, Notheizung, PV) und die Karte **Jahresarbeitszahl & COP**
  (Kennzahlen, COP pro Monat, JAZ pro Jahr ab dem zweiten Jahr).
- **Verlauf:** Temperaturen und Laufzeiten (7 Tage), Energie pro Tag und Monat.

Benötigt wird nur noch **button-card**. Bis HA 2026.10 installiert die Integration
sie bei Bedarf über HACS. Ab HA 2026.11 (eingebauter Marketplace) erscheint stattdessen
ein Reparatur-Hinweis – installieren unter *Einstellungen → Marketplace*.

**Aktualisierung:** Solange du das Dashboard nicht veränderst, bringt die Integration es
bei Updates automatisch auf den neuesten Stand. Angepasste Dashboards (und alle aus
Versionen vor 2.0.0) werden nie ungefragt überschrieben. Stattdessen:

- **Reparatur-Hinweis** unter *Einstellungen → Reparaturen*: „Neues Dashboard-Layout
  übernehmen?“ mit **Ja** (neues Layout übernehmen – eigene Anpassungen gehen verloren)
  oder **Nein** (Dashboard behalten; der Hinweis kommt für dieses Layout nicht wieder).
  **Erst vergleichen** legt das neue Layout zusätzlich als „… (neu)“ an; der Hinweis bleibt
  und bietet danach an, das Vergleichs-Dashboard (samt deiner Änderungen) zu übernehmen.
- Update **„Dashboard“** (`update.haier_hwhp_dashboard`) unter *Einstellungen*, im neuen
  Layout zusätzlich als Kachel. *Aktualisieren* übernimmt das neue Layout (alternativ:
  Aktion `haier_modbus.rebuild_dashboard`).
- **Erst vergleichen:** *Einstellungen → Geräte & Dienste → Haier → Zahnrad (Konfigurieren)
  → Dashboard* → Aktion **„Neues Dashboard zum Vergleich anlegen“** legt das neue Layout
  zusätzlich als „… (neu)“ an. An derselben Stelle (oder per „Ja“ im Reparatur-Hinweis bzw.
  *Aktualisieren*) wird es samt deiner Änderungen daran zum Standard.

Lässt Home Assistant kein Storage-Dashboard zu, legt die Integration ersatzweise ein
**nicht editierbares YAML-Dashboard** an und schreibt den Grund als Warnung ins Log.
Wer das nicht möchte: Option **„Dashboard automatisch anlegen"** ausschalten.

## Entity-IDs & Verbindung
Alle Entitäten werden auf **`<domain>.haier_hwhp_<key>`** standardisiert. Ein
Modbus-Grundtest je Zyklus unterscheidet Konverter- vs. Geräte-Störung; kurze
Aussetzer halten die letzten Werte bis zu **5 Minuten** (kein Flattern).
Beim kurzen Standard-Abfrageintervall (5 s) wächst die Recorder-Datenbank spürbar —
Vorlage für sinnvolle Ausschlüsse: [`docs/recorder-exclude.yaml`](docs/recorder-exclude.yaml).

## Register, Änderungen & Lizenz
Registerkarte & Herleitung: [`docs/register-map.md`](docs/register-map.md)
(Quelle: Hersteller-Doku „MODBUS Einstellung"). Änderungen je Version:
[`CHANGELOG.md`](CHANGELOG.md). Lizenz: [MIT](LICENSE).

---

## 🇬🇧 English

Local Home Assistant integration for the Haier heat-pump water heater of the
**M7 family** (HP200/HP250 M7, also with heat exchanger …M7C-F9, R290; the M8 HP80/110/150M8-9 can be selected but is untested) over **Modbus RTU** – via a TCP converter or
directly serial (USB/RS-485) – with **write
access**, energy/COP evaluation and a bundled, editable dashboard. Display name
depends on the system language: **“Haier HWHP”** (English), **“Haier BWWP”** (German).

Fully **local** over Modbus – no hOn cloud account required. Versus the cloud, the
local path offers write access, direct access to the energy registers and runs
**without any internet/cloud dependency**.

The bundled dashboard (single page, German/English) shows the tank as a drawing of your model (since 2.1.0; variants with heat exchanger …M7C-F9 show the coil, lit while solar/boiler heats). Hot water is drawn as a layer from the top, blending into the cold zone – softly when top and bottom are almost equal, as an edge from ~10 K difference; colours go from blue (below the emergency-heating threshold) via yellow to red (setpoint reached). **Tapping a value opens its history** (since 2.1.2). It needs only **button-card**. It is kept up to date automatically as long as you do not edit it; edited dashboards (and all from versions before 2.0.0) are never overwritten without asking. Instead a **repair notice** under *Settings → Repairs* asks “Adopt the new dashboard layout?” – **Yes**, **Compare first** (adds the new layout as “… (new)”; adopt it there later, including your changes) or **No**. The same is available under *Configure → Dashboard* and via the update entity **“Dashboard”** (`update.haier_hwhp_dashboard`).

### ⚠️ Important: does your unit even have Modbus?
**Not every** unit in this series has the Modbus interface – unofficially it is only
fitted from **production date ~April 2025**. Check the **device/service menu** or the
**manual** for a **Modbus / Slave-ID configuration** item; if present, your unit
supports Modbus (and that's where the **Slave ID**, default `1`, is set).

**Required hardware:**
- Native interface is **Modbus RTU over RS485** (9600 baud, 8N1).
- Either a **Modbus-RTU→TCP converter (gateway)** on the network; Home Assistant
  connects to **its IP on port 502** (not to the heat pump directly).
- Or **directly via a USB/RS485 adapter** on the Home Assistant machine (since
  v1.23.0, connection type “Serial”). Prefer a `/dev/serial/by-id/…` path, and do not
  also use the same adapter in a YAML `modbus:` configuration.
- Or a **USB/RS485 adapter on an ESPHome device** with a serial proxy, e.g. the **Home
  Assistant Connect AUX-2** (since v2.9.0, needs Home Assistant 2026.5). Set the device up
  in the ESPHome integration first, then choose “Serial”; its port is in the list.
- The **RS485 cable** from the heat pump (terminals A/B, possibly GND) to the
  converter or adapter usually has to be **made yourself**. See the manual for the exact
  terminal layout and this community thread for practical notes:
  [haustechnikdialog.de](https://www.haustechnikdialog.de/Forum/t/285616/Brauchwasserwaermepumpe-Haier-R290).
- Writable registers only accept FC `0x10` (the integration handles this).

### Features
Setup wizard (connection + model → COP → optional PV surplus), bilingual names,
control (setpoint, mode AUTO/ECO/ELEC/VAC, switches), a combined **current source**
display with dynamic icon, temperature/energy sensors, **fault code with plain text**,
calculated **COP/JAZ** with selectable sources, Modbus link diagnostics, a **device
clock drift** sensor (the device clock is read-only via Modbus), built-in
**PV surplus control** with an optional **daily hot-water goal** (since v2.3.0), a **visit mode**
(since v2.6.0), emergency
reheat and legionella protection, and an **editable storage dashboard** (can be switched off via the
option “Create dashboard automatically”; if Home Assistant does not allow a storage
dashboard, a non-editable YAML fallback is used and the reason is logged as a warning).

### COP / JAZ – system vs. device
The reported COP/JAZ is a **system COP**: with an external meter (Shelly) it includes
**standby, control electronics and the fan** – so it is **noticeably lower** than the
**device's internal** value, which only counts **operating** consumption (no standby/
aux loads), is rounded to whole kWh and reads **far too low**. **Use an external
electricity meter for a meaningful seasonal performance factor.** See
[`docs/register-map.md`](docs/register-map.md).

> **Heat is an estimate (corrected since v2.4.0):** without an external heat meter the
> produced heat comes from the device register. It does not measure heat: on an HP200M7-F9 it
> counts about 2 kWh per compressor hour, while about 1.1–1.3 kWh reach the tank. The
> integration therefore applies a **correction factor** (default 0.6) and **determines it
> during operation**, from tank volume and temperature rise in runs without draws, after three
> measurements. Both can be set under *Energy & COP*; the effective value is shown in
> `sensor.haier_hwhp_heat_factor`. Monthly and yearly values are corrected retroactively, the
> total heat counter only from the update on, so long-term statistics do not jump.

### Reset energy statistics
On a one-off spike, the service **`haier_modbus.reset_energy_statistics`** clears the
long-term statistics of the total counters (heat + electricity) and rebuilds them
cleanly. This affects **both** counters – their previous daily/monthly history is lost.

### Fault codes
Register 18 returns a number mapped group-wise to the display codes
(`1–15 E.., 16–31 L.., 32–47 F.., 48–63 P.., 64 PP`). The fault sensor decodes it and
exposes **code + description** attributes. Full table:
[`docs/fault-codes.md`](docs/fault-codes.md).

### PV surplus — operating modes
> **Prerequisite – external power (W) metering:** the Modbus interface only exposes
> cumulative **kWh** registers, **not instantaneous power**. The Coordinator mode therefore
> needs an external **watt** sensor: the **PV-surplus sensor** (`sensor.pv_uberschuss_watt`,
> raw, clips at 0). Without it the Coordinator stays inactive; if
> the sensor is only temporarily unavailable, an active daily goal still starts for the deadline.

> **Battery, car & priority (since v1.20.0):** control expects a **feed-in based** surplus.
> If your sensor computes `PV − house consumption`, hybrid inverters (Fronius, SMA, Huawei …)
> include the **battery charging** in it — the battery is its own branch of the balance, not
> a consumer — and the heat pump would start while the battery charges. The PV step offers,
> optionally:
> - **Battery power sensor** (+ sign): control on `surplus − battery charging`. Don't set it
>   if your sensor already is the grid feed-in. Unreadable → surplus counts as 0 above the normal target.
>   - **Only above normal (since v2.3.1):** below the normal target, hot water comes before the
>     battery; the heating element still waits for real surplus. As with the daily goal, a new
>     start needs a gap of a few kelvin.
>   - **Grid charging doesn't count (since v2.3.1):** if the battery charges clearly more than
>     the PV surplus (by over 300 W or 10 %, longer than the debounce time), the power comes from
>     the grid, e.g. for a backup reserve. That triggers no priority.
> - **Battery SoC sensor + limit (%)**: from that limit on, battery charging counts again, until
>   the SoC drops 5 points below it.
> - **Priority lock** (binary_sensor/input_boolean/switch): `on` → no raise, no heater, only
>   the morning start to normal in ECO or, with the daily goal, the deadline start (e.g. car
>   waiting for PV).
>
> A **charging wallbox** behind the grid meter is already part of house consumption and
> needs no option. The `PV control status` sensor shows the priority directly as its state
> (“Priority: battery charging” / “lock active” / “battery sensor missing”) and the
> breakdown as attributes (`surplus_raw_w`, `battery_charge_w`, `battery_grid_charge`, `priority`).
>
> **PV mode “Off”/“Executor”:** the integration no longer controls by PV (emergency
> heating, legionella protection and the control entities stay active). On switching, an
> elevated state it set itself is reset once to normal/ECO; a manually set setpoint is
> left alone.

> **⚠️ Target temperatures: register limit ≠ device limit.** The manufacturer's M7 data
> sheet lists both separately: **setting range *with heater* 35–75 °C** vs. **max.
> temperature output *heat pump only* 65 °C**. The 65–75 °C band is therefore only
> reachable with the **1500 W electric heater** (COP ≈ 1). The integration enforces this:
> **normal** and **elevated** are capped at **65 °C** (compressor alone), only the **boost
> target** may go up to **75 °C** (with the heater) — but only for the **Executor**
> program "boost"; in Coordinator mode Boost is a pure power sink with no target
> temperature of its own and uses the same target as elevated (≤ 65 °C). Recommended:
> **50 / 60 / 75 °C**. Evidence, field measurements and legionella-protection notes:
> [`docs/geraete-grenzen.md`](docs/geraete-grenzen.md).

Instead of a checkbox there is a **"PV mode" dropdown** (setup step 3 / *Configure*).
Only **one** brain ever regulates — no double controller:

| Mode | Who decides | What the integration does |
|---|---|---|
| **Off** | nobody (device ECO/manual) | nothing; only the raw entities + 38 °C guard |
| **Coordinator** | the integration | regulates from surplus + a fixed morning start or the daily goal |
| **Executor** | external HEMS (e.g. evcc) | does not regulate; provides the program select, the HEMS triggers it |

The **control entities** (`number.haier_hwhp_set_temp`, `select.haier_hwhp_mode`, boost
switch) stay writable in every mode. The **38 °C guard** (emergency reheat) is a separate option and
stays active as a local hot-water safety net; threshold (default 38 °C) and sensor are configurable.

**Coordinator** regulates from the surplus in **two coordinated layers**, deliberately
built so the heat pump does not **short-cycle** and so the **compressor always takes
precedence over the electric heater**:

*Layer 1 — heat-pump cycle, 2 tiers (normal → elevated), on the **raw** surplus:*
- **Fixed once-a-day morning start:** at the configured time (default 10:00 = ECO window
  start), if the water is still below normal, setpoint goes to **normal** in **ECO** — an
  efficient base charge. Deliberately *not* elevated/AUTO: the morning start is the
  guaranteed daily start, not a surplus reaction (otherwise a cloudy day would pull the
  full charge from the grid). The rise to elevated follows on surplus via the piggyback
  branch below — without spending a start allowance.
- **Daily goal with deadline (since v2.3.0, optional, off by default):** once a day the tank
  should reach the **normal target**; until then hot water takes priority **over the battery**.
  - If the device starts by itself in its ECO program and reaches the goal, that counts — no
    further start follows.
  - Otherwise the pump starts on PV surplus from `pv_coldstart`, even while the battery charges.
  - Without enough sun it starts in time for the deadline (`pv_goal_deadline`, default 15:00),
    if necessary with grid power. The latest start is derived from the missing temperature rise
    and the assumed heat-up rate (`pv_goal_rate`, default 2.5 K/h).
  - While the top of the tank is still warm, the setpoint is at **elevated** (e.g. 65 °C) during
    the run, because otherwise the unit does not start. If the top is already 5 °C below the
    normal target, the run starts directly with the normal target (since v2.8.1). Without surplus the run still ends at the
    normal target; the dashboard shows “Daily goal: heating to 50 °C”.
  - **Reheating (since v2.8.2):** if the water then drops 6 °C below the normal target (e.g. to
    44 °C), the pump heats back up to it once more: on surplus if possible before the deadline,
    immediately after it, if necessary with grid power. At most once a day, last start before
    midnight. The device itself often stays off in this case because it only looks at the upper
    sensor; a large draw the next morning would then run cold.
  - Afterwards the regular control with battery priority applies. The goal replaces the morning
    start, whose time remains the beginning of the day. Changing the setpoint by hand suspends
    these starts until the next day.
- **No abort below normal (since v2.3.0):** a running elevated cycle only returns to normal once
  the water has reached the normal target. Switching earlier stopped the compressor in the
  middle of the base charge.
- **Daily cold start:** surplus-driven, with a **minimum deficit** — the water sits at
  least `pv_coldstart_delta` (default 7 K) below the elevated target, the fully debounced
  surplus reaches `pv_coldstart` (default 600 W), the anti-cycling time (`pv_min_off`) is
  satisfied, and the **daily start allowance** (`pv_max_starts`, default 3) isn't spent
  yet. The minimum deficit blocks starts for a few degrees; the allowance is the backstop,
  the actual anti-cycling guard is `pv_min_off`. To let an interrupted cycle (e.g. stopped at
  60 °C because battery or car had priority) resume in the afternoon, lower the minimum
  deficit to ≈ 5 K and keep the allowance at 3.
- **Dead-start guard (since v1.21.0):** if the compressor doesn't start within 10 min of a
  start (water still inside the device's hysteresis), the ladder returns to normal/ECO,
  doesn't count the start and only retries today once the water is at least 2 K lower. The
  logbook names water and setpoint — revealing the device's real hysteresis.
- **Raising normal → elevated only while the pump is already running** (piggyback), above
  the **hold threshold** (default 50 W) — no extra cold start, no cycling.
- **Minimum run time** (`pv_min_run`, default 30 min): once a cycle starts it is held for
  at least this long regardless of surplus — a passing cloud must not abort it. Symmetric
  to `pv_min_off` (minimum standstill before the next start).
- **Falls back to normal + ECO as soon as a cycle ends** — even mid-day, to keep the daily
  plan intact. Raising it again must pass the anti-cycling guard and the daily allowance.
- **No separate night setback:** the fallback to normal+ECO above already is the night
  behaviour. If the temperature drops below normal overnight the device reheats normally;
  if it gets critical, the emergency reheat escalates (see below).

*Layer 2 — electric heater/boost, on the **normalized** surplus ("available"):*
- The surplus sensor is feed-in based (self-consumption already subtracted) — the heater
  would lower its own reading the moment it switches on. The normalized signal
  `available = raw surplus + (heater on ? heater power : 0)` makes the threshold invariant
  against its own switching action.
- **Boost** (pump + heater, Reg 2 bit 1) means what the name says — **both together**,
  only while the pump is already running. Boost is a **power sink, not its own temperature
  tier** — the target stays the elevated target (≤ 65 °C).
- **A single on/off threshold** `pv_high` (default **1600 W** = heater nominal power
  1500 W + 100 W margin) on `available`: **on** is debounced (the full time, to guard
  against sensor outliers), **off is immediate** (one poll) — asymmetric, because grid
  draw for the heater must be strictly avoided.
- **Optional negative-price sensor as a gate**, not a threshold-lowerer: if
  `pv_boost_only_negative_price` is set, Boost only fires while the sensor reports a
  negative-price quarter-hour — it does not shift the threshold itself.
- If the surplus drops below the threshold: **only the heater** drops out; the pump keeps
  running unchanged (layer 1 unaffected).

ELEC (heater only, pump off) is **no longer part of the PV escalation** — that's now the
emergency reheat (`emergency.py`), which escalates to AUTO or ELEC on critically low
temperature, independent of surplus. It triggers on the water temperature (average of top and
bottom) or, since v2.3.0, optionally on **tank top** (`emergency_sensor`): at an average of 38 °C
the top is often still at 43–44 °C, so “tank top” with 40 °C waits longer. Either way it ends only
once the water temperature has recovered.

The diagnostic sensor **“PV control status”** (`sensor.haier_hwhp_pv_status`) shows the
live state (off / base / normal / boost, daily goal open/heating, plus manual override and “active cycle held”,
with surplus/setpoint/pump/heater attributes, and for the daily goal `goal_reached`,
`goal_latest_start`, `goal_reason` = `device`/`pv`/`deadline`/`reserve`); the bundled dashboard has a dedicated PV
section for it. All thresholds, target temps and timings are editable in the Configure
dialog; the **target temperatures, surplus thresholds and daily-plan figures**
(cold-start threshold/deficit, daily start allowance, minimum run time, daily goal) are additionally
exposed as entities on the device page (`number.haier_hwhp_pv_*`,
`switch.haier_hwhp_pv_boost_only_negative_price`, `switch.haier_hwhp_pv_goal_enabled`,
`time.haier_hwhp_pv_goal_deadline`, *config* category) — same single
source of truth, just easier to reach, and changing them there triggers **no** reload,
so a running cycle is not disturbed.

**Executor** does not regulate; it exposes `select.haier_hwhp_pv_program`
(`aus`/`grund`/`ueberschuss`/`boost`) that an external HEMS (or you) sets — the
integration translates the program into setpoint/mode/boost. A HEMS controls **either**
the high level (program select, recommended) **or** the low level
(`number.haier_hwhp_set_temp` directly), not both. For efficiency: aim for **one deep
cycle per day** at good surplus (fewer, longer cycles → better COP & lifetime), **avoid
short-cycling** (debounce program changes, keep a minimum off-time), use **AUTO only when
needed**, **Boost/heater only at really high surplus**, and **keep the 38 °C guard on**.
evcc doesn't know the heat pump natively → bridge via HA (*evcc decision → MQTT/HA →
program select/setpoint*), never write Modbus directly in parallel (avoid a second bus
master). Example automation: [`docs/pv-executor-evcc.md`](docs/pv-executor-evcc.md).

### Visit mode
Since v2.6.0. For days with much more hot-water demand than usual: during the visit period the
integration heats the tank once a day to the visit temperature (default 60 °C, 65 °C at most, with a PV mode not below the normal target), with
grid power if necessary and in every PV mode.

- **Switch it on** (dashboard section “Visit” or device page): set the *duration* in days and turn on
  *Visit mode*, or enter *start* and *end* first. It turns itself off at the end; the previous
  setpoint and mode (with PV control: Normal/ECO) then apply again. Heating begins at *start*; allow
  about three hours from 50 to 60 °C.
- **Daily charge (since v2.8.4):** right away when the visit begins, then once a day if the water is
  at least 5 °C below the visit temperature: from the morning time (default 10 am) on PV surplus,
  otherwise in time for the daily-goal deadline (default 3 pm). These times apply even if the daily
  goal is switched off.
- **Reheating** in between only once the water drops to 45 °C, then immediately, also at night, up
  to the visit temperature. Otherwise setpoint and mode are the same as without a visit.
- The unit decides when to start. If the top of the tank is still warmer than 5 °C below the visit
  temperature, the start may be delayed; the status then shows “Starting soon”.
- **Electric heater:** automatically only on PV surplus. With *Heater on PV surplus*
  (`switch.haier_hwhp_visit_heater`, since v2.8.0, default off) it helps with reheating during a visit
  and during emergency heating while the surplus is above the boost threshold (`pv_high`). This needs
  PV mode *Coordinator*. Otherwise it is your decision: the *Boost* switch turns it on at any time and
  stays on until you turn it off.
- **Message to your phone** when the temperature drops to the *critical temperature* of the emergency
  heating and when it is 5 °C above again, so you can switch on Boost if needed. Choose the target
  under *Configure → Visit mode*; without one the message appears in Home Assistant.
- PV control and emergency heating pause meanwhile; a due legionella run takes precedence. Setpoint
  and mode changed by hand are reset.

> **Scald hazard:** fit a thermostatic mixing valve from 60 °C.

### Installation (HACS)
One click via My Home Assistant:
[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=st03psn&repository=haier-modbus&category=integration)
(adds the repository to HACS – then *Download* and restart) and
[![Set up integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=haier_modbus)
(starts the setup wizard after the restart).

Manually: HACS → custom repository (category *Integration*) → download → restart → add the
integration → choose the connection type: **TCP** (converter's IP, port `502`) or
**Serial** (USB/RS485 adapter port, also on an ESPHome device, 9600 baud) → slave `1`, model → energy & COP →
protection (emergency heating, legionella) → optional PV surplus (fine-tuning in collapsible
sections). Everything is changeable later under *Configure* (menu: connection, energy, PV,
protection, dashboard). Requires Home Assistant **2025.1 or later**. License: [MIT](LICENSE).
