#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# --------------------------------------------------------------------------
# Mediathekview auf der Kommandozeile
#
# Class Fortschritt: Stand der laufenden und angehaltenen Downloads
#
# Der Stand liegt in der Datenbank. So sieht das Webinterface auch Downloads,
# die mtv_cli.py gestartet hat, und kann sie abbrechen.
#
# Author: Bernhard Bablok
# License: GPL3
#
# Website: https://github.com/bablokb/mtv_cli
#
# --------------------------------------------------------------------------

# --- System-Imports   -----------------------------------------------------

import datetime, os, signal, sqlite3, time
from contextlib import contextmanager

# --- eigene Imports   ------------------------------------------------------

from mtv_msg import Msg as Msg

# --- Kennung eines Prozesses   ---------------------------------------------

def prozess_kennung(pid):
  """Startzeit eines Prozesses, None falls es ihn nicht (mehr) gibt.

  Prozessnummern werden wiederverwendet. Erst zusammen mit der Startzeit ist
  ein Prozess eindeutig.
  """
  try:
    with open("/proc/%d/stat" % pid) as f:
      # Der Programmname in Klammern kann Leerzeichen enthalten
      felder = f.read().rpartition(")")[2].split()
  except (OSError,TypeError):
    return None
  return None if felder[0] == "Z" else felder[19]

# --- Fortschritt   ---------------------------------------------------------

class Fortschritt:
  """Zugriff auf die Tabelle fortschritt.

  Jede Methode öffnet eine eigene Verbindung und darf deshalb aus mehreren
  Threads gleichzeitig aufgerufen werden.

  Spalten:
    ziel,url:     Zieldatei und Adresse, zum Fortsetzen
    gesamt:       Größe in Bytes, NULL falls unbekannt
    pid,kennung:  Prozess, der gerade arbeitet
    phase:        start, laden oder pruefen
    beginn:       Beginn des Ladens (Unixzeit), start_bytes: Größe dabei
    stopp:        Status-Code, den der Film nach dem Anhalten bekommen soll
  """

  CREATE_STMT = """CREATE TABLE IF NOT EXISTS fortschritt (
                     _id         text primary key,
                     ziel        text,
                     url         text,
                     gesamt      integer,
                     pid         integer,
                     kennung     text,
                     phase       text,
                     beginn      real,
                     start_bytes integer,
                     stopp       text)"""

  # ------------------------------------------------------------------------

  def __init__(self,dbfile,timeout=5):
    """Constructor. timeout: so viele Sekunden auf eine Sperre warten"""
    self.dbfile  = dbfile
    self.timeout = timeout

  # ------------------------------------------------------------------------

  def vorbereiten(self):
    """Tabelle anlegen und auf Write-Ahead-Log umstellen.

    Damit bleiben Listen und Suche lesbar, während die Filmliste
    aktualisiert wird.
    """
    db = sqlite3.connect(self.dbfile,timeout=self.timeout)
    try:
      db.execute("PRAGMA journal_mode=WAL")
      db.execute(self.CREATE_STMT)
      db.commit()
    except sqlite3.OperationalError as e:
      Msg.msg("WARN","Fortschrittstabelle nicht vorbereitet: %s" % e)
    finally:
      db.close()

  # ------------------------------------------------------------------------

  @contextmanager
  def _transaktion(self):
    """Verbindung mit Schreibsperre, am Ende Commit oder Rollback"""
    db = sqlite3.connect(self.dbfile,timeout=self.timeout,isolation_level=None)
    db.row_factory = sqlite3.Row
    try:
      db.execute("BEGIN IMMEDIATE")
      db.execute(self.CREATE_STMT)
      yield db
      db.execute("COMMIT")
    finally:
      db.close()                 # verwirft eine offene Transaktion

  # ------------------------------------------------------------------------

  def belege(self,_id):
    """Film für den aufrufenden Prozess reservieren (Status A).

    Gibt False zurück, wenn der Film nicht mehr in der Vormerkliste steht
    oder ihn schon ein anderer Vorgang lädt.
    """
    pid = os.getpid()
    with self._transaktion() as db:
      row = db.execute("SELECT status FROM downloads WHERE _id=?",
                       (_id,)).fetchone()
      if not row or (row["status"] == "A" and self._lebt(db,_id)):
        return False
      db.execute("UPDATE downloads SET status='A',DatumStatus=? WHERE _id=?",
                 (datetime.date.today().isoformat(),_id))
      db.execute("INSERT OR IGNORE INTO fortschritt(_id) VALUES (?)",(_id,))
      db.execute("""UPDATE fortschritt SET pid=?,kennung=?,phase='start',
                    beginn=NULL,stopp=NULL WHERE _id=?""",
                 (pid,prozess_kennung(pid),_id))
    return True

  # ------------------------------------------------------------------------

  def _lebt(self,db,_id):
    """Gibt True zurück, wenn der eingetragene Prozess noch läuft"""
    row = db.execute("SELECT pid,kennung FROM fortschritt WHERE _id=?",
                     (_id,)).fetchone()
    return bool(row and row["kennung"] and
                prozess_kennung(row["pid"]) == row["kennung"])

  # ------------------------------------------------------------------------

  def lese(self,_id):
    """Eintrag eines Films als Dictionary, leer falls es keinen gibt"""
    return next((e for e in self._alle() if e["_id"] == _id),{})

  # ------------------------------------------------------------------------

  def _alle(self):
    """Alle Einträge als Liste von Dictionaries"""
    db = sqlite3.connect(self.dbfile,timeout=self.timeout)
    db.row_factory = sqlite3.Row
    try:
      return [dict(row) for row in db.execute("SELECT * FROM fortschritt")]
    except sqlite3.OperationalError as e:
      Msg.msg("DEBUG","SQL-Fehler: %s" % e)
      return []
    finally:
      db.close()

  # ------------------------------------------------------------------------

  def laufende(self):
    """Einträge aller Filme, die gerade geladen oder geprüft werden.

    Zusätzlich zu den Spalten enthält jeder Eintrag geladen (Bytes) und
    rate (Bytes je Sekunde, None falls noch unbekannt).
    """
    result = []
    for eintrag in self._alle():
      if (not eintrag["kennung"] or
          prozess_kennung(eintrag["pid"]) != eintrag["kennung"]):
        continue
      eintrag["geladen"] = dateigroesse(eintrag["ziel"])
      eintrag["rate"]    = None
      if eintrag["phase"] == "laden" and eintrag["beginn"]:
        sekunden = time.time() - eintrag["beginn"]
        if sekunden >= 2:
          eintrag["rate"] = max(
            0,(eintrag["geladen"] - eintrag["start_bytes"]) / sekunden)
      result.append(eintrag)
    return result

  # ------------------------------------------------------------------------

  def setze(self,_id,**werte):
    """Spalten eines Eintrags ändern"""
    zuweisung = ",".join(name + "=?" for name in werte)
    with self._transaktion() as db:
      db.execute("UPDATE fortschritt SET %s WHERE _id=?" % zuweisung,
                 (*werte.values(),_id))

  # ------------------------------------------------------------------------

  def setze_prozess(self,_id,pid,phase):
    """Arbeitenden Prozess eintragen.

    Gibt False zurück, wenn der Film inzwischen angehalten werden soll.
    """
    with self._transaktion() as db:
      db.execute("UPDATE fortschritt SET pid=?,kennung=?,phase=? WHERE _id=?",
                 (pid,prozess_kennung(pid),phase,_id))
      row = db.execute("SELECT stopp FROM fortschritt WHERE _id=?",
                       (_id,)).fetchone()
    return not (row and row["stopp"])

  # ------------------------------------------------------------------------

  def halte_an(self,_id,status):
    """Laufenden Film anhalten.

    status ist X (abgebrochen) oder P (angehalten, wird fortgesetzt). Gibt
    False zurück, wenn der Film gar nicht läuft.
    """
    with self._transaktion() as db:
      if not self._lebt(db,_id):
        return False
      db.execute("UPDATE fortschritt SET stopp=? WHERE _id=?",(status,_id))
      row = db.execute("SELECT pid,phase FROM fortschritt WHERE _id=?",
                       (_id,)).fetchone()
    # In der Phase start ist pid das Programm selbst. Es liest stopp, bevor
    # es den Download beginnt.
    if row["phase"] != "start":
      beende_prozess(row["pid"])
    return True

  # ------------------------------------------------------------------------

  def gib_frei(self,_id,status):
    """Arbeit an einem Film beenden und seinen Status setzen"""
    with self._transaktion() as db:
      db.execute("UPDATE downloads SET status=?,DatumStatus=? WHERE _id=?",
                 (status,datetime.date.today().isoformat(),_id))
      if status == "K":
        db.execute("DELETE FROM fortschritt WHERE _id=?",(_id,))
      else:
        db.execute("""UPDATE fortschritt SET pid=NULL,kennung=NULL,phase=NULL,
                      stopp=NULL WHERE _id=?""",(_id,))

  # ------------------------------------------------------------------------

  def entferne(self,ids):
    """Filme aus der Vormerkliste löschen, unvollständige Dateien entfernen.

    Laufende Filme bleiben erhalten. Gibt die Anzahl der gelöschten und der
    noch laufenden Filme zurück.
    """
    dateien   = []
    geloescht = laufend = 0
    with self._transaktion() as db:
      for _id in ids:
        if self._lebt(db,_id):
          laufend += 1
          continue
        row = db.execute("""SELECT f.ziel FROM fortschritt f,downloads d
                            WHERE f._id=d._id AND f._id=? AND d.status<>'K'""",
                         (_id,)).fetchone()
        if row and row["ziel"]:
          dateien.append(row["ziel"])
        geloescht += db.execute("DELETE FROM downloads WHERE _id=?",
                                (_id,)).rowcount
        db.execute("DELETE FROM fortschritt WHERE _id=?",(_id,))
    for datei in dateien:
      loesche_datei(datei)
    return geloescht,laufend

  # ------------------------------------------------------------------------

  def raeume_auf(self):
    """Verwaiste Filme (Status A ohne Prozess) als angehalten markieren"""
    with self._transaktion() as db:
      if not db.execute("""SELECT 1 FROM sqlite_master
                           WHERE type='table' AND name='downloads'""").fetchone():
        return
      for row in db.execute(
          "SELECT _id FROM downloads WHERE status='A'").fetchall():
        if not self._lebt(db,row["_id"]):
          db.execute("UPDATE downloads SET status='P' WHERE _id=?",
                     (row["_id"],))

# --- Hilfsfunktionen   -----------------------------------------------------

def beende_prozess(pid):
  """Prozess beenden, bei einer eigenen Prozessgruppe die ganze Gruppe"""
  try:
    if os.getpgid(pid) == pid:
      os.killpg(pid,signal.SIGTERM)
    else:
      os.kill(pid,signal.SIGTERM)
  except ProcessLookupError:
    pass                         # war gerade fertig

def dateigroesse(datei):
  """Größe einer Datei in Bytes, 0 falls es sie nicht gibt"""
  try:
    return os.path.getsize(datei)
  except (OSError,TypeError):
    return 0

def loesche_datei(datei):
  """Datei löschen, falls es sie gibt"""
  try:
    os.unlink(datei)
    Msg.msg("INFO","Unvollständige Datei %s entfernt" % datei)
  except FileNotFoundError:
    pass
  except OSError as e:
    Msg.msg("ERROR","Datei %s nicht entfernt: %s" % (datei,e))
