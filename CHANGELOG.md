# Änderungen

Hier steht, was sich zwischen Versionen an den **Daten** ändert – jede Änderung einer Prüfsumme in
`rsg2030/erwartete_ausgaben.csv`, mit Grund –, an den Befehlen und an der **importierbaren Schnittstelle**. Wer das
Paket in einer festen Version einbindet (README, «Mitarbeiten»), liest vor dem Umstellen den Abschnitt
«Schnittstelle» der neuen Version. Versionen: `<Verordnungsstand>.<Nummer>`.

## 2026.4 – in Arbeit

**Webseite:**

- **Die Startseite ist das Verzeichnis, das Dashboard liegt unter `/matrix/`** (docs/WEB.md, «Adressen»): Links von
  außen zeigen auf die Domain, und dort steht jetzt die Seite mit Text, dem Datensatz-Eintrag und Links auf alle
  Seiten statt des Dashboards, dessen Inhalt erst im Browser entsteht. `/daten/` leitet auf `/` weiter, alte Links
  wie `/?region=61` führen in die Matrix. An den Daten ändert sich nichts.
- **Icon, Name der Website und Vorschau beim Teilen** (docs/WEB.md, «Kopf für Suche und Vorschau»): Das Zeichen des
  Herausgebers als Icon auf allen Seiten, `WebSite` mit dem Namen «RSG-2030-Daten» auf der Startseite, Open Graph auf
  Dashboard und Seiten. Ohne JavaScript verweist das Dashboard auf das Verzeichnis. An den Daten ändert sich nichts.
- **Titel:** Das Dashboard nennt die interaktive Matrix. Die Seiten heißen einheitlich «Versorgungsdichte und
  Planstellen …», beim Teilen kurz «RSG-2030-Daten:» mit Region oder Fach. Der Name allein klang nach dem amtlichen
  Plan. Überschrift und Beschreibungen sagen jetzt, dass die Versorgungsdichte gerechnet ist.
- **Werte, die so nicht in der Verordnung stehen, sind auf den Seiten gekennzeichnet** (docs/WEB.md, «Tabelle
  ÄAVE»): Unter jeder ÄAVE-Tabelle stand «Die ÄAVE stehen so in der Verordnung», auch dort, wo ein Wert einer
  Korrekturregel folgt (Wien PLAN: Zeile «insgesamt» im PDF leer, aus Teilzeilen addiert; Burgenland AU, Kärnten
  KIJU und KFO; Oberösterreich KFO aus einer Fußnote). Solche Werte tragen jetzt das Zeichen †, und
  direkt unter der Tabelle steht, was gedruckt ist und warum hier etwas anderes steht (Begründung wörtlich aus
  `korrekturen.csv`); der Satz gilt nur noch für die übrigen. Das Dashboard sagte es schon je
  Wert. Dazu genauer: Eine entfallene Spalte zusätzlicher Stellen heißt «für kein Fach zusätzliche Stellen
  eingetragen («0» oder «-»)» statt «steht für jedes Fach 0». An den Daten ändert sich nichts.
- **Sitemap: `lastmod` ist der Tag der letzten Änderung der Seiten** (docs/WEB.md, «Sitemap: `lastmod`»): der Tag des
  Commits, den die Fußzeile als «Stand der Seite» nennt, statt des Tags des Release. Die Seiten ändern sich auch
  zwischen zwei Releases, das Datum blieb bisher stehen.
- **Offene Fragen auch bei Wien:** Die Seiten zu Wien (Land, VR 91–93) zeigen jetzt den Verweis «Offene Fragen zu
  dieser Verordnung», weil docs/offene_punkte.md einen Abschnitt zu Wien hat (bewertete Sachleistungsstellen, unten).

**Doku:**

- **Stellen IST und PLAN vergleichen** (docs/METHODIK.md, «Stellen»; docs/DATEN.md, «Stellen lesen»): Die
  IST-Planstellen zählen nur den niedergelassenen Bereich; gleich definiert ist im PLAN nur Stellen × Maximalanteil,
  und der ist laut ÖSG eine Obergrenze («davon maximal», Tabellenband S.239), kein Zielwert. Der Rest der
  Sachleistungsstellen ist für Ambulatorien (Handrechnung Steiermark, AM). Die Zuordnung je Träger (gemeinsam +
  zusätzlich) folgt aus der ÖSG-Definition («zusätzliche Sachleistungsstellen einzelner KV-Träger») und den
  Glossaren; den Vergleich mit den IST-Planstellen stützen Wien und die Zahlen. Offen bleiben Stellen mit SVS- und
  BVAEB-, aber ohne ÖGK-Vertrag. Was die
  Länder dazu sagen, ergänzt um OÖ, Tirol, Steiermark und Wien; die Wiener Methodenbeschreibung (nicht Teil der
  Verordnung) als Gegencheck. Neu als Hinweis: Die SVS hat im IST keine ZMK-Planstellen (kein Stellenplan mit der
  Zahnärztekammer). Neue Tests in `tests/test_stellen.py`: SVS in ZMK samt Fußnote, Handrechnung Steiermark AM,
  ÖGK-Planstellen auch bei SVS und BVAEB.
- **Neue offene Fragen** (docs/offene_punkte.md): OÖ, ob gemeinsame und zusätzliche Sachleistungsstellen addiert
  werden dürfen (ein mehrdeutiger Satz im Glossar); Wien, mit welchen Faktoren die Stellen bewertet sind.
- Drei Seitenangaben ohne Bandnamen zeigten auf eine leere Seite (252); richtig ist S.232 des Tabellenbands. Ohne
  Bandnamen prüft `tests/test_zitate.py` sie nicht, deshalb blieben sie stehen. Die Daten sind unverändert.

## 2026.3 – Spalten gegen die ÖSG-Vorlage

Keine Datenänderung: Die drei Tabellen sind Byte für Byte dieselben wie in 2026.2. Grund für die neue Version ist der
Abgleich der Planungsmatrizen mit der ÖSG-Vorlage (Tabellenband S.239). Der Prüfbericht nennt jetzt je Land, welche
Fachspalten zusätzlich sind oder fehlen. Neu beschrieben ist auch, was daraus folgt: Ein weggelassenes Fach fehlt auch
in den Kennzahlen, so MKG in Kärnten (docs/DATEN.md, Fallstrick 13). Für KFO hat die Vorlage keine Spalte, obwohl der
ÖSG dafür ein Soll-Intervall festlegt (docs/METHODIK.md, R4).

**Doku und Prüfbericht:**

- **Sachleistungsstellen: «Stellen lesen» an die Tabelle Stellen angeglichen.** Dort stand noch aus 2026.1
  «Nie über Träger addieren, weder im IST noch im PLAN». Seit der Tabelle Stellen gilt mit Beleg: IST nicht
  addieren, PLAN schon – gemeinsame und zusätzliche Sachleistungsstellen sind verschiedene Stellen (Vorlage,
  Tabellenband S.232; Wiens gedruckte Gesamtzeile ist ihre Summe). Jetzt sagt docs/DATEN.md an beiden Stellen
  dasselbe. An den Daten ändert sich nichts.
- **KFO: Richtwert ohne Zelle in der Vorlage.** Die ÖSG-Vorlage der RSG-Planungsmatrix hat keine KFO-Spalte, obwohl
  der ÖSG für die Unterzeile «- davon mit kieferorthopädischem Schwerpunkt» ein Soll-Intervall festlegt – anders als
  bei PUL, das eine Spalte hat. Begründet wird das in keinem der drei Bände. Dass die Länder trotzdem unterschiedlich
  ausweisen durften, steht im Textband S.76 («kann um weitere bundeslandspezifische Planungsgrößen … ergänzt werden»,
  «Klarstellungen … in Fußnoten»). Jetzt belegt in docs/METHODIK.md (R4 und «Bekannte Grenzen» 8) mit Ankern in
  `oesg_zitate.csv`. An den Daten ändert sich nichts.
- **Neuer Fallstrick 13: Ein Fach kann in einem Land ganz fehlen.** Kärnten druckt keine MKG-Spalte; in der Tabelle
  Versorgungsdichte fehlt MKG dort in allen drei Matrizen, in IST und PLAN. Ein Ländervergleich für MKG umfasst also
  8 von 9 Ländern. Der **Prüfbericht** nennt jetzt je Land die Fachspalten gegen die Vorlage («Spalten gegen die
  ÖSG-Vorlage»); bisher stand das nur in der Freigabe-Mappe.
- **Wiens drei Zusatzzeilen** stehen in docs/DATEN.md nicht mehr als Sammelzeile «Wien-spezifische Zeilen», sondern
  je mit Inhalt und Lesehinweis – vor allem `gastpat_spitalsambulant` und `gastpat_extramural`, die einzige Stelle in
  allen 41 Matrizen, an der ein Land die Mitversorgung von außerhalb beziffert.
- Die Freigabe-Mappe sagt bei abweichenden Spalten jetzt dazu, dass Ergänzungen laut Textband S.76 zulässig sind.

**Webseite:**

- **Neu: 59 statische Seiten ohne JavaScript** (`python -m rsg2030 lesefassung`, docs/WEB.md «Lesefassung»):
  ein Einstieg `/daten/` (Verzeichnis der Regionen und Fächer, Downloads, alle 537 Zeilen «insgesamt»
  zugeklappt), 9 Bundesländer, 32 Versorgungsregionen, 17 Fächer, dazu eine Sitemap. Grund: In den
  Verordnungs-PDFs sind die Zahlen für Suchmaschinen und Abrufsysteme unerreichbar, und auf dem Dashboard
  entstehen sie erst im Browser. Jede Seite hat drei Tabellen mit je einer Einheit – Versorgungsdichte (IST, PLAN
  2030, Soll-Intervall, Lage), ÄAVE (IST, PLAN 2030, Abstand zum Soll-Intervall) und Sachleistungsstellen PLAN 2030
  –, darunter jeweils, was man zum Lesen braucht: was «unter» heißt (nur Sachleistung, ohne Wahlärzt:innen), die
  Vorbehalte dieser Tabelle je einmal mit Zeichen an den Zeilen, Zuschnitt und Teilmengen. In `<details>` der
  Apparat: Fußnoten wörtlich mit Seitensprung, Korrekturregeln mit Begründung, bekannte Abweichungen. Oben
  Brotkrumen und die beiden Wege durch den Datensatz (nachschlagen, interaktiv vergleichen). Adressen sind
  endgültig (`/daten/`, `/bl/<kurz>/`, `/vr/<nr>/`, `/fach/<id>/`), weil GitHub Pages nicht umleiten kann. Genau
  ein `Dataset`-Eintrag, auf der Indexseite. Der Bau bricht ab bei unausgefüllten Vorlagen und bei Urteilen, die
  die Daten nicht tragen; Tests prüfen Adressen, Zahlen, Vorbehalte, Fußnoten, Aufteilung der Tabellen und
  Auffindbarkeit. Die Sitemap trägt als `lastmod` den Tag des Release aus `CITATION.cff`, nicht das Baudatum;
  jede Tabelle hat eine `<caption>`. Wo es offene Fragen zu einer Verordnung gibt, steht ein Verweis auf
  `docs/offene_punkte.md` – nicht der Fragetext: Die Unsicherheit ist unsere, nicht die des Landes.
- **Eine Fußzeile für Dashboard und Lesefassung**, aus `darstellung.fusszeile`: wer sie erstellt hat, die Links
  (Release, Lizenz, Methodik, Zitieren, Fehler melden, Impressum, Datenschutz) und die Quellen, wie LIZENZ_DATEN.md
  es verlangt: Bevölkerung von Statistik Austria und ÖROK-Prognose (beide CC BY 4.0, bearbeitet), Verordnungen
  (RIS), ÖSG 2023. Die Prüfsummen stehen nicht mehr in der Fußzeile des Dashboards, nur noch im Release und in
  `data.json`; der Commit steht in beiden Darstellungen kurz hinter «Angaben ohne Gewähr».
- **Ein `Dataset`-Eintrag, auf `/daten/`**, mit gemessenen Größen, Schlagwörtern, Datum und Excel-Mappe; die anderen
  Seiten verweisen mit `isBasedOn` darauf statt ihn als Hauptthema zu nennen. Die Seite auf loesungswerk.at trägt
  keinen eigenen mehr (docs/WEB.md, «Strukturierte Daten»).
- **Fußnoten der Verordnung auf den Seiten nur gezählt, mit Link auf die Seite im PDF**, nicht mehr als Liste: Ohne
  die Stelle, an der ein Zeichen im PDF hängt, waren sie nicht zuzuordnen. Was die Werte betrifft, steht in den
  Hinweisen unter der Tabelle Versorgungsdichte; ein Test prüft das für jede dieser Fußnoten. Wo das Verzeichnis
  keine solche Fußnote führt, stehen nur Anzahl und Link (docs/WEB.md, «Fußnoten»).
- **Bei Werten eines Bundeslands steht jetzt, dass der ÖSG das Soll-Intervall je Versorgungsregion setzt** (Dashboard
  und Lesefassung; docs/METHODIK.md, «Österreich»; docs/DATEN.md, Fallstrick 11). An den Daten ändert sich nichts.
- **Korrekturregeln je Seite nach Ebene getrennt:** Eine Regel nur für die Landesmatrix steht nicht mehr auf den Seiten
  ihrer Regionen, und umgekehrt.
- **Eine Rundungsregel für alle Zahlen** (Seiten und Dashboard; docs/WEB.md, «Zahlen auf der Seite»): eine
  Nachkommastelle, auch bei KJP und MKG, wie der ÖSG die Soll-Intervalle druckt (bisher zwei); eine Stelle mehr, wo
  die Rundung sonst etwas Falsches sagte («1,59» statt «1,6» knapp unter VDmin 1,6; «0,04» statt «0,0»); genau 0
  als «0» statt «0,00».
- **Neue Adresse `https://rsg.loesungswerk.at/`** für Dashboard und Lesefassung (canonical, Sitemap, README); dazu
  eine `robots.txt` mit dem Ort der Sitemap.
- **Die Lesefassung führt ins Dashboard; zurück nur ein Link unter «Über diese Daten»**, fest im HTML, damit
  Suchmaschinen die Seiten finden. Kein Link je Zelle: Das Dashboard zeigt zu jeder Zelle mehr als die Seiten
  (docs/WEB.md, «Zwei Wege»).
- **Das Dashboard liest `?region=` und `?fach=`** aus der Adresse, damit die statischen Seiten mit vorbelegtem
  Zustand hierher verlinken können. Ohne Parameter verhält es sich genau wie vorher; unbekannte Werte werden
  verworfen, und die Adresse wird nie geschrieben. `data.json` enthält dafür je Region einen `slug` (Nummer der VR
  bzw. Kürzel des Landes ohne Umlaute, derselbe wie in den Adressen der Lesefassung).
- `python -m rsg2030 web` **räumt nur noch die eigenen Dateien weg** statt das ganze Zielverzeichnis: Dort liegt
  jetzt auch die Lesefassung, und ein Lauf von «web» nähme sie sonst mit.

- **Falscher Vorbehalt bei ZMK in Wien und Vorarlberg behoben.** Dort stand «KFO in Oberösterreich: nur als Fußnote
  zu ZMK gedruckt … per Korrekturregel übernommen», weil die Bedingung in `app.js` auch auf den Zuschnitt-Text «KFO
  nicht getrennt ausgewiesen» passte. In Wien und Vorarlberg ist KFO aber laut Fußnote bzw. Textteil **in ZMK
  enthalten**, nur nicht einzeln gezeigt (docs/DATEN.md, Fallstrick 4); betroffen waren alle 14 ZMK-Zellen dieser beiden Länder. Jetzt sind es zwei
  getrennte Vorbehalte, und ein Test bindet jeden an den Zuschnitt-Text, der ihn trägt.
- **Bevölkerung wird gerundet statt abgeschnitten.** `data.json` wandelte die Bevölkerung mit `int()` um, das
  schneidet ab: Aus 378.282,6 wurde 378.282 statt 378.283. Betrifft die Versorgungsregionen im PLAN 2030 (nur dort
  hat die Zahl Nachkommastellen: Landesprognose × Anteil der Region laut ÖROK) – 20 der 32 Regionen, je um eine
  Person. Dashboard und Lesefassung zeigen jetzt denselben gerundeten Wert. Die veröffentlichten Tabellen ändern
  sich nicht.
- **«Bis zur Untergrenze fehlen 0,0 ÄAVE» behoben.** Wo der ÄAVE-Abstand auf 0,0 rundet, nannte der Satz in
  Worten eine Zahl, die nichts sagt. Jetzt nennt er die Richtung: «knapp unter der Untergrenze – es fehlen weniger
  als 0,05 ÄAVE Sachleistung». Betrifft 10 der 637 Zellen außerhalb des Soll-Intervalls, auf dem Dashboard.
- **Auch ohne Wert führt die Herkunft in die Quelle.** Die Klappe «Woher kommt diese Zahl?» sagte bei einer Zelle
  ohne Wert nur, es gebe nichts herzuleiten – ohne PDF und Seite. Genau dort will man aber nachsehen, dass in der
  Matrix wirklich nichts steht. Jetzt nennt sie immer PDF, Seite und die Verordnung im RIS und dazu den Grund: Fach
  steckt im Elternfach (KFO in Wien und Vorarlberg), Matrix hat die Spalte nicht (Kärnten, MKG) oder Zelle leer.
  Betrifft 20 Zellen.
- **Neuer Vorbehalt an Wiens ZMK-Zellen:** Fußnote (5) rechnet neben der Kieferorthopädie auch «Zahnbehandler +
  Dentisten» zu ZMK; die anderen acht Länder sagen dazu nichts (docs/DATEN.md, Fallstrick 4;
  docs/offene_punkte.md). Die Seite sagt das jetzt an den acht betroffenen Zellen, statt es nur in der Doku zu
  haben.
- **Der Wert in Worten und die Vorbehalte stehen nur noch einmal**, in `rsg2030/darstellung.py` statt in `app.js`
  (docs/WEB.md, «Der Satz und die Vorbehalte stehen einmal»). `data.json` enthält die Texte einmal und je Zelle,
  welche gelten; die Seite setzt ein. Vorarbeit für die statischen Seiten, die dieselben Texte brauchen. `data.json`
  wächst dadurch von 229 auf 328 KB (über die Leitung von 58 auf 66 KB). An den Daten ändert sich nichts.

- **Die Seite zeigt zu jedem Wert, woher er kommt** (docs/WEB.md): PDF, Seite und die Zeile der Matrix wie gedruckt,
  je eingegangener Matrixspalte den Text wie gedruckt und den übernommenen Wert, dazu jede Korrekturregel mit Art und
  Begründung wörtlich aus `korrekturen.csv` und einen Link auf die Verordnung im RIS. Zugeklappt eine Zeile in einem
  eigenen Panel unter Matrix und Detailspalte. «Seite 11 öffnen» springt mit `#page=` in die Datei auf dem
  OGD-Dateiserver; die Seitenzahl steht auch als Text da, weil nicht jeder PDF-Betrachter `#page=` kennt. `data.json`
  wächst dadurch von 135 auf 229 KB (über die Leitung von 44 auf 58 KB); die Seite rechnet nichts nach, sie zitiert.
  Der Bau prüft Zelle für Zelle, dass die gezeigten Spalten den veröffentlichten Wert ergeben, und bricht sonst ab.
- `python -m rsg2030 web` liest dafür **auch** `RSG_2030_Planungsmatrizen.csv` und prüft beide Tabellen gegen
  `erwartete_ausgaben.csv`; `webseite.yml` lädt beide aus dem Release und prüft sie gegen `SHA256SUMS.txt`.
  An den Daten ändert sich nichts – keine neue Prüfsumme, kein neues Release nötig.
- **Am Handy fehlten im Positions-Plot und in der Kachelkarte einzelne Namen und Zahlen.** iOS meldet eine
  Größenänderung auch, wenn beim Scrollen bloß die Adressleiste ein- und ausfährt; die Seite baute beide Grafiken
  dann mitten im Scrollen neu auf, und Safari zeichnete sie nur halb fertig. Jetzt zeichnet sie nur neu, wenn sich
  die Breite wirklich ändert (docs/WEB.md, Punkt 9).
- **Am Handy unterstrich iOS Regionsnamen gestrichelt** und fing das Tippen ab: Die Datenerkennung las Zeilen wie
  «61 Graz» als Adresse. Die Seite schaltet sie jetzt ab (`format-detection`).
- **Die Lesehilfe unter dem Positions-Plot war am Handy an beiden Enden abgeschnitten.** Sie stand als Beschriftung
  in der Grafik, und Text in einer Grafik bricht nicht um; jetzt steht sie als Text darunter.

**Schnittstelle:**

- Neu: `korrekturen.regel_fuer_zelle(regeln, zelle)` – welche Regel aus `korrekturen.csv` eine korrigierte Zelle der
  Long-CSV erklärt (die Long-CSV nennt je Zelle nur den Namen der Regel, nicht die Begründung).
- Neu: `quellen.ris_dokument_url(kennung)` – Seite eines RIS-Dokuments im Portal, für Links, die ein Mensch öffnet.
  `quellen.download.RIS_URL` ist dafür entfallen (der Wächter baute diese Adresse bisher zweimal selbst).
- Neu: `quellen.ogd_pdf_url(kennung, datei, praefix="", seite=None)`, `quellen.quell_dateiname(datei, praefix)` und
  `quellen.OGD_HOST` – Adresse einer Verordnungs-PDF auf dem OGD-Dateiserver, mit Sprungziel. Geladen wird weiter
  über die Schnittstelle (`download.ris_links`).

**Befehle:**

- `waechter --quellen` prüft zusätzlich jede Verordnungs-PDF unter der Adresse, die die Webseite verlinkt: Sie wird
  aus Dokumentnummer und Dateiname abgeleitet, also brächen alle Links der Seite auf einmal und still, wenn der
  OGD-Server sein Muster änderte – die RIS-Prüfung sieht nur die Dokumentnummern.
- `waechter` sucht die geltenden Verordnungen und das ÖSG-Gutachten ebenfalls über die OGD-Schnittstelle (der Typ
  steht in den Metadaten der Treffer und wird aus der Antwort gefiltert; die Links in den Hinweisen zeigen weiter
  auf das Portal, denn die liest ein Mensch im Browser). Davor war der Montagslauf seit dem Bot-Schutz rot.

**Doku:**

- `LIZENZ_DATEN.md` nennt `RSG_2030_Stellen.csv` (seit 2026.2 Teil des Datensatzes) jetzt ausdrücklich mit; der
  Änderungshinweis von CC BY steht nun bei den Quellen, für die er gilt (Statistik Austria, ÖROK), nicht am Ende der
  Liste hinter dem ÖSG.
- Eine Zahl in docs/METHODIK.md (R4, Wirkung der KFO-Fußnote in OÖ) war falsch gerundet: die VD ZMK im PLAN ist 41,4,
  nicht 41,5. Die Daten selbst sind unverändert.
- `tests/test_zitation.py` prüft, dass README, `LIZENZ_DATEN.md` und docs/DATEN.md keine andere Version nennen als
  `pyproject.toml`: Der Einbinde-Pin im README zeigte nach dem Release 2026.2 noch auf 2026.1.

## 2026.2 – Tabelle Stellen

**Daten:**

| Datei | SHA-256 | Zeilen (inkl. Kopf) |
|---|---|---:|
| `RSG_2030_Planungsmatrizen.csv` | `071178b62b46c2fda2e99f78226d8871ed98382baf0264f60b7282872ca2498e` | 30.841 |

`RSG_2030_Versorgungsdichte.csv` bleibt unverändert (gleiche Prüfsumme wie 2026.1): In die Versorgungsdichte gehen nur
ÄAVE-Zeilen ein, und an denen ändert sich nichts.

- **Oberösterreich: die KFO-Stellen der Fußnote übernommen** (39 Zellen mehr). Die Fußnote zu «ZMK*» nennt «IST 2022
  und Plan 2030: 38,2 ÄAVE bzw. 32 vertragskieferorthopädische Planstellen SV» (Anlage S.10, je Region S.12–27). Die
  ÄAVE standen schon in den Daten, die Planstellen nicht – das Fach ZMK bedeutete damit bei den ÄAVE etwas anderes als
  bei den Stellen. Jetzt: IST in jeder Träger-Zeile 32 (ÖGK, SVS, BVAEB – so führen alle sechs Länder mit eigener
  KFO-Spalte ihre KFO-Planstellen, auch wo ZMK bei der SVS «-» ist), PLAN 32 in den gemeinsamen Sachleistungsstellen
  («SV» ohne Träger), Maximalanteil vertragsärztlicher Planstellen 100 % (die Fußnote nennt Planstellen), «gesamt» der
  Zeilen + 32. Die Träger nennt die Verordnung selbst, auf den Bezirksseiten derselben Anlage: «ZMK – zuzügl. in
  Kieferorthopädie (KFO): n vertragskieferorthopädische Planstellen: ÖGK, SVS, BVAEB», je Seite die Zahl der
  VR-Fußnote und zusammen 32 (neuer Test). «zuzügl.» steht dort neben «davon in Unfallchirurgie (UC)» – die
  Verordnung trennt zusätzlich von enthalten. Dazu das RSG-Monitoring, das ZMK «inkl. KFO» führt: ÖGK-Planstellen 414
  gegenüber gedruckt 381, mit der Übernahme 413; Gegenprobe Wien, das «ZMK einschließlich 54 SLS KFO» schreibt und
  ohne Ergänzung passt. Welches Indiz was zeigt und was nicht:
  [docs/PRUEFUNG.md](docs/PRUEFUNG.md), «Steckt KFO schon in der gedruckten ZMK-Spalte?». Offen bleiben der
  Maximalanteil von 100 % und die PLAN-Zuordnung ([docs/offene_punkte.md](docs/offene_punkte.md), «Oberösterreich»).
- **Oberösterreich: Maximalanteil der zusätzlichen SVS-Stellen für URO = 0 %**, bisher leer und als bekannte
  Abweichung geführt. Der Wert folgt aus keiner anderen Zahl; 0 % ist in dieser Zeile der häufigste gedruckte Wert und
  steht als Lesart da, nicht als Herleitung. Folge: Das gesamt-% der Zeile wird jetzt abgeleitet.
- **ÖSG-Zitate maschinell belegt:** Zu jeder zitierten ÖSG-Seite steht ein wörtlicher Anker in
  [`oesg_zitate.csv`](oesg_methodik/referenz/oesg_zitate.csv); `tests/test_zitate.py` prüft, dass er auf dieser Seite
  steht und keine zitierte Seite ohne Anker bleibt (docs/PRUEFUNG.md, Regel 1). Die Dateinamen der drei ÖSG-Bände
  stehen nur noch an einer Stelle (`oesg_methodik.pfade.OESG_BAENDE`).

**Neue Datei:**

| Datei | SHA-256 | Zeilen (inkl. Kopf) |
|---|---|---:|
| `RSG_2030_Stellen.csv` | `06ad54ed4dc18b95a939fc25edccdee2e830b64be9f9703b5d0cfae571ffe04f` | 4.934 |

- **`RSG_2030_Stellen.csv`** – vertragsärztliche Planstellen (IST) und Sachleistungsstellen (PLAN) im **selben
  Fach-Zuschnitt wie die ÄAVE** (ZMK inkl. KFO, IM inkl. PUL, CH inkl. KJC/PCH), je Region, Abschnitt, Stellen-Zeile
  und Fach. Bisher standen die Stellen nur je Matrixspalte in der Tabelle Planungsmatrizen; wer sie den ÄAVE
  gegenüberstellte, musste den Zuschnitt selbst nachbauen – und zwar genau so, sonst verglich er ZMK ohne KFO mit ZMK
  inklusive KFO. Geschnitten wird mit derselben Funktion wie die ÄAVE, nicht mit einer zweiten Umsetzung.
  Neuer Befehl `python -m rsg2030 stellen`, Teil von `alles`; Spalten und Fallstricke: [docs/DATEN.md](docs/DATEN.md).
- Dazu der Maximalanteil vertragsärztlicher Planstellen: Stellen × Prozent **je Matrixspalte**, erst danach summiert
  (`Max_VAEP_Stellen`), und als gewichtetes Mittel (`Max_VAEP_Prozent`) – nie ein Mittel aus Prozentsätzen. Wo für
  einen Teil der Stellen kein Prozentsatz gedruckt ist, bleibt der Anteil leer und der Lauf sagt es; heute kommt das
  nirgends vor.
- **AM ist in den Stellen-Zeilen ohne ZAE** – anders als bei den ÄAVE. Sachleistungsstellen bilden den extramuralen
  Bereich ab (Tabellenband S.232), ZAE sind spitalsambulant (Vorlage, Fußnote (5)). Betroffen ist nur Tirol
  (8,05 Stellen in SON/IDB).

**Quellen:**

- **ÖSG 2023 auf den Stand 09.10.2026** (RIS `SPG_AT_OSG_G_20261009_8_2026`); die Fassung vom 10.10.2025 gilt nicht
  mehr. **Keine Datenänderung:** Alle 20 Zeilen der Planungsrichtwerte sind Wert für Wert gleich (inkl. PUL und KFO),
  die Vorlage der RSG-Planungsmatrix hat dieselben 28 Fachspalten, 6 Fußnoten und 39 Zeilenbeschriftungen, das
  Regelwerk zur ÄAVE (Anhang 5) ist zeichengleich, und alle 32 Versorgungsregionen stehen unverändert da. Geändert
  haben sich die **Seitenzahlen**: Textband 250 → 262 Seiten, Tabellenband 289 → 269. Die RSG-PM-Teile des
  Tabellenbands verschieben sich um −20 (251 → 231, 252 → 232, 254 → 234, 259 → 239, 269 → 249), der Textband vorne
  um +1 bis +2 und ab dem Glossar um +11 (37 → 39, 216 → 227, 223 → 235, 225 → 236). Die alte Seite 36 liegt jetzt
  auf zwei Seiten: Regiomed und SVE auf 37, alles zur Versorgungsdichte auf 38.
- Die ~200 Seitenangaben im Repo sind entsprechend nachgezogen, jede einzeln belegt durch `tests/test_zitate.py`
  (siehe oben). Bloße Verweise («Vorlage S.259») nennen jetzt den Band, damit der Test sie sieht.
- `tests/test_referenz.py` liest die Richtwerttabelle nicht mehr zeilenweise: Der ÖSG bricht PUL und PCH um, bei PCH
  steht das Kürzel **nach** den Werten. Jetzt wird jede Folge von fünf Werten in der Form der Tabellenspalten gesucht
  und ihr das nächstgelegene Kürzel zugeordnet – damit fallen auch Fußnotenzeichen weg, die vorne («(KJP)1 30 …»)
  wie hinten («… 3,9 * 1 vorrangig …») an die Werte stoßen.

**Schnittstelle – Umstellung nötig:**

- `oesg_methodik.faecher.aave_fach` heißt jetzt **`summe_im_zuschnitt`**. Gleiche Argumente, gleiches Verhalten, nur
  der Name. Grund: Der Zuschnitt gilt einheitenneutral – dieselbe Funktion schneidet ÄAVE und Stellen zu (für eine
  Stellen-Zeile fällt die ZAE von selbst weg), und «aave» wäre dort falsch. Bewusst **ohne Alias**: Zwei Namen für
  eine Funktion laden dazu ein, den falschen zu nehmen.

  ```python
  from oesg_methodik.faecher import summe_im_zuschnitt  # vorher: aave_fach

  summe_im_zuschnitt(zeile, "ZMK")  # unverändert
  ```

  Betroffen ist nur, wer `oesg_methodik` **importiert**. Wer die veröffentlichten Dateien liest – der Normalfall –,
  muss nichts tun.

**Befehle:**

- `monitoring_abgleich` vergleicht jetzt auch die **ÖGK-Planstellen** des RSG-Monitorings je Fach und Land, nicht nur
  die ÄAVE-Zeilen (docs/PRUEFUNG.md, «Vertragsärztliche Planstellen»). Nebenbei behoben: ORTR blieb im Abgleich leer,
  wenn das Monitoring eine der Teilspalten OR/UCH/ORTR leer lässt – eine leere Teilspalte zählt jetzt als 0.
- `monitoring_abgleich` stellt außerdem **ZMK und KFO getrennt** neben den Monitoring-Wert, der ZMK «inkl. KFO»
  führt. Daran liest man ab, ob KFO in der gedruckten ZMK-Spalte eines Landes schon steckt, fehlt oder dazugehört –
  die Gegenprobe zur KFO-Fußnote Oberösterreichs (docs/PRUEFUNG.md).
- `waechter`: Antwortet das RIS nicht (es schickt gelegentlich «HTTP 503» und bittet um Pause), ist das ein Hinweis
  «nicht erreichbar – kein Abgleich in diesem Lauf» statt eines Abbruchs mit Traceback. Der Lauf endet weiter mit
  Exit 1, damit in der Mail steht, dass dieser Abgleich ausgefallen ist.
- `download` holt die Dateiliste eines RIS-Dokuments über die **OGD-Schnittstelle des RIS** (data.bka.gv.at) und
  die Dateien von ogd.ris.bka.gv.at statt vom Portal www.ris.bka.gv.at – das Portal beantwortet Anfragen aus
  Rechenzentren mit dem unten genannten Bot-Schutz, die OGD-Schnittstelle ist der dokumentierte Weg für
  maschinelle Abrufe. Dass beide Wege dieselben Bytes liefern, belegen die Prüfsummen im Register.
- CI: Tests **und Release** laden die Quellen aus dem Zwischenspeicher und prüfen jede Datei per SHA-256 gegen das
  Register; frisch geladen wird nur, was neu ist oder fehlt. Grund: Das RIS beantwortet Anfragen aus Rechenzentren
  seit Ende Oktober 2026 mit einem Bot-Schutz («Security Check», HTTP 503) – auch der Wayback-Crawler erhält nur
  die Sperrseite. Der Nachweis der Release-Dateien war immer schon die Prüfsumme, nicht die frische Verbindung
  (docs/PIPELINE.md, «Release»).

## 2026.1 – erste veröffentlichte Version

**Daten** (Verordnungsstand 2026, alle neun RSG 2030 laut RIS):

| Datei | SHA-256 | Zeilen (inkl. Kopf) |
|---|---|---:|
| `RSG_2030_Planungsmatrizen.csv` | `e698e4e1bea31891b6a9885451f5bc65db697cc3e8f9fcd0b12221f0b0435058` | 30.802 |
| `RSG_2030_Versorgungsdichte.csv` | `10d40c25de44662ab48f039d3f905bda87598faa0e66027d5528e6f9ecbfaa49` | 4.191 |

**Was drin ist:**

- **Tabelle Planungsmatrizen:** jede Zelle der 41 Planungsmatrizen (9 Bundesländer, 32
  Versorgungsregionen), 39 aus dem PDF ausgelesen, 2 Bildseiten von Hand abgetippt. Je Zelle Originaltext (`Roh`),
  Seite und Herkunft (`Quelle`, `Regel`). Zeilen und Fächer heißen wie in der ÖSG-Vorlage (Tabellenband Anhang 9,
  S.239); Spalten: docs/DATEN.md.
- **Abgeleitete Zeilen,** wo die Vorlage ein Feld vorsieht, ein Land es aber nicht ausfüllt: IST «extramural» (acht
  Länder) und gesamt-% der Sachleistungsstellen (gewichtetes Mittel der Fach-%). `Quelle = abgeleitet`, `Roh` leer.
- **Tabelle Versorgungsdichte:** je Region, IST/PLAN, Zeile und Fach die ÄAVE im Zuschnitt der ÖSG-Richtwerte,
  Bevölkerung und Versorgungsdichte. Zeilen spitalsambulant, extramural, insgesamt und PVE (nur AM und KIJU, PLAN als
  Mindestwert); Versorgungsdichte-Soll-Intervall (ÖSG) und drei Kennzahlen dazu, nur bei insgesamt: Lage
  (`Lage_im_Intervall`: unter, im, über), Position (`Position_im_Intervall`, 0 = VDmin, 1 = VDmax) und ÄAVE-Abstand
  (`AAVE_Abstand_Intervall`) (docs/METHODIK.md, R3, R10). Basis Sachleistung (ohne Wahlärzt:innen), Ebenen BL und VR,
  keine Österreich-Ebene (METHODIK R1 und «Österreich»). Fächerzuschnitt (METHODIK R4, R5): AM inkl. ZAE (nur
  spitalsambulant und insgesamt), CH inkl. KJC und PCH, IM inkl. PUL, ZMK inkl. KFO; KFO zusätzlich als eigenes Fach
  gegen sein eigenes Soll-Intervall. Die Spalte `Zuschnitt` zeigt je Wert, welche Spalten eingegangen sind. Stellen, VGF
  und Wahlärzt:innen bleiben in der Tabelle Planungsmatrizen (METHODIK, «Stellen»).
- **SVE-Länder** (Burgenland, Kärnten, Steiermark): vergleichbare ÄAVE aus dem Block der ÄAVE-Äquivalente; «SVE
  spitalsambulant» trägt die Einheit `SVE`.
- **Bevölkerung** nach ÖSG-Methode aus Open Data von Statistik Austria (CC BY 4.0) und ÖROK-Prognose 2021
  (METHODIK R7).

**Wie die Daten abgesichert sind** (docs/PRUEFUNG.md; alle Zahlen eines Laufs im Prüfbericht):

- Jede Quelldatei per SHA-256 geprüft, URL-Quellen mit Archivkopie in der Wayback Machine. ÖSG-Text- und
  Tabellenband kommen aus dem RIS (ÖSG-Gutachten 5/2025), nicht von goeg.at: amtlich kundgemacht, und der Wächter
  meldet eine neue Fassung. Der Text ist Seite für Seite derselbe wie in den goeg.at-Fassungen (verglichen mit
  pdfplumber, 19.10.2026); die Dateien unterscheiden sich, weil das RIS seine PDFs signiert.
- Jede Abweichung vom PDF ist eine Regel in `korrekturen.csv` mit Befund und Begründung: 39 Regeln, 381 Zellen.
- 13 Rechenprüfungen (Teile = Summe, VR = BL, SVE × Faktor = ÄAVE-Ä, %-Zeilen u. a.): 15.142 ok, 40 bekannte
  Abweichungen mit Grund in `bekannte_abweichungen.csv`, keine offene.
- **Zweitlesung:** jede Matrix ein zweites Mal unabhängig gelesen (KI aus dem Seitenbild, ohne die erste Lesung zu
  kennen). 29.516 Zellen gleich, 9 Abweichungen, 6 Zellen nicht verglichen – alle 15 am PDF entschieden, in allen
  stimmt die erste Lesung.
- **Fußnoten:** jede Fußnote jeder Matrix im Verzeichnis `fussnoten.csv`, Text wie gedruckt und eingeordnet; ein Test
  prüft am PDF, dass keine fehlt.
- **Tests gegen die Quelle:** Richtwerte gegen ÖSG-Textband S.39, Zuordnung Bezirk → Versorgungsregion gegen die
  GÖG-Datei «Regionale Gliederung», Zeilen und Spalten der Vorlage gegen Tabellenband S.239; Versorgungsdichte für
  jedes Land von Hand nachgerechnet, die Teilzeilen an Beispielen; spitalsambulant + extramural = insgesamt in jeder
  Region, jedem Abschnitt und Fach.
- **Freigabe:** Was keine Maschine unabhängig prüfen kann (Abweichungen der Zweitlesung, Bildseiten, abweichende
  Spalten und Zeilen, Fußnoten, jede Korrektur und bekannte Abweichung), hat ein Mensch je Zeile bestätigt
  (`freigabe.xlsx`, alle Blätter). Der Lauf endet mit `FREIGEGEBEN`.
- Geprüft: Lauf in einem leeren Ordner mit frischem Download aller 38 Quellen ergibt beide Dateien Byte für Byte
  (19.10.2026).

**Bekannte Grenzen:** docs/METHODIK.md, «Bekannte Grenzen und offene Fragen»; Widersprüche im PDF und wie sie
entschieden sind: Blatt «Entscheidungen» der Freigabe.
