#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# --------------------------------------------------------------------------
# Mediathekview auf der Kommandozeile
#
# Fortschritt beim Aktualisieren der Filmliste
#
# Das Update läuft in einem eigenen Programm (Webdienst oder Cronjob). Der
# Stand liegt deshalb in der Tabelle status der Datenbank.
#
# Author: Bernhard Bablok
# License: GPL3
#
# Website: https://github.com/bablokb/mtv_cli
#
# --------------------------------------------------------------------------

# --- System-Imports   -----------------------------------------------------

import datetime, json, time

# --- eigene Imports   ------------------------------------------------------

from mtv_filmdb import FilmDB

# --- Datei mit Zähler   ----------------------------------------------------

class Zaehler:
  """Datei-Objekt, das die gelesenen Bytes zählt"""

  # ------------------------------------------------------------------------

  def __init__(self,datei,groesse):
    """Constructor. groesse ist None, falls unbekannt."""
    self.datei   = datei
    self.groesse = groesse
    self.gelesen = 0

  # ------------------------------------------------------------------------

  def read(self,*args):
    """Lesen und zählen"""
    daten = self.datei.read(*args)
    self.gelesen += len(daten)
    return daten

  # ------------------------------------------------------------------------

  def __getattr__(self,name):
    """Alles andere erledigt die eigentliche Datei"""
    return getattr(self.datei,name)

# --- Stand der Aktualisierung   --------------------------------------------

class Listenstand:
  """Stand der Aktualisierung speichern und lesen"""

  SCHLUESSEL = "_update"
  TAKT       = 2                 # Sekunden zwischen zwei Meldungen
  VERALTET   = 120               # Sekunden, nach denen ein Update als tot gilt

  # ------------------------------------------------------------------------

  def __init__(self,options):
    """Constructor"""
    self.filmDB  = FilmDB(options)
    self.quelle  = None          # Zaehler der gelesenen Datei
    self.zuletzt = 0

  # ------------------------------------------------------------------------

  def melde(self,phase,filme=0,fehler=""):
    """Stand speichern. phase ist laden, eintragen, fertig oder fehler."""
    anteil = None
    if self.quelle and self.quelle.groesse:
      anteil = min(1,self.quelle.gelesen / self.quelle.groesse)
    self.filmDB.save_status(self.SCHLUESSEL,json.dumps(
      {"phase": phase, "anteil": anteil, "filme": filme, "fehler": fehler}))
    self.zuletzt = time.time()

  # ------------------------------------------------------------------------

  def ist_faellig(self):
    """Gibt True zurück, wenn die nächste Meldung ansteht"""
    return time.time() - self.zuletzt >= self.TAKT

  # ------------------------------------------------------------------------

  def lese(self):
    """Stand für die Anzeige, None falls noch nie gemeldet"""
    rows = self.filmDB.read_status([self.SCHLUESSEL])
    if not rows:
      return None
    stand = json.loads(rows[0]['text'])
    alter = (datetime.datetime.now() - rows[0]['Zeit']).total_seconds()
    stand["laeuft"] = stand["phase"] in ("laden","eintragen")
    if stand["laeuft"] and alter > self.VERALTET:
      stand.update(laeuft=False,phase="fehler",fehler="Abgebrochen")
    return stand
