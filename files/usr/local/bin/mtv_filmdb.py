#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# --------------------------------------------------------------------------
# Mediathekview auf der Kommandozeile
#
# Class FilmDB, MtvDB: Alles rund um Datenbanken
#
# Author: Bernhard Bablok
# License: GPL3
#
# Website: https://github.com/bablokb/mtv_cli
#
# --------------------------------------------------------------------------

import sqlite3, json, datetime
from multiprocessing import Lock

from mtv_filminfo import FilmInfo
from mtv_msg      import Msg as Msg
from mtv_suche    import Suchbedingung

# --- FilmDB: Datenbank aller Filme   --------------------------------------

class FilmDB:
  """Datenbank aller Filme"""

  # ------------------------------------------------------------------------

  def __init__(self,options):
    """Constructor"""
    self.config = options.config
    self.dbfile = options.dbfile
    self.last_liste = None
    self.db   = None             # offene Verbindung
    self.lock = Lock()
    self.timeout = 5             # Sekunden, die open() auf eine Sperre wartet
    self.total = 0
    self.error = 0
    self.date_cutoff=(datetime.date.today() -
                      datetime.timedelta(days=self.config["DATE_CUTOFF"]))

  # ------------------------------------------------------------------------

  def open(self):
    """Datenbank öffnen und Cursor zurückgeben"""
    self.db = sqlite3.connect(self.dbfile,timeout=self.timeout,
                              detect_types=sqlite3.PARSE_DECLTYPES)
    self.db.row_factory = sqlite3.Row
    self.cursor = self.db.cursor()
    return self.cursor

  # ------------------------------------------------------------------------

  def close(self):
    """Datenbank schließen"""
    self.db.close()

  # ------------------------------------------------------------------------

  def create_filmtable(self):
    """Leere Tabelle filme_neu für die neue Filmliste erzeugen.

    Die bisherige Liste bleibt bis save_filmtable() benutzbar, auch wenn die
    Aktualisierung scheitert.
    """
    self.db = sqlite3.connect(self.dbfile,timeout=60,
                              detect_types=sqlite3.PARSE_DECLTYPES)
    self.cursor = self.db.cursor()

    self.cursor.execute("DROP TABLE IF EXISTS filme_neu")
    self.cursor.execute("""CREATE TABLE filme_neu
      (Sender text,
      Thema text,
      Titel text,
      Datum date,
      Zeit text,
      Dauer text,
      Groesse integer,
      Beschreibung text,
      Url text,
      Website text,
      Url_Untertitel text,
      Url_RTMP text,
      Url_Klein text,
      Url_RTMP_Klein text,
      Url_HD text,
      Url_RTMP_HD text,
      DatumL text,
      Url_History text,
      Geo text,
      neu text,
      _id text primary key )""")

  # ------------------------------------------------------------------------

  def blacklist(self,film_info):
    """Gibt True zurück für Filme, die eingeschlossen werden sollen"""
    return (film_info.datum < self.date_cutoff or
          film_info.dauer_as_minutes() < self.config["DAUER_CUTOFF"])

  # ------------------------------------------------------------------------

  def rec2FilmInfo(self,record):
    """Ein Record in ein FilmInfo-Objekt umwandeln.
       Dazu erzeugt der JSON-Parser erste eine Liste,
       die anschließend an den Constructor übergeben wird. Damit die
       Datenbank nicht zu groß wird, werden nur Sätze der letzten x Tage
       zurückgegeben."""

    try:
      liste = json.loads(record)
    except json.JSONDecodeError:
      Msg.msg("ERROR", "JSONDecodeError beim parsen von %s" % (record,))
      raise
    if self.last_liste:
      # ersetzen leerer Werte durch Werte aus dem Satz davor (Sender, Thema)
      for i in range(2):
        if not liste[i]:
          liste[i] = self.last_liste[i]

    # Liste für nächsten Durchgang speichern
    self.last_liste = liste

    if liste[3]:
      film_info = FilmInfo(*liste)
    else:
      # Filme ohne Datum aussortieren (Livestreams)
      return None

    # Sätze per blacklist aussortieren (def in mtv_cfg)
    if self.blacklist(film_info):
      return None
    else:
      return film_info

  # ------------------------------------------------------------------------

  def insert_film(self,record):
    """Satz zur Datenbank hinzufügen"""
    INSERT_STMT = 'INSERT INTO filme_neu VALUES (' + 20 * '?,' + '?)'

    film_info = self.rec2FilmInfo(record)
    if film_info:
      try:
        self.cursor.execute(INSERT_STMT,film_info.asTuple())
        self.total += 1
      except Exception as ex:
        Msg.msg("TRACE", f"{ex} beim insert von {record}")
        self.error += 1

  # ------------------------------------------------------------------------

  def commit(self):
    """Commit durchführen"""
    self.db.commit()

  # ------------------------------------------------------------------------

  def get_count(self):
    """Anzahl der schon eingefügten Sätze zurückgeben"""
    return self.total

  # ------------------------------------------------------------------------

  def get_error(self):
    """Anzahl der nicht eingefügten Sätze zurückgeben"""
    return self.error

  # ------------------------------------------------------------------------

  def save_filmtable(self):
    """Bisherige Filmliste durch die neue ersetzen und Index erstellen"""
    self.db.commit()
    self.cursor.execute("BEGIN IMMEDIATE")
    self.cursor.execute("DROP TABLE IF EXISTS filme")
    self.cursor.execute("ALTER TABLE filme_neu RENAME TO filme")
    self.cursor.execute("CREATE index sender_index ON filme(sender)")
    self.cursor.execute("CREATE index thema_index ON filme(thema)")
    self.db.commit()
    self.db.close()
    self.save_status('_akt')
    self.save_status('_anzahl',str(self.total))

  # ------------------------------------------------------------------------

  def verwirf_filmtable(self):
    """Unvollständige neue Filmliste entfernen, die bisherige bleibt"""
    if self.db:
      self.db.rollback()
      self.cursor.execute("DROP TABLE IF EXISTS filme_neu")
      self.db.close()

  # ------------------------------------------------------------------------

  def get_query(self,suche):
    """Aus Suchbegriffen eine SQL-Query erzeugen: (Statement, Werte)"""
    if suche and suche[0].lower().startswith("select "):
      # Suchausdruck ist fertige Query
      return ' '.join(suche),[]
    bedingung = Suchbedingung.aus_begriffen(suche)
    Msg.msg("DEBUG","SQL-Where: %s %r" % (bedingung.sql(),bedingung.werte))
    return "select * from Filme" + bedingung.sql(),bedingung.werte

  # ------------------------------------------------------------------------

  def execute_query(self,statement,werte=()):
    """Suche ausführen"""
    cursor = self.open()
    try:
      return cursor.execute(statement,werte).fetchall()
    finally:
      self.close()

  # ------------------------------------------------------------------------

  def read_filme(self,index_liste):
    """Alle Filme lesen, deren _id in index_liste ist"""

    # Zeilen lesen
    cursor = self.open()
    statement = "select * from Filme where _id in %s" % str(tuple(index_liste))
    cursor.execute(statement)
    rows = cursor.fetchall()
    self.close()

    # Zeilen als Liste von FilmInfo-Objekten zurückgeben
    return [FilmInfo(*row) for row in rows]

  # ------------------------------------------------------------------------

  def save_downloads(self,rows):
    """Downloads, sichern.
       rows ist eine Liste von (_id,Datum,Status)-Tupeln"""

    CREATE_STMT = """CREATE TABLE IF NOT EXISTS downloads (
                     _id          text primary key,
                     Datum        date,
                     status       text,
                     DatumStatus  date)"""
    INSERT_STMT = """INSERT OR IGNORE INTO downloads Values (?,?,?,?)"""

    # Aktuelles Datum an Werte anfügen
    today = datetime.date.today()
    for i in range(len(rows)):
      rows[i] = rows[i] + (today,)

    # Tabelle bei Bedarf erstellen
    cursor = self.open()
    cursor.execute(CREATE_STMT)
    self.commit()

    # Ein Lock ist hier nicht nötig, da Downloads bei -V immer in
    # einem eigenen Aufruf von mtv_cli stattfinden und bei -S immer
    # nach save_downloads

    cursor.executemany(INSERT_STMT,rows)
    changes = self.db.total_changes
    self.commit()
    self.close()
    return changes

  # ------------------------------------------------------------------------

  def delete_downloads(self,rows):
    """Downloads löschen"""
    DEL_STMT = "DELETE FROM downloads where _id=?"

    Msg.msg("DEBUG","rows: " + str(rows))

    # Ein Lock ist hier nicht nötig, da Downloads immer in
    # einem eigene Aufruf von mtv_cli stattfinden

    cursor = self.open()
    cursor.executemany(DEL_STMT,rows)
    changes = self.db.total_changes
    self.commit()
    self.close()
    return changes

  # ------------------------------------------------------------------------

  def update_downloads(self,_id,status):
    """Status eines Satzes ändern"""
    UPD_STMT = "UPDATE downloads SET status=?,DatumStatus=? where _id=?"
    with self.lock:
      cursor = self.open()
      cursor.execute(UPD_STMT,(status,datetime.date.today(),_id))
      self.commit()
      self.close()

  # ------------------------------------------------------------------------

  def read_downloads(self,ui=True,status="'V','S','A','F','K','P','X'"):
    """Downloads auslesen. Falls ui=True, Subset für Anzeige.
       Bedeutung der Status-Codes:
       V - Vorgemerkt
       S - Sofort
       A - Aktiv
       F - Fehler
       K - Komplett
       P - Pausiert (wird automatisch fortgesetzt)
       X - Abgebrochen (nur auf Wunsch fortgesetzt)
    """

    # SQL-Teile
    if ui:
      SEL_STMT = """SELECT d.status      as status,
                           d.DatumStatus as DatumStatus,
                           d._id         as _id,
                           f.sender      as sender,
                           f.thema       as thema,
                           f.titel       as titel,
                           f.dauer       as dauer,
                           f.datum       as datum,
                           f.groesse     as groesse
                      FROM filme as f, downloads as d
                        WHERE f._id = d._id AND d.status in (%s)
                        ORDER BY DatumStatus DESC""" % status
    else:
      SEL_STMT = """SELECT f.*
                      FROM filme as f, downloads as d
                        WHERE f._id = d._id AND d.status in (%s)""" % status

    Msg.msg("DEBUG","SQL-Query: %s" % SEL_STMT)
    cursor = self.open()
    try:
      cursor.execute(SEL_STMT)
      rows = cursor.fetchall()
    except sqlite3.OperationalError as e:
      Msg.msg("DEBUG","SQL-Fehler: %s" % e)
      rows = None
    self.close()
    if ui:
      return rows
    else:
      return [FilmInfo(*row) for row in rows]

  # ------------------------------------------------------------------------

  def lese_stand(self):
    """Kennung, die sich bei jeder Änderung der Downloads oder Dateien ändert"""
    cursor = self.open()
    teile  = []
    try:
      for stmt in ("SELECT count(*),max(rowid) FROM recordings",
                   "SELECT status,count(*),max(DatumStatus) FROM downloads "
                   "GROUP BY status ORDER BY status",
                   "SELECT Zeit FROM status WHERE key='_akt'"):
        try:
          teile += [str(wert) for row in cursor.execute(stmt) for wert in row]
        except sqlite3.OperationalError:
          teile.append("-")      # Tabelle gibt es noch nicht
    finally:
      self.close()
    return "/".join(teile)

  # ------------------------------------------------------------------------

  def save_status(self,key,text=None):
    """Status in Status-Tabelle speichern"""

    CREATE_STMT = """CREATE TABLE IF NOT EXISTS status (
                     key          text primary key,
                     Zeit         timestamp,
                     text         text)"""
    INSERT_STMT = """INSERT OR REPLACE INTO status Values (?,?,?)"""

    # Zeitstempel
    now = datetime.datetime.now()

    # Tabelle bei Bedarf erstellen
    with self.lock:
      cursor = self.open()
      cursor.execute(CREATE_STMT)
      self.commit()
      cursor.execute(INSERT_STMT,(key,now,text))
      self.commit()
      self.close()

  # ------------------------------------------------------------------------

  def read_status(self,keys):
    """Status aus Status-Tabelle auslesen"""

    SEL_STMT = "SELECT * FROM status WHERE key in (%s)" % ",".join("?"*len(keys))
    rows = None
    try:
      with self.lock:
        cursor = self.open()
        cursor.execute(SEL_STMT,list(keys))
        rows = cursor.fetchall()
        self.close()
    except sqlite3.OperationalError as e:
      Msg.msg("DEBUG","SQL-Fehler: %s" % e)
    return rows

  # ------------------------------------------------------------------------

  def save_recs(self,id,Dateiname):
    """Aufnahme sichern."""

    Msg.msg("INFO","Sichere Aufnahmen: %s,%s" % (id,Dateiname))
    CREATE_STMT = """CREATE TABLE IF NOT EXISTS recordings (
                     Sender       text,
                     Titel        text,
                     Beschreibung text,
                     DatumFilm    date,
                     Dateiname    text primary key,
                     DatumDatei   date)"""
    INSERT_STMT = """INSERT OR IGNORE INTO recordings Values (?,?,?,?,?,?)"""
    SEL_STMT    = """SELECT sender,
                            titel,
                            beschreibung,
                            datum
                      FROM filme
                        WHERE _id = ?"""

    # Alles unter einem Lock: Parallele Downloads teilen sich dieses Objekt und
    # damit self.db. Ohne Lock geht der Eintrag verloren, wenn zwei Filme
    # gleichzeitig fertig werden.
    with self.lock:
      cursor = self.open()
      try:
        # ausgewählte Felder aus Film-DB lesen
        Msg.msg("DEBUG","SQL-Query: %s" % SEL_STMT)
        cursor.execute(SEL_STMT,(id,))
        row = cursor.fetchone()
        if not row:
          Msg.msg("WARN","Film %s nicht in Film-DB" % id)
          return
        for r in row:
          Msg.msg("INFO","row: %r" % r)

        # Tabelle bei Bedarf erstellen
        Msg.msg("DEBUG","SQL-Create: %s" % CREATE_STMT)
        cursor.execute(CREATE_STMT)
        Msg.msg("DEBUG","SQL-Insert: %s" % INSERT_STMT)
        cursor.execute(
          INSERT_STMT, tuple(row) + (Dateiname,datetime.date.today())
        )
        self.commit()
      except sqlite3.OperationalError as e:
        Msg.msg("ERROR","Aufnahme %s nicht gesichert: %s" % (Dateiname,e))
      finally:
        self.close()

  # ------------------------------------------------------------------------

  def delete_recs(self,rows):
    """ Aufnahme löschen.
        rows ist Array von Tuplen: [(name,),(name,), ...]"""
    DEL_STMT = "DELETE FROM recordings where Dateiname=?"

    Msg.msg("DEBUG","rows: " + str(rows))

    # Ein Lock ist hier nicht nötig, da Downloads immer in
    # einem eigene Aufruf von mtv_cli stattfinden

    cursor = self.open()
    cursor.executemany(DEL_STMT,rows)
    changes = self.db.total_changes
    self.commit()
    self.close()
    return changes

  # ------------------------------------------------------------------------

  def read_recs(self,Dateiname=None):
    """Aufnahmen auslesen. """

    if Dateiname:
      SEL_STMT = "SELECT * from recordings where Dateiname=?"
    else:
      SEL_STMT = "SELECT * from recordings"

    Msg.msg("DEBUG","SQL-Query: %s" % SEL_STMT)
    cursor = self.open()
    try:
      if Dateiname:
        cursor.execute(SEL_STMT,(Dateiname,))
      else:
        cursor.execute(SEL_STMT)
      rows = cursor.fetchall()
    except sqlite3.OperationalError as e:
      Msg.msg("DEBUG","SQL-Fehler: %s" % e)
      rows = None
    self.close()
    return rows
