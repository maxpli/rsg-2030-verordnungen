"""Lesefassung: statische Seiten zu den veröffentlichten Tabellen, ohne JavaScript.

Zweck: Die Zahlen sollen überhaupt in maschinenlesbarer Form existieren. In den Verordnungs-PDFs sind sie für
Suchmaschinen und Abrufsysteme unerreichbar (oft Bildseiten, immer Querformat), und auf dem Dashboard entstehen sie
erst im Browser. Hier steht jede Zahl als Text im HTML. Was es nirgends sonst gibt, ist nicht die Abschrift, sondern
der Vergleich: Versorgungsdichte, Lage zum Soll-Intervall des ÖSG, Position und ÄAVE-Abstand.

Gebaut werden (Adressen sind endgültig, GitHub Pages kann nicht per Server umleiten – deshalb Nummern und Kürzel,
keine Namen):

    /              Startseite: Verzeichnis der Regionen und Fächer, Downloads, Datensatz; alle Zeilen «insgesamt»
                   zugeklappt
    /bl/<kurz>/    9 Bundesländer
    /vr/<nr>/      32 Versorgungsregionen
    /fach/<id>/    17 Fächer (dieselbe Tabelle gekippt)
    /daten/        bis November 2026 die Startseite; leitet auf / weiter (`UMGEZOGEN`)
    /sitemap.xml   alle Seiten

Das Dashboard (`rsg2030.web`) liegt daneben unter /matrix/.

Dieselben Darstellungsregeln wie das Dashboard, aus derselben Schicht: Satz in Worten und Vorbehalte kommen aus
`rsg2030.darstellung`, die Werte und ihre Herkunft aus `rsg2030.web.baue_daten` – also aus genau dem, was auch
`data.json` füllt. Prosa ist ausschließlich vorlagengesteuert; die einzigen festen Texte sind Überschriften,
Spaltenköpfe und die Hinweise, die docs/WEB.md begründet.

    python -m rsg2030 lesefassung
"""

from __future__ import annotations

import argparse
import html
import json
import logging
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast

import pandas as pd

from oesg_methodik.bevoelkerung import lade_regionen
from rsg2030.abgleich import gleiche_ab, paketversion
from rsg2030.analyse_eingang import lade_matrix_long
from rsg2030.config import LONG_DATEI, STELLEN_DATEI, VERSORGUNGSDICHTE_DATEI, ausgabe_dir
from rsg2030.darstellung import (
    KEIN_WERT,
    SEITENNAME,
    VORBEHALTE,
    Zelle,
    fusszeile,
    icon_links,
    lesbar,
    vorschau_meta,
    zahl,
)
from rsg2030.fussnoten import MIT_VERWEIS
from rsg2030.korrekturen import lade_regeln
from rsg2030.protokoll import einrichten, schreibe_laufprotokoll
from rsg2030.quellen import lade_quellen, ogd_pdf_url
from rsg2030.web import HERKUNFT_ANGABE, ICONS, LAND_SLUG, MATRIX, baue_daten, repo_url, seiten_commit, web_dir

log = logging.getLogger(__name__)

BASIS_STANDARD = "https://rsg.loesungswerk.at"
"""Adresse, unter der die Seiten liegen – für `canonical`, Sitemap und `robots.txt`. GitHub Pages leitet
`maxpli.github.io/rsg-2030-verordnungen/` auf diese Domain um. Bei einem Umzug nur hier und im Aufruf (`--basis`)
ändern; die Pfade bleiben."""

START = ""
"""Pfad der Startseite: die Wurzel. Bis November 2026 lag das Verzeichnis unter `daten/` und auf der Wurzel das
Dashboard. Umgezogen, damit Links auf die Domain auf der Seite landen, die alle anderen verlinkt und Text trägt
(docs/WEB.md, «Adressen»)."""

UMGEZOGEN = {"daten/": START}
"""Alte Adresse → neue. Unter der alten bleibt eine Seite, die sofort weiterleitet (`_weiterleitung`): GitHub Pages
kann nicht per Server umleiten, und eine Weiterleitung per `<meta http-equiv="refresh">` ohne Wartezeit wertet Google
wie eine dauerhafte."""

WEITERLEITUNG_MATRIX = (
    "<script>"
    f'if (/[?&](region|fach|abschnitt)=/.test(location.search)) location.replace("{MATRIX}" + location.search);'
    "</script>"
)
"""Das einzige Skript der Lesefassung, nur auf der Startseite: Bis November 2026 lag dort das Dashboard, und die
Seiten verlinkten es mit `?region=…`, `?fach=…`, `?abschnitt=…` (die Angaben, die `app.js` liest). Solche Links
führen weiter in die Matrix; ohne diese Angaben bleibt die Startseite, wie sie ist."""

OESG_TEXTBAND = "oesg/SPG_AT_OSG_G_20261009_8_2026.pdf"
"""Der ÖSG-Textband in `quellen.csv`; aus seiner Zeile kommt die Adresse beim RIS. Bei einem neuen ÖSG hier tauschen."""
RICHTWERTE_SEITE = 39
"""Seite der Soll-Intervalle im Textband – gedruckte Seite und Seite der PDF-Datei sind dieselbe (METHODIK.md, VDmin /
VDmax; `oesg_methodik/referenz/oesg_planungsrichtwerte.csv`, Spalte «Quelle»; Test in tests/test_lesefassung.py)."""


def oesg_textband_url(seite: int) -> str:
    """Link auf eine Seite des ÖSG-Textbands auf dem Dateiserver des RIS. Der ÖSG wird nur verlinkt, nicht
    weitergegeben (Lizenz in `quellen.csv`)."""
    q = lade_quellen()
    zeile = q[q["Datei"] == OESG_TEXTBAND]
    if len(zeile) != 1:
        raise ValueError(f"{OESG_TEXTBAND} steht nicht (genau einmal) in quellen.csv")
    r = zeile.iloc[0]
    return ogd_pdf_url(str(r["Kennung"]), str(r["Datei"]), "", seite)


VERBOTEN = ("unterversorg", "versorgungsmangel", "versorgungslücke", "ärztemangel", "mangelversorgung")
"""Urteile über die Versorgung, die die Daten nicht tragen (docs/DATEN.md, Fallstricke 1 und 11). Der Bau bricht
ab, wenn eines im erzeugten HTML steht.

Gesucht wird nach dem Wortstamm, damit auch «Unterversorgung» und «unterversorgten Regionen» auffallen – auch in
einer Verneinung: Ein Abrufsystem, das die Seite zusammenfasst, nimmt das Wort mit und die Verneinung nicht.
Nicht verboten ist «Lücke» allein: So heißt die *Art* einer Korrekturregel, wenn eine Zelle im PDF leer ist
(`korrekturen.csv`), und diese Begründungen stehen wörtlich auf der Seite."""

ZEILEN_VD = ("insgesamt", "extramural", "spitalsambulant", "pve")
"""Zeilen der Tabelle Versorgungsdichte, die die Seiten zeigen (METHODIK R10). Soll-Intervall nur bei `insgesamt`."""

STELLEN_PLAN = ("slst_gemeinsam", "slst_zus_oegk", "slst_zus_svs", "slst_zus_bvaeb")
"""Stellen-Zeilen, die auf die Seiten kommen: nur PLAN. IST-Planstellen und PLAN-Sachleistungsstellen zählen
Verschiedenes, ein Vergleich bräuchte Annahmen (METHODIK, «Stellen – nicht in der Tabelle Versorgungsdichte»)."""

STELLEN_KOPF = {
    "slst_gemeinsam": "gemeinsam (alle Träger)",
    "slst_zus_oegk": "zusätzlich ÖGK",
    "slst_zus_svs": "zusätzlich SVS",
    "slst_zus_bvaeb": "zusätzlich BVAEB",
}
"""Spaltenköpfe der Stellen-Tabelle, nach der gedruckten Beschriftung der Vorlage (Tabellenband S.239)."""


def esc(text: object) -> str:
    """Text für HTML; None wird zum Gedankenstrich der Seite."""
    return "–" if text is None else html.escape(str(text), quote=True)


@dataclass(frozen=True)
class Seite:
    """Eine erzeugte Seite: Pfad ohne führenden Schrägstrich, Titel, Beschreibung und der Rumpf."""

    pfad: str
    titel: str
    beschreibung: str
    rumpf: str
    dashboard: str = ""
    """Abfrageteil für den Link auf das Dashboard, z. B. «?region=41» – vorbelegter Zustand statt Standardansicht."""
    pfadleiste: tuple[tuple[str, str | None], ...] = ()
    """Brotkrumen: (Name, Pfad ab der Wurzel – die Startseite ist `START`, also leer); der letzte Eintrag ist die
    Seite selbst, mit None."""
    thema: str = field(kw_only=True)
    """Worum es geht, für den Titel beim Teilen: «RSG 2030: <thema>» (docs/WEB.md, «Kopf für Suche und Vorschau»)."""


def _long_je_zelle(long: pd.DataFrame) -> pd.DataFrame:
    """Tabelle Planungsmatrizen, auf die Spalten reduziert, die die Seiten zitieren."""
    return long[["Land", "Ebene", "Region_ID", "Abschnitt", "Zeile_ID", "Fach", "Roh", "Wert", "Quelle", "Regel"]]


def lade_tabellen() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Die drei veröffentlichten Tabellen aus `daten_ergebnis/`, je gegen die Version des Pakets geprüft."""
    pfade = [ausgabe_dir() / n for n in (VERSORGUNGSDICHTE_DATEI, STELLEN_DATEI, LONG_DATEI)]
    for datei in pfade:
        if not datei.is_file():
            raise FileNotFoundError(f"{datei} fehlt: erst «python -m rsg2030 alles» oder die Dateien des Release")
        if gleiche_ab(datei) is not True:
            raise ValueError(f"{datei.name} ist nicht die Version {paketversion()}: Seiten nicht gebaut")
    vd, stellen, long = (pd.read_csv(p, dtype={"Region_ID": str}) for p in pfade)
    return vd, stellen, long


class Aufbau:
    """Alles, was die Seiten brauchen, einmal geladen: die Tabellen, die geteilte Darstellungsschicht und die
    Eingaben, die den Apparat tragen (Fußnoten, Korrekturregeln, bekannte Abweichungen)."""

    def __init__(self, basis: str) -> None:
        self.basis = basis.rstrip("/")
        self.vd, self.stellen, self.long = lade_tabellen()
        self.daten = baue_daten(
            self.vd,
            lade_regionen(),
            pd.read_csv(web_dir() / "kacheln.csv", dtype=str),
            pd.read_csv(web_dir() / "faecher.csv", dtype=str),
            lade_matrix_long(ausgabe_dir() / LONG_DATEI),
            lade_regeln(),
            {"version": paketversion(), "commit": seiten_commit(), "repo": repo_url()},
        )
        self.faecher = cast("list[dict[str, object]]", self.daten["faecher"])
        self.regionen = cast("list[dict[str, object]]", self.daten["regionen"])
        self.meta = cast("dict[str, str]", self.daten["meta"])
        self.werte = cast("dict[str, list[object]]", self.daten["werte"])
        self._vorbehalte = cast("dict[str, list[list[object]]]", self.daten["vorbehalte"])
        self._kein_wert = cast("dict[str, list[object]]", self.daten["kein_wert"])
        self._matrizen = cast("dict[str, list[object]]", self.daten["matrizen"])
        self._quellen = cast("list[list[object]]", self.daten["quellen"])
        self._herkunft = cast("dict[str, list[list[object]]]", self.daten["herkunft"])
        self.regionen_csv = lade_regionen()
        eingaben = Path(str(web_dir().parent / "rsg2030" / "eingaben" / "2026"))
        self.fussnoten = pd.read_csv(eingaben / "fussnoten.csv", dtype={"Region_ID": str})
        self.regeln = lade_regeln()
        self.abweichungen = pd.read_csv(eingaben / "bekannte_abweichungen.csv", dtype={"Region_ID": str})

    # --- Zugriff auf die geteilte Schicht ---------------------------------------------------------------------

    def zelle(self, rid: str, abschnitt: str, fach: str) -> Zelle | None:
        w = self.werte.get(f"{rid}|{abschnitt}|{fach}")
        if w is None:
            return None
        return Zelle(
            cast("str | None", w[4]), cast("float | None", w[6]), cast("str | None", w[7]), cast("int | None", w[3])
        )

    def wert(self, rid: str, abschnitt: str, fach: str, i: int) -> object:
        w = self.werte.get(f"{rid}|{abschnitt}|{fach}")
        return None if w is None else w[i]

    def vorbehalte_roh(self, rid: str, abschnitt: str, fach: str) -> list[list[object]]:
        """Die Vorbehalte dieser Zelle als Kennung und Argumente, wie `data.json` sie trägt."""
        return self._vorbehalte.get(f"{rid}|{abschnitt}|{fach}", [])

    def vorbehalte(self, rid: str, abschnitt: str, fach: str) -> list[tuple[int, str]]:
        """Die Vorbehalte dieser Zelle als (Fallstrick, Text) – Texte und Auswahl aus `rsg2030.darstellung`."""
        out = []
        for kennung, *args in self._vorbehalte.get(f"{rid}|{abschnitt}|{fach}", []):
            fallstrick, text = VORBEHALTE[str(kennung)]
            for i, a in enumerate(args):
                text = text.replace(f"{{{i}}}", esc(a))
            out.append((fallstrick, text))
        return out

    def nicht_wie_gedruckt(self, rid: str, abschnitt: str, fach: str) -> bool:
        """Geht in diesen ÄAVE-Wert eine Zelle ein, die nicht aus dem PDF gelesen oder abgeschrieben ist (`Quelle`
        der Tabelle Planungsmatrizen)? Dann steht er so nicht in der Zeile «insgesamt» der Verordnung, und die Seite
        kennzeichnet ihn (docs/WEB.md, «Tabelle ÄAVE»). Dieselbe Herkunft wie im Dashboard (`web.baue_herkunft`)."""
        q, regel = HERKUNFT_ANGABE.index("quelle"), HERKUNFT_ANGABE.index("regel")
        teile = [t for t in self._herkunft.get(f"{rid}|{abschnitt}|{fach}", []) if t[q] not in WIE_GEDRUCKT]
        # Die Seite sagt zu jedem Zeichen «folgt einer Korrekturregel» und nennt deren Begründung. Eine Zelle, die
        # nicht wie gedruckt ist und keine Regel hat (etwa eine abgeleitete), bekäme ein Zeichen ohne Erklärung.
        if any(t[regel] is None for t in teile):
            raise ValueError(
                f"{rid} {abschnitt} {fach}: eine eingegangene Zelle ist nicht wie gedruckt, hat aber keine "
                "Korrekturregel – der Text zum Zeichen passt dann nicht (docs/WEB.md, «Tabelle ÄAVE»)"
            )
        return bool(teile)

    def korrigierte_teile(self, rid: str, abschnitt: str, fach: str) -> list[tuple[int, str, str | None, float | None]]:
        """Die eingegangenen Zellen dieses ÄAVE-Werts, die einer Korrekturregel folgen: Platz der Regel in
        `regeln`, Matrixspalte, Text wie gedruckt und Wert nach der Regel."""
        n = {name: i for i, name in enumerate(HERKUNFT_ANGABE)}
        return [
            (
                int(str(t[n["regel"]])),
                str(t[n["spalte"]]),
                cast("str | None", t[n["roh"]]),
                cast("float | None", t[n["wert"]]),
            )
            for t in self._herkunft.get(f"{rid}|{abschnitt}|{fach}", [])
            if t[n["quelle"]] not in WIE_GEDRUCKT and t[n["regel"]] is not None
        ]

    def kein_wert(self, rid: str, abschnitt: str, fach: str) -> str | None:
        g = self._kein_wert.get(f"{rid}|{abschnitt}|{fach}")
        if g is None:
            return None
        kennung, *args = g
        text = KEIN_WERT[str(kennung)]
        for i, a in enumerate(args):
            text = text.replace(f"{{{i}}}", esc(a))
        return text

    def quelle(self, rid: str, abschnitt: str) -> tuple[str, int, str, str] | None:
        """PDF-Name, Seite, Adresse der Datei und Adresse des RIS-Dokuments dieser Matrix."""
        m = self._matrizen.get(f"{rid}|{abschnitt}")
        if m is None:
            return None
        pdf, ris, datei = self._quellen[int(str(m[0]))]
        return str(pdf), int(str(m[1])), str(datei), str(ris)

    # --- Namen und Adressen ----------------------------------------------------------------------------------

    def stellen_plan(self, rid: str, fach: str) -> dict[str, object]:
        """Sachleistungsstellen 2030 dieses Fachs je Stellen-Zeile (gemeinsam, zusätzlich je Träger)."""
        s = self.stellen
        treffer = s[(s["Region_ID"] == rid) & (s["Abschnitt"] == "PLAN") & (s["Fach"] == fach)]
        return {str(z.Zeile_ID): z.Stellen for z in treffer.itertuples() if z.Zeile_ID in STELLEN_PLAN}

    def quellen_liste(self) -> list[list[object]]:
        """Je Verordnungs-PDF Dateiname, RIS-Adresse und Adresse der Datei (aus `quellen.csv` abgeleitet)."""
        return self._quellen

    def region(self, rid: str) -> dict[str, object]:
        return next(r for r in self.regionen if str(r["id"]) == rid)

    def pfad(self, r: dict[str, object]) -> str:
        return f"bl/{LAND_SLUG[str(r['land'])]}/" if r["ebene"] == "BL" else f"vr/{r['id']}/"

    def fach(self, fid: str) -> dict[str, object]:
        return next(f for f in self.faecher if str(f["id"]) == fid)

    def bezirke(self, rid: str) -> list[str]:
        """Bezirke der Region nach Bezirkskennzahl, wie in der Regionalen Gliederung des ÖSG: Alphabetisch stünde
        «Wien 10.» vor «Wien 2.». Die Namen bleiben wie in der Quelle."""
        z = self.regionen_csv[self.regionen_csv["VR"].astype(str) == rid]
        return z.sort_values("Bezirk")["Bezirk_Name"].astype(str).drop_duplicates().tolist()

    def vr_des_landes(self, land_name: str) -> list[str]:
        z = self.regionen_csv[self.regionen_csv["Bundesland"] == land_name]
        return sorted(set(z["VR"].astype(str)), key=int)

    def hoch(self, pfad: str) -> str:
        """Weg von dieser Seite zur Wurzel («../../» für «vr/41/»); ohne absolute Pfade läuft die Seite auch
        lokal und unter einem Unterordner wie auf GitHub Pages."""
        return "../" * len([t for t in pfad.strip("/").split("/") if t])

    def link(self, von: str, nach: str) -> str:
        """Relativer Link von einer Seite auf eine andere (beide als Pfad ab der Wurzel). Von der Startseite auf sich
        selbst «./»: Ein leeres `href` wäre zwar dieselbe Seite, sieht im HTML aber wie ein vergessener Link aus."""
        return f"{self.hoch(von)}{nach}" or "./"

    def stil(self, pfad: str) -> str:
        return f"{self.hoch(pfad)}lesefassung.css"


# --- Bausteine ------------------------------------------------------------------------------------------------

LAGE_KURZ = {"unter": "unterhalb", "im": "innerhalb", "über": "oberhalb"}
"""Lage in der Tabelle: ein Wort, das für sich steht («im» allein ist kein Deutsch), der Bezug im Spaltenkopf
(`LAGE_KOPF`). Ausgeschrieben bräche «unter dem Soll-Intervall» in jeder Zeile um. Weiterhin ein Wort, keine Farbe
(docs/WEB.md, «Wörter für das Soll-Intervall»)."""

LAGE_KOPF = "Lage zum Soll-Intervall, PLAN 2030"

TEILMENGEN_HINWEIS = (
    '<p class="t2">PUL und KFO stecken bereits in IM bzw. ZMK und haben zusätzlich ein eigenes Soll-Intervall; '
    "für eine Summe über alle Fächer beide weglassen.</p>"
)
"""Steht unter jeder Tabelle, die Fächer auflistet (docs/DATEN.md, Fallstrick 4)."""

ZUSCHNITT_ZEICHEN = "◆"
"""Zeichen an Zeilen, deren Zuschnitt vom Fach abweicht; aufgelöst in einer Zeile unter der Tabelle. Ohne diese
Angabe vergleicht man «Innere Medizin Tirol» mit «Innere Medizin Wien», wo einmal die Pulmologie drinsteckt."""


def num(x: object, stellen: int = 1) -> str:
    """Wie `darstellung.zahl`, aber für die Werte aus `data.json`, die als `object` ankommen."""
    if x is None or (isinstance(x, float) and x != x):
        return "–"
    return zahl(float(str(x)), stellen)


def _tausend(x: object) -> str:
    """Ganze Zahl mit Punkt als Tausendertrennzeichen, wie im deutschsprachigen Raum üblich."""
    if x is None:
        return "–"
    return f"{round(float(str(x))):,}".replace(",", ".")


def _vd(a: Aufbau, rid: str, abschnitt: str, f: dict[str, object]) -> str:
    """Versorgungsdichte einer Zelle wie auf der Seite (`darstellung.lesbar`): mit dem Soll-Intervall, damit sie
    gerundet nicht auf der Grenze landet, wenn sie außerhalb liegt."""
    x = a.wert(rid, abschnitt, str(f["id"]), 0)
    vd = None if x is None else float(str(x))
    return lesbar(vd, float(str(f["min"])), float(str(f["max"])))


def _aave(x: object) -> str:
    """ÄAVE (und Stellen) wie auf der Seite (`darstellung.lesbar`): genau 0 als «0»."""
    return lesbar(None if x is None else float(str(x)))


def _stellen(x: object) -> str:
    """Stellen aus der Tabelle Stellen; leer (NaN) als «–», sonst wie ÄAVE."""
    return "–" if x is None or pd.isna(x) else _aave(x)


def _zuschnitt_abweichend(zuschnitt: str | None, fach: str) -> bool:
    return bool(zuschnitt) and str(zuschnitt).strip() != fach


def _beschriftung(text: str) -> str:
    """`<caption>`: das Stück Metadatum, mit dem Extraktoren und Bildschirmleser eine Tabelle benennen. Ohne das
    steht die Überschrift nur daneben, und die Zuordnung muss erraten werden (docs/WEB.md, «Lesefassung»)."""
    return f"<caption>{text}</caption>"


def _zuschnitt_zeile(zuschnitte: list[str]) -> str:
    """Das Zeichen an den Zeilen auflösen, in einer Zeile unter der Tabelle – keine weitere Spalte voll Kürzel."""
    if not zuschnitte:
        return ""
    return (
        f'<p class="t2">{ZUSCHNITT_ZEICHEN} Im Zuschnitt des ÖSG gerechnet, nicht als Spalte der Matrix: '
        + "; ".join(esc(z) for z in zuschnitte)
        + ".</p>"
    )


def _tabelle_stellen(a: Aufbau, rid: str) -> str:
    """Sachleistungsstellen 2030 je Fach – nur PLAN, gemeinsam und zusätzlich je Träger."""
    s = a.stellen[(a.stellen["Region_ID"] == rid) & (a.stellen["Abschnitt"] == "PLAN")]
    if s.empty:
        return ""
    werte = {(r.Zeile_ID, r.Fach): r for r in s.itertuples()}
    # Eine Spalte «zusätzlich …», in der für jedes Fach 0 steht, sagt nur «keine»; das steht dann als Satz unter
    # der Tabelle, und die Tabelle passt am Handy ohne Scrollen. Die gemeinsamen Stellen bleiben immer.
    nur_null = [
        z
        for z in STELLEN_PLAN[1:]
        if all(pd.isna(r.Stellen) or float(r.Stellen) == 0 for (zid, _), r in werte.items() if zid == z)
    ]
    spalten = [z for z in STELLEN_PLAN if z not in nur_null]
    zeilen: list[str] = []
    zuschnitte: list[str] = []
    for f in a.faecher:
        fid = str(f["id"])
        if not any((z, fid) in werte for z in STELLEN_PLAN):
            continue
        g = werte.get(("slst_gemeinsam", fid))
        zellen = []
        for z in spalten:
            r = werte.get((z, fid))
            zellen.append(f'<td class="num">{_aave(r.Stellen) if r is not None else "–"}</td>')
        zuschnitt = None if g is None else str(g.Zuschnitt)
        mark = ZUSCHNITT_ZEICHEN if _zuschnitt_abweichend(zuschnitt, fid) else ""
        if mark and zuschnitt is not None and zuschnitt not in zuschnitte:
            zuschnitte.append(zuschnitt)
        zeilen.append(
            f'<tr><th scope="row">{esc(f["name"])} <span class="t2">({esc(fid)}{mark})</span></th>'
            + "".join(zellen)
            + "</tr>"
        )
    # Ohne die Obergrenze für vertragsärztliche Planstellen: Die Matrix druckt sie je Träger-Zeile, eine Spalte für
    # alle wäre eine eigene Rechnung, eine nur für die gemeinsamen Stellen missverständlich. Sie steht in der
    # Tabelle Stellen (`Max_VAEP_Stellen`; docs/WEB.md, «Lesefassung»).
    kopf = (
        '<thead><tr><th scope="col">Fach</th>'
        + "".join(f'<th scope="col" class="num">{esc(STELLEN_KOPF[z])}</th>' for z in spalten)
        + "</tr></thead>"
    )
    zusatz = " und zusätzliche Stellen einzelner Träger" if len(spalten) > 1 else ""
    titel = _beschriftung(
        f"Sachleistungsstellen im PLAN 2030 je Fach, {esc(a.region(rid)['name'])}: gemeinsame Stellen aller "
        f"Krankenversicherungsträger{zusatz}. Die vertragsärztlichen Planstellen des IST-Stands sind nicht "
        "enthalten – sie zählen etwas anderes."
    )
    traeger = {
        "slst_zus_oegk": "ÖGK (Österreichische Gesundheitskasse)",
        "slst_zus_svs": "SVS (Sozialversicherung der Selbständigen)",
        "slst_zus_bvaeb": "BVAEB (Versicherungsanstalt öffentlich Bediensteter, Eisenbahnen und Bergbau)",
    }
    # Ein Absatz zu den zusätzlichen Stellen: was sie sind, welche Träger gezeigt sind und welche nicht (lauter 0)
    gezeigt = [traeger[z] for z in spalten if z in traeger]
    teile = []
    if gezeigt:
        teile.append(f"{STELLEN_ZUSAMMEN} Gezeigt: {_und(gezeigt)}.")
    if nur_null:
        teile.append(
            f"Bei {_und([traeger[z] for z in nur_null])} sind in der Matrix für kein Fach zusätzliche Stellen "
            "eingetragen («0» oder «-»); "
            f"{'diese Spalte entfällt' if len(nur_null) == 1 else 'diese Spalten entfallen'}."
        )
    hinweise = [f"<p>{' '.join(teile)}</p>"] if teile else []
    wien = f" {STELLEN_WIEN}" if a.region(rid)["land"] == "Wien" else ""
    return (
        f'<div class="scroll"><table class="t">{titel}{kopf}<tbody>{"".join(zeilen)}</tbody></table></div>'
        f'<div class="lesehilfe"><p>{STELLEN_HILFE}{wien}</p>'
        + _zuschnitt_zeile(zuschnitte)
        + TEILMENGEN_HINWEIS
        + "".join(hinweise)
        + "</div>"
    )


def _kennungen(a: Aufbau, rid: str, fid: str) -> list[tuple[str, str]]:
    """Die Vorbehalte einer Zelle als (Kennung, fertiger Text); die Kennung, um Gemeinsames zu erkennen."""
    out = []
    for kennung, *args in a.vorbehalte_roh(rid, "PLAN", fid):
        _, text = VORBEHALTE[str(kennung)]
        for i, arg in enumerate(args):
            text = text.replace(f"{{{i}}}", esc(arg))
        out.append((str(kennung), text))
    return out


def _und(teile: list[str]) -> str:
    """«a, b und c» – damit die Sätze der Vorlagen nicht wie eine Aufzählung einer Maschine klingen."""
    if not teile:
        return ""
    return teile[0] if len(teile) == 1 else ", ".join(teile[:-1]) + " und " + teile[-1]


def _seite_link(a: Aufbau, pdf: str, seite: int) -> str:
    """«Seite 12: öffnen» in die Datei auf dem OGD-Dateiserver. Die Zahl steht auch als Text da, weil `#page=`
    eine Übereinkunft der PDF-Betrachter ist und kein Standard des Web."""
    for eintrag in a.quellen_liste():
        if str(eintrag[0]) == pdf:
            return f'Seite {seite}: <a href="{esc(eintrag[2])}#page={seite}" target="_blank" rel="noopener noreferrer">öffnen</a>'
    return f"Seite {seite}"


def _fussnoten(a: Aufbau, r: dict[str, object]) -> str:
    """Die Fußnoten der Matrix nur gezählt, mit Link auf die Seite im PDF – nicht als Liste (docs/WEB.md,
    «Fußnoten»). Wo ein Zeichen wie (2) im PDF hängt, steht nicht in `fussnoten.csv`; als Liste ohne Bezug wären die
    meisten nicht zuzuordnen (Vorlagetext, Vertragsdetails, «davon …»). Was die Werte betrifft («betrifft Werte»,
    «Methodenfrage»), steht als Vorbehalt bei der Tabelle oder unter «Offene Fragen»; das prüft
    tests/test_lesefassung.py für jede dieser Fußnoten."""
    f = a.fussnoten
    treffer = f[(f["Ebene"] == r["ebene"]) & (f["Region_ID"].astype(str) == str(r["id"]))]
    if treffer.empty:
        return ""
    n = len(treffer.drop_duplicates(["Zeichen", "Text"]))
    orte = treffer.drop_duplicates(["PDF", "Seite"]).sort_values("Seite", key=lambda s: s.astype(int))
    links = ", ".join(_seite_link(a, str(z.PDF), int(z.Seite)) for z in orte.itertuples())
    wort = "Fußnote" if n == 1 else "Fußnoten"
    # Der Verweis nur, wo das Verzeichnis eine Fußnote als wertrelevant führt. Sonst keine Aussage «keine ändert
    # etwas»: Auch «Teilmenge» und «Vorlage» sagen oft, was in einer Zahl steckt (spitalsambulant = ZAE).
    folge = (
        ' Was davon die Werte hier betrifft, steht in den Hinweisen unter der <a href="#vd">Tabelle '
        "Versorgungsdichte</a>."
        if treffer["Einordnung"].isin(MIT_VERWEIS).any()
        else ""
    )
    return f"<p>Die Verordnung druckt zu dieser Matrix {n} {wort} ({links}).{folge}</p>"


def _korrigiert(a: Aufbau, r: dict[str, object], regeln: int) -> str:
    """«18 Werte nach 4 dokumentierten Regeln korrigiert» – eine Regel kann viele Zellen betreffen."""
    zellen = a.long[(a.long["Region_ID"] == str(r["id"])) & (a.long["Quelle"] == "korrigiert")]
    if not len(zellen):
        return f"{regeln} dokumentierte {'Regel' if regeln == 1 else 'Regeln'} für diese Matrix"
    werte = "Wert" if len(zellen) == 1 else "Werte"
    return f"{len(zellen)} {werte} nach {regeln} dokumentierten {'Regel' if regeln == 1 else 'Regeln'} korrigiert"


def _korrekturen(a: Aufbau, r: dict[str, object]) -> str:
    """Die Korrekturregeln, die für diese Matrix gelten – wörtlich mit Art, Befund und Begründung. Region_ID «*» heißt
    «alle Matrizen der Ebene»: Eine Regel nur für die Landesmatrix gehört nicht auf die Seite einer Region."""
    k = a.regeln
    land = str(r["land"])
    treffer = k[
        ((k["Land"] == land) | (k["Land"] == "*"))
        & k["Ebene"].isin([str(r["ebene"]), "*"])
        & ((k["Region_ID"].astype(str) == str(r["id"])) | (k["Region_ID"] == "*"))
    ]
    if treffer.empty:
        return ""
    punkte = "".join(
        f"<li><b>{esc(z.Art)}</b> <code>{esc(z.Regel)}</code> "
        f'<span class="t2">(Befund {esc(z.Befund)}, {esc(z.Abschnitt)} {esc(z.Zeile_ID)}, Fach {esc(z.Fach)})</span>'
        f"<br>{esc(z.Begruendung)}</li>"
        for z in treffer.itertuples()
    )
    return (
        f"<details><summary>Woher kommt diese Zahl? {_korrigiert(a, r, len(treffer))}</summary>"
        '<p class="t2">Jede Abweichung vom PDF ist eine Regel mit Begründung, wörtlich aus <code>korrekturen.csv'
        "</code>. Der Rohtext des PDF bleibt in der veröffentlichten Tabelle erhalten.</p>"
        f"<ul>{punkte}</ul></details>"
    )


def _anker(ueberschrift: str) -> str:
    """Sprungmarke, wie GitHub sie aus einer Markdown-Überschrift bildet: klein, ohne Satzzeichen, Leerzeichen
    zu Bindestrichen. Dass sie stimmt, prüft ein Test gegen die Überschriften der Datei."""
    kern = re.sub(r"[^\w\s-]", "", ueberschrift.strip().lower(), flags=re.U)
    return re.sub(r"\s+", "-", kern)


def offene_fragen_ueberschrift(land_name: str) -> str | None:
    """Die Überschrift des Abschnitts in docs/offene_punkte.md für dieses Land, falls es einen gibt."""
    datei = web_dir().parent / "docs" / "offene_punkte.md"
    if not datei.is_file():
        return None
    for zeile in datei.read_text(encoding="utf-8").splitlines():
        if zeile.startswith("### ") and zeile[4:].startswith(land_name):
            return zeile[4:].strip()
    return None


def _offene_fragen(a: Aufbau, r: dict[str, object]) -> str:
    """Verweis auf die offenen Fragen zu dieser Verordnung – **ohne** sie hier zu wiederholen.

    Die Unsicherheit ist unsere, nicht die des Landes: «Hier lässt sich aus der Verordnung allein nicht
    entscheiden, wie ein Wert gemeint ist» (docs/offene_punkte.md). Auf einer Seite, die den Namen des Landes in
    der Überschrift trägt, wäre eine aufgezählte Frage ein Befund gegen das Land – und damit ein Urteil über die
    Fallstricke hinaus. Was eine Zahl wirklich betrifft, steht ohnehin als Vorbehalt oder Korrekturregel auf der
    Seite (docs/WEB.md, «Lesefassung»).
    """
    ueberschrift = offene_fragen_ueberschrift(str(r["land_name"]))
    if ueberschrift is None:
        return ""
    meta = a.daten["meta"]
    repo, version = str(meta["repo"]), str(meta["version"])  # type: ignore[index]
    ziel = f"{repo}/blob/{version}/docs/offene_punkte.md#{_anker(ueberschrift)}"
    return (
        "<details><summary>Offene Fragen zu dieser Verordnung</summary>"
        "<p>Bei einzelnen Werten lässt sich aus der Verordnung allein nicht entscheiden, wie sie gemeint sind. "
        "Wir haben uns für eine Lesart entschieden und sie dokumentiert; bestätigen kann sie nur das Land. "
        f'Nachzulesen im Datensatz: <a href="{esc(ziel)}" target="_blank" rel="noopener noreferrer">offene Punkte, '
        f"«{esc(ueberschrift)}»</a>.</p></details>"
    )


def _abweichungen(a: Aufbau, r: dict[str, object]) -> str:
    """Bekannte Abweichungen: Prüfungen, die hier bewusst nicht aufgehen, mit Grund."""
    w = a.abweichungen
    land = str(r["land"])
    treffer = w[(w["Land"] == land) & ((w["Region_ID"].astype(str) == str(r["id"])) | (w["Region_ID"] == "*"))]
    if treffer.empty:
        return ""
    punkte = "".join(
        f'<li><b>{esc(z.Check)}</b> <span class="t2">({esc(z.Abschnitt)} {esc(z.Zeile_ID)}, Fach {esc(z.Fach)})'
        f"</span><br>{esc(z.Grund)}</li>"
        for z in treffer.itertuples()
    )
    return (
        f"<details><summary>Bekannte Abweichungen ({len(treffer)})</summary>"
        '<p class="t2">Eine Prüfung, die hier nicht aufgeht, und warum sie so bleibt – wörtlich aus '
        "<code>bekannte_abweichungen.csv</code>.</p>"
        f"<ul>{punkte}</ul></details>"
    )


# --- Seiten ---------------------------------------------------------------------------------------------------


PERSON: dict[str, object] = {
    "@type": "Person",
    "@id": "https://loesungswerk.at/#max-plischke",
    "name": "Max Plischke",
    "honorificPrefix": "Priv.-Doz. Dr.",
    "url": "https://loesungswerk.at/max-plischke",
    "sameAs": "https://orcid.org/0000-0002-7410-2611",
}
"""Dieselbe Person mit derselben Kennung wie auf loesungswerk.at: So erkennt eine Suchmaschine beide Seiten als ein
Werk desselben Menschen. Ausgeschrieben, nicht nur als Kennung – über Seiten hinweg löst Google `@id` nicht auf."""

DATENSATZ_NAME = "RSG 2030 – Planungsmatrizen der Verordnungen"

RELEASE_DATEIEN = (
    ("RSG_2030_Versorgungsdichte.csv", "text/csv"),
    ("RSG_2030_Stellen.csv", "text/csv"),
    ("RSG_2030_Planungsmatrizen.csv", "text/csv"),
    ("RSG_2030_Planungsmatrizen.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
)
"""Downloads im `Dataset`; ein Test prüft, dass `.github/workflows/release.yml` jede davon ans Release hängt."""


def _ld(daten: dict[str, object]) -> str:
    """JSON-LD-Block. `</` maskiert, damit kein Text den Skriptblock schließen kann."""
    text = json.dumps(daten, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return f'<script type="application/ld+json">\n{text}\n</script>'


def _website(a: Aufbau) -> dict[str, object]:
    return {
        "@type": "WebSite",
        "@id": f"{a.basis}/#website",
        "url": f"{a.basis}/",
        "name": SEITENNAME,
        "alternateName": DATENSATZ_NAME,
        "inLanguage": "de-AT",
        "publisher": PERSON,
    }


def _webpage(a: Aufbau, s: Seite) -> str:
    """Jede Seite ist Teil der Website. Die Startseite beschreibt den Datensatz (`mainEntity`); die anderen Seiten
    zeigen einen Ausschnitt daraus (`isBasedOn`) – ihr Thema ist eine Region, ein Land oder ein Fach, nicht der ganze
    Datensatz (docs/WEB.md, «Strukturierte Daten»)."""
    dataset = {"@id": f"{a.basis}/{START}#dataset"}
    seite: dict[str, object] = {
        "@type": "WebPage",
        "@id": f"{a.basis}/{s.pfad}#webpage",
        "url": f"{a.basis}/{s.pfad}",
        "name": s.titel,
        "description": s.beschreibung,
        "inLanguage": "de-AT",
        "isPartOf": {"@id": f"{a.basis}/#website"},
        "license": "https://creativecommons.org/licenses/by/4.0/",
    }
    if s.pfad == START:
        seite["mainEntity"] = dataset
    else:
        seite["isBasedOn"] = dataset
    return _ld({"@context": "https://schema.org", "@graph": [seite, _website(a)]})


def _dataset(a: Aufbau) -> str:
    """Der einzige `Dataset`-Eintrag, für Google Dataset Search. Version, Datum und Downloads aus dem Release, das
    die Seiten zeigen – nichts davon von Hand gepflegt (docs/WEB.md, «Strukturierte Daten»)."""
    meta = a.daten["meta"]
    repo, version = str(meta["repo"]), str(meta["version"])  # type: ignore[index]
    rel = f"{repo}/releases/download/{version}"
    eintrag: dict[str, object] = {
        "@context": "https://schema.org",
        "@type": "Dataset",
        "@id": f"{a.basis}/{START}#dataset",
        "name": DATENSATZ_NAME,
        "description": (
            "Die Planungsmatrizen der Regionalen Strukturpläne Gesundheit 2030 aller neun österreichischen "
            "Bundesländer: ambulante ärztliche Kapazität in ÄAVE und Sachleistungsstellen je Bundesland, "
            "Versorgungsregion und Fach, IST und PLAN 2030, dazu Versorgungsdichte und Lage zum "
            "Versorgungsdichte-Soll-Intervall des ÖSG. Aus den Verordnungstexten im RIS erfasst, jede Zelle bis "
            "zur PDF-Seite nachvollziehbar."
        ),
        "url": f"{a.basis}/{START}",
        "sameAs": repo,
        "version": version,
        "license": "https://creativecommons.org/licenses/by/4.0/",
        "isAccessibleForFree": True,
        "inLanguage": "de-AT",
        "creator": PERSON,
        "spatialCoverage": "Österreich",
        "temporalCoverage": "2022/2030",
        "variableMeasured": [
            {
                "@type": "PropertyValue",
                "name": "Versorgungsdichte",
                "description": "Ambulante ärztliche Kapazität der Sachleistung je Fach, bezogen auf die Bevölkerung "
                "der Region",
                "unitText": "ÄAVE je 100.000 Einwohner:innen",
            },
            {
                "@type": "PropertyValue",
                "name": "Ambulante ärztliche Kapazität",
                "description": "IST (2022 oder 2023, je Bundesland) und PLAN 2030 je Bundesland, Versorgungsregion "
                "und Fach",
                "unitText": "ÄAVE",
            },
            {
                "@type": "PropertyValue",
                "name": "Lage zum Soll-Intervall des ÖSG",
                "description": "Unter, im oder über dem Versorgungsdichte-Soll-Intervall (VDmin–VDmax), mit "
                "Position im Intervall und Abstand in ÄAVE",
            },
            {
                "@type": "PropertyValue",
                "name": "Sachleistungsstellen",
                "description": "PLAN 2030, niedergelassener Bereich und Ambulatorien, gemeinsam und je "
                "Krankenversicherungsträger",
                "unitText": "Stellen",
            },
        ],
        "keywords": [
            "Regionaler Strukturplan Gesundheit",
            "RSG 2030",
            "Österreichischer Strukturplan Gesundheit",
            "Versorgungsdichte",
            "Sachleistungsstellen",
            "ambulante Versorgung",
            "Gesundheitsplanung",
            "Österreich",
        ],
        "distribution": [
            {"@type": "DataDownload", "name": name, "encodingFormat": typ, "contentUrl": f"{rel}/{name}"}
            for name, typ in RELEASE_DATEIEN
        ],
    }
    datum = release_datum()
    if datum:
        eintrag["datePublished"] = datum
    return _ld(eintrag)


def _abstand(z: Zelle | None) -> str:
    """ÄAVE-Abstand wie in der Tabelle: 0 im Intervall, sonst mit Vorzeichen. Rundet der Abstand auf 0,0, stehen
    zwei Nachkommastellen da – «−0,0» sähe aus wie ein Fehler, und «0» hieße «im Intervall»."""
    if z is None or z.aave_abstand is None:
        return "–"
    v = float(z.aave_abstand)
    return ("+" if v > 0 else "") + lesbar(v)


def _lage_zelle(z: Zelle | None) -> str:
    """Die Lage als Wort. «unter» und «über» sind die Auskunft und stehen kräftig, «im» ist der Normalfall und
    steht zurückhaltend – über die Schrift, nicht über eine Farbe: Das Wort trägt die Aussage."""
    if z is None or z.lage is None:
        return "<td>–</td>"
    wort = esc(LAGE_KURZ.get(str(z.lage), "–"))
    if z.lage == "im":
        return f'<td class="lage lage-im">{wort}</td>'
    return f'<td class="lage"><strong>{wort}</strong></td>'


def _quellenzeile(a: Aufbau, rid: str) -> str:
    """Verordnung, Seite und RIS – die Seitenzahl auch als Text, weil `#page=` kein Standard des Web ist."""
    q = a.quelle(rid, "PLAN") or a.quelle(rid, "IST")
    if q is None:
        return ""
    pdf, seite, datei, ris = q
    return (
        f'<p class="quelle">Verordnung: <span class="nb">{esc(pdf)}</span>, <b>Seite {seite}</b> · '
        f'<a href="{esc(datei)}#page={seite}" target="_blank" rel="noopener noreferrer">Seite {seite} öffnen</a> · '
        f'<a href="{esc(ris)}" target="_blank" rel="noopener noreferrer">Verordnung im RIS</a></p>'
    )


LESEHILFE = (
    "Die VD steht nicht in der Verordnung. Sie ist gerechnet: ÄAVE aus der Verordnung, geteilt durch die "
    "Wohnbevölkerung von Statistik Austria und ÖROK. Lage und Abstand folgen daraus mit dem Soll-Intervall des ÖSG. "
    "VD = ÄAVE je 100.000 Einwohner:innen; eine ÄAVE entspricht grundsätzlich einer durchschnittlich arbeitenden "
    "Kassenärztin bzw. einem Kassenarzt des Fachs. Gezählt ist nur die Sachleistung (Kassenvertrag, Ambulatorien, "
    "Spitalsambulanzen), ohne Wahlärzt:innen. Die Soll-Intervalle des ÖSG (dort VDmin–VDmax) zählen Wahlärzt:innen "
    "mit, die Werte hier nicht. Steht in der Tabelle <b>«unterhalb»</b>, kann das Fach mit Wahlärzt:innen trotzdem "
    "innerhalb liegen; steht <b>«oberhalb»</b>, liegt es mit Wahlärzt:innen erst recht oberhalb. Innerhalb des "
    "Intervalls macht der ÖSG keinen Unterschied."
)
"""Die eine Lesehilfe unter jeder Tabelle: dass die VD gerechnet ist – über der Tabelle steht nur die Verordnung, und
die hat keine VD-Zeile –, was VD und ÄAVE sind, der wichtigste Vorbehalt und was «unter» deshalb
heißt (docs/DATEN.md, Fallstricke 1 und 11, «Vergleich mit dem Soll-Intervall»). Steht direkt bei den Zahlen,
nicht in einem Kasten darüber – wer eine Tabelle zitiert, nimmt den Text darunter eher mit als einen Kasten weiter
oben."""


IST_HILFE = (
    "Das Soll-Intervall gilt für 2030; am IST-Wert gemessen zeigt es den Abstand zur Norm 2030, keine Verletzung im "
    "IST-Jahr."
)
"""Weil die VD IST in derselben Tabelle neben dem Soll-Intervall steht (docs/DATEN.md, Fallstrick 11)."""

ABSTAND_HILFE = (
    "Abstand zum Soll-Intervall: so viele ÄAVE Sachleistung fehlen im PLAN 2030 bis zur Untergrenze (−) oder liegen "
    "über der Obergrenze (+); 0 heißt im Intervall."
)
"""Unter der ÄAVE-Tabelle: der Abstand ist in ÄAVE angegeben und steht bei seiner Einheit (docs/DATEN.md,
«Vergleich mit dem Soll-Intervall»)."""

WIE_GEDRUCKT = frozenset({"PDF", "manuell"})
"""`Quelle` einer Zelle, die so im PDF steht: ausgelesen oder von Hand aus dem Seitenbild abgeschrieben. Alles andere
(Korrekturregel, Ableitung) steht so nicht dort."""

NICHT_GEDRUCKT_ZEICHEN = "†"
"""Zeichen an einem ÄAVE-Wert, der einer Korrekturregel folgt; aufgelöst in einer Zeile unter der Tabelle. Das
Dashboard sagt an derselben Stelle «steht so nicht im PDF» (`QUELLE` in `app.js`)."""

AAVE_INDEX = (
    "Die ÄAVE dahinter kommen aus den Verordnungen. "
    f'<span class="nb">{NICHT_GEDRUCKT_ZEICHEN} Die</span> ÄAVE dieses Werts folgen einer Korrekturregel und stehen '
    "so nicht in der Zeile «insgesamt» der Verordnung; Regel und Begründung stehen auf der Seite der Region."
)
"""Auf der Startseite: Ihre Tabelle zeigt keine ÄAVE, aber VD, Lage und Abstand sind daraus gerechnet – das Zeichen
steht deshalb an der VD (docs/WEB.md, «Tabelle ÄAVE»)."""


def _zeichen(gilt: bool) -> str:
    return f'<span class="zeichen">{NICHT_GEDRUCKT_ZEICHEN}</span>' if gilt else ""


def _begruendungen(a: Aufbau, rid: str, faecher: list[str], ganz: dict[str, bool]) -> str:
    """Unter der ÄAVE-Tabelle einer Region: zu jedem gekennzeichneten Wert, was gedruckt ist und warum hier etwas
    anderes steht – die Begründung wörtlich aus `korrekturen.csv`, je Regel einmal. Sonst stünde das Zeichen an der
    Zahl, die Erklärung aber zugeklappt zwischen allen Regeln der Matrix (docs/WEB.md, «Tabelle ÄAVE»).

    Genannt ist die Spalte der Matrix und, wo sie in eine andere Zeile der Tabelle eingeht, auch diese («KFO (auch
    in ZMK enthalten)») – sonst stünde das Zeichen bei ZMK und die Erklärung spräche nur von KFO. `ganz`: in welchem
    Abschnitt das Zeichen im Spaltenkopf steht; gilt eine Regel dort für jeden Wert, heißt es «alle Werte».
    """
    regeln = cast("list[list[object]]", a.daten["regeln"])
    # Regel → Abschnitt → Matrixspalte → (Text wie gedruckt, Wert, Zeilen der Tabelle, in die sie eingeht)
    je_regel: dict[int, dict[str, dict[str, tuple[str | None, float | None, list[str]]]]] = {}
    gezeigt = {ab: [fid for fid in faecher if a.wert(rid, ab, fid, 1) is not None] for ab in ("IST", "PLAN")}
    for ab in ("IST", "PLAN"):
        for fid in gezeigt[ab]:
            for regel, spalte, roh, wert in a.korrigierte_teile(rid, ab, fid):
                je_regel.setdefault(regel, {}).setdefault(ab, {}).setdefault(spalte, (roh, wert, []))[2].append(fid)

    def nennung(spalte: str, roh: str | None, wert: float | None, zeilen: list[str]) -> str:
        zusaetze = []
        # Was gedruckt ist, nur wo es vom Wert abweicht: Eine leere Zelle nennt die Begründung selbst, und «-» neben
        # 0 ist keine Abweichung (Zellbedeutung, docs/DATEN.md)
        if not (roh is None or wert is None or roh == zahl_exakt(wert) or (roh == "-" and wert == 0)):
            zusaetze.append(f"gedruckt «{roh}», hier {zahl_exakt(wert)}")
        andere = [z for z in zeilen if z != spalte]
        if andere:
            zusaetze.append(f"{'auch ' if spalte in zeilen else ''}in {_und(andere)} enthalten")
        return f"{spalte} ({'; '.join(zusaetze)})" if zusaetze else spalte

    jahre = {"IST": f"IST {a.wert(rid, 'IST', 'AM', 3)}", "PLAN": "PLAN 2030"}
    punkte = []
    for regel, je_abschnitt in je_regel.items():
        listen = {}
        for ab, spalten in je_abschnitt.items():
            betroffen = {z for _, _, zeilen in spalten.values() for z in zeilen}
            # «alle Werte» nur, wenn diese Regel wirklich jeden Wert der Spalte trifft – nicht schon, weil das Zeichen
            # im Spaltenkopf steht: Dort könnte eine zweite Regel nur ein Fach betreffen
            if ganz[ab] and betroffen == set(gezeigt[ab]):
                listen[jahre[ab]] = ["alle Werte"]
            else:
                listen[jahre[ab]] = [nennung(spalte, *angaben) for spalte, angaben in spalten.items()]
        erste = next(iter(listen.values()))
        if all(x == erste for x in listen.values()):  # dieselben Spalten in IST und PLAN: einmal nennen
            wo = f"{' und '.join(listen)}, {', '.join(erste)}"
        else:
            wo = "; ".join(f"{jahr}, {', '.join(spalten)}" for jahr, spalten in listen.items())
        punkte.append(f"<li><sup>{NICHT_GEDRUCKT_ZEICHEN}</sup> <b>{esc(wo)}:</b> {esc(regeln[regel][2])}</li>")
    return f'<ul class="vorbehalte korrigiert">{"".join(punkte)}</ul>' if punkte else ""


def zahl_exakt(wert: float | None) -> str:
    """Ein Wert der Tabelle ohne Runden, mit Komma und mindestens einer Nachkommastelle, wie die Matrizen ÄAVE
    drucken und wie die Herkunft im Dashboard (`nfExakt` in `app.js`) – zum Vergleich mit dem Text im PDF."""
    if wert is None:
        return ""
    text = f"{wert:.10g}"
    return (text if "." in text else f"{text}.0").replace(".", ",")


def _aave_gedruckt(marken: list[bool], wo: str, spalte: bool = False) -> str:
    """Der Satz unter einer ÄAVE-Tabelle, der sagt, welche Werte so in der Verordnung stehen – an die Daten gebunden:
    «Die ÄAVE stehen so in der Verordnung» nur, wo das für jeden gezeigten Wert stimmt (`marken`: je gezeigtem
    Wert, ob er einer Korrekturregel folgt). `wo` nennt, wo Regel und Begründung stehen."""
    gedruckt = (
        "ÄAVE stehen so in der Verordnung – bei den Ländern, die in SVE planen, als ÄAVE-Äquivalente –, die Fächer "
        "zugeschnitten wie in der Tabelle darüber."
    )
    if not any(marken):
        return f"Die {gedruckt}"
    kopf = " Im Spaltenkopf gilt das Zeichen für jeden Wert der Spalte." if spalte else ""
    hinweis = (
        f'<span class="nb">{NICHT_GEDRUCKT_ZEICHEN} Folgt</span> einer Korrekturregel und steht so nicht in der Zeile '
        f"«insgesamt» der Verordnung; Regel und Begründung {wo}.{kopf}"
    )
    if all(marken):
        return f"Die Fächer sind zugeschnitten wie in der Tabelle darüber. {hinweis}"
    return f"Die übrigen {gedruckt} {hinweis}"


STELLEN_HILFE = (
    "Sachleistungsstellen sind Planstellen für Vertragsärzt:innen und geplante ärztliche Vollzeitäquivalente in "
    "Ambulatorien; Niederösterreich nennt sie «Kassenstellen». Sie planen nur den niedergelassenen Bereich und die "
    "Ambulatorien, nicht die Spitalsambulanzen – mit den ÄAVE der Versorgungsdichte deshalb nicht gegeneinander "
    "rechnen. Die Fächer sind wie dort zugeschnitten, nur AM ohne die ZAE, die spitalsambulant sind."
)
"""Unter jeder Stellen-Tabelle. Sachleistung (ÄAVE, mit Spitalsambulanzen) und Sachleistungsstellen (extramural)
sind «nicht zu verwechseln» (docs/METHODIK.md, «Begriffe»; Tabellenband S.232); AM ohne ZAE: docs/DATEN.md,
Tabelle Stellen. Deshalb eine eigene Tabelle und keine Spalte neben den ÄAVE."""

STELLEN_ZUSAMMEN = (
    "Zusätzliche Stellen stehen nur den Versicherten eines Trägers offen. Anders als die IST-Planstellen sind "
    "gemeinsame und zusätzliche Sachleistungsstellen verschiedene Stellen; zusammen ergeben sie alle geplanten Stellen."
)
"""docs/DATEN.md, Tabelle Stellen («IST nicht addieren, PLAN schon»). Die Summe selbst steht noch in keiner Datei
(docs/offene_punkte.md, «alle Sachleistungsstellen als eigene Zeile»)."""

STELLEN_WIEN = (
    "Wien bewertet zusätzliche Sachleistungsstellen nach ihrer Versorgungswirksamkeit (Textteil S.19); eine Wiener "
    "Sachleistungsstelle ist nicht unbedingt eine Stelle im Sinn einer Planstelle."
)
"""Nur auf Seiten mit Wiener Stellen (docs/DATEN.md, «Stellen lesen»; docs/METHODIK.md, «Stellen»)."""


def _vorbehalte_je_zeile(zeilen: list[tuple[str, list[tuple[str, str]]]]) -> tuple[dict[str, str], str]:
    """Vorbehalte einer Tabelle: jeder **einmal**, unter der Tabelle; an den Zeilen, für die er gilt, eine Zahl.

    `zeilen` ist je Tabellenzeile (Schlüssel, [(Kennung, fertiger Text)]). Was für **jede** Zeile gilt (z. B.
    «ohne Patientenströme» auf einer Regionsseite), steht ohne Zahl; der Rest nummeriert in der Reihenfolge des
    ersten Auftretens. «Teil von» bleibt weg: Das sagt der Satz zu PUL und KFO, der unter jeder Tabelle steht.
    Gleiche Kennung mit anderem Text (SVE: «Burgenland plant …», «Kärnten plant …») sind verschiedene Vorbehalte.
    """
    je_zeile = {k: [t for kennung, t in v if kennung != "teil_von"] for k, v in zeilen}
    mengen = [set(v) for v in je_zeile.values()]
    gemeinsam = set.intersection(*mengen) if mengen else set()
    reihenfolge: list[str] = []
    for v in je_zeile.values():
        for t in v:
            if t not in gemeinsam and t not in reihenfolge:
                reihenfolge.append(t)
    nummer = {t: i for i, t in enumerate(reihenfolge, start=1)}
    zeichen = {k: "".join(f"<sup>{nummer[t]}</sup>" for t in v if t in nummer) for k, v in je_zeile.items()}
    erste = next(iter(je_zeile.values()), [])
    punkte = [f"<li>{t}</li>" for t in erste if t in gemeinsam]
    punkte += [f"<li><sup>{nummer[t]}</sup> {t}</li>" for t in reihenfolge]
    return zeichen, (f'<ul class="vorbehalte">{"".join(punkte)}</ul>' if punkte else "")


def _ohne_wert(fehlen: list[str]) -> str:
    return f'<p class="t2">Ohne Wert in dieser Matrix: {" ".join(fehlen)}</p>' if fehlen else ""


def _tabelle_region(a: Aufbau, rid: str, titel: str) -> str:
    """Die erste Tabelle einer Region: Versorgungsdichte im IST und im PLAN 2030, Soll-Intervall, Lage.

    Eine Einheit je Tabelle: hier nur die VD (ÄAVE je 100.000), darunter die ÄAVE selbst mit dem Abstand zum
    Soll-Intervall (`_tabelle_aave_region`), dann die Stellen. IST und PLAN nebeneinander, damit man eine
    Veränderung sieht, ohne eine Differenz zu rechnen: beide Werte stehen so in der Tabelle Versorgungsdichte. Die
    heiklen Fälle an der Grenze trägt die Zahl am Fach («weniger als 1 ÄAVE vom Intervall entfernt»), so bleibt die
    Lage nicht allein stehen (docs/DATEN.md, «Vergleich mit dem Soll-Intervall»).
    """
    zuschnitte, fehlen, roh = [], [], []
    faecher = []
    for f in a.faecher:
        fid = str(f["id"])
        p = a.zelle(rid, "PLAN", fid)
        if p is None and a.zelle(rid, "IST", fid) is None:
            grund = a.kein_wert(rid, "PLAN", fid)
            fehlen.append(f"<b>{esc(fid)}</b> {esc(f['name'])}: {grund or 'kein Wert in dieser Matrix.'}")
            continue
        faecher.append(f)
        roh.append((fid, _kennungen(a, rid, fid)))
    zeichen, vorbehalte = _vorbehalte_je_zeile(roh)
    jahr = esc(a.wert(rid, "IST", "AM", 3))
    zeilen = []
    for f in faecher:
        fid = str(f["id"])
        p = a.zelle(rid, "PLAN", fid)
        mark = ZUSCHNITT_ZEICHEN if _zuschnitt_abweichend(p.zuschnitt if p else None, fid) else ""
        if mark and p is not None and str(p.zuschnitt) not in zuschnitte:
            zuschnitte.append(str(p.zuschnitt))
        zeilen.append(
            f'<tr><th scope="row">{esc(f["name"])} <span class="t2">({esc(fid)}{mark})</span>{zeichen[fid]}</th>'
            f'<td class="num">{_vd(a, rid, "IST", f)}</td>'
            f'<td class="num">{_vd(a, rid, "PLAN", f)}</td>'
            f'<td class="num">{num(f["min"])}–{num(f["max"])}</td>'
            f"{_lage_zelle(p)}</tr>"
        )
    n = '<th scope="col" class="num">'
    kopf = (
        f'<thead><tr><th scope="col">Fach</th>{n}VD IST {jahr}</th>{n}VD PLAN 2030</th>{n}Soll-Intervall</th>'
        f'<th scope="col" class="lage-kopf">{LAGE_KOPF}</th></tr></thead>'
    )
    tabelle = (
        f'<div class="scroll"><table class="t">{_beschriftung(titel)}{kopf}<tbody>{"".join(zeilen)}</tbody>'
        "</table></div>"
    )
    return (
        tabelle
        + f'<div class="lesehilfe"><p>{LESEHILFE} {IST_HILFE}</p>'
        + vorbehalte
        + _zuschnitt_zeile(zuschnitte)
        + TEILMENGEN_HINWEIS
        + _ohne_wert(fehlen)
        + "</div>"
    )


def _tabelle_aave_region(a: Aufbau, rid: str) -> str:
    """Die zweite Tabelle einer Region: die ÄAVE im IST und im PLAN 2030 und der Abstand zum Soll-Intervall.

    Die ÄAVE kommen aus der Verordnung – wer «Seite … öffnen» klickt, findet sie dort; wo ein Wert einer
    Korrekturregel folgt und so nicht gedruckt ist, trägt er ein Zeichen (`NICHT_GEDRUCKT_ZEICHEN`). Der Abstand ist
    in ÄAVE angegeben und steht deshalb hier, bei seiner Einheit. Alle Werte aus der Tabelle Versorgungsdichte.
    """
    name = esc(a.region(rid)["name"])
    jahr = esc(a.wert(rid, "IST", "AM", 3))
    faecher = [
        str(f["id"])
        for f in a.faecher
        if a.zelle(rid, "PLAN", str(f["id"])) is not None or a.zelle(rid, "IST", str(f["id"])) is not None
    ]
    # Welche gezeigten Werte so nicht gedruckt sind. Gilt das für eine ganze Spalte (Wien: die Zeile «PLAN ÄAVE
    # insgesamt» ist im PDF leer), steht das Zeichen einmal im Spaltenkopf statt an jedem Wert.
    marken = {
        ab: {fid: a.nicht_wie_gedruckt(rid, ab, fid) for fid in faecher if a.wert(rid, ab, fid, 1) is not None}
        for ab in ("IST", "PLAN")
    }
    ganz = {ab: len(m) > 1 and all(m.values()) for ab, m in marken.items()}
    zeilen = []
    for f in a.faecher:
        fid = str(f["id"])
        if fid not in faecher:
            continue
        p = a.zelle(rid, "PLAN", fid)
        mark = ZUSCHNITT_ZEICHEN if _zuschnitt_abweichend(p.zuschnitt if p else None, fid) else ""
        ist, plan = (_zeichen(marken[ab].get(fid, False) and not ganz[ab]) for ab in ("IST", "PLAN"))
        zeilen.append(
            f'<tr><th scope="row">{esc(f["name"])} <span class="t2">({esc(fid)}{mark})</span></th>'
            f'<td class="num">{_aave(a.wert(rid, "IST", fid, 1))}{ist}</td>'
            f'<td class="num">{_aave(a.wert(rid, "PLAN", fid, 1))}{plan}</td>'
            f'<td class="num">{_abstand(p)}</td></tr>'
        )
    alle = [m for ab in marken.values() for m in ab.values()]
    gedruckt = _aave_gedruckt(
        alle, 'stehen darunter, alle Regeln dieser Matrix unter <a href="#herkunft">Herkunft</a>', any(ganz.values())
    )
    n = '<th scope="col" class="num">'
    titel = _beschriftung(
        f"{name}: ÄAVE der Sachleistung je Fach im IST {jahr} und im PLAN 2030, Abstand zum Soll-Intervall"
    )
    return (
        f'<div class="scroll"><table class="t">{titel}<thead><tr><th scope="col">Fach</th>{n}ÄAVE IST {jahr}'
        f"{_zeichen(ganz['IST'])}</th>{n}ÄAVE PLAN 2030{_zeichen(ganz['PLAN'])}</th>"
        f"{n}Abstand PLAN 2030 zum Soll-Intervall (ÄAVE)</th></tr></thead>"
        f"<tbody>{''.join(zeilen)}</tbody></table></div>"
        f'<div class="lesehilfe"><p>{ABSTAND_HILFE} {gedruckt}</p>{_begruendungen(a, rid, faecher, ganz)}</div>'
    )


def seite_fach(a: Aufbau, f: dict[str, object]) -> Seite:
    """Ein Fach über alle Versorgungsregionen – dieselben drei Tabellen wie auf der Seite einer Region, gekippt.
    Kein Ranking, keine Österreich-Zahl."""
    fid, name = str(f["id"]), str(f["name"])
    regionen, ohne, roh = [], [], []
    for r in a.regionen:
        if r["ebene"] != "VR":
            continue
        rid = str(r["id"])
        if a.zelle(rid, "PLAN", fid) is None and a.zelle(rid, "IST", fid) is None:
            ohne.append(f"{esc(rid)} {esc(r['name'])}")
            continue
        regionen.append(r)
        roh.append((rid, _kennungen(a, rid, fid)))
    zeichen, vorbehalte = _vorbehalte_je_zeile(roh)
    hoch = a.hoch(f"fach/{fid}/")
    vd_zeilen, aave_zeilen, stellen_zeilen = [], [], []
    marken: list[bool] = []
    stellen_je_region: dict[str, dict[str, object]] = {}
    jahre: dict[str, list[str]] = {}
    for r in regionen:
        rid = str(r["id"])
        p = a.zelle(rid, "PLAN", fid)
        jahr = str(a.wert(rid, "IST", fid, 3))
        land = str(r["land_name"])
        if land not in jahre.setdefault(jahr, []):
            jahre[jahr].append(land)
        vd_zeilen.append(
            f'<tr><th scope="row"><a href="{hoch}vr/{esc(rid)}/">{esc(rid)} {esc(r["name"])}</a>{zeichen[rid]}</th>'
            f"<td>{esc(land)}</td>"
            f'<td class="num">{_vd(a, rid, "IST", f)}</td>'
            f'<td class="num">{_vd(a, rid, "PLAN", f)}</td>'
            f"{_lage_zelle(p)}</tr>"
        )
        ist, plan = (
            a.wert(rid, ab, fid, 1) is not None and a.nicht_wie_gedruckt(rid, ab, fid) for ab in ("IST", "PLAN")
        )
        marken += [ist, plan]
        aave_zeilen.append(
            f'<tr><th scope="row">{esc(rid)} {esc(r["name"])}</th>'
            f'<td class="num">{_aave(a.wert(rid, "IST", fid, 1))}{_zeichen(ist)}</td>'
            f'<td class="num">{_aave(a.wert(rid, "PLAN", fid, 1))}{_zeichen(plan)}</td>'
            f'<td class="num">{_abstand(p)}</td></tr>'
        )
        stellen_je_region[rid] = a.stellen_plan(rid, fid)
    # Wie auf der Seite einer Region: gemeinsame und zusätzliche Stellen je Träger. Im PLAN sind das verschiedene
    # Stellen (docs/DATEN.md, Tabelle Stellen) – nur die gemeinsamen zu zeigen, verzerrte den Vergleich der Regionen
    # dort, wo ein Land viele trägerspezifische Stellen plant. Eine Spalte mit lauter 0 (ÖGK) entfällt.
    spalten = [
        z
        for z in STELLEN_PLAN
        if z == "slst_gemeinsam"
        or any(not pd.isna(w.get(z)) and float(str(w.get(z) or 0)) != 0 for w in stellen_je_region.values())
    ]
    for r in regionen:
        rid = str(r["id"])
        w = stellen_je_region[rid]
        stellen_zeilen.append(
            f'<tr><th scope="row">{esc(rid)} {esc(r["name"])}</th>'
            + "".join(f'<td class="num">{_stellen(w.get(z))}</td>' for z in spalten)
            + "</tr>"
        )
    stellen_kopf = "".join(f'<th scope="col" class="num">{esc(STELLEN_KOPF[z])}</th>' for z in spalten)
    ist_jahre = "; ".join(f"{esc(j)} in {_und([esc(x) for x in jahre[j]])}" for j in sorted(jahre))
    ist_kopf = esc("/".join(sorted(j for j in jahre if j.isdigit())))
    teil = (
        f'Teil von <a href="{hoch}fach/{esc(f["teil_von"])}/">{esc(f["teil_von"])}</a>, mit eigenem Soll-Intervall '
        "(nicht addieren)"
        if f["teil_von"]
        else ""
    )
    soll = (
        f'Soll-Intervall des ÖSG <b class="num">{num(f["min"])} bis {num(f["max"])}</b> ÄAVE je 100.000 '
        f'Einwohner:innen (<a href="{esc(oesg_textband_url(RICHTWERTE_SEITE))}" target="_blank" '
        f'rel="noopener noreferrer">ÖSG-Textband S.{RICHTWERTE_SEITE}</a>)'
    )
    n = '<th scope="col" class="num">'
    b_vd = (
        f"{esc(name)} ({esc(fid)}): Versorgungsdichte der Sachleistung je Versorgungsregion im IST und im PLAN 2030, "
        "Lage zum Soll-Intervall des ÖSG"
    )
    b_aave = f"{esc(name)} ({esc(fid)}): ÄAVE der Sachleistung je Versorgungsregion, Abstand zum Soll-Intervall"
    b_stellen = (
        f"{esc(name)} ({esc(fid)}): Sachleistungsstellen im PLAN 2030 je Versorgungsregion, gemeinsame aller Träger "
        "und zusätzliche einzelner Träger"
    )
    lage_kopf = f'<th scope="col" class="lage-kopf">{LAGE_KOPF}</th>'
    rumpf = f"""<h1>{esc(name)} ({esc(fid)})</h1>
{_kopfzeile([soll, teil])}
<h2 id="vd">Versorgungsdichte: {esc(name)}</h2>
<div class="scroll"><table class="t">{_beschriftung(b_vd)}<thead><tr><th scope="col">Versorgungsregion</th>
<th scope="col">Bundesland</th>{n}VD IST {ist_kopf}</th>{n}VD PLAN 2030</th>{lage_kopf}</tr></thead>
<tbody>{"".join(vd_zeilen)}</tbody></table></div>
<div class="lesehilfe"><p>{LESEHILFE} {IST_HILFE} IST-Jahr: {ist_jahre}. Keine Summe und kein Österreich-Wert:
Der ÖSG misst je Versorgungsregion.</p>
{vorbehalte}
{f'<p class="t2">Ohne Wert in der Matrix: {", ".join(ohne)}.</p>' if ohne else ""}</div>
<h2 id="aave">ÄAVE: {esc(name)}</h2>
<div class="scroll"><table class="t">{_beschriftung(b_aave)}<thead><tr><th scope="col">Versorgungsregion</th>
{n}ÄAVE IST {ist_kopf}</th>{n}ÄAVE PLAN 2030</th>{n}Abstand PLAN 2030 zum Soll-Intervall (ÄAVE)</th></tr></thead>
<tbody>{"".join(aave_zeilen)}</tbody></table></div>
<div class="lesehilfe"><p>{ABSTAND_HILFE} {_aave_gedruckt(marken, "stehen auf der Seite der Region")}</p></div>
<h2 id="stellen">Sachleistungsstellen PLAN 2030: {esc(name)}</h2>
<div class="scroll"><table class="t">{_beschriftung(b_stellen)}
<thead><tr><th scope="col">Versorgungsregion</th>{stellen_kopf}</tr></thead>
<tbody>{"".join(stellen_zeilen)}</tbody></table></div>
<div class="lesehilfe"><p>{STELLEN_HILFE} {STELLEN_ZUSAMMEN} {STELLEN_WIEN}</p>
{TEILMENGEN_HINWEIS}</div>"""
    titel = f"Versorgungsdichte und Planstellen {name} 2030 | {SEITENNAME}"
    beschreibung = (
        f"{name} ({fid}) in allen 32 Versorgungsregionen: Versorgungsdichte 2030 im Vergleich zum "
        f"Soll-Intervall des ÖSG ({num(f['min'])}–{num(f['max'])} ÄAVE je 100.000)."
    )
    pfadleiste = (("RSG 2030", START), ("Fächer", f"{START}#faecher"), (name, None))
    return Seite(f"fach/{fid}/", titel, beschreibung, rumpf, f"?fach={fid}", pfadleiste, thema=name)


def _urheber(a: Aufbau) -> str:
    """Fußzeile, dieselbe wie im Dashboard (`darstellung.fusszeile`). Die ORCID steht in den strukturierten Daten
    (`creator`), nicht sichtbar auf jeder Seite; die Methode einmal auf der Startseite."""
    meta = a.daten["meta"]
    return fusszeile(str(meta["repo"]), str(meta["version"]), str(meta["commit"]))  # type: ignore[index]


def _kopfzeile(teile: list[str]) -> str:
    """Die Eckdaten in einer Zeile unter der Überschrift, getrennt durch Punkte."""
    return f'<p class="eckdaten">{" · ".join(t for t in teile if t)}</p>'


def seite_region(a: Aufbau, r: dict[str, object]) -> Seite:
    """Eine Versorgungsregion oder ein Bundesland: Eckdaten, Quelle, die Tabelle mit ihren Vorbehalten, dann zum
    Aufklappen der Apparat (docs/WEB.md, «Lesefassung»)."""
    rid, ebene = str(r["id"]), str(r["ebene"])
    name = str(r["name"])
    nummer = f" (VR {rid})" if ebene == "VR" else ""
    titel = f"Versorgungsdichte und Planstellen {name}{nummer} 2030 | {SEITENNAME}"
    jahr_ist = a.wert(rid, "IST", "AM", 3)
    bev_ist, bev_plan = a.wert(rid, "IST", "AM", 2), a.wert(rid, "PLAN", "AM", 2)
    hoch = a.hoch(a.pfad(r))
    land_pfad = f"bl/{LAND_SLUG[str(r['land'])]}/"
    # Dass die VR-Zahl geschätzt ist, muss dastehen; wie sie geschätzt ist, steht in der Methodik
    geschaetzt = " (für die Region geschätzt)" if ebene == "VR" else ""
    bevoelkerung = (
        f"Wohnbevölkerung {_tausend(bev_plan)} zum 1.1.2030{geschaetzt}, {_tausend(bev_ist)} am 1.1.{esc(jahr_ist)}"
    )
    if ebene == "VR":
        bezirke = a.bezirke(rid)
        eck = [
            f'<a href="{hoch}{land_pfad}">{esc(r["land_name"])}</a>',
            f"{'Bezirk' if len(bezirke) == 1 else 'Bezirke'} {esc(', '.join(bezirke))} "
            "(geplant wird je Versorgungsregion, nicht je Bezirk)",
            bevoelkerung,
        ]
        pfadleiste: tuple[tuple[str, str | None], ...] = (
            ("RSG 2030", START),
            (str(r["land_name"]), land_pfad),
            (name, None),
        )
        weiter = [
            f'<a href="{hoch}vr/{v}/">{esc(a.region(v)["name"])}</a>'
            for v in a.vr_des_landes(str(r["land_name"]))
            if v != rid
        ]
        # Oben bei den Eckdaten, nicht am Ende: Dort sucht man es, wenn man zwischen Regionen wechseln will
        verweis = (
            f'<p class="eckdaten">Weitere Regionen in {esc(r["land_name"])}: {" · ".join(weiter)}</p>' if weiter else ""
        )
    else:
        vr = a.vr_des_landes(str(r["land_name"]))
        liste = ", ".join(f'<a href="{hoch}vr/{v}/">{esc(a.region(v)["name"])}</a>' for v in vr)
        eck = [f"Bundesland mit {len(vr)} Versorgungsregionen: {liste}", bevoelkerung]
        pfadleiste = (("RSG 2030", START), (name, None))
        verweis = ""
    beschriftung = (
        f"{esc(name)}{esc(nummer)}: Versorgungsdichte der Sachleistung je Fach im IST und im PLAN 2030, Lage zum "
        "Soll-Intervall des ÖSG"
    )
    rumpf = f"""<h1>{esc(name)}{esc(nummer)}</h1>
{_kopfzeile(eck)}
{verweis}
{_quellenzeile(a, rid)}
<h2 id="vd">Versorgungsdichte: {esc(name)}</h2>
{_tabelle_region(a, rid, beschriftung)}
<h2 id="aave">ÄAVE: {esc(name)}</h2>
{_tabelle_aave_region(a, rid)}
<h2 id="stellen">Sachleistungsstellen PLAN 2030: {esc(name)}</h2>
{_tabelle_stellen(a, rid)}
<h2 id="herkunft">Herkunft</h2>
{_fussnoten(a, r)}
{_korrekturen(a, r)}
{_abweichungen(a, r)}
{_offene_fragen(a, r)}"""
    beschreibung = (
        f"Sachleistungsstellen und ÄAVE aus der Verordnung zum RSG 2030, daraus gerechnet die Versorgungsdichte 2030 "
        f"für {name}{nummer} je Fach, verglichen mit dem Versorgungsdichte-Soll-Intervall des ÖSG."
    )
    return Seite(a.pfad(r), titel, beschreibung, rumpf, f"?region={r['slug']}", pfadleiste, thema=f"{name}{nummer}")


def _pfadleiste(a: Aufbau, s: Seite) -> tuple[str, str]:
    """Brotkrumen als Navigation und als `BreadcrumbList`: wo die Seite steht, und ein Klick zum Land."""
    if not s.pfadleiste:
        return "", ""
    punkte, glieder = [], []
    for i, (name, ziel) in enumerate(s.pfadleiste, start=1):
        if ziel is None:
            punkte.append(f'<li aria-current="page">{esc(name)}</li>')
            ziel = s.pfad
        else:
            punkte.append(f'<li><a href="{esc(a.link(s.pfad, ziel))}">{esc(name)}</a></li>')
        glieder.append({"@type": "ListItem", "position": i, "name": name, "item": f"{a.basis}/{ziel}"})
    nav = f'<nav class="pfad" aria-label="Pfad"><ol>{"".join(punkte)}</ol></nav>'
    ld = _ld({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": glieder})
    return nav, ld


def _dokument(a: Aufbau, s: Seite) -> str:
    """Eine ganze Seite: Kopf mit canonical und Dataset-Bezug, Rumpf, Fußzeile. Kein Skript, kein fremder Server.

    Oben stehen die beiden Wege durch den Datensatz nebeneinander: nachschlagen (diese Seiten) und vergleichen
    (das Dashboard, mit vorbelegtem Zustand). So sieht man, warum es beides gibt (docs/WEB.md, «Lesefassung»).
    """
    meta = a.daten["meta"]
    version = esc(meta["version"])  # type: ignore[index]
    hoch = esc(a.hoch(s.pfad))
    start = esc(a.link(s.pfad, START))
    nav, ld_pfad = _pfadleiste(a, s)
    # Vor allem anderen im Kopf: Ein alter Link aufs Dashboard soll nicht erst die Startseite zeichnen
    weiter = f"\n{WEITERLEITUNG_MATRIX}" if s.pfad == START else ""
    return f"""<!doctype html>
<html lang="de-AT">
<head>
<meta charset="utf-8">{weiter}
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="format-detection" content="telephone=no,date=no,address=no">
<title>{esc(s.titel)}</title>
<meta name="description" content="{esc(s.beschreibung)}">
<link rel="canonical" href="{esc(a.basis)}/{esc(s.pfad)}">
{icon_links(a.hoch(s.pfad))}
{vorschau_meta(f"{SEITENNAME}: {s.thema}", s.beschreibung, f"{a.basis}/{s.pfad}")}
<link rel="stylesheet" href="{esc(a.stil(s.pfad))}">
{_webpage(a, s)}
{ld_pfad}
</head>
<body>
<a class="skip" href="#inhalt">Zum Inhalt</a>
<header class="kopf">
  <p class="eyebrow"><a href="{start}">RSG 2030 – Planungsmatrizen der Verordnungen</a> · Release {version}</p>
  <nav class="bereiche" aria-label="Bereiche">
    <a href="{start}"{' aria-current="page"' if s.pfad == START else ""}>Nachschlagen: Regionen und Fächer</a>
    <a href="{hoch}{MATRIX}{esc(s.dashboard)}">Vergleichen: interaktive Matrix</a>
  </nav>
</header>
<main id="inhalt">
{nav}
{s.rumpf}
</main>
<footer class="fuss">
{_urheber(a)}
</footer>
</body>
</html>
"""


def _verzeichnis_regionen(a: Aufbau) -> str:
    """Je Bundesland seine Versorgungsregionen – der Weg zur eigenen Region in zwei Klicks, ohne Suchfeld."""
    bloecke = []
    for r in a.regionen:
        if r["ebene"] != "BL":
            continue
        vr = a.vr_des_landes(str(r["land_name"]))
        punkte = "".join(f'<li><a href="vr/{esc(v)}/">{esc(a.region(v)["name"])}</a></li>' for v in vr)
        bloecke.append(
            f'<section><h3><a href="bl/{LAND_SLUG[str(r["land"])]}/">{esc(r["land_name"])}</a></h3>'
            f'<ul class="vr-liste">{punkte}</ul></section>'
        )
    return f'<div class="verzeichnis">{"".join(bloecke)}</div>'


def _verzeichnis_faecher(a: Aufbau) -> str:
    """Die 17 Fächer mit ihrem Soll-Intervall – das Intervall gilt für ganz Österreich, also steht es hier."""
    punkte = []
    for f in a.faecher:
        teil = f" · Teil von {esc(f['teil_von'])}" if f["teil_von"] else ""
        punkte.append(
            f'<li><a href="fach/{esc(f["id"])}/">{esc(f["name"])}</a> '
            f'<span class="t2">{esc(f["id"])} · Soll-Intervall <span class="num">{num(f["min"])}–'
            f"{num(f['max'])}</span>{teil}</span></li>"
        )
    return f'<ul class="fach-liste">{"".join(punkte)}</ul>'


def seite_index(a: Aufbau) -> Seite:
    """Die Startseite, an der Wurzel: wofür der Datensatz da ist, das Verzeichnis der Regionen und Fächer, die
    Downloads – und am Ende alle Zeilen «insgesamt» in einer Tabelle, zugeklappt. Hierher zeigen die Links von außen;
    von hier ist jede Seite einen Klick entfernt. Die Links gehen deshalb von der Wurzel aus, ohne «../».

    Bewusst kein 537-zeiliges Raster als Hauptinhalt: Wer vergleichen will, nimmt das Dashboard, wer rechnen will,
    die CSV. Die große Tabelle steht trotzdem im HTML, zugeklappt: Ein Abrufsystem (Chatbot, Agent) liest meist nur
    eine Seite und kann eine Frage über alle Regionen («wo liegt IM unter dem Soll-Intervall?») nur hier mit einem
    Abruf beantworten; die CSV erreicht nicht jedes Werkzeug. Spalten wie in der Tabelle Versorgungsdichte einer
    Region, darunter dieselbe Lesehilfe – wer nur diese Seite liest, hat den wichtigsten Vorbehalt.

    Ein **einziger** `Dataset`-Eintrag im ganzen Werk, auch über loesungswerk.at hinweg; alle anderen Seiten
    verweisen mit `isBasedOn` hierher.
    Mehrere Einträge für denselben Datensatz konkurrieren miteinander (docs/WEB.md, «Lesefassung»).
    """
    meta = a.daten["meta"]
    repo, version = str(meta["repo"]), str(meta["version"])  # type: ignore[index]
    rel = f"{repo}/releases/download/{version}"
    zeilen = []
    for r in a.regionen:
        if r["ebene"] != "VR":
            continue
        rid = str(r["id"])
        for f in a.faecher:
            fid = str(f["id"])
            p = a.zelle(rid, "PLAN", fid)
            if p is None:
                continue
            zeilen.append(
                f'<tr><th scope="row"><a href="vr/{esc(rid)}/">{esc(rid)} {esc(r["name"])}</a></th>'
                f'<td><a href="fach/{esc(fid)}/">{esc(fid)}</a></td>'
                f'<td class="num">{_vd(a, rid, "PLAN", f)}{_zeichen(a.nicht_wie_gedruckt(rid, "PLAN", fid))}</td>'
                f'<td class="num">{num(f["min"])}–{num(f["max"])}</td>'
                f"{_lage_zelle(p)}"
                f'<td class="num">{_abstand(p)}</td></tr>'
            )
    dataset = _dataset(a)
    lesehilfe = f"{LESEHILFE} {ABSTAND_HILFE} {AAVE_INDEX}"
    rumpf = f"""{dataset}
<h1>Versorgungsdichte und Planstellen 2030 je Region und Fach</h1>
<p>Was die Verordnungen zu den Regionalen Strukturplänen Gesundheit (RSG) 2030 für die ambulante ärztliche
Versorgung festlegen, mit Verordnung und Seite als Beleg, und die daraus gerechnete Versorgungsdichte, je
Versorgungsregion und Fach. Zum Vergleichen über alle Regionen auf einmal: <a href="{
        MATRIX
    }">interaktive Matrix</a>.</p>
<p>Gezählt ist nur die Sachleistung, ohne Wahlärzt:innen; was das für den Vergleich mit dem ÖSG heißt, steht unter
jeder Tabelle.</p>
<h2 id="regionen">Nach Region</h2>
{_verzeichnis_regionen(a)}
<h2 id="faecher">Nach Fach</h2>
{_verzeichnis_faecher(a)}
<h2 id="herunterladen">Daten und Quellen</h2>
<p><a href="{
        rel
    }/RSG_2030_Versorgungsdichte.csv" target="_blank" rel="noopener noreferrer">Versorgungsdichte (CSV)</a> ·
<a href="{rel}/RSG_2030_Stellen.csv" target="_blank" rel="noopener noreferrer">Stellen (CSV)</a> ·
<a href="{rel}/RSG_2030_Planungsmatrizen.csv" target="_blank" rel="noopener noreferrer">Planungsmatrizen (CSV)</a> ·
<a href="{rel}/RSG_2030_Planungsmatrizen.xlsx" target="_blank" rel="noopener noreferrer">Excel-Mappe</a> ·
<a href="{rel}/Pruefbericht.md" target="_blank" rel="noopener noreferrer">Prüfbericht</a></p>
<p>Die Planungsmatrizen aller neun Verordnungen sind aus den PDFs ausgelesen, jede Zelle zweimal unabhängig
gelesen, jede Abweichung vom PDF mit einer dokumentierten Regel begründet; Versorgungsdichte, Lage und ÄAVE-Abstand
sind nach der Methode des ÖSG gerechnet.</p>
<p>Vor der Verwendung bitte lesen:
<a href="{repo}/blob/{version}/docs/DATEN.md#fallstricke" target="_blank" rel="noopener noreferrer">Fallstricke</a> ·
<a href="{repo}/blob/{version}/docs/METHODIK.md" target="_blank" rel="noopener noreferrer">Methodik</a> ·
<a href="{repo}/blob/{version}/docs/PRUEFUNG.md" target="_blank" rel="noopener noreferrer">Prüfkonzept</a></p>
{_quellen_uebersicht(a)}
<details><summary>Bewusst weggelassen</summary><div data-nosnippet><ul>
<li><b>Eine Bewertung.</b> Die Zahlen sagen, wo ein Fach zum Soll-Intervall liegt, nicht, ob die Versorgung reicht.</li>
<li><b>Weitere Kennzahlen.</b> Gerechnet sind nur Versorgungsdichte, Lage, Position im Intervall und ÄAVE-Abstand.
Die ÄAVE kommen aus den Verordnungen; wo der ÖSG Fächer zusammenfasst, sind die Spalten der Matrix addiert, und wo
wir vom PDF abweichen, steht die Regel mit Begründung dabei.</li>
<li><b>Werte für ganz Österreich.</b> Die Soll-Intervalle des ÖSG gelten je Versorgungsregion, und die Länder haben
verschiedene IST-Jahre (2022 oder 2023).</li>
<li><b>Ein Vergleich der Stellen zwischen IST und PLAN.</b> Im IST stehen vertragsärztliche Planstellen je
Krankenversicherungsträger, im PLAN Sachleistungsstellen: Planstellen und ärztliche Vollzeitäquivalente in
Ambulatorien.</li>
<li><b>Daten aus anderen Quellen.</b> Verwendet sind nur die Verordnungen, die Richtwerte des ÖSG und die
Bevölkerungsdaten von Statistik Austria und ÖROK.</li>
</ul></div></details>
<details class="alle"><summary>Alle {len(zeilen)} Werte in einer Tabelle (PLAN 2030)</summary>
<div class="scroll"><table class="t t-index">{
        _beschriftung(
            f"Versorgungsdichte PLAN 2030 je Versorgungsregion und Fach, alle {len(zeilen)} Zeilen «ÄAVE insgesamt» der "
            "Tabelle Versorgungsdichte, im Vergleich zum Soll-Intervall des ÖSG"
        )
    }<thead><tr><th scope="col">Versorgungsregion</th><th scope="col">Fach</th>
<th scope="col" class="num">VD PLAN 2030</th><th scope="col" class="num">Soll-Intervall</th>
<th scope="col" class="lage-kopf">{LAGE_KOPF}</th>
<th scope="col" class="num">Abstand PLAN 2030 zum Soll-Intervall (ÄAVE)</th></tr></thead>
<tbody>{"".join(zeilen)}</tbody></table></div>
<div class="lesehilfe"><p>{lesehilfe} Die Vorbehalte, die für einzelne Werte gelten (Zuschnitt,
SVE, Umbuchungen, Fußnoten), stehen auf der Seite der jeweiligen Region.</p>
{TEILMENGEN_HINWEIS}</div>
</details>"""
    return Seite(
        START,
        f"Versorgungsdichte und Planstellen 2030 je Region und Fach | {SEITENNAME}",
        "Daten aus den RSG-2030-Verordnungen: die daraus gerechnete Versorgungsdichte je Versorgungsregion und Fach "
        "im Vergleich zum Soll-Intervall des ÖSG, dazu Sachleistungsstellen – maschinenlesbar, mit Quelle je Wert.",
        rumpf,
        thema="Versorgungsdichte und Planstellen je Region und Fach",
    )


def _quellen_uebersicht(a: Aufbau) -> str:
    """Je Bundesland die Verordnung mit Seite und RIS-Link – die Herkunft aller Zahlen auf einen Blick."""
    punkte = []
    for r in a.regionen:
        if r["ebene"] != "BL":
            continue
        q = a.quelle(str(r["id"]), "PLAN")
        if q is None:
            continue
        pdf, seite, datei, ris = q
        punkte.append(
            f'<li><a href="bl/{LAND_SLUG[str(r["land"])]}/">{esc(r["land_name"])}</a>: '
            f'<span class="nb">{esc(pdf)}</span>, Seite {seite} '
            f'(<a href="{esc(datei)}#page={seite}" target="_blank" rel="noopener noreferrer">öffnen</a>, '
            f'<a href="{esc(ris)}" target="_blank" rel="noopener noreferrer">RIS</a>)</li>'
        )
    return f"<details><summary>Die neun Verordnungen</summary><ul>{''.join(punkte)}</ul></details>"


def release_datum() -> str | None:
    """Tag der Veröffentlichung der Version, die die Seiten zeigen – aus `CITATION.cff`.

    Die Zahlen ändern sich mit dem Release, nicht mit dem Bau; Text und Aufbau der Seiten ändern sich auch
    dazwischen (`seiten_datum`). Ein `lastmod` in Höhe des Baudatums behauptet bei jedem Lauf eine Änderung;
    Suchmaschinen ziehen daraus die richtige Folgerung und ignorieren es. Passt die Version in `CITATION.cff`
    nicht zur Paketversion (z. B. zwischen zwei Releases), bleibt das Datum weg – lieber keine Angabe als eine
    falsche.
    """
    datei = web_dir().parent / "CITATION.cff"
    if not datei.is_file():
        return None
    text = datei.read_text(encoding="utf-8")
    version = re.search(r'^version:\s*"?([^"\n]+)"?', text, re.M)
    datum = re.search(r"^date-released:\s*(\d{4}-\d{2}-\d{2})", text, re.M)
    if not version or not datum or version.group(1).strip() != paketversion():
        log.info("CITATION.cff passt nicht zur Paketversion – Sitemap ohne «lastmod»")
        return None
    return datum.group(1)


def seiten_datum() -> str | None:
    """Tag des Commits, aus dem die Seiten gebaut werden – derselbe Commit, den die Fußzeile als «Stand der Seite»
    nennt (`seiten_commit`). Die Seiten ändern sich auch ohne neues Release (docs/WEB.md, Entscheidung 14), und die
    Webseite wird nur neu gebaut, wenn sich ihr Code ändert: Dieser Tag ist die letzte echte Änderung. Nicht das
    Baudatum (siehe `release_datum`). None ohne bekannten Commit, etwa in einem Ordner ohne git."""
    commit = seiten_commit()
    if not re.fullmatch(r"[0-9a-f]{7,40}", commit):
        return None
    try:
        out = subprocess.run(
            ["git", "show", "-s", "--format=%cs", commit], cwd=web_dir(), capture_output=True, text=True, check=True
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    datum = out.stdout.strip()
    return datum if re.fullmatch(r"\d{4}-\d{2}-\d{2}", datum) else None


def sitemap_datum() -> str | None:
    """`lastmod` der Sitemap: der Tag des Commits der Seiten, ohne bekannten Commit der Tag des Release, sonst
    keines. Nie früher als das Release: Dessen Zahlen sind an diesem Tag erschienen."""
    release, seiten = release_datum(), seiten_datum()
    if release and seiten:
        return max(release, seiten)
    return seiten or release


def _sitemap(a: Aufbau, seiten: list[Seite]) -> str:
    stand = sitemap_datum()
    mod = f"<lastmod>{stand}</lastmod>" if stand else ""
    eintraege = "".join(f"<url><loc>{a.basis}/{s.pfad}</loc>{mod}</url>" for s in seiten)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{eintraege}</urlset>\n'


def _robots(a: Aufbau) -> str:
    """Alles darf gelesen werden; die Zeile `Sitemap` sagt Suchmaschinen, wo die Liste aller Seiten liegt – auch ohne
    Search Console. Geht nur an der Wurzel einer Domain, deshalb erst seit der eigenen Adresse."""
    return f"User-agent: *\nAllow: /\n\nSitemap: {a.basis}/sitemap.xml\n"


def _weiterleitung(a: Aufbau, alt: str, neu: str) -> str:
    """Seite unter einer alten Adresse (`UMGEZOGEN`): leitet sofort weiter, ohne Skript. `canonical` nennt die neue
    Adresse, damit Google beide als eine Seite zählt; der Link ist für alle, deren Browser nicht weiterleitet. Ein
    Sprungziel (`#faecher`) geht dabei verloren – ohne Skript lässt es sich nicht mitnehmen."""
    ziel = esc(a.link(alt, neu))
    return f"""<!doctype html>
<html lang="de-AT">
<head>
<meta charset="utf-8">
<title>{esc(SEITENNAME)}</title>
<link rel="canonical" href="{esc(a.basis)}/{esc(neu)}">
<meta http-equiv="refresh" content="0; url={ziel}">
</head>
<body>
<p>Diese Seite ist umgezogen: <a href="{ziel}">{esc(SEITENNAME)}</a></p>
</body>
</html>
"""


def baue_lesefassung(basis: str = BASIS_STANDARD) -> Path:
    """Alle Seiten erzeugen und nach `daten_ergebnis/web/` schreiben (neben das Dashboard)."""
    a = Aufbau(basis)
    seiten = [seite_index(a)]
    seiten += [seite_region(a, r) for r in a.regionen]
    seiten += [seite_fach(a, f) for f in a.faecher]

    ziel = ausgabe_dir() / "web"
    ziel.mkdir(parents=True, exist_ok=True)
    for s in seiten:
        text = _dokument(a, s)
        _pruefe_seite(s, text)
        ordner = ziel / s.pfad
        ordner.mkdir(parents=True, exist_ok=True)
        (ordner / "index.html").write_text(text, encoding="utf-8")
    for alt, neu in UMGEZOGEN.items():
        (ziel / alt).mkdir(parents=True, exist_ok=True)
        (ziel / alt / "index.html").write_text(_weiterleitung(a, alt, neu), encoding="utf-8")
    (ziel / "sitemap.xml").write_text(_sitemap(a, seiten), encoding="utf-8")
    (ziel / "robots.txt").write_text(_robots(a), encoding="utf-8")
    shutil.copyfile(web_dir() / "lesefassung" / "lesefassung.css", ziel / "lesefassung.css")
    # Dieselben Schriften wie das Dashboard, aus demselben Ordner – auch wenn «web» nicht vorher lief
    shutil.copytree(web_dir() / "fonts", ziel / "fonts", dirs_exist_ok=True)
    for icon in ICONS:
        shutil.copyfile(web_dir() / icon, ziel / icon)
    log.info(f"{len(seiten)} Seiten: 1 Startseite, {sum(1 for s in seiten if s.pfad.startswith('bl/'))} Bundesländer, "
             f"{sum(1 for s in seiten if s.pfad.startswith('vr/'))} Versorgungsregionen, "
             f"{sum(1 for s in seiten if s.pfad.startswith('fach/'))} Fächer")  # fmt: skip
    schreibe_laufprotokoll(ausgabe_dir(), "lesefassung", [ziel / "sitemap.xml"], {"Seiten": str(len(seiten))})
    return ziel


def _pruefe_seite(s: Seite, text: str) -> None:
    """Was eine Vorlage kaputt macht, soll den Bau abbrechen, nicht still auf der Seite landen."""
    klein = text.lower()
    for wort in VERBOTEN:
        if wort in klein:
            raise ValueError(f"{s.pfad}: verbotenes Wort «{wort}» im erzeugten HTML (docs/DATEN.md, Fallstrick 1)")
    for marke in ("{0}", "{1}", "{2}"):
        if marke in text:
            raise ValueError(f"{s.pfad}: «{marke}» im erzeugten HTML – eine Vorlage ist nicht gefüllt")
    # Nur als eigenes Wort: «nan» steckt sonst in «Krankenanstalten», «None» in keinem deutschen Wort, aber
    # Wortgrenzen sind hier ohnehin die richtige Frage – gesucht ist eine durchgerutschte Zahl, kein Textteil.
    if treffer := re.findall(r"\b(nan|None|NaN)\b", text):
        raise ValueError(f"{s.pfad}: «{treffer[0]}» als Wert im erzeugten HTML – eine Vorlage ist nicht gefüllt")
    for pflicht in ("<h1>", "<title>", 'rel="canonical"'):
        if pflicht not in text:
            raise ValueError(f"{s.pfad}: {pflicht} fehlt")


def main(argv: list[str] | None = None) -> int:
    einrichten()
    p = argparse.ArgumentParser(
        prog="python -m rsg2030 lesefassung",
        description="statische Seiten zu den veröffentlichten Tabellen bauen (docs/WEB.md, «Lesefassung»)",
    )
    p.add_argument("--basis", default=BASIS_STANDARD, help=f"Adresse der Seiten (Standard: {BASIS_STANDARD})")
    args = p.parse_args(argv)
    try:
        ziel = baue_lesefassung(args.basis)
    except (ValueError, KeyError, FileNotFoundError) as e:
        log.error(f"❌ Lesefassung nicht gebaut: {e}")
        return 1
    log.info(f"Lesefassung gebaut: {ziel} (Ansehen: python -m http.server -d {ziel})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
