#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# --------------------------------------------------------------------------
# Mediathekview auf der Kommandozeile
#
# Suche in der Filmliste
#
#   Suchbedingung: übersetzt Suchbegriffe in eine SQL-Bedingung
#   Filmsuche:     Suche und Vorschläge für das Webinterface
#
# Author: Bernhard Bablok
# License: GPL3
#
# Website: https://github.com/bablokb/mtv_cli
#
# --------------------------------------------------------------------------

# --- System-Imports   -----------------------------------------------------

import collections, datetime, re

# --- eigene Imports   ------------------------------------------------------

from mtv_fassungen import fasse_zusammen, trenne_fassung

# --- Hilfsfunktionen   -----------------------------------------------------

def iso_datum(text):
  """Deutsches Datum in ISO-Datum umwandeln, ValueError falls ungültig"""
  for muster in ("%d.%m.%Y","%d.%m.%y"):
    try:
      return datetime.datetime.strptime(text.strip(),muster).date().isoformat()
    except ValueError:
      pass
  raise ValueError("Ungültiges Datum: %s" % text)

# --- Suchbedingung   -------------------------------------------------------

class Suchbedingung:
  """WHERE-Teil einer Suche.

  Suchtexte stehen nie im SQL-Text, sondern in werte. Deshalb sind auch
  Apostrophe und andere Sonderzeichen erlaubt.
  """

  VOLLTEXT = ("Sender","Thema","Titel","Beschreibung")
  SPALTEN  = {name.lower() for name in VOLLTEXT + (
    "Datum","Zeit","Dauer","Groesse","Url","Website","Url_Untertitel",
    "Url_RTMP","Url_Klein","Url_RTMP_Klein","Url_HD","Url_RTMP_HD","DatumL",
    "Url_History","Geo","neu","_id")}
  OPERATOREN = {"und": "and", "and": "and", "oder": "or", "or": "or"}

  # ------------------------------------------------------------------------

  def __init__(self):
    """Constructor"""
    self.teile  = []             # Bedingungen und Operatoren
    self.werte  = []             # Werte für die Platzhalter
    self._offen = False          # True, wenn als nächstes ein Operator fehlt

  # ------------------------------------------------------------------------

  @classmethod
  def aus_begriffen(cls,begriffe):
    """Bedingung aus der Suchsyntax der Kommandozeile (siehe README)"""
    bedingung = cls()
    for begriff in begriffe:
      name,trenner,wert = begriff.partition(":")
      if begriff in cls.OPERATOREN:
        bedingung._operator(cls.OPERATOREN[begriff])
      elif begriff in ("(",")"):
        bedingung._klammer(begriff)
      elif trenner and name.lower() in cls.SPALTEN:
        bedingung.feld(name,wert)
      else:
        bedingung.volltext(begriff)
    return bedingung

  # ------------------------------------------------------------------------

  def _operator(self,operator):
    """Operator des Benutzers übernehmen"""
    self.teile.append(operator)
    self._offen = False

  # ------------------------------------------------------------------------

  def _klammer(self,klammer):
    """Klammer des Benutzers übernehmen"""
    if klammer == "(" and self._offen:
      self.teile.append("and")
    self.teile.append(klammer)
    self._offen = klammer == ")"

  # ------------------------------------------------------------------------

  def _ergaenze(self,sql,werte,operator):
    """Bedingung anhängen, ohne Operator des Benutzers mit dem angegebenen"""
    if self._offen:
      self.teile.append(operator)
    self.teile.append("(%s)" % sql)
    self.werte += werte
    self._offen = True

  # ------------------------------------------------------------------------

  def feld(self,name,text):
    """Suche in einem Feld"""
    if name.lower() == "datum":
      sql,werte = self._datum(text)
    else:
      sql,wert = self._enthaelt(name,text)
      werte    = [wert]
    self._ergaenze(sql,werte,"and")

  # ------------------------------------------------------------------------

  def volltext(self,text):
    """Suche in Sender, Thema, Titel und Beschreibung"""
    paare = [self._enthaelt(name,text) for name in self.VOLLTEXT]
    self._ergaenze(" or ".join(sql for sql,_ in paare),
                   [wert for _,wert in paare],"or")

  # ------------------------------------------------------------------------

  def _enthaelt(self,name,text):
    """(SQL,Wert) für "Feld enthält Text" ohne Beachtung der Großschreibung"""
    if text.isascii():
      return "%s like ?" % name,"%" + text + "%"
    # LIKE unterscheidet bei Umlauten zwischen groß und klein, daher GLOB mit
    # beiden Schreibweisen. % und _ bleiben wie bei LIKE Platzhalter.
    muster = "".join(
      {"%": "*", "_": "?"}.get(z) or
      ("[%s%s]" % (z.lower(),z.upper()) if len(z.upper()) == 1 else "[%s]" % z)
      for z in text)
    return "%s glob ?" % name,"*" + muster + "*"

  # ------------------------------------------------------------------------

  def _datum(self,text):
    """(SQL,Werte) für ein Datum, einen Vergleich (>=xxx) oder Bereich (xxx-yyy)"""
    vergleich,rest = re.match(r"\s*([<>=]{0,2})(.*)",text,re.S).groups()
    if vergleich:
      if vergleich not in ("<",">","=","<=",">=","<>","=="):
        raise ValueError("Ungültiger Vergleich: %s" % vergleich)
      return "Datum %s ?" % vergleich,[iso_datum(rest)]
    if "-" in rest:
      von,bis = rest.split("-",1)
      return "Datum between ? and ?",[iso_datum(von),iso_datum(bis)]
    return "Datum = ?",[iso_datum(rest)]

  # ------------------------------------------------------------------------

  def sql(self):
    """WHERE-Klausel, leer ohne Bedingungen"""
    return " where " + " ".join(self.teile) if self.teile else ""

# --- Filmsuche   -----------------------------------------------------------

class Filmsuche:
  """Suche und Vorschläge für das Webinterface"""

  MAX_FILME      = 1000
  MAX_VORSCHLAEGE = 12
  FELDER         = ("sender","thema","datum","titel","beschreibung")

  # ------------------------------------------------------------------------

  def __init__(self,filmDB,eingaben):
    """Constructor. eingaben enthält die Texte der Suchfelder."""
    self.filmDB   = filmDB
    self.eingaben = {name: eingaben.get(name,"").strip()
                     for name in self.FELDER + ("global",)}

  # ------------------------------------------------------------------------

  def _bedingung(self,ohne=None):
    """Bedingung aus allen ausgefüllten Feldern, ohne das angegebene"""
    bedingung = Suchbedingung()
    if self.eingaben["global"]:
      bedingung.volltext(self.eingaben["global"])
    for name in self.FELDER:
      if self.eingaben[name] and name != ohne:
        bedingung.feld(name,self.eingaben[name])
    return bedingung

  # ------------------------------------------------------------------------

  def suche(self,zusammenfassen):
    """Neueste passende Filme.

    Ergebnis ist (Liste von Gruppen, True falls es weitere Treffer gibt).
    Eine Gruppe enthält die Fassungen eines Films, siehe fasse_zusammen().
    """
    bedingung = self._bedingung()
    rows = self.filmDB.execute_query(
      "select Sender,Thema,Titel,Datum,Zeit,Dauer,Beschreibung,_id from filme" +
      bedingung.sql() + " order by Datum desc,Zeit desc limit ?",
      bedingung.werte + [self.MAX_FILME + 1])
    filme = rows[:self.MAX_FILME]
    if zusammenfassen:
      gruppen = fasse_zusammen(filme)
    else:
      gruppen = [[(film,trenne_fassung(film['TITEL'])[1])] for film in filme]
    return gruppen,len(rows) > self.MAX_FILME

  # ------------------------------------------------------------------------

  def vorschlaege(self,feld):
    """Vorschläge für ein Suchfeld, passend zu den übrigen Feldern"""
    if feld == "datum":
      return self._datumsvorschlaege()
    if feld == "beschreibung":
      return self._wortvorschlaege()
    if feld not in ("sender","thema","titel"):
      return []
    bedingung = self._bedingung()
    rows = self.filmDB.execute_query(
      # Texte, die mit der Eingabe beginnen, stehen vorn
      "select distinct {0} as wert from filme{1} "
      "order by {0} like ? desc,{0} collate nocase limit ?".format(
        feld,bedingung.sql()),
      bedingung.werte + [self.eingaben[feld] + "%",self.MAX_VORSCHLAEGE])
    return [row["wert"] for row in rows]

  # ------------------------------------------------------------------------

  def _datumsvorschlaege(self):
    """Tage, an denen es passende Filme gibt, der neueste zuerst.

    Die Filmliste enthält auch Vorschauen mit einem Datum in der Zukunft.
    Sie sind als Vorschlag nicht sinnvoll.
    """
    bedingung = self._bedingung(ohne="datum")
    bedingung.feld("datum","<=" + datetime.date.today().strftime("%d.%m.%Y"))
    rows = self.filmDB.execute_query(
      "select distinct Datum from filme" + bedingung.sql() +
      " order by Datum desc",bedingung.werte)
    tage = [row['DATUM'].strftime("%d.%m.%Y") for row in rows]
    return [tag for tag in tage
            if tag.startswith(self.eingaben["datum"])][:self.MAX_VORSCHLAEGE]

  # ------------------------------------------------------------------------

  def _wortvorschlaege(self):
    """Häufigste Fortsetzungen der Eingabe in passenden Beschreibungen"""
    text = self.eingaben["beschreibung"]
    if not text:
      return []
    bedingung = self._bedingung()
    rows = self.filmDB.execute_query(
      "select Beschreibung from filme" + bedingung.sql() + " limit 500",
      bedingung.werte)
    muster  = re.compile(r"\b" + re.escape(text) + r"\w*",re.IGNORECASE)
    anzahl  = collections.Counter(
      wort for row in rows for wort in set(muster.findall(row['BESCHREIBUNG'])))
    return [wort for wort,_ in anzahl.most_common(self.MAX_VORSCHLAEGE)]
