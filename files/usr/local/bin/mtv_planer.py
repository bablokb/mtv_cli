#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# --------------------------------------------------------------------------
# Mediathekview auf der Kommandozeile (Webinterface)
#
# Ablauf der Downloads im Webdienst
#
#   Zeitfenster:    berechnet Beginn und Ende des Downloadzeitfensters
#   Downloadplaner: startet, überwacht und beendet Downloads
#
# Author: Bernhard Bablok
# License: GPL3
#
# Website: https://github.com/bablokb/mtv_cli
#
# --------------------------------------------------------------------------

# --- System-Imports   -----------------------------------------------------

import datetime, threading, time

# --- eigene Imports   ------------------------------------------------------

from mtv_download    import Download, lese_rate, pruefe_url
from mtv_filmdb      import FilmDB
from mtv_fortschritt import Fortschritt, dateigroesse
from mtv_msg         import Msg as Msg

# --- Zeitfenster   ---------------------------------------------------------

class Zeitfenster:
  """Tägliches Zeitfenster für automatische Downloads.

  Liegt das Ende vor dem Beginn, reicht das Fenster über Mitternacht.
  """

  # ------------------------------------------------------------------------

  def __init__(self,config):
    """Constructor"""
    self.aktiv  = config["ZEITFENSTER"] == "true"
    self.beginn = self._zeit(config["ZEITFENSTER_BEGINN"])
    self.ende   = self._zeit(config["ZEITFENSTER_ENDE"])
    self.ueberschreitung = datetime.timedelta(
      minutes=config["ZEITFENSTER_UEBERSCHREITUNG"])

  # ------------------------------------------------------------------------

  def _zeit(self,text):
    """Text "HH:MM" in eine Uhrzeit umwandeln"""
    return datetime.datetime.strptime(text,"%H:%M").time()

  # ------------------------------------------------------------------------

  def _am(self,tag):
    """Beginn und Ende des Fensters, das an einem Tag beginnt"""
    beginn = datetime.datetime.combine(tag,self.beginn)
    ende   = datetime.datetime.combine(tag,self.ende)
    if ende <= beginn:
      ende += datetime.timedelta(days=1)
    return beginn,ende

  # ------------------------------------------------------------------------

  def aktuelles(self,jetzt):
    """(Beginn,Ende) des laufenden Fensters, None außerhalb"""
    for tage in (0,1):
      beginn,ende = self._am(jetzt.date() - datetime.timedelta(days=tage))
      if beginn <= jetzt < ende:
        return beginn,ende
    return None

  # ------------------------------------------------------------------------

  def naechster_beginn(self,jetzt):
    """Beginn des nächsten Fensters"""
    beginn = self._am(jetzt.date())[0]
    return beginn if beginn > jetzt else beginn + datetime.timedelta(days=1)

  # ------------------------------------------------------------------------

  def ist_ueberschritten(self,jetzt):
    """Gibt True zurück, wenn auch die erlaubte Überschreitung vorbei ist"""
    if self.aktuelles(jetzt):
      return False
    letztes_ende = max(ende for ende in
      (self._am(jetzt.date() - datetime.timedelta(days=t))[1] for t in (0,1,2))
      if ende <= jetzt)
    return jetzt >= letztes_ende + self.ueberschreitung

# --- Downloadplaner   ------------------------------------------------------

class Downloadplaner(threading.Thread):
  """Lädt Filme im Hintergrund.

  Von Hand gestartete Filme kommen in eine Warteschlange und laufen sofort,
  unabhängig vom Zeitfenster. Im Zeitfenster startet der Planer zusätzlich
  offene Filme der Vormerkliste. Insgesamt laufen höchstens NUM_DOWNLOADS
  Filme gleichzeitig.
  """

  TAKT = 2                       # Sekunden zwischen zwei Durchgängen

  # ------------------------------------------------------------------------

  def __init__(self,options):
    """Constructor"""
    super().__init__(daemon=True)
    self.options       = options
    self.fortschritt   = Fortschritt(options.dbfile)
    self.sperre        = threading.RLock()   # schützt die folgenden Attribute
    self.warteschlange = []                  # IDs, von Hand gestartet
    self.threads       = {}                  # ID -> (Thread, automatisch)
    self.runde         = set()               # IDs seit dem letzten Leerlauf
    self.groessen      = {}                  # ID -> Bytes oder None
    self.versucht      = (None,set())        # (Fensterbeginn, IDs)
    self.wecker        = threading.Event()
    self.ermittler     = threading.Thread(target=self._ermittle_groessen,
                                          daemon=True)

  # --- Aufrufe aus dem Webinterface   -------------------------------------

  def starte_filme(self,ids=None):
    """Ausgewählte Filme laden, ohne ids alle noch nicht fertigen.

    Gibt die Anzahl der neuen und der schon laufenden Filme zurück.
    """
    status = {row['_ID']: row['STATUS']
              for row in self.options.filmDB.read_downloads() or []}
    if ids is None:
      wahl = [id for id in status if status[id] in ('V','F','A','P')]
    else:
      wahl = [id for id in ids if id in status]
    with self.sperre:
      belegt = (set(self.warteschlange) | set(self.threads) |
                {e["_id"] for e in self.fortschritt.laufende()})
      neu = [id for id in wahl if id not in belegt]
      self._beginne_runde()
      self.warteschlange += neu
      self.runde.update(neu)
    self.wecker.set()
    return len(neu),len(wahl)-len(neu)

  # ------------------------------------------------------------------------

  def brich_ab(self,ids=None):
    """Filme abbrechen, ohne ids alle laufenden und wartenden.

    Gibt die Anzahl der abgebrochenen Filme zurück.
    """
    with self.sperre:
      laufend = {e["_id"] for e in self.fortschritt.laufende()}
      if ids is None:
        ids = laufend | set(self.warteschlange)
      wartend = [id for id in self.warteschlange if id in ids]
      self.warteschlange = [id for id in self.warteschlange if id not in ids]
      self.runde.difference_update(ids)
      # Im selben Zeitfenster nicht gleich wieder automatisch starten
      self.versucht[1].update(ids)
    return len(wartend) + sum(
      self.fortschritt.halte_an(id,"X") for id in laufend & set(ids))

  # ------------------------------------------------------------------------

  def uebersicht(self):
    """Stand aller laufenden Downloads für die Anzeige"""
    filme   = {row['_ID']: row
               for row in self.options.filmDB.read_downloads() or []}
    laufend = [e for e in self.fortschritt.laufende() if e["_id"] in filme]
    with self.sperre:
      self.groessen.update({e["_id"]: e["gesamt"] for e in laufend})
      runde   = (self.runde | {e["_id"] for e in laufend}) & set(filme)
      wartend = len(self.warteschlange)
      gesamt  = self._gesamtfortschritt(runde,laufend,filme)
    return {
      "laufend": [{
        "_ID":     e["_id"],
        "TITEL":   filme[e["_id"]]["TITEL"],
        "SENDER":  filme[e["_id"]]["SENDER"],
        "geladen": e["geladen"],
        "gesamt":  e["gesamt"],
        "rate":    e["rate"],
        "phase":   e["phase"]
        } for e in laufend],
      "wartend":     wartend,
      "gesamt":      gesamt if laufend or wartend else None,
      "zeitfenster": self._beschreibe_fenster()
      }

  # ------------------------------------------------------------------------

  def _gesamtfortschritt(self,runde,laufend,filme):
    """Fortschritt über alle Filme der Runde, gewichtet nach Größe.

    Dazu gehören auch die vorgemerkten und angehaltenen Filme, die noch
    niemand gestartet hat. Filme mit unbekannter Größe zählen wie ein
    durchschnittlicher Film.
    """
    aktiv    = {e["_id"] for e in laufend} | set(self.warteschlange)
    offen    = {id for id in filme if filme[id]['STATUS'] in ('V','S','P')}
    fertig   = {id for id in runde if filme[id]['STATUS'] == 'K'}
    fehler   = {id for id in runde if filme[id]['STATUS'] == 'F'} - aktiv
    alle     = (runde | offen) - fehler
    groessen = {id: self._erwartete_groesse(filme[id]) for id in alle}
    bekannt  = [groesse for groesse in groessen.values() if groesse]
    mittel   = sum(bekannt) / len(bekannt) if bekannt else 1
    gewicht  = {id: groessen[id] or mittel for id in alle}
    teile    = {e["_id"]: e["geladen"] for e in laufend if e["gesamt"]}
    for id in offen - set(teile):
      if filme[id]['STATUS'] == 'P':
        teile[id] = self._teilgroesse(id)
    geladen  = (sum(gewicht[id] for id in fertig) +
                sum(min(teile[id],gewicht[id]) for id in teile if id in alle))
    summe    = sum(gewicht.values())
    rate     = sum(e["rate"] or 0 for e in laufend)
    return {
      "fertig":     len(fertig),
      "filme":      len(alle),
      "fehler":     len(fehler),
      "vorgemerkt": len(offen - aktiv),
      "anteil":     geladen / summe if summe else 0,
      # Ohne bekannte Größen ist summe nur eine Anzahl
      "rest":       (summe - geladen) / rate if bekannt and rate else None
      }

  # ------------------------------------------------------------------------

  def _erwartete_groesse(self,row):
    """Größe eines Films in Bytes, 0 falls unbekannt.

    Hat der Server sie noch nicht genannt, gilt die ungefähre Angabe der
    Filmliste (in MB, für die Qualität SD).
    """
    return self.groessen.get(row['_ID']) or int(row['GROESSE'] or 0) * 10**6

  # ------------------------------------------------------------------------

  def _teilgroesse(self,id):
    """Bytes, die von einem angehaltenen Film schon geladen sind"""
    return dateigroesse(self.fortschritt.lese(id).get("ziel"))

  # ------------------------------------------------------------------------

  def speicherbedarf(self):
    """Bytes, die für die vorgemerkten und laufenden Filme noch fehlen"""
    geladen = {e["_id"]: e["geladen"] for e in self.fortschritt.laufende()}
    bedarf  = 0
    for row in self.options.filmDB.read_downloads(status="'V','S','P','A'") or []:
      id     = row['_ID']
      if row['STATUS'] == 'P':
        geladen[id] = self._teilgroesse(id)
      bedarf += max(0,self._erwartete_groesse(row) - geladen.get(id,0))
    return bedarf

  # ------------------------------------------------------------------------

  def vergiss_groessen(self):
    """Größen neu erfragen, zum Beispiel nach einer Änderung der Qualität"""
    with self.sperre:
      self.groessen.clear()

  # ------------------------------------------------------------------------

  def _beschreibe_fenster(self):
    """Zustand des Zeitfensters für die Anzeige, None falls ausgeschaltet"""
    fenster = Zeitfenster(self.options.config)
    if not fenster.aktiv:
      return None
    jetzt    = datetime.datetime.now()
    aktuell  = fenster.aktuelles(jetzt)
    return {
      "offen": bool(aktuell),
      "zeit":  (aktuell[1] if aktuell else
                fenster.naechster_beginn(jetzt)).strftime("%d.%m. %H:%M")
      }

  # --- Ablauf im Hintergrund   --------------------------------------------

  def run(self):
    """Regelmäßig prüfen, was zu tun ist"""
    self.ermittler.start()
    while True:
      try:
        self.durchgang(datetime.datetime.now())
      except Exception as e:
        # Zum Beispiel eine gesperrte Datenbank: beim nächsten Mal klappt es
        Msg.msg("ERROR","Downloadplaner: %s" % e)
      self.wecker.wait(self.TAKT)
      self.wecker.clear()

  # ------------------------------------------------------------------------

  def durchgang(self,jetzt):
    """Fertige Threads aufräumen, Fenster beachten, neue Filme starten"""
    with self.sperre:
      fertig = [id for id,(thread,_) in self.threads.items()
                if not thread.is_alive()]
      for id in fertig:
        del self.threads[id]
      if fertig and not self.threads and not self.warteschlange:
        FilmDB(self.options).save_status('_download')

    fenster = Zeitfenster(self.options.config)
    if fenster.aktiv and fenster.ist_ueberschritten(jetzt):
      self._halte_automatische_an()

    while len(self.threads) < self.options.config["NUM_DOWNLOADS"]:
      if self._starte_aus_warteschlange():
        continue
      aktuell = fenster.aktiv and fenster.aktuelles(jetzt)
      if not aktuell or not self._starte_im_fenster(jetzt,*aktuell):
        break

  # ------------------------------------------------------------------------

  def _beginne_runde(self):
    """Nach einem Leerlauf beginnt der Gesamtfortschritt von vorn"""
    if not self.threads and not self.warteschlange:
      self.runde = set()

  # ------------------------------------------------------------------------

  def _halte_automatische_an(self):
    """Im Zeitfenster gestartete Filme bis zum nächsten Fenster anhalten"""
    with self.sperre:
      ids = [id for id,(_,automatisch) in self.threads.items() if automatisch]
    for id in ids:
      if self.fortschritt.halte_an(id,"P"):
        Msg.msg("INFO","Zeitfenster vorbei, Film %s angehalten" % id)

  # ------------------------------------------------------------------------

  def _starte_aus_warteschlange(self):
    """Nächsten von Hand gestarteten Film laden, False falls keiner wartet"""
    with self.sperre:
      if not self.warteschlange:
        return False
      id = self.warteschlange.pop(0)
      self._starte_thread(id,automatisch=False)
    return True

  # ------------------------------------------------------------------------

  def _starte_im_fenster(self,jetzt,beginn,ende):
    """Nächsten passenden Film im Zeitfenster laden, False falls keiner passt"""
    rate = lese_rate(FilmDB(self.options))
    zu_gross = None
    for id in self._kandidaten(beginn):
      dauer = self._geschaetzte_dauer(id,rate)
      if dauer is None or jetzt + dauer <= ende:
        break                    # passt oder ist nicht abschätzbar
      if zu_gross is None and dauer > ende - beginn:
        zu_gross = id
    else:
      # Filme, die in kein Fenster passen, werden auf mehrere verteilt
      if zu_gross is None:
        return False
      id = zu_gross
    with self.sperre:
      if id in self.warteschlange or id in self.threads:
        return True              # inzwischen von Hand gestartet
      self._beginne_runde()
      self.versucht[1].add(id)
      self.runde.add(id)
      self._starte_thread(id,automatisch=True)
    return True

  # ------------------------------------------------------------------------

  def _kandidaten(self,beginn):
    """Offene Filme: erst angehaltene, dann vorgemerkte, dann gescheiterte.

    Jeder Film wird je Fenster nur einmal versucht.
    """
    rows = FilmDB(self.options).read_downloads(status="'P','V','F'") or []
    rows = sorted(reversed(rows),key=lambda row: "PVF".index(row['STATUS']))
    with self.sperre:
      if self.versucht[0] != beginn:
        self.versucht = (beginn,set())
      belegt = self.versucht[1] | set(self.warteschlange) | set(self.threads)
    return [row['_ID'] for row in rows if row['_ID'] not in belegt]

  # ------------------------------------------------------------------------

  def _geschaetzte_dauer(self,id,rate):
    """Voraussichtliche Restdauer eines Films, None falls unbekannt"""
    gesamt = self._groesse(id)
    if not gesamt or not rate:
      return None
    teil = dateigroesse(self.fortschritt.lese(id).get("ziel"))
    return datetime.timedelta(seconds=max(0,gesamt-teil) / rate)

  # ------------------------------------------------------------------------

  def _groesse(self,id):
    """Größe eines Films in Bytes, None falls unbekannt"""
    if id not in self.groessen:
      film   = self._film(id)
      gesamt = None
      if film:
        download = Download(self.options,film)
        if not download.ist_playlist:
          gesamt = pruefe_url(download.url)[0]
      with self.sperre:
        self.groessen[id] = gesamt
    return self.groessen.get(id)

  # ------------------------------------------------------------------------

  def _ermittle_groessen(self):
    """Größen aller offenen Filme beim Server erfragen, einen je Takt.

    Läuft in einem eigenen Thread, damit ein langsamer Server den Start von
    Downloads nicht aufhält.
    """
    while True:
      try:
        self._erfrage_groesse()
      except Exception as e:
        Msg.msg("WARN","Größe nicht ermittelt: %s" % e)
      time.sleep(self.TAKT)

  # ------------------------------------------------------------------------

  def _erfrage_groesse(self):
    """Eine fehlende Größe erfragen, wartende Filme zuerst"""
    rows = FilmDB(self.options).read_downloads(status="'V','S','P'") or []
    with self.sperre:
      offen = [id for id in self.warteschlange + [row['_ID'] for row in rows]
               if id not in self.groessen]
    if offen:
      self._groesse(offen[0])

  # ------------------------------------------------------------------------

  def _film(self,id):
    """Film aus der Datenbank lesen, None falls er nicht mehr vorgemerkt ist"""
    filme = FilmDB(self.options).read_downloads(
      ui=False,status="'V','S','A','F','K','P','X'")
    return next((film for film in filme if film._id == id),None)

  # ------------------------------------------------------------------------

  def _starte_thread(self,id,automatisch):
    """Film in einem eigenen Thread laden"""
    film = self._film(id)
    if not film:
      self.runde.discard(id)
      return
    self.groessen.pop(id,None)   # Qualität oder Datei können sich ändern
    thread = threading.Thread(target=Download(self.options,film).lade,
                              daemon=True)
    self.threads[id] = (thread,automatisch)
    thread.start()
