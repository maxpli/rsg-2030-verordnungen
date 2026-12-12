"""Lesefassung (docs/WEB.md, «Lesefassung»): Adressen, Vorlagen, Zahlen und der Apparat.

Was diese Tests belegen: Die Seiten sagen nichts, was die Daten nicht tragen, jede Zahl steht so da wie in der
veröffentlichten Tabelle, und jede Seite ist erreichbar und auffindbar. Was sie nicht belegen: ob die Seiten
verständlich sind – das liest ein Mensch (docs/WEB.md, «Wer prüft was»).

Die Tests brauchen die veröffentlichten Tabellen in `daten_ergebnis/` und sind deshalb `slow`; sie bauen die
Seiten einmal je Testlauf (Fixture `lesefassung`).
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd
import pytest
from conftest import ROOT

from rsg2030.config import VERSORGUNGSDICHTE_DATEI, ausgabe_dir
from rsg2030.darstellung import SEITENNAME, VORBEHALTE, VORSCHAU_BILD, icon_links, lesbar, zahl
from rsg2030.lesefassung import (
    LAND_SLUG,
    START,
    UMGEZOGEN,
    VERBOTEN,
    WEITERLEITUNG_MATRIX,
    Aufbau,
    _anker,
    _dokument,
    _kennungen,
    _sitemap,
    _weiterleitung,
    offene_fragen_ueberschrift,
    release_datum,
    seite_fach,
    seite_index,
    seite_region,
    seiten_datum,
    sitemap_datum,
)
from rsg2030.web import MATRIX

BASIS = "https://beispiel.invalid/rsg"


@pytest.fixture(scope="module")
def seiten() -> dict[str, str]:
    """Alle Seiten einmal bauen: Pfad → fertiges HTML."""
    a = Aufbau(BASIS)
    alle = [seite_index(a), *[seite_region(a, r) for r in a.regionen], *[seite_fach(a, f) for f in a.faecher]]
    return {s.pfad: _dokument(a, s) for s in alle}


@pytest.fixture(scope="module")
def aufbau() -> Aufbau:
    return Aufbau(BASIS)


pytestmark = pytest.mark.slow


# --- Umfang und Adressen --------------------------------------------------------------------------------------


def test_umfang(seiten):
    """9 Bundesländer, 32 Versorgungsregionen, 17 Fächer, eine Startseite – mehr nicht, weniger nicht."""
    assert sum(1 for p in seiten if p.startswith("bl/")) == 9
    assert sum(1 for p in seiten if p.startswith("vr/")) == 32
    assert sum(1 for p in seiten if p.startswith("fach/")) == 17
    assert START == "" and START in seiten
    assert len(seiten) == 59


def test_adressen_bleiben_nummern_und_kuerzel(seiten):
    """Eine Adresse soll nicht umziehen (GitHub Pages kann nicht per Server umleiten): keine Namen, keine Umlaute."""
    for pfad in seiten:
        assert pfad == START or re.fullmatch(r"(bl/[a-z]+|vr/\d{2}|fach/[A-Z/]+)/", pfad), pfad
    assert set(LAND_SLUG.values()) == {p.split("/")[1] for p in seiten if p.startswith("bl/")}


def test_alte_adressen_leiten_weiter(seiten, aufbau):
    """Umgezogene Seiten (`UMGEZOGEN`) bleiben als Weiterleitung stehen: sofort, ohne Skript, mit `canonical` auf die
    neue Adresse. Keine Seite verlinkt mehr eine alte Adresse (docs/WEB.md, «Adressen»)."""
    assert UMGEZOGEN == {"daten/": START}
    for alt, neu in UMGEZOGEN.items():
        assert alt not in seiten and neu in seiten
        html = _weiterleitung(aufbau, alt, neu)
        ziel = aufbau.link(alt, neu)
        assert ziel == "../"
        assert f'<meta http-equiv="refresh" content="0; url={ziel}">' in html
        assert f'<link rel="canonical" href="{BASIS}/{neu}">' in html
        assert f'<a href="{ziel}">' in html and "<script" not in html
        for pfad, seite in seiten.items():
            assert not re.search(rf'href="(?:\.\./)*{re.escape(alt)}', seite), (pfad, alt)
            assert f"{BASIS}/{alt}" not in seite, (pfad, alt)


def test_startseite_leitet_alte_links_aufs_dashboard_weiter(seiten):
    """Bis November 2026 lag das Dashboard auf der Wurzel; Links mit ?region=… führen weiter in die Matrix. Das
    einzige Skript der Lesefassung, nur auf der Startseite, und es kennt genau die Angaben, die app.js liest."""
    assert seiten[START].count(WEITERLEITUNG_MATRIX) == 1
    kopf = seiten[START][: seiten[START].index("</head>")]
    assert WEITERLEITUNG_MATRIX in kopf
    assert f'location.replace("{MATRIX}" + location.search)' in WEITERLEITUNG_MATRIX
    js = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
    gelesen = set(re.findall(r'q\.get\("([a-z]+)"\)', js))
    weitergeleitet = re.search(r"\[\?&\]\(([a-z|]+)\)=", WEITERLEITUNG_MATRIX)
    assert gelesen and weitergeleitet and set(weitergeleitet[1].split("|")) == gelesen
    for pfad, html in seiten.items():
        if pfad != START:
            assert WEITERLEITUNG_MATRIX not in html, pfad


def test_startseite_traegt_den_namen_der_website(seiten):
    """Google liest Name und Icon der Website nur von der Startseite (docs/WEB.md, «Kopf für Suche und Vorschau»)."""
    site = next(k for k in _ld_bloecke(seiten[START]) if k["@type"] == "WebSite")
    assert site["url"] == f"{BASIS}/" and site["name"] == SEITENNAME
    assert icon_links("") in seiten[START]


def test_jede_seite_hat_titel_h1_und_canonical(seiten):
    for pfad, html in seiten.items():
        assert "<title>" in html and "</title>" in html, pfad
        assert html.count("<h1>") == 1, pfad
        assert f'<link rel="canonical" href="{BASIS}/{pfad}">' in html, pfad
        assert 'name="description"' in html, pfad
        titel = re.search(r"<title>(.*?)</title>", html, re.S)
        assert titel and 20 < len(titel.group(1)) < 120, pfad


def test_kein_javascript_und_nichts_von_fremden_servern(seiten):
    """Der ganze Zweck ist reiner Text; und die Seiten geben nichts an Dritte weiter. Einzige Ausnahme: die
    Weiterleitung alter Dashboard-Links auf der Startseite (eigener Test)."""
    for pfad, html in seiten.items():
        ohne_jsonld = re.sub(r'<script type="application/ld\+json">.*?</script>', "", html, flags=re.S)
        assert "<script" not in ohne_jsonld.replace(WEITERLEITUNG_MATRIX, ""), pfad
        assert "onclick" not in html and "javascript:" not in html, pfad
        fremde = [
            u
            for u in re.findall(r'(?:src|href)="(https?://[^"]+)"', html)
            if "ogd.ris.bka.gv.at" not in u and not u.startswith(BASIS)
        ]
        for url in fremde:
            assert re.match(r"https://(www\.ris\.bka\.gv\.at|github\.com|loesungswerk\.at|orcid\.org|creativecommons\.org)", url), (pfad, url)  # fmt: skip
        # Jeder Link nach außen: neues Fenster wie im Dashboard, und nichts über die Herkunft verraten
        for url in re.findall(r'<a href="(https?://[^"]+)"', html):
            stelle = html[html.index(f'<a href="{url}"') : html.index(f'<a href="{url}"') + 400]
            assert 'rel="noopener noreferrer"' in stelle, (pfad, url)
            assert 'target="_blank"' in stelle, (pfad, url)
        # Interne Links bleiben im selben Fenster – geprüft im Tag selbst, nicht in den Zeichen danach (dort steht
        # oft schon der nächste, externe Link)
        for url, rest in re.findall(r'<a href="(\.\./[^"]+|[a-z]+/[^":]*)"([^>]*)>', html):
            assert "target=" not in rest, (pfad, url)


def test_jede_seite_ist_von_der_startseite_erreichbar(seiten):
    """Ohne Verlinkung findet ein Crawler die Unterseiten nur über die Sitemap – beides soll stimmen. Von der
    Startseite, auf die die Links von außen zeigen, ist jede Seite einen Klick entfernt."""
    start = seiten[START]
    for pfad in seiten:
        if pfad == START:
            continue
        assert f'href="{pfad}"' in start, pfad


def test_brotkrumen_und_beide_wege(seiten, aufbau):
    """Jede Seite zeigt, wo sie steht, und führt in beide Richtungen: nachschlagen (die Startseite) und vergleichen
    (das Dashboard unter /matrix/, vorbelegt)."""
    for pfad, html in seiten.items():
        assert '<nav class="bereiche"' in html, pfad
        assert "Nachschlagen: Regionen und Fächer" in html and "Vergleichen: interaktive Matrix" in html, pfad
        hoch = aufbau.hoch(pfad)
        assert f'<a href="{hoch or "./"}"' in html, pfad
        assert f'<a href="{hoch}{MATRIX}' in html, pfad
        if pfad == START:
            continue
        assert '<nav class="pfad"' in html and '"@type":"BreadcrumbList"' in html, pfad
        glieder = next(k for k in _ld_bloecke(html) if k["@type"] == "BreadcrumbList")["itemListElement"]
        assert glieder[0]["item"] == f"{BASIS}/" and glieder[-1]["item"] == f"{BASIS}/{pfad}", pfad
    for r in aufbau.regionen:
        assert f'{MATRIX}?region={r["slug"]}"' in seiten[aufbau.pfad(r)], r["id"]
    for f in aufbau.faecher:
        assert f'{MATRIX}?fach={f["id"]}"' in seiten[f"fach/{f['id']}/"], f["id"]


def test_jeder_vorbehalt_steht_einmal_bei_der_tabelle(seiten, aufbau):
    """Was für eine Zelle gilt, steht unter der Tabelle – einmal, nicht je Fach wiederholt; jede Zahl an einer
    Zeile hat ihren Vorbehalt darunter («Teil von» sagt der Satz zu PUL und KFO)."""
    for r in aufbau.regionen:
        seite = seiten[aufbau.pfad(r)]
        liste = re.search(r'<ul class="vorbehalte">(.*?)</ul>', seite, re.S)
        texte = set()
        for f in aufbau.faecher:
            for kennung, text in _kennungen(aufbau, str(r["id"]), str(f["id"])):
                if kennung != "teil_von":
                    texte.add(text)
        if not texte:
            continue
        assert liste, r["id"]
        for text in texte:
            assert liste.group(1).count(text) == 1, (r["id"], text[:60])
        zeichen = set(re.findall(r"<sup>(\d+)</sup>", seite.split('<ul class="vorbehalte">')[0]))
        unten = set(re.findall(r"<li><sup>(\d+)</sup>", liste.group(1)))
        assert zeichen == unten, (r["id"], zeichen, unten)


def test_eine_einheit_je_tabelle(seiten, aufbau):
    """Drei Tabellen, je eine Einheit: Versorgungsdichte (IST und PLAN, Soll-Intervall, Lage), ÄAVE mit dem Abstand
    zum Soll-Intervall, Sachleistungsstellen. Die Stellen (extramural) nie als Spalte neben den ÄAVE (ganze
    Sachleistung), dazu der Hinweis, beide nicht gegeneinander zu rechnen (docs/METHODIK.md, «Begriffe»)."""
    for pfad, html in seiten.items():
        if not pfad.startswith(("bl/", "vr/", "fach/")):
            continue
        tabellen = html.split("</table>")
        vd, aave = tabellen[0].split("<thead>")[1], tabellen[1].split("<thead>")[1]
        assert "VD IST" in vd and "VD PLAN 2030" in vd and "ÄAVE" not in vd and "Abstand" not in vd, pfad
        assert (
            "ÄAVE PLAN 2030" in aave and "Abstand PLAN 2030 zum Soll-Intervall" in aave and "Sachleistungs" not in aave
        ), pfad
        assert html.index('id="vd"') < html.index('id="aave"') < html.index('id="stellen"'), pfad
        assert "nicht gegeneinander rechnen" in html, pfad
    for r in aufbau.regionen:
        html = seiten[aufbau.pfad(r)]
        assert ("Wien bewertet zusätzliche Sachleistungsstellen" in html) == (r["land"] == "Wien"), r["id"]


def _aave_tabelle(html: str) -> tuple[str, list[tuple[str, list[str]]]]:
    """Kopf und Zeilen der ÄAVE-Tabelle einer Seite: je Zeile der Text der ersten Spalte und die Zellen als HTML."""
    tabelle = html.split('id="aave"')[1].split("</table>")[0]
    kopf, rumpf = tabelle.split("<tbody>")
    zeilen = []
    for z in re.findall(r"<tr>(.*?)</tr>", rumpf, re.S):
        th = re.search(r"<th[^>]*>(.*?)</th>", z, re.S)
        assert th, z
        erste = re.sub(r"<[^>]+>", "", th.group(1))
        zeilen.append((erste, re.findall(r"<td[^>]*>(.*?)</td>", z, re.S)))
    return kopf, zeilen


def _nicht_wie_gedruckt(aufbau, rid: str, abschnitt: str, fach: str) -> bool | None:
    """Aus der Herkunft in `data.json`, nicht aus der Funktion der Seiten: None ohne Wert, sonst ob eine
    eingegangene Zelle nicht ausgelesen oder abgeschrieben ist."""
    angaben = aufbau.daten["herkunft"].get(f"{rid}|{abschnitt}|{fach}")
    if angaben is None:
        return None
    return any(t[3] not in ("PDF", "manuell") for t in angaben)


def test_wert_der_nicht_so_gedruckt_ist_traegt_ein_zeichen(seiten, aufbau):
    """Folgt ein ÄAVE-Wert einer Korrekturregel, steht er so nicht in der Verordnung – dann trägt er das Zeichen
    (oder, wenn es für die ganze Spalte gilt, der Spaltenkopf), und kein anderer Wert trägt es. «Die ÄAVE stehen so
    in der Verordnung» steht nur dort ohne Einschränkung, wo es für jeden gezeigten Wert stimmt (docs/WEB.md,
    «Tabelle ÄAVE»)."""
    zeichen = '<span class="zeichen">†</span>'
    faelle = {"ohne": 0, "einzeln": 0, "spalte": 0}

    def pruefe_saetze(pfad: str, html: str, marken: list[bool]) -> None:
        assert ("Die ÄAVE stehen so in der Verordnung" in html) == (not any(marken)), pfad
        assert ("Die übrigen ÄAVE stehen so in der Verordnung" in html) == (any(marken) and not all(marken)), pfad
        assert ("steht so nicht in der Zeile «insgesamt» der Verordnung" in html) == any(marken), pfad
        # das Zeichen steht nur in der ÄAVE-Tabelle
        assert html.count(zeichen) == html.split('id="aave"')[1].split("</table>")[0].count(zeichen), pfad

    for r in aufbau.regionen:
        rid, pfad = str(r["id"]), aufbau.pfad(r)
        kopf, zeilen = _aave_tabelle(seiten[pfad])
        alle: list[bool] = []
        for spalte, (abschnitt, titel) in enumerate((("IST", "ÄAVE IST"), ("PLAN", "ÄAVE PLAN 2030"))):
            erwartet, gezeigt = {}, {}
            for erste, zellen in zeilen:
                kuerzel = re.search(r"\((\w+)◆?\)$", erste)
                assert kuerzel, (pfad, erste)
                fid = kuerzel.group(1)
                soll = _nicht_wie_gedruckt(aufbau, rid, abschnitt, fid)
                if soll is not None:
                    erwartet[fid], gezeigt[fid] = soll, zeichen in zellen[spalte]
                else:
                    assert zeichen not in zellen[spalte], (pfad, abschnitt, fid)
            spaltenkopf = re.search(rf"<th[^>]*>{titel}[^<]*(.*?)</th>", kopf, re.S)
            assert spaltenkopf, (pfad, titel)
            im_kopf = zeichen in spaltenkopf.group(1)
            if im_kopf:
                assert all(erwartet.values()) and not any(gezeigt.values()), (pfad, abschnitt)
                faelle["spalte"] += 1
            else:
                assert gezeigt == erwartet, (pfad, abschnitt)
                assert not (len(erwartet) > 1 and all(erwartet.values())), (pfad, abschnitt)
                faelle["einzeln" if any(erwartet.values()) else "ohne"] += 1
            alle += erwartet.values()
        pruefe_saetze(pfad, seiten[pfad], alle)
        assert ("Im Spaltenkopf gilt das Zeichen" in seiten[pfad]) == (kopf.count(zeichen) > 0), pfad
        assert ('href="#herkunft"' in seiten[pfad]) == any(alle), pfad
    # die drei Fälle kommen in den Daten vor – sonst prüfte der Test nichts
    assert all(faelle.values()), faelle

    for f in aufbau.faecher:
        fid, pfad = str(f["id"]), f"fach/{f['id']}/"
        kopf, zeilen = _aave_tabelle(seiten[pfad])
        assert zeichen not in kopf, pfad
        alle = []
        for erste, zellen in zeilen:
            rid = erste.split(" ")[0]
            for spalte, abschnitt in enumerate(("IST", "PLAN")):
                soll = _nicht_wie_gedruckt(aufbau, rid, abschnitt, fid)
                assert (zeichen in zellen[spalte]) == bool(soll), (pfad, rid, abschnitt)
                if soll is not None:
                    alle.append(soll)
        pruefe_saetze(pfad, seiten[pfad], alle)

    # Die Startseite zeigt keine ÄAVE, aber die VD ist daraus gerechnet: Das Zeichen steht an der VD jeder Zeile,
    # deren ÄAVE einer Korrekturregel folgen, und an keiner anderen
    tabelle = seiten[START].split('class="t t-index"')[1].split("</table>")[0]
    gekennzeichnet = 0
    for zeile in re.findall(r"<tr>(.*?)</tr>", tabelle.split("<tbody>")[1], re.S):
        ort = re.search(r'href="vr/(\d+)/".*?href="fach/(\w+)/"', zeile, re.S)
        assert ort, zeile
        soll = _nicht_wie_gedruckt(aufbau, ort.group(1), "PLAN", ort.group(2))
        assert (zeichen in zeile) == bool(soll), ort.groups()
        gekennzeichnet += bool(soll)
    assert gekennzeichnet > 0 and seiten[START].count(zeichen) == gekennzeichnet
    assert "Die ÄAVE stehen so in der Verordnung" not in seiten[START]
    assert "stehen so nicht in der Zeile «insgesamt» der Verordnung" in seiten[START]


def test_begruendung_steht_bei_der_gekennzeichneten_zahl(seiten, aufbau):
    """Das Zeichen allein erklärt nichts: Unter der ÄAVE-Tabelle einer Region steht zu jedem gekennzeichneten Wert
    die Begründung seiner Regel, wörtlich aus `korrekturen.csv` – nicht nur zugeklappt unter «Herkunft». Wo ein
    einzelner Wert vom gedruckten abweicht, stehen beide da."""
    import html as html_mod

    regeln = aufbau.daten["regeln"]
    mit_begruendung = 0
    for r in aufbau.regionen:
        rid, seite = str(r["id"]), seiten[aufbau.pfad(r)]
        abschnitt = seite.split('id="aave"')[1].split('id="stellen"')[0]
        erwartet = set()
        for f in aufbau.faecher:
            for ab in ("IST", "PLAN"):
                for t in aufbau.daten["herkunft"].get(f"{rid}|{ab}|{f['id']}", []):
                    if t[3] not in ("PDF", "manuell"):
                        assert t[4] is not None, (rid, ab, f["id"])
                        erwartet.add(str(regeln[t[4]][2]))
                        # die Zeile der Tabelle, an der das Zeichen steht, ist in der Beschriftung genannt
                        if '<span class="zeichen">†</span></th>' not in abschnitt.split("<tbody>")[0]:
                            assert re.search(rf"<b>[^<]*\b{f['id']}\b[^<]*</b>", abschnitt), (rid, ab, f["id"])
        assert ('<ul class="vorbehalte korrigiert">' in abschnitt) == bool(erwartet), rid
        for text in erwartet:
            assert abschnitt.count(html_mod.escape(text, quote=True)) == 1, (rid, text[:60])
            mit_begruendung += 1
    assert mit_begruendung > 10, mit_begruendung
    # Handprobe (Verordnung Burgenland, Anlage 1 S.1; docs/offene_punkte.md, Burgenland 1)
    burgenland = seiten["bl/burgenland/"].split('id="aave"')[1].split('id="stellen"')[0]
    assert "PLAN 2030, AU (gedruckt «18,5», hier 19,5):" in burgenland
    assert "VR 11 (11,2) + VR 12 (8,3) = 19,5" in burgenland
    # Das Zeichen steht auch an der Zeile ZMK (Zuschnitt ZMK + KFO): Die Beschriftung nennt sie
    ooe = seiten["bl/ooe/"].split('id="aave"')[1].split('id="stellen"')[0]
    assert "<b>IST 2022 und PLAN 2030, KFO (auch in ZMK enthalten):</b>" in ooe
    kaernten = seiten["bl/kaernten/"].split('id="aave"')[1].split('id="stellen"')[0]
    assert "KFO (gedruckt «-», hier 12,1; auch in ZMK enthalten):" in kaernten
    # «alle Werte» nur im Spaltenkopf-Fall (Wien: die Zeile «PLAN ÄAVE insgesamt» ist leer)
    assert "<b>PLAN 2030, alle Werte:</b>" in seiten["bl/wien/"]
    for r in aufbau.regionen:
        seite = seiten[aufbau.pfad(r)]
        assert ("alle Werte:</b>" in seite) == ("Im Spaltenkopf gilt das Zeichen" in seite), r["id"]


def test_zeichen_ohne_korrekturregel_bricht_den_bau_ab(aufbau):
    """Der Text zum Zeichen sagt «folgt einer Korrekturregel». Ginge eine Zelle ein, die nicht wie gedruckt ist und
    keine Regel hat (eine abgeleitete), stünde ein Zeichen ohne Begründung da – dann lieber kein Bau."""
    schluessel = "probe|PLAN|AM"
    aufbau._herkunft[schluessel] = [["AM", None, 1.0, "abgeleitet", None, None]]
    try:
        with pytest.raises(ValueError, match="keine Korrekturregel"):
            aufbau.nicht_wie_gedruckt("probe", "PLAN", "AM")
    finally:
        del aufbau._herkunft[schluessel]


def test_entfallene_stellenspalte_nennt_was_gedruckt_ist(seiten, aufbau):
    """«Für kein Fach zusätzliche Stellen eingetragen («0» oder «-»)»: Genau die Träger sind genannt, bei denen in
    der Matrix kein Fach eine Stelle hat, und gedruckt ist dort nur «0» oder «-» («-» lesen wir in Stellen-Zeilen
    als 0; docs/DATEN.md, Zellbedeutung)."""
    long = aufbau.long
    plan = long[(long["Abschnitt"] == "PLAN") & (long["Fach"] != "gesamt")]
    traeger = {"slst_zus_oegk": "ÖGK (", "slst_zus_svs": "SVS (", "slst_zus_bvaeb": "BVAEB ("}
    genannt_gesamt = 0
    for r in aufbau.regionen:
        html = seiten[aufbau.pfad(r)]
        satz = re.search(r"Bei ([^.]*?) sind in der Matrix für kein Fach zusätzliche Stellen eingetragen", html)
        assert "steht in der Matrix für jedes Fach 0" not in html, r["id"]
        for zeile, name in traeger.items():
            zellen = plan[(plan["Region_ID"] == str(r["id"])) & (plan["Zeile_ID"] == zeile)]
            leer = not zellen.empty and not (zellen["Wert"].fillna(0) != 0).any()
            assert (satz is not None and name in satz.group(1)) == leer, (r["id"], zeile)
            if leer:
                assert set(zellen["Roh"].astype(str)) <= {"0", "-"}, (r["id"], zeile, set(zellen["Roh"]))
                genannt_gesamt += 1
    assert genannt_gesamt > 40, genannt_gesamt


def test_fachseite_zeigt_auch_zusaetzliche_stellen(seiten, aufbau):
    """Im PLAN sind zusätzliche Stellen eigene Stellen (docs/DATEN.md, Tabelle Stellen): Wo ein Träger in einem Fach
    irgendwo zusätzliche Stellen plant, hat die Fachseite die Spalte – sonst verzerrt der Vergleich der Regionen."""
    s = aufbau.stellen
    plan = s[(s["Ebene"] == "VR") & (s["Abschnitt"] == "PLAN") & (s["Stellen"].fillna(0) != 0)]
    for f in aufbau.faecher:
        html = seiten[f"fach/{f['id']}/"].split('id="stellen"')[1].split("</table>")[0]
        for zeile, kopf in (("slst_zus_svs", "zusätzlich SVS"), ("slst_zus_bvaeb", "zusätzlich BVAEB")):
            erwartet = not plan[(plan["Fach"] == f["id"]) & (plan["Zeile_ID"] == zeile)].empty
            assert (kopf in html) == erwartet, (f["id"], zeile)


def test_jede_seite_nennt_die_quellen_wie_die_lizenz_verlangt(seiten):
    """Bevölkerung (Statistik Austria, ÖROK) steht unter CC BY 4.0 und geht bearbeitet ein: Namensnennung auf jeder
    Seite, im Wortlaut von LIZENZ_DATEN.md."""
    for pfad, html in seiten.items():
        assert "Statistik Austria – data.statistik.gv.at (CC BY 4.0, bearbeitet)" in html, pfad
        assert "ÖROK-Prognose 2021 (CC BY 4.0, bearbeitet)" in html and "ÖSG 2023" in html, pfad


def test_keine_null_mit_vorzeichen(seiten):
    """«−0,0» sähe aus wie ein Fehler; gerundet auf null stehen zwei Nachkommastellen da."""
    for pfad, html in seiten.items():
        assert not re.search(r"[−+]0,0<", html), pfad


# --- Was die Seiten sagen dürfen ------------------------------------------------------------------------------


def test_kein_urteil_das_die_daten_nicht_tragen(seiten):
    for pfad, html in seiten.items():
        for wort in VERBOTEN:
            assert wort not in html.lower(), (pfad, wort)


def test_keine_unausgefuellte_vorlage(seiten):
    for pfad, html in seiten.items():
        assert not re.search(r"\{\d\}", html), pfad
        assert not re.search(r"\b(nan|NaN|None)\b", html), pfad
        assert "  ," not in html and "( )" not in html, pfad


def test_jede_seite_nennt_die_grenzen_der_zahlen(seiten):
    """Der wichtigste Vorbehalt steht auf jeder Seite, bei den Zahlen: nur Sachleistung, ohne Wahlärzt:innen,
    und dass der ÖSG innerhalb des Intervalls keinen Unterschied macht (docs/DATEN.md, Fallstricke 1 und 11)."""
    for pfad, html in seiten.items():
        assert "Gezählt ist nur die Sachleistung" in html, pfad
        assert "ohne Wahlärzt:innen" in html, pfad
        assert "Innerhalb des Intervalls macht der ÖSG keinen Unterschied" in html, pfad


def test_zuschnitt_und_teilmengen_stehen_bei_jeder_fachtabelle(seiten):
    """19 % der Zeilen haben einen Zuschnitt, der vom Fach abweicht; ohne Hinweis vergleicht man Verschiedenes."""
    for pfad, html in seiten.items():
        if not (pfad.startswith(("bl/", "vr/"))):
            continue
        assert "◆" in html, pfad
        assert "Zuschnitt des ÖSG" in html, pfad
        assert "stecken bereits in IM bzw. ZMK" in html, pfad


def test_sve_laender_nennen_den_block_der_aequivalente(seiten, aufbau):
    """Nur der zweite Block ist mit den anderen Ländern vergleichbar (docs/DATEN.md, Fallstrick 3)."""
    for r in aufbau.regionen:
        if aufbau.daten["matrizen"].get(f"{r['id']}|PLAN", [None, None, None, None])[3] != "aequivalent":
            continue
        html = seiten[aufbau.pfad(r)]
        assert "ÄAVE-Äquivalente" in html, r["id"]


# --- Zahlen gegen die veröffentlichte Tabelle -----------------------------------------------------------------


def test_jede_zahl_steht_so_in_der_tabelle(seiten, aufbau):
    """Stichprobe über alle Regionen: VD und ÄAVE der Zeile «insgesamt» stehen zeichengleich auf der Seite."""
    tabelle = pd.read_csv(ausgabe_dir() / VERSORGUNGSDICHTE_DATEI, dtype={"Region_ID": str})
    ins = tabelle[(tabelle["Zeile_ID"] == "insgesamt") & (tabelle["Abschnitt"] == "PLAN")]
    geprueft = 0
    for r in aufbau.regionen:
        html = seiten[aufbau.pfad(r)]
        for z in ins[ins["Region_ID"] == str(r["id"])].itertuples():
            fach = next(f for f in aufbau.faecher if f["id"] == z.Fach)
            lo, hi = float(str(fach["min"])), float(str(fach["max"]))
            # Rundung nach docs/WEB.md, «Zahlen auf der Seite» (Fälle in tests/test_web.py)
            for text in (lesbar(float(z.AAVE)), lesbar(float(z.VD), lo, hi)):
                assert f">{text}<" in html, (r["id"], z.Fach, text)
                geprueft += 1
    assert geprueft > 1000, geprueft


def test_soll_intervall_wie_im_richtwert(seiten, aufbau):
    """Das Soll-Intervall steht auf jeder Fachseite so da, wie der ÖSG es druckt (Textband S.39, eine Stelle):
    zeichengleich mit der Referenz der Richtwerte, die es von dort abschreibt."""
    richtwerte = pd.read_csv(ROOT / "oesg_methodik" / "referenz" / "oesg_planungsrichtwerte.csv", sep=";", dtype=str)
    gedruckt = {z.OESG_Code: (z.VDmin, z.VDmax) for z in richtwerte.itertuples()}
    for f in aufbau.faecher:
        html = seiten[f"fach/{f['id']}/"]
        min_t, max_t = gedruckt[str(f["id"])]
        assert f"{min_t} bis {max_t}" in html, f["id"]


def test_zellen_ohne_wert_nennen_grund_und_quelle(seiten, aufbau):
    """Auch ohne Wert muss die Seite sagen, woran es liegt (Kärnten/MKG, Wien und Vorarlberg/KFO)."""
    fehlend = [k.split("|") for k in aufbau.daten["kein_wert"]]
    assert fehlend, "keine Zelle ohne Wert – stimmt die Erwartung noch?"
    for rid, abschnitt, fach in fehlend:
        if abschnitt != "PLAN":
            continue
        html = seiten[aufbau.pfad(aufbau.region(rid))]
        assert "Ohne Wert in dieser Matrix" in html, (rid, fach)
        assert f"<b>{fach}</b>" in html, (rid, fach)


# --- Apparat --------------------------------------------------------------------------------------------------


FUSSNOTE_AUF_DER_SEITE: dict[str, tuple[str, ...] | None] = {
    # Verweis in fussnoten.csv → woran man auf der Seite erkennt, dass die Fußnote berücksichtigt ist (eines genügt).
    # Wörter aus den Vorbehalten (rsg2030/darstellung.py) und dem Zuschnitt, nicht Fachnamen, die überall stehen.
    "METHODIK.md R5": ("AM + ZAE", "ZAE nicht getrennt ausgewiesen"),  # spitalsambulant = ZAE
    "Art «Fußnote» (KFO)": ("KFO in Oberösterreich",),  # OÖ: KFO nur als Fußnote, per Korrekturregel
    "R4 «ZMK und KFO je Land»": ("Wien rechnet mehr zu ZMK", "KFO in Oberösterreich"),  # was in ZMK steckt
    "OÖ spitalsambulant": ("OÖ PLAN spitalsambulant",),  # fortgeschriebenes IST
    "offene_punkte.md": ("offene_punkte.md",),  # Methodenfrage: Link unter «Offene Fragen»
    "planstellen_oegk_svs_bvaeb": None,  # betrifft IST-Planstellen; die zeigen die Seiten nicht
}


def test_jede_fussnote_die_werte_betrifft_steht_auf_der_seite(seiten, aufbau):
    """Die Fußnoten stehen nur gezählt da (docs/WEB.md, «Fußnoten»). Das ist nur vertretbar, wenn jede, die Werte
    betrifft oder eine offene Frage ist, auf der Seite ihrer Matrix berücksichtigt ist – als Vorbehalt, Zuschnitt
    oder Link. Eine neue Art Verweis lässt den Test scheitern: dann entscheiden, was die Seite dazu sagen muss."""
    from rsg2030.fussnoten import MIT_VERWEIS

    fn = aufbau.fussnoten
    pfade = {(str(r["ebene"]), str(r["id"])): aufbau.pfad(r) for r in aufbau.regionen}
    geprueft = 0
    for z in fn[fn["Einordnung"].isin(MIT_VERWEIS)].itertuples():
        merkmale = [m for k, m in FUSSNOTE_AUF_DER_SEITE.items() if k in str(z.Verweis)]
        assert merkmale, f"{z.Land} {z.Zeichen}: Verweis «{z.Verweis}» ohne Regel für die Seite"
        html = seiten[pfade[(str(z.Ebene), str(z.Region_ID))]]
        for m in merkmale:
            if m is not None:
                assert any(x in html for x in m), (z.Land, z.Region_ID, z.Zeichen, m)
                geprueft += 1
    assert geprueft > 30, geprueft


def test_fussnoten_gezaehlt_mit_link(seiten, aufbau):
    """Statt der Liste: Zahl der Fußnoten und die Seite im PDF – und kein Fußnotentext mehr auf der Seite. Der Verweis
    auf die Hinweise steht nur, wo eine Fußnote Werte betrifft; ein Leser soll nicht vergeblich suchen."""
    import html as html_mod

    from rsg2030.fussnoten import MIT_VERWEIS

    fn = aufbau.fussnoten
    mit, ohne = 0, 0
    for r in aufbau.regionen:
        seite = seiten[aufbau.pfad(r)]
        treffer = fn[(fn["Ebene"] == r["ebene"]) & (fn["Region_ID"].astype(str) == str(r["id"]))]
        if treffer.empty:
            continue
        n = len(treffer.drop_duplicates(["Zeichen", "Text"]))
        assert f"druckt zu dieser Matrix {n} Fußnote" in seite, r["id"]
        lang = [t for t in treffer["Text"] if len(str(t)) > 40]
        assert not any(html_mod.escape(str(t), quote=True) in seite for t in lang), r["id"]
        verweis = "Was davon die Werte hier betrifft" in seite
        erwartet = bool(treffer["Einordnung"].isin(MIT_VERWEIS).any())
        assert verweis == erwartet, r["id"]
        mit, ohne = mit + erwartet, ohne + (not erwartet)
    assert mit and ohne, (mit, ohne)


def test_korrekturregeln_nur_von_der_eigenen_ebene(seiten, aufbau):
    """Auf einer Seite stehen die Regeln ihrer Matrix, wörtlich und richtig gezählt – eine Regel nur für die
    Landesmatrix (Ebene BL, Region_ID «*») gehört nicht auf die Seite einer Region, und umgekehrt."""
    import html as html_mod

    k = aufbau.regeln
    ausgeschlossen = 0
    for r in aufbau.regionen:
        seite = seiten[aufbau.pfad(r)]
        passt = k["Land"].isin([str(r["land"]), "*"]) & k["Region_ID"].astype(str).isin([str(r["id"]), "*"])
        ebene = k["Ebene"].isin([str(r["ebene"]), "*"])
        eigene, andere = k[passt & ebene], k[passt & ~ebene]
        texte = set(eigene["Begruendung"])
        for t in texte:
            assert html_mod.escape(str(t), quote=True) in seite, (r["id"], str(t)[:60])
        for t in set(andere["Begruendung"]) - texte:
            assert html_mod.escape(str(t), quote=True) not in seite, (r["id"], str(t)[:60])
            ausgeschlossen += 1
        if len(eigene):
            assert re.search(rf"\b{len(eigene)} dokumentierte", seite), r["id"]
        assert not re.search(r"\b1 Werte\b|\b1 dokumentierten? Regeln\b", seite), r["id"]
    assert ausgeschlossen > 0


def test_bundesland_nennt_die_ebene_des_soll_intervalls(seiten, aufbau):
    """Der ÖSG setzt das Soll-Intervall je Versorgungsregion (Textband S.38): Auf jeder Seite eines Bundeslands steht
    das einmal bei der Tabelle, auf den Seiten der Regionen nicht (docs/DATEN.md, Fallstrick 11)."""
    text = VORBEHALTE["soll_je_region"].text
    for r in aufbau.regionen:
        assert seiten[aufbau.pfad(r)].count(text) == (1 if r["ebene"] == "BL" else 0), r["id"]


def test_jede_seite_sagt_dass_die_vd_gerechnet_ist(seiten):
    """Über der Tabelle steht nur die Verordnung, und die Matrizen haben keine VD-Zeile: Unter jeder Tabelle der VD
    steht deshalb, dass sie gerechnet ist und woher die Bevölkerung kommt (docs/WEB.md, «Was auf die Seite gehört»)."""
    for pfad, html in seiten.items():
        assert html.count("Die VD steht nicht in der Verordnung. Sie ist gerechnet") >= 1, pfad
        assert "Statistik Austria und ÖROK" in html, pfad
    assert "zu jeder Zahl" not in seiten[START]


def test_jede_seite_hat_icon_und_vorschau(seiten):
    """Icon relativ zur Wurzel; die Vorschau nennt die eigene Adresse und einen kurzen Titel, der Seitentitel für die
    Suche behält die gesuchten Begriffe (docs/WEB.md, «Kopf für Suche und Vorschau»)."""
    for pfad, html in seiten.items():
        hoch = "../" * pfad.count("/")
        assert icon_links(hoch) in html, pfad
        assert f'<meta property="og:url" content="{BASIS}/{pfad}">' in html, pfad
        assert f'<meta property="og:image" content="{VORSCHAU_BILD}">' in html, pfad
        titel = re.search(r'<meta property="og:title" content="([^"]+)"', html)
        assert titel and titel[1].startswith("RSG-2030-Daten: "), pfad
        assert titel[1].count("2030") == 1 and "|" not in titel[1], pfad
        assert "<title>Versorgungsdichte und Planstellen " in html and " | RSG-2030-Daten</title>" in html, pfad
    for pfad, soll in {
        START: "RSG-2030-Daten: Versorgungsdichte und Planstellen je Region und Fach",
        "bl/burgenland/": "RSG-2030-Daten: Burgenland",
        "vr/12/": "RSG-2030-Daten: Burgenland-Süd (VR 12)",
        "fach/ZMK/": "RSG-2030-Daten: Zahn-, Mund- und Kieferheilkunde (inkl. KFO)",
    }.items():
        assert f'<meta property="og:title" content="{soll}">' in seiten[pfad], pfad


def test_beschreibung_sagt_dass_die_vd_gerechnet_ist(seiten):
    """Google zeigt die Beschreibung ohne die Lesehilfe: Auch dort darf die VD nicht als Inhalt der Verordnung stehen."""
    for pfad, html in seiten.items():
        if pfad == START or pfad.startswith(("bl/", "vr/")):
            assert re.search(r'<meta name="description" content="[^"]*daraus gerechnet', html), pfad


def test_bezirke_nach_kennzahl(seiten, aufbau):
    """Die Bezirke stehen wie in der Regionalen Gliederung des ÖSG, nicht alphabetisch («Wien 2.» vor «Wien 10.»)."""
    g = aufbau.regionen_csv
    for vr in g["VR"].unique():
        soll = g[g["VR"] == vr].sort_values("Bezirk")["Bezirk_Name"].astype(str).tolist()
        assert aufbau.bezirke(str(vr)) == soll, vr
    wien = seiten["vr/91/"]
    assert wien.index("Wien 2., Leopoldstadt") < wien.index("Wien 10., Favoriten")


def test_fachseite_nennt_die_ist_jahre_im_kopf(seiten, aufbau):
    """Spaltenköpfe mit dem IST-Jahr (docs/WEB.md, «Aufbau»); auf Fachseiten die Jahre der Länder, die das Fach haben."""
    tab = pd.read_csv(ausgabe_dir() / VERSORGUNGSDICHTE_DATEI, dtype={"Region_ID": str})
    ist = tab[(tab["Ebene"] == "VR") & (tab["Abschnitt"] == "IST") & (tab["Zeile_ID"] == "insgesamt")]
    for f in aufbau.faecher:
        jahre = "/".join(sorted({str(int(j)) for j in ist.loc[ist["Fach"] == f["id"], "Jahr"]}))
        html = seiten[f"fach/{f['id']}/"]
        assert f"VD IST {jahre}<" in html and f"ÄAVE IST {jahre}<" in html, (f["id"], jahre)


def test_jede_korrigierte_matrix_zeigt_ihre_regeln(seiten, aufbau):
    """Eine korrigierte Zelle ohne Begründung auf der Seite wäre genau die Lücke, die der Datensatz schließt."""
    import html as html_mod

    long = aufbau.long
    for r in aufbau.regionen:
        korrigiert = long[(long["Region_ID"] == str(r["id"])) & (long["Quelle"] == "korrigiert")]
        if korrigiert.empty:
            continue
        seite = seiten[aufbau.pfad(r)]
        assert "Woher kommt diese Zahl?" in seite, r["id"]
        for regel in sorted(set(korrigiert["Regel"].dropna())):
            assert html_mod.escape(str(regel), quote=True) in seite, (r["id"], regel)


def test_jede_seite_verlinkt_pdf_mit_seite_und_das_ris(seiten, aufbau):
    """«Seite 11 öffnen» und «Verordnung im RIS»; die Seitenzahl steht auch als Text da."""
    import html as html_mod

    for r in aufbau.regionen:
        seite = seiten[aufbau.pfad(r)]
        q = aufbau.quelle(str(r["id"]), "PLAN")
        assert q is not None, r["id"]
        pdf, nummer, datei, ris = q
        assert f"{datei}#page={nummer}" in seite, r["id"]
        assert f"Seite {nummer}" in seite, r["id"]
        # Der Link steht im HTML maskiert («&amp;» in der RIS-Adresse)
        assert html_mod.escape(ris, quote=True) in seite, r["id"]


def test_vorbehalte_kommen_aus_der_gemeinsamen_schicht(seiten, aufbau):
    """Kein eigener Vorbehaltstext in der Lesefassung: Jeder gezeigte stammt aus rsg2030/darstellung.py."""
    quelle = (ROOT / "rsg2030" / "lesefassung.py").read_text(encoding="utf-8")
    for kennung, v in VORBEHALTE.items():
        # Der Teil **nach** der Hervorhebung: «Wien» allein wäre kein Fingerabdruck (das Wort steht auch in
        # der Adressliste), der Satz danach schon.
        kern = v.text.split("</b>", 1)[-1].strip()[:30]
        assert kern not in quelle, f"Vorbehalt «{kennung}» steht als Text in lesefassung.py"


def test_offene_fragen_nur_als_verweis_und_mit_gueltigem_anker(seiten, aufbau):
    """Die Fragen stehen nicht auf der Seite, nur der Verweis – und die Sprungmarke muss es wirklich geben.

    Begründung für den Verweis statt des Texts: docs/WEB.md, «Lesefassung». Eine aufgezählte Frage wäre auf einer
    Seite mit dem Namen des Landes in der Überschrift ein Befund gegen das Land.
    """
    doku = (ROOT / "docs" / "offene_punkte.md").read_text(encoding="utf-8")
    fragen = [z for z in doku.splitlines() if z.startswith("*Frage:")]
    assert fragen, "keine Fragen in offene_punkte.md – stimmt die Erwartung noch?"
    for r in aufbau.regionen:
        html = seiten[aufbau.pfad(r)]
        # Kein Fragetext auf der Seite
        for frage in fragen:
            assert frage.strip("*").split("–")[0][:40] not in html, (r["id"], frage[:40])
        ueberschrift = offene_fragen_ueberschrift(str(r["land_name"]))
        if ueberschrift is None:
            assert "Offene Fragen zu dieser Verordnung" not in html, r["id"]
            continue
        assert "Offene Fragen zu dieser Verordnung" in html, r["id"]
        assert f"offene_punkte.md#{_anker(ueberschrift)}" in html, r["id"]
        assert f"### {ueberschrift}" in doku, ueberschrift


# --- Sitemap und Dataset --------------------------------------------------------------------------------------


def _ld_bloecke(html: str) -> list[dict]:
    """Alle JSON-LD-Blöcke einer Seite, geparst – ein Block, der kein gültiges JSON ist, lässt den Test scheitern."""
    import json

    bloecke = re.findall(r'<script type="application/ld\+json">\n(.*?)\n</script>', html, re.S)
    knoten: list[dict] = []
    for b in bloecke:
        d = json.loads(b)
        knoten += d.get("@graph", [d])
    return knoten


def test_genau_ein_dataset_eintrag(seiten):
    """Ein Dataset für den ganzen Datensatz, auf der Startseite (docs/WEB.md, «Strukturierte Daten»). Die anderen
    Seiten zeigen einen Ausschnitt daraus (`isBasedOn`), ihr Hauptthema ist nicht der Datensatz (kein `mainEntity`)."""
    dataset_id = f"{BASIS}/#dataset"
    mit = [p for p, h in seiten.items() if any(k["@type"] == "Dataset" for k in _ld_bloecke(h))]
    assert mit == [START], mit
    ds = next(k for k in _ld_bloecke(seiten[START]) if k["@type"] == "Dataset")
    assert ds["@id"] == dataset_id and ds["url"] == f"{BASIS}/"
    for pfad, html in seiten.items():
        seite = next(k for k in _ld_bloecke(html) if k["@type"] == "WebPage")
        assert seite["isPartOf"] == {"@id": f"{BASIS}/#website"}, pfad
        if pfad == START:
            assert seite["mainEntity"] == {"@id": dataset_id}
        else:
            assert seite["isBasedOn"] == {"@id": dataset_id} and "mainEntity" not in seite, pfad


def test_adresse_der_seiten_ist_die_eigene_domain():
    """Die Adresse steht in canonical, Sitemap, robots.txt und jedem JSON-LD-Block, und die alte github.io-Adresse
    leitet dorthin um (docs/WEB.md, «Die Adressen sind endgültig»). Ändert sie sich still, verlieren indexierte Seiten
    ihren Platz – deshalb steht sie hier ein zweites Mal."""
    from rsg2030.lesefassung import BASIS_STANDARD

    assert BASIS_STANDARD == "https://rsg.loesungswerk.at"


def test_dataset_vollstaendig_und_downloads_im_release(seiten):
    """Was Google Dataset Search braucht, und jeder Download liegt wirklich im Release – release.yml hängt ihn an."""
    from rsg2030.lesefassung import PERSON, RELEASE_DATEIEN

    ds = next(k for k in _ld_bloecke(seiten[START]) if k["@type"] == "Dataset")
    for feld in ("name", "description", "license", "creator", "version", "variableMeasured", "distribution"):
        assert ds.get(feld), feld
    assert len(ds["description"]) >= 50
    assert ds["creator"] == PERSON and PERSON["@id"] == "https://loesungswerk.at/#max-plischke"
    workflow = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    liste = re.search(r'dateien="([^"]+)"', workflow)
    assert liste, "release.yml: Liste «dateien» nicht gefunden"
    angehaengt = set(liste.group(1).split())
    for name, _ in RELEASE_DATEIEN:
        assert name in angehaengt, name
    assert [d["name"] for d in ds["distribution"]] == [n for n, _ in RELEASE_DATEIEN]


def test_sitemap_enthaelt_jede_seite():
    """Gebaute Sitemap gegen die gebauten Seiten – der Bau schreibt beide. Nicht hinein gehören das Dashboard (eigene
    Adresse, Inhalt erst im Browser) und die Weiterleitungen alter Adressen."""
    ziel: Path = ausgabe_dir() / "web"
    if not (ziel / "sitemap.xml").is_file():
        pytest.skip("Lesefassung nicht gebaut (python -m rsg2030 lesefassung)")
    xml = (ziel / "sitemap.xml").read_text(encoding="utf-8")
    nicht = {MATRIX, *UMGEZOGEN}
    auf_platte = [p.parent.relative_to(ziel).as_posix() for p in ziel.rglob("index.html")]
    seiten_auf_platte = sorted(f"{p}/" if p != "." else START for p in auf_platte)
    seiten_auf_platte = [p for p in seiten_auf_platte if p not in nicht]
    assert START in seiten_auf_platte
    from rsg2030.lesefassung import BASIS_STANDARD  # so baut der Workflow

    for pfad in seiten_auf_platte:
        assert f"<loc>{BASIS_STANDARD}/{pfad}</loc>" in xml, pfad
    assert xml.count("<url>") == len(seiten_auf_platte)
    for p in nicht:
        assert not re.search(rf"/{re.escape(p)}</loc>", xml), p


def test_gebaute_weiterleitungen_und_dashboard():
    """Im gebauten Ordner: unter jeder alten Adresse die Weiterleitung, das Dashboard unter /matrix/ mit seinen
    Daten, die Startseite von der Lesefassung (nicht das Dashboard von früher)."""
    ziel: Path = ausgabe_dir() / "web"
    if not (ziel / "sitemap.xml").is_file() or not (ziel / MATRIX / "data.json").is_file():
        pytest.skip("Seite nicht gebaut (python -m rsg2030 web, dann python -m rsg2030 lesefassung)")
    for alt in UMGEZOGEN:
        assert 'http-equiv="refresh"' in (ziel / alt / "index.html").read_text(encoding="utf-8"), alt
    assert 'id="mx"' in (ziel / MATRIX / "index.html").read_text(encoding="utf-8")
    start = (ziel / "index.html").read_text(encoding="utf-8")
    assert WEITERLEITUNG_MATRIX in start and 'id="mx"' not in start


def test_robots_nennt_die_sitemap():
    """Die eigene Domain erlaubt eine robots.txt an der Wurzel; sie zeigt auf die Sitemap derselben Adresse."""
    from rsg2030.lesefassung import Aufbau, _robots

    text = _robots(Aufbau(BASIS))
    assert f"Sitemap: {BASIS}/sitemap.xml" in text and "Disallow" not in text


def test_seiten_haben_die_fusszeile_des_dashboards(seiten, aufbau):
    """Dieselbe Fußzeile wie im Dashboard, aus derselben Funktion – nicht nur ähnlich."""
    from rsg2030.darstellung import fusszeile

    meta = aufbau.daten["meta"]
    erwartet = fusszeile(str(meta["repo"]), str(meta["version"]), str(meta["commit"]))
    for pfad, html in seiten.items():
        assert erwartet in html, pfad


def test_oesg_link_zeigt_auf_die_seite_der_richtwerte(seiten):
    """Der Link «ÖSG-Textband S.39» springt auf die Seite, von der die Soll-Intervalle stammen: dieselbe Seite wie in
    der Referenz der Richtwerte, und auf die Datei, die quellen.csv als Textband führt."""
    from rsg2030.lesefassung import OESG_TEXTBAND, RICHTWERTE_SEITE, oesg_textband_url

    richtwerte = pd.read_csv(ROOT / "oesg_methodik" / "referenz" / "oesg_planungsrichtwerte.csv", sep=";", dtype=str)
    mit_intervall = richtwerte[richtwerte["VDmin"].notna()]
    assert len(mit_intervall) and (mit_intervall["Quelle"].str.endswith(f"S.{RICHTWERTE_SEITE}")).all()
    url = oesg_textband_url(RICHTWERTE_SEITE)
    assert url.startswith("https://ogd.ris.bka.gv.at/") and url.endswith(f"{Path(OESG_TEXTBAND).name}#page=39")
    fachseiten = [h for p, h in seiten.items() if p.startswith("fach/")]
    assert fachseiten and all(f'href="{url}"' in h for h in fachseiten)


def test_keine_vd_steht_gerundet_auf_der_grenze_obwohl_ausserhalb(aufbau, seiten):
    """Liegt eine VD außerhalb, steht sie nie gerundet gleich wie VDmin/VDmax da (Burgenland-Nord, PUL: 1,59 statt 1,6
    neben 1,6–3,0). Geprüft an jeder Zelle mit Lage, über die Funktion, die die Tabellen füllen."""
    from rsg2030.lesefassung import _vd

    geprueft = 0
    for f in aufbau.faecher:
        lo, hi = float(str(f["min"])), float(str(f["max"]))
        for r in aufbau.regionen:
            for ab in ("IST", "PLAN"):
                z = aufbau.zelle(str(r["id"]), ab, str(f["id"]))
                if z is None or z.lage not in ("unter", "über"):
                    continue
                text = _vd(aufbau, str(r["id"]), ab, f)
                if text == "0":
                    continue  # nichts geplant, liegt nie auf einer Grenze
                stellen = len(text.split(",")[1])
                assert text != zahl(lo if z.lage == "unter" else hi, stellen), (r["id"], ab, f["id"], text)
                geprueft += 1
    assert geprueft > 300
    assert '<td class="num">1,59</td>' in seiten["vr/11/"]


def test_null_steht_als_null_und_fast_null_nicht_als_null(seiten):
    """Genau 0 steht als «0», nie «0,0» oder «0,00»; ein Wert ungleich 0 nie gerundet als 0 (docs/WEB.md)."""
    for pfad, html in seiten.items():
        assert not re.search(r'class="num">−?0,0+<', html), pfad
    assert '<td class="num">0</td>' in seiten["vr/11/"]  # MKG, nichts geplant


def test_lastmod_ist_der_tag_der_letzten_aenderung(seiten, aufbau, monkeypatch):
    """Das Datum muss eine echte Änderung bedeuten – sonst gar keines: der Tag des Commits, aus dem die Seiten
    gebaut sind (derselbe wie «Stand der Seite» in der Fußzeile), ohne bekannten Commit der Tag des Release. Nie das
    Baudatum, nie in der Zukunft, nie vor dem Release (docs/WEB.md, «Sitemap: `lastmod`»)."""
    import datetime
    import subprocess

    alle = [seite_index(aufbau), *[seite_region(aufbau, r) for r in aufbau.regionen]]
    release = release_datum()
    cff = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
    assert release is None or f"date-released: {release}" in cff

    # mit bekanntem Commit: dessen Tag, in jeder Adresse derselbe
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    kopf = subprocess.run(
        ["git", "show", "-s", "--format=%H %cs", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.split()
    assert seiten_datum() == kopf[1] and kopf[0][:7] in seiten[START]
    stand = sitemap_datum()
    assert stand is not None and stand <= datetime.date.today().isoformat()
    assert release is None or stand >= release
    xml = _sitemap(aufbau, alle)
    assert xml.count(f"<lastmod>{stand}</lastmod>") == xml.count("<url>") == len(alle)

    # ohne bekannten Commit: der Tag des Release, oder kein Datum
    monkeypatch.setenv("GITHUB_SHA", "0" * 40)
    assert seiten_datum() is None and sitemap_datum() == release
    xml = _sitemap(aufbau, alle)
    assert xml.count("<lastmod>") == (len(alle) if release else 0)
    assert release is None or f"<lastmod>{release}</lastmod>" in xml
