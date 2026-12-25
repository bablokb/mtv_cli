#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# --------------------------------------------------------------------------
# Mediathekview auf der Kommandozeile
#
# Methoden rund um den Download
#
# Author: Bernhard Bablok
# License: GPL3
#
# Website: https://github.com/bablokb/mtv_cli
#
# --------------------------------------------------------------------------

# Default Ersatzzeichen-Tabelle
# (Shells und Dateisysteme haben Probleme mit einigen Zeichen)

REP_TAB_FROM = ("/" +
                "'" +
                "`" +
                ":" +
                "\"" +
                "*" +
                "<" +
                ">" +
                "?" +
                "\\" +
                "|" +
                "&")
REP_TAB_TO   = ("\u2215" +         # division slash
                "\u2019" +         # right single quotation mark
                "\u2018" +         # left single quotation mark
                "\u2236" +         # ratio
                "\uFF02" +         # full width quotation mark
                "\u2731" +         # heavy asterisk
                "\u3008" +         # left angle bracket
                "\u3009" +         # right angle bracket
                "\uFF1F" +         # fullwidth question mark
                "\uFF3C" +         # fullwidth reverse solidus
                "\uFF5C" +         # fullwidth vertical line
                "\uFF06")          # fullwidth ampersand

# --- System-Imports   -----------------------------------------------------

import os
import subprocess
import shlex
import time
import urllib.error
import urllib.request
from subprocess import DEVNULL,STDOUT
from multiprocessing.pool import ThreadPool

# --- eigene Imports   ------------------------------------------------------

from mtv_filmdb      import FilmDB
from mtv_fortschritt import (Fortschritt, beende_prozess, dateigroesse,
                             loesche_datei)
from mtv_msg         import Msg as Msg

# --- Download eines Films   -----------------------------------------------

def build_args(template,**values):
  """Argumentliste ohne Shell: erst zerlegen, dann Werte einsetzen"""
  return [token.format(**values) for token in shlex.split(template)]

def build_shell_cmd(template,**values):
  """Shell-Kommando: jeden Wert mit shlex.quote absichern"""
  for key in values:
    # Anführungszeichen aus der Konfiguration entfernen, quote() setzt eigene
    for q in ("'",'"'):
      template = template.replace(q+"{"+key+"}"+q,"{"+key+"}")
  return template.format(**{k: shlex.quote(v) for k,v in values.items()})

def pruefe_url(url):
  """Größe eines Films beim Server erfragen, ohne ihn zu laden.

  Ergebnis ist (Größe in Bytes, Fortsetzen möglich). Was der Server nicht
  verrät, ist None.
  """
  anfrage = urllib.request.Request(url,headers={"Range": "bytes=0-0"})
  try:
    with urllib.request.urlopen(anfrage,timeout=15) as antwort:
      if antwort.status == 206:
        gesamt = antwort.headers.get("Content-Range","").rpartition("/")[2]
        return (int(gesamt) if gesamt.isdigit() else None),True
      gesamt = antwort.headers.get("Content-Length","")
      return (int(gesamt) if gesamt.isdigit() else None),False
  except (OSError,ValueError) as e:
    Msg.msg("DEBUG","Größe von %s unbekannt: %s" % (url,e))
    return None,None

class Download:
  """Download eines einzelnen Films"""

  # Status-Codes für das Ergebnis, siehe FilmDB.read_downloads()
  KOMPLETT = "K"
  FEHLER   = "F"

  # ------------------------------------------------------------------------

  def __init__(self,options,film):
    """Constructor"""
    self.config      = options.config
    self.film        = film
    self.qualitaet,self.url = film.get_url(self.config["QUALITAET"])
    self.ist_playlist = self._endung().startswith("m3u")
    # Eigene Objekte, weil mehrere Downloads parallel laufen. Während die
    # Filmliste aktualisiert wird, ist die Datenbank minutenlang gesperrt.
    self.filmDB      = FilmDB(options)
    self.filmDB.timeout = 900
    self.fortschritt = Fortschritt(options.dbfile,timeout=900)
    self.titel       = film.titel[0:50]

  # ------------------------------------------------------------------------

  def lade(self):
    """Film laden. Gibt False zurück, wenn ihn schon jemand anders lädt."""
    _id = self.film._id
    if not self.fortschritt.belege(_id):
      Msg.msg("INFO","Wird schon geladen: %s" % self.titel)
      return False
    status = self.FEHLER
    try:
      if self.url.startswith(("http://","https://")):
        status = self._lade_und_pruefe()
      else:
        Msg.msg("ERROR","Ungültige URL: %r" % self.url)
    except Exception as e:
      # Der Aufrufer ist ein Thread, dort ginge die Meldung verloren
      Msg.msg("ERROR","Download von %s gescheitert: %s" % (self.titel,e))
    finally:
      self.fortschritt.gib_frei(_id,status)
    return True

  # ------------------------------------------------------------------------

  def _lade_und_pruefe(self):
    """Alle Schritte eines Downloads. Gibt den neuen Status zurück."""
    ziel = self._bereite_vor()
    if self._stopp():
      return self._stopp()

    Msg.msg("INFO","Start Download (%s) %s" % (self.qualitaet,self.titel))
    beginn,vorher = time.time(),dateigroesse(ziel)
    self.fortschritt.setze(self.film._id,beginn=beginn,start_bytes=vorher)
    rc = self._fuehre_aus(self._kommando(ziel),"laden")
    if rc and vorher and not self._stopp():
      Msg.msg("WARN","Fortsetzen nicht möglich, lade neu: %s" % self.titel)
      loesche_datei(ziel)
      beginn,vorher = time.time(),0
      self.fortschritt.setze(self.film._id,beginn=beginn,start_bytes=0)
      rc = self._fuehre_aus(self._kommando(ziel),"laden")
    self._merke_rate(dateigroesse(ziel)-vorher,time.time()-beginn)
    Msg.msg("INFO","Ende  Download (%s) %s (Return-Code: %d)" %
            (self.qualitaet,self.titel,rc))

    if not rc and self.config.get("MOVIE_CHECK","false") == "true":
      rc = self._pruefe_film(ziel)
    if self._stopp():
      return self._stopp()
    if rc:
      if not dateigroesse(ziel):
        loesche_datei(ziel)      # wget legt auch bei einem Fehler 404 eine an
      return self.FEHLER
    self.filmDB.save_recs(self.film._id,ziel)
    return self.KOMPLETT

  # ------------------------------------------------------------------------

  def _stopp(self):
    """Status, mit dem der Film angehalten werden soll, sonst None"""
    return self.fortschritt.lese(self.film._id).get("stopp")

  # ------------------------------------------------------------------------

  def _bereite_vor(self):
    """Zieldatei bestimmen und entscheiden, ob sie fortgesetzt werden kann"""
    alt              = self.fortschritt.lese(self.film._id)
    gesamt,fortsetzbar = (None,False) if self.ist_playlist else \
                         pruefe_url(self.url)
    ziel = self._ziel()
    if alt.get("ziel") and dateigroesse(alt["ziel"]):
      passend = (alt["url"] == self.url and fortsetzbar is not False and
                 (not gesamt or not alt["gesamt"] or gesamt == alt["gesamt"]))
      if passend:
        ziel = alt["ziel"]       # auch wenn ZIEL_DOWNLOADS inzwischen anders ist
      else:
        loesche_datei(alt["ziel"])
    os.makedirs(os.path.dirname(ziel),exist_ok=True)
    self.fortschritt.setze(self.film._id,ziel=ziel,url=self.url,gesamt=gesamt)
    return ziel

  # ------------------------------------------------------------------------

  def _endung(self):
    """Endung der Adresse in Kleinbuchstaben"""
    return self.url.split(".")[-1].lower()

  # ------------------------------------------------------------------------

  def _ziel(self):
    """Name der Zieldatei gemäß ZIEL_DOWNLOADS"""
    rep_tab = str.maketrans(
      self.config.get("REP_TAB_FROM", REP_TAB_FROM),
      self.config.get("REP_TAB_TO", REP_TAB_TO)
      )
    werte = self.film.asDict()
    for name in ("Thema","Titel"):
      werte[name] = werte[name].translate(rep_tab)
    # Aus Playlisten entsteht eine mp4-Datei
    ext = "mp4" if self.ist_playlist else self._endung()
    return self.config["ZIEL_DOWNLOADS"].format(ext=ext,**werte)

  # ------------------------------------------------------------------------

  def _kommando(self,ziel):
    """Download-Kommando als Liste, für Playlisten als Shell-Kommando"""
    if self.ist_playlist:
      return build_shell_cmd(self.config["CMD_DOWNLOADS_M3U"],
                             ziel=ziel,url=self.url)
    return build_args(self.config["CMD_DOWNLOADS"],ziel=ziel,url=self.url)

  # ------------------------------------------------------------------------

  def _fuehre_aus(self,kommando,phase,stderr=STDOUT):
    """Kommando ausführen, Return-Code zurückgeben"""
    Msg.msg("DEBUG","Kommando: %r" % (kommando,))
    ist_shell = isinstance(kommando,str)
    # Eigene Gruppe, damit beim Abbrechen die ganze Shell-Pipeline endet
    p = subprocess.Popen(kommando,shell=ist_shell,start_new_session=ist_shell,
                         stdout=DEVNULL,stderr=stderr,text=True)
    if not self.fortschritt.setze_prozess(self.film._id,p.pid,phase):
      beende_prozess(p.pid)
    ausgabe = p.communicate()[1]
    if ausgabe:
      Msg.msg("ERROR","%s meldet Fehler:\n%s" % (kommando[0],ausgabe))
      return p.returncode or 1
    return p.returncode

  # ------------------------------------------------------------------------

  def _pruefe_film(self,ziel):
    """Film mit ffmpeg prüfen. Gibt 0 zurück, wenn er in Ordnung ist."""
    Msg.msg("INFO","Start Film Check %s" % self.titel)
    rc = self._fuehre_aus(
      ["ffmpeg","-v","error","-i",ziel,"-f","null","-"],"pruefen",
      stderr=subprocess.PIPE)
    Msg.msg("INFO","Ende Film Check %s" % self.titel)
    return rc

  # ------------------------------------------------------------------------

  def _merke_rate(self,geladen,sekunden):
    """Mittlere Geschwindigkeit für die Planung des Zeitfensters fortschreiben"""
    if geladen < 1e6 or sekunden < 2:
      return                     # zu kurz für eine Aussage
    rate = geladen / sekunden
    alt  = lese_rate(self.filmDB)
    if alt:
      rate = 0.7 * alt + 0.3 * rate
    self.filmDB.save_status("_rate",str(int(rate)))

def lese_rate(filmDB):
  """Mittlere Geschwindigkeit je Film in Bytes/s, None falls unbekannt"""
  rows = filmDB.read_status(["_rate"])
  return int(rows[0]["text"]) if rows else None

# --- Download aller Filme   -----------------------------------------------

def download_filme(options,status="'V','F','A','P'"):
  """Vorgemerkte Filme mit passendem Status herunterladen"""
  Fortschritt(options.dbfile).vorbereiten()
  filme = options.filmDB.read_downloads(ui=False,status=status)

  if not filme:
    Msg.msg("INFO","Keine vorgemerkten Filme vorhanden")
    return

  if options.config["NUM_DOWNLOADS"] == 1:
    # Spezialbehandlung (erleichtert Debugging)
    for film in filme:
      Download(options,film).lade()
  else:
    with ThreadPool(options.config["NUM_DOWNLOADS"]) as pool:
      for film in filme:
        pool.apply_async(Download(options,film).lade)
      pool.close()
      pool.join()

  options.filmDB.save_status('_download')
