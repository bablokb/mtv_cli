#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# --------------------------------------------------------------------------
# Mediathekview auf der Kommandozeile
#
# Konfigurationsdatei lesen, prüfen und ändern (für das Webinterface)
#
#   Einstellung:   beschreibt eine einzelne Einstellung und prüft ihren Wert
#   Konfiguration: liest und schreibt die Konfigurationsdatei
#
# Author: Bernhard Bablok
# License: GPL3
#
# Website: https://github.com/bablokb/mtv_cli
#
# --------------------------------------------------------------------------

# --- System-Imports   -----------------------------------------------------

import configparser, os, re, shutil, socket, string

# --- eigene Imports   ------------------------------------------------------

from mtv_const    import MTV_CLI_HOME
from mtv_filminfo import FilmInfo

CONFIG_DATEI = "/etc/mtv_cli.conf"

# --- Ausnahme für ungültige Werte   ----------------------------------------

class UngueltigeWerte(Exception):
  """Mindestens ein Wert ist ungültig.

  fehler ist ein Dictionary {Name der Einstellung: Fehlertext}.
  """

  def __init__(self,fehler):
    super().__init__("Ungültige Werte: %s" % ", ".join(fehler))
    self.fehler = fehler

# --- Prüfung des Zielpfads   -----------------------------------------------

def pruefe_ziel(wert):
  """Maske für Zieldateien prüfen. Löst bei Fehlern ValueError aus."""

  beispiel = FilmInfo("Sender","Thema","Titel","24.12.2026","20:15:00",
                      "00:45:00","1","","http://localhost/film.mp4",
                      *[""]*11).asDict()
  beispiel["ext"] = "mp4"

  if not wert.startswith("/"):
    raise ValueError("Der Pfad muss mit / beginnen.")
  try:
    felder = [feld for _,feld,_,_ in string.Formatter().parse(wert)
              if feld is not None]
  except ValueError:
    raise ValueError("Die geschweiften Klammern passen nicht zusammen.")
  for feld in felder:
    if feld not in beispiel:
      raise ValueError("Unbekannter Platzhalter: {%s}" % feld)
  try:
    ziel = wert.format(**beispiel)
  except (ValueError,TypeError):
    raise ValueError("Ein Platzhalter hat ein ungültiges Format.")
  if ziel.endswith("/"):
    raise ValueError("Der Dateiname fehlt.")

  # Fehlende Unterverzeichnisse legt der Download an. Dafür muss das nächste
  # vorhandene Verzeichnis im festen Teil des Pfads beschreibbar sein.
  pfad = os.path.dirname(wert.split("{")[0])
  while not os.path.isdir(pfad):
    pfad = os.path.dirname(pfad)
  if not os.access(pfad,os.W_OK|os.X_OK):
    raise ValueError("Der Dienst darf in %s nicht schreiben." % pfad)

def pruefe_uhrzeit(wert):
  """Uhrzeit HH:MM prüfen. Löst bei Fehlern ValueError aus."""
  if not re.fullmatch("([01][0-9]|2[0-3]):[0-5][0-9]",wert):
    raise ValueError("Bitte eine Uhrzeit wie 23:00 angeben.")

# --- Einstellung   ---------------------------------------------------------

class Einstellung:
  """Beschreibung einer Einstellung für Anzeige und Prüfung"""

  # ------------------------------------------------------------------------

  def __init__(self,name,titel,hilfe,erlaeuterung=(),abschnitt="CONFIG",standard="",
               auswahl=None,bereich=None,pruefung=None,
               feldtyp="text",aenderbar=True):
    """Constructor

    hilfe:        kurzer Hinweis, steht immer am Feld
    erlaeuterung: Absätze der ausführlichen Erläuterung
    auswahl:      Liste der erlaubten Werte
    bereich:      (Minimum,Maximum) für ganze Zahlen
    pruefung:     Funktion, die bei einem ungültigen Wert ValueError auslöst
    feldtyp:      Typ des Eingabefelds im Browser
    aenderbar:    False für Werte, die im Browser nur angezeigt werden
    """
    self.name         = name
    self.titel        = titel
    self.hilfe        = hilfe
    self.erlaeuterung = erlaeuterung
    self.abschnitt    = abschnitt
    self.standard     = standard
    self.auswahl      = auswahl
    self.bereich      = bereich
    self.pruefung     = pruefung
    self.feldtyp      = "number" if bereich else feldtyp
    self.aenderbar    = aenderbar

  # ------------------------------------------------------------------------

  def pruefe(self,wert):
    """Wert prüfen und bereinigt zurückgeben, sonst ValueError auslösen"""
    wert = wert.strip()
    if not self.aenderbar:
      raise ValueError("Nur direkt in der Konfigurationsdatei änderbar.")
    if not wert:
      raise ValueError("Der Wert fehlt.")
    if not wert.isprintable():
      raise ValueError("Steuerzeichen sind nicht erlaubt.")
    if self.auswahl and wert not in self.auswahl:
      raise ValueError("Erlaubt sind: %s" % ", ".join(self.auswahl))
    if self.bereich:
      minimum,maximum = self.bereich
      if not re.fullmatch("[0-9]{1,9}",wert) or not minimum <= int(wert) <= maximum:
        raise ValueError("Erlaubt sind ganze Zahlen von %d bis %d." % self.bereich)
      wert = str(int(wert))
    if self.pruefung:
      self.pruefung(wert)
    return wert

# --- Alle Einstellungen, gruppiert für die Anzeige   -----------------------

# Die Download-Kommandos sind absichtlich nicht änderbar: Das Webinterface hat
# kein Passwort. Sonst könnte jeder im Netz beliebige Befehle ausführen lassen.
GRUPPEN = [
  ("Downloads",
   "Diese Werte gelten für alle Downloads, die nach dem Speichern starten, "
   "auch für die zeitgesteuerten. Laufende Downloads ändern sich nicht.", [
    Einstellung("ZIEL_DOWNLOADS","Zieldatei",
      "Pfad und Dateiname mit Platzhaltern.",
      erlaeuterung=[
        "Die Platzhalter ersetzt das Programm für jeden Film: {Sender}, "
        "{Thema}, {Titel}, {Datum}, {Zeit}, {Dauer} und {ext} für die "
        "Dateiendung.",
        "Beispiel: /data/videos/{Sender}/{Datum}_{Titel}.{ext} legt für "
        "jeden Sender ein Verzeichnis an. Fehlende Verzeichnisse entstehen "
        "beim Download.",
        "{Datum:%Y} setzt nur das Jahr ein. Zeichen wie : oder ? in Thema und "
        "Titel ersetzt das Programm durch ähnlich aussehende.",
        "Schon geladene Dateien bleiben am alten Ort."],
      pruefung=pruefe_ziel),
    Einstellung("QUALITAET","Qualität",
      "LOW ist die kleinste, HD die beste Qualität.",
      erlaeuterung=[
        "Eine bessere Qualität braucht mehr Speicherplatz und lädt länger.",
        "Gibt es einen Film nicht in HD, lädt das Programm immer die "
        "SD-Fassung."],
      auswahl=["LOW","SD","HD"]),
    Einstellung("NUM_DOWNLOADS","Parallele Downloads",
      "So viele Filme lädt das Webinterface gleichzeitig.",
      erlaeuterung=[
        "Weitere Filme warten, bis einer fertig ist. Bei einer langsamen "
        "Internetverbindung ist ein kleiner Wert sinnvoll.",
        "Für Downloads über den Zeitplan des Systems (Cronjob) gilt die "
        "Grenze getrennt."],
      bereich=(1,20)),
    Einstellung("MOVIE_CHECK","Filme nach dem Download prüfen",
      "Prüft jeden Film mit ffmpeg.",
      erlaeuterung=[
        "Die Prüfung liest den ganzen Film und kann auf kleinen Rechnern "
        "lange dauern.",
        "Findet sie Fehler, gilt der Download als fehlgeschlagen. Die Datei "
        "bleibt trotzdem erhalten."],
      standard="false",auswahl=["true","false"]),
    Einstellung("SPEICHER_WARNUNG","Speicherwarnung in GB",
      "Warnt, wenn weniger Speicherplatz übrig bleibt.",
      erlaeuterung=[
        "Das Programm zieht vom freien Speicher ab, was die Filme der "
        "Vormerkliste voraussichtlich brauchen. Bleibt weniger übrig als hier "
        "angegeben, steht auf den Seiten Start und Downloads eine Warnung.",
        "Bei 0 warnt es erst, wenn der Platz für die Vormerkliste nicht "
        "reicht. Downloads startet es trotz Warnung."],
      standard="5",bereich=(0,10000)),
    Einstellung("CMD_DOWNLOADS","Download-Kommando",
      "Nur in der Konfigurationsdatei änderbar.",
      erlaeuterung=[
        "Mit diesem Befehl lädt das Programm einen Film. {url} ist die Adresse "
        "des Films, {ziel} die Zieldatei.",
        "Das Webinterface hat kein Passwort. Wäre der Befehl hier änderbar, "
        "könnte jeder im Netz beliebige Befehle ausführen lassen."],
      aenderbar=False),
    Einstellung("CMD_DOWNLOADS_M3U","Download-Kommando für Playlisten",
      "Nur in der Konfigurationsdatei änderbar.",
      erlaeuterung=[
        "Manche Filme bestehen aus einer Liste von Teilstücken (Endung m3u "
        "oder m3u8). Für sie gilt dieser Befehl."],
      aenderbar=False),
  ]),
  ("Downloadzeitfenster",
   "Im Zeitfenster lädt das Webinterface die offenen Filme der Vormerkliste "
   "von selbst. Von Hand gestartete Downloads laufen immer sofort und werden "
   "am Ende des Fensters nicht angehalten.", [
    Einstellung("ZEITFENSTER","Zeitfenster verwenden",
      "Schaltet die automatischen Downloads ein oder aus.",
      erlaeuterung=[
        "Bei Ja ersetzt das Zeitfenster den Zeitplan des Systems: Der "
        "Cronjob für Downloads lädt dann nichts mehr.",
        "Zuerst kommen angehaltene Filme an die Reihe, dann vorgemerkte, "
        "zuletzt fehlgeschlagene. Jeder Film wird je Fenster einmal versucht. "
        "Abgebrochene Filme startet das Fenster nicht."],
      standard="false",auswahl=["true","false"]),
    Einstellung("ZEITFENSTER_BEGINN","Beginn",
      "Ab dieser Uhrzeit starten Downloads.",
      erlaeuterung=[
        "Zu Beginn setzt das Programm zuerst die Filme fort, die im letzten "
        "Fenster angehalten wurden. Erlaubt der Server das nicht, entfernt es "
        "die unvollständige Datei und lädt den Film neu."],
      standard="23:00",pruefung=pruefe_uhrzeit,feldtyp="time"),
    Einstellung("ZEITFENSTER_ENDE","Ende",
      "Nach dieser Uhrzeit startet kein Download mehr.",
      erlaeuterung=[
        "Liegt das Ende vor dem Beginn, reicht das Fenster über Mitternacht, "
        "zum Beispiel von 23:00 bis 06:00.",
        "Ein Film startet nur, wenn er voraussichtlich vor dem Ende fertig "
        "wird. Dafür vergleicht das Programm seine Größe mit der bisherigen "
        "Geschwindigkeit. Passt ein großer Film nicht mehr, kommt ein "
        "kleinerer an die Reihe.",
        "Filme, die länger als das ganze Fenster brauchen, verteilt das "
        "Programm auf mehrere Fenster."],
      standard="06:00",pruefung=pruefe_uhrzeit,feldtyp="time"),
    Einstellung("ZEITFENSTER_UEBERSCHREITUNG","Überschreitung in Minuten",
      "So lange dürfen laufende Downloads nach dem Ende weiterlaufen.",
      erlaeuterung=[
        "Danach hält das Programm sie an und setzt sie im nächsten Fenster "
        "fort. Bei 0 hält es sie sofort am Ende an."],
      standard="30",bereich=(0,720)),
  ]),
  ("Filmliste",
   "Diese Werte begrenzen, welche Filme die Suche kennt. Sie wirken bei der "
   "nächsten Aktualisierung der Filmliste.", [
    Einstellung("DATE_CUTOFF","Höchstalter in Tagen",
      "Ältere Filme kommen nicht in die Filmliste.",
      erlaeuterung=[
        "Ein großer Wert liefert mehr Treffer, macht aber Suche und "
        "Aktualisierung langsamer.",
        "Fällt ein vorgemerkter Film aus der Filmliste, verschwindet er auch "
        "aus den Downloads. Geladene Dateien bleiben erhalten."],
      bereich=(1,36500)),
    Einstellung("DAUER_CUTOFF","Mindestdauer in Minuten",
      "Kürzere Filme kommen nicht in die Filmliste.",
      erlaeuterung=[
        "So bleiben zum Beispiel Trailer und kurze Ausschnitte außen vor. "
        "Bei 0 fehlt kein Film. Filme ohne Angabe der Dauer sind immer dabei."],
      bereich=(0,1440)),
  ]),
  ("Webserver und Protokoll",
   "Port und Adresse wirken erst nach einem Neustart, die Stufe der Meldungen "
   "sofort. Statt den ganzen Rechner neu zu starten, genügt auf der "
   "Kommandozeile: sudo systemctl restart mtv_web.service", [
    Einstellung("PORT","Port","Wirkt erst nach einem Neustart.",
      erlaeuterung=[
        "Der Port steht in der Adresse dieser Seite hinter dem Doppelpunkt. "
        "Nach einer Änderung braucht der Browser die neue Adresse.",
        "Ports unter 1024 darf der Dienst in der Regel nicht verwenden."],
      abschnitt="WEB",standard="8026",bereich=(1,65535)),
    Einstellung("HOST","Adresse","Wirkt erst nach einem Neustart.",
      erlaeuterung=[
        "0.0.0.0 erlaubt Zugriffe aus dem ganzen Netz. 127.0.0.1 erlaubt sie "
        "nur vom Rechner selbst, andere Geräte erreichen die Seite dann nicht "
        "mehr."],
      abschnitt="WEB",standard="0.0.0.0"),
    Einstellung("MSG_LEVEL","Meldungen ab Stufe",
      "TRACE protokolliert am meisten, ERROR nur Fehler.",
      erlaeuterung=[
        "Im Alltag reicht INFO. DEBUG hilft bei der Fehlersuche.",
        "Die Meldungen des Webinterfaces zeigt: "
        "journalctl -u mtv_web.service"],
      auswahl=["TRACE","DEBUG","INFO","WARN","ERROR"]),
  ]),
]

EINSTELLUNGEN = {e.name: e for _,_,liste in GRUPPEN for e in liste}

# --- Konfiguration   -------------------------------------------------------

class Konfiguration:
  """Zugriff auf die Konfigurationsdatei.

  Geändert werden nur die betroffenen Zeilen, damit Kommentare und
  unbekannte Einträge erhalten bleiben.
  """

  # ------------------------------------------------------------------------

  def __init__(self,datei=CONFIG_DATEI,
               sicherung=os.path.join(MTV_CLI_HOME,"mtv_cli.conf.bak")):
    """Constructor"""
    self.datei     = datei
    self.sicherung = sicherung

  # ------------------------------------------------------------------------

  def ist_schreibbar(self):
    """Gibt True zurück, wenn der Dienst die Datei ändern darf"""
    return os.access(self.datei,os.W_OK)

  # ------------------------------------------------------------------------

  def lese_parser(self):
    """Datei einlesen und als Parser-Objekt zurückgeben"""
    return self._parse(self._lese_text())

  # ------------------------------------------------------------------------

  def lese_werte(self):
    """Aktuelle Werte als Dictionary {Name: Wert} zurückgeben"""
    parser = self.lese_parser()
    return {e.name: parser.get(e.abschnitt,e.name,fallback=e.standard)
            for e in EINSTELLUNGEN.values()}

  # ------------------------------------------------------------------------

  def speichere(self,eingaben):
    """Geänderte Werte prüfen und speichern.

    Gibt die Namen der geänderten Einstellungen zurück. Bei ungültigen
    Werten wird nichts gespeichert und UngueltigeWerte ausgelöst.
    """
    alt = self.lese_werte()
    neu = self._pruefe(alt,eingaben)
    if not neu:
      return []

    text_alt = self._lese_text()
    text_neu = text_alt
    for name,wert in neu.items():
      text_neu = self._ersetze(text_neu,EINSTELLUNGEN[name],wert)
    self._kontrolliere(text_alt,text_neu,neu)

    # /etc ist für den Dienst nicht beschreibbar, die Datei kann daher nicht
    # durch Umbenennen ersetzt werden. Der alte Stand wird vorher gesichert.
    shutil.copyfile(self.datei,self.sicherung)
    with open(self.datei,"r+",encoding="utf-8",newline="") as f:
      f.write(text_neu)
      f.truncate()
      f.flush()
      os.fsync(f.fileno())
    return list(neu)

  # ------------------------------------------------------------------------

  def _lese_text(self):
    """Inhalt der Datei mit unveränderten Zeilenenden zurückgeben"""
    with open(self.datei,encoding="utf-8",newline="") as f:
      return f.read()

  # ------------------------------------------------------------------------

  def _parse(self,text):
    """Text in ein Parser-Objekt umwandeln"""
    parser = configparser.RawConfigParser()
    parser.read_string(text)
    return parser

  # ------------------------------------------------------------------------

  def _pruefe(self,alt,eingaben):
    """Eingaben prüfen, nur tatsächlich geänderte Werte zurückgeben"""
    neu    = {}
    fehler = {}
    for name,wert in eingaben.items():
      if name not in EINSTELLUNGEN:
        fehler[name] = "Unbekannte Einstellung."
      elif wert.strip() != alt[name]:
        try:
          neu[name] = EINSTELLUNGEN[name].pruefe(wert)
        except ValueError as e:
          fehler[name] = str(e)

    beginn,ende = [neu.get(name,alt[name])
                   for name in ("ZEITFENSTER_BEGINN","ZEITFENSTER_ENDE")]
    if beginn == ende and any(name.startswith("ZEITFENSTER_") for name in neu):
      fehler["ZEITFENSTER_ENDE"] = "Beginn und Ende müssen verschieden sein."
    if not fehler and ("PORT" in neu or "HOST" in neu):
      fehler = self._pruefe_adresse(neu.get("HOST",alt["HOST"]),
                                    neu.get("PORT"))
    if fehler:
      raise UngueltigeWerte(fehler)
    return neu

  # ------------------------------------------------------------------------

  def _pruefe_adresse(self,host,port):
    """Testen, ob der Webserver mit den neuen Werten starten könnte.

    Ist port None (unverändert), wird nur die Adresse getestet, weil der
    laufende Webserver den Port selbst belegt.
    """
    familie = socket.AF_INET6 if ":" in host else socket.AF_INET
    try:
      with socket.socket(familie) as s:
        s.bind((host,0))
    except (OSError,UnicodeError):
      return {"HOST": "Diese Adresse gehört nicht zu diesem Rechner."}
    if port:
      try:
        with socket.socket(familie) as s:
          s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
          s.bind((host,int(port)))
      except PermissionError:
        return {"PORT": "Der Dienst darf diesen Port nicht verwenden."}
      except OSError:
        return {"PORT": "Dieser Port ist schon belegt."}
    return {}

  # ------------------------------------------------------------------------

  def _ersetze(self,text,einstellung,wert):
    """Zeile einer Einstellung ersetzen oder im Abschnitt ergänzen"""
    zeilen = text.splitlines(keepends=True)
    ende   = "\r\n" if "\r\n" in text else "\n"
    if zeilen and not zeilen[-1].endswith("\n"):
      zeilen[-1] += ende

    abschnitt = None
    kopf      = None        # Zeilennummer der Abschnittsüberschrift
    muster    = re.compile(r"(%s\s*[:=]\s*)" % re.escape(einstellung.name),
                           re.IGNORECASE)
    for i,zeile in enumerate(zeilen):
      ueberschrift = re.match(r"\[(.+)\]",zeile)
      if ueberschrift:
        abschnitt = ueberschrift.group(1)
        if abschnitt == einstellung.abschnitt:
          kopf = i
      elif abschnitt == einstellung.abschnitt:
        treffer = muster.match(zeile)
        if treffer:
          zeilen[i] = treffer.group(1).rstrip("\r\n") + wert + ende
          return "".join(zeilen)

    if kopf is None:
      zeilen.append(ende + "[%s]" % einstellung.abschnitt + ende)
      kopf = len(zeilen) - 1
    zeilen.insert(kopf+1,"%s: %s" % (einstellung.name,wert) + ende)
    return "".join(zeilen)

  # ------------------------------------------------------------------------

  def _kontrolliere(self,text_alt,text_neu,neu):
    """Sicherstellen, dass sich genau die gewünschten Werte ändern"""
    erwartet = self._parse(text_alt)
    for name,wert in neu.items():
      abschnitt = EINSTELLUNGEN[name].abschnitt
      if not erwartet.has_section(abschnitt):
        erwartet.add_section(abschnitt)
      erwartet.set(abschnitt,name,wert)
    if self._parse(text_neu) != erwartet:
      raise RuntimeError("Aufbau der Konfigurationsdatei nicht erkannt")
