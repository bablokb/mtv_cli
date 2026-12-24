#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ---------------------------------------------------------------------------
# Mediathekview auf der Kommandozeile (Webinterface)
#
# Einfaches Webinterface auf Basis von Bottle
#
# Author: Bernhard Bablok
# License: GPL3
#
# Website: https://github.com/bablokb/mtv_cli
#
# ---------------------------------------------------------------------------

# --- System-Imports   ------------------------------------------------------

import os, json, shutil, socket, subprocess, threading
from urllib.parse import quote
from argparse import ArgumentParser
from multiprocessing import Process
from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIServer
import configparser

import bottle
from bottle import route

# --- eigene Imports   ------------------------------------------------------

import mtv_cli
from mtv_const    import FILME_SQLITE, MTV_CLI_HOME
from mtv_filmdb   import FilmDB as FilmDB
from mtv_msg      import Msg as Msg
from mtv_download import download_filme
from mtv_config   import CONFIG_DATEI, GRUPPEN, Konfiguration, UngueltigeWerte

# --- Hilfsklasse für Optionen   --------------------------------------------

class Options:
  pass

# --- Webserver mit mehreren Threads   --------------------------------------

class ThreadServer(ThreadingMixIn,WSGIServer):
  """Webserver, der während der Auslieferung großer Dateien bedienbar bleibt"""
  daemon_threads = True

def nacheinander(funktion):
  """Bottle-Plugin: Anfragen einzeln bearbeiten.

  FilmDB verträgt keine gleichzeitigen Zugriffe. Nur die Auslieferung von
  Dateien läuft parallel, sie beginnt erst nach dem Ende der Funktion.
  """
  def gesperrt(*args,**kwargs):
    with SPERRE:
      return funktion(*args,**kwargs)
  return gesperrt

SPERRE = threading.Lock()
bottle.install(nacheinander)

# --- Webroot dynamisch bestimmen   -----------------------------------------

def get_webroot(pgm):
  pgm_dir = os.path.dirname(os.path.realpath(pgm))
  return os.path.realpath(os.path.join(pgm_dir,"..","lib","mtv_cli","web"))

def get_webpath(path):
  return os.path.join(WEB_ROOT,path)

# --- JSON-Antworten   -------------------------------------------------------

def json_liste(eintraege):
  """Liste als JSON-Antwort ausliefern.

  Die Tabellen im Browser erwarten immer ein Array, auch ein leeres.
  """
  bottle.response.content_type = 'application/json'
  return json.dumps(eintraege)

def json_fehler(status,meldung,**weitere):
  """Fehlermeldung mit HTTP-Status als JSON-Antwort ausliefern"""
  bottle.response.status = status
  return dict(msg=meldung,**weitere)

# --- Herkunft einer Anfrage prüfen   ----------------------------------------

def ist_eigene_anfrage():
  """Aufrufe von fremden Webseiten erkennen (jQuery setzt diesen Header)"""
  return bottle.request.headers.get('X-Requested-With') == 'XMLHttpRequest'

# --- IDs aus der Anfrage lesen   --------------------------------------------

def get_ids():
  """Film-IDs aus dem Request-Parameter ids als Liste zurückgeben"""
  return (bottle.request.forms.get('ids') or "").split()

# --- Steuerung der Downloads   ----------------------------------------------

class DownloadSteuerung:
  """Startet Downloads und merkt sich, welche Filme gerade geladen werden.

  Ohne diese Buchführung würde ein zweiter Start denselben Film noch einmal
  in dieselbe Datei laden.
  """

  # ------------------------------------------------------------------------

  def __init__(self,options):
    """Constructor"""
    self.options   = options
    self.vorgaenge = []            # Liste von (Prozess, Menge der Film-IDs)

  # ------------------------------------------------------------------------

  def _in_arbeit(self):
    """IDs aller Filme aus noch laufenden Vorgängen zurückgeben"""
    self.vorgaenge = [v for v in self.vorgaenge if v[0].is_alive()]
    return set().union(*[ids for _,ids in self.vorgaenge])

  # ------------------------------------------------------------------------

  def starte(self,ids=None):
    """Ausgewählte Filme laden, ohne ids alle noch nicht fertigen.

    Gibt die Anzahl der gestarteten und der schon laufenden Filme zurück.
    """
    status = {row['_ID']: row['STATUS']
              for row in self.options.filmDB.read_downloads() or []}
    if ids is None:
      wahl = {id for id in status if status[id] in ('V','F','A')}
    else:
      wahl = {id for id in ids if id in status}

    # Filme eines Vorgangs mit Status F oder K sind schon abgearbeitet
    laufend = {id for id in wahl & self._in_arbeit()
               if status[id] not in ('F','K')}
    neu     = wahl - laufend
    if neu:
      for id in neu:
        if status[id] in ('F','K'):
          self.options.filmDB.update_downloads(id,'V')
      prozess = Process(target=download_filme,
                        args=(self.options,"'V','S','A'",neu))
      prozess.start()
      self.vorgaenge.append((prozess,neu))
    return len(neu),len(laufend)

# --- Statische Routen   ----------------------------------------------------

@route('/css/<filepath:path>')
def css_pages(filepath):
    print(filepath)
    return bottle.static_file(filepath, root=get_webpath('css'))

@route('/js/<filepath:path>')
def js_pages(filepath):
    return bottle.static_file(filepath, root=get_webpath('js'))

@route('/images/<filepath:path>')
def images(filepath):
    return bottle.static_file(filepath, root=get_webpath('images'))

# --- Hauptseite   ----------------------------------------------------------

@route('/')
def main_page():
  tpl = bottle.SimpleTemplate(name="index.html",lookup=[WEB_ROOT])
  return tpl.render(gruppen=GRUPPEN,config_datei=CONFIG_DATEI)

# --- Status   --------------------------------------------------------------

@route('/status')
def status():
  """Übersicht für die Startseite"""
  result = {"_akt": "unbekannt", "_download": "unbekannt", "_anzahl": "0"}
  for row in options.filmDB.read_status(list(result)) or []:
    if row['key'] == "_anzahl":
      result["_anzahl"] = row['text']
    else:
      result[row['key']] = row['Zeit'].strftime("%d.%m.%Y %H:%M")

  # Downloads je Status-Code, Bedeutung siehe FilmDB.read_downloads()
  downloads = dict.fromkeys("VSAFK",0)
  for row in options.filmDB.read_downloads() or []:
    downloads[row['STATUS']] += 1

  groessen = []
  for row in options.filmDB.read_recs() or []:
    try:
      groessen.append(os.path.getsize(row['DATEINAME']))
    except OSError:
      pass                       # Datei fehlt, siehe dateien()

  result.update(downloads=downloads,dateien=len(groessen),
                groesse=sum(groessen),frei=freier_speicher())
  Msg.msg("DEBUG","Status: " + str(result))
  return result

def freier_speicher():
  """Freien Platz für Downloads in Bytes zurückgeben, None falls unbekannt"""
  # erstes vorhandenes Verzeichnis oberhalb des festen Teils des Zielpfads
  pfad = os.path.dirname(options.config["ZIEL_DOWNLOADS"].split('{')[0]) or '.'
  while not os.path.exists(pfad) and pfad != os.path.dirname(pfad):
    pfad = os.path.dirname(pfad)
  return shutil.disk_usage(pfad).free if os.path.exists(pfad) else None

# --- Suche   ---------------------------------------------------------------

@route('/suche',method='POST')
def suche():
  # Auslesen Request-Parameter
  such_args = []
  token = bottle.request.forms.getunicode("global")
  if token:
    such_args.append(token)
  for arg in ['sender','thema','datum','titel','beschreibung']:
    token = bottle.request.forms.getunicode(arg)
    if token:
      such_args.append(arg+':'+token)
  Msg.msg("DEBUG","Suchbegriffe: " + str(such_args))

  # Film-DB abfragen
  statement = options.filmDB.get_query(such_args)
  rows = options.filmDB.execute_query(statement)

  # Ergebnis aufbereiten
  result = []
  for row in rows:
    item = {}
    item['DATUM'] = row['DATUM'].strftime("%d.%m.%y")
    for key in ['SENDER','THEMA','TITEL','DAUER','BESCHREIBUNG','_ID']:
      item[key] = row[key]
    result.append(item)

  Msg.msg("DEBUG","Anzahl Treffer: %d" % len(result))
  bottle.response.content_type = 'application/json'
  return json.dumps(result)

# --- Downloads   -----------------------------------------------------------

@route('/downloads',method='POST')
def downloads():
  # Film-DB abfragen
  rows = options.filmDB.read_downloads()
  if not rows:
    Msg.msg("DEBUG","Keine vorgemerkten Filme vorhanden")
    return json_liste([])

  # Liste aufbereiten
  result = []
  for row in rows:
    item = {}
    item['DATUM']       = row['DATUM'].strftime("%d.%m.%y")
    item['DATUMSTATUS'] = row['DATUMSTATUS'].strftime("%d.%m.%y")
    for key in ['STATUS','SENDER','THEMA','TITEL','DAUER','_ID']:
      item[key] = row[key]
    result.append(item)

  Msg.msg("DEBUG","Anzahl Einträge in Downloadliste: %d" % len(result))
  return json_liste(result)

# --- Dateien   -------------------------------------------------------------

@route('/dateien',method='POST')
def dateien():
  # Film-DB abfragen
  rows = options.filmDB.read_recs()
  if not rows:
    Msg.msg("DEBUG","Keine Dateien gefunden")
    return json_liste([])

  # Liste aufbereiten
  result = []
  deleted = []
  for row in rows:
    dateiname = row['DATEINAME']
    if not os.path.exists(dateiname):
      Msg.msg("WARN","Datei %s existiert nicht" % dateiname)
      deleted.append((dateiname,))
      continue

    item = {}
    item['DATEI']       = os.path.basename(dateiname)
    item['GROESSE']     = os.path.getsize(dateiname)
    item['DATUMFILM']   = row['DATUMFILM'].strftime("%d.%m.%y")
    item['DATUMDATEI']  = row['DATUMDATEI'].strftime("%d.%m.%y")
    for key in ['SENDER','TITEL','BESCHREIBUNG','DATEINAME']:
      item[key] = row[key]
    result.append(item)

  # Löschen nicht mehr vorhandener Dateien
  if deleted:
    Msg.msg("DEBUG","Lösche %d Einträge in Aufnahmelisteliste" % len(deleted))
    options.filmDB.delete_recs(deleted)

  # Ergebnis ausliefern
  Msg.msg("DEBUG","Anzahl Einträge in Dateilisteliste: %d" % len(result))
  return json_liste(result)

# --- Datei löschen   -------------------------------------------------------

@route('/del_datei',method='POST')
def del_datei():
  """Eine oder mehrere Dateien löschen (Request-Parameter name)"""
  namen = bottle.request.forms.decode().getall('name')
  Msg.msg("DEBUG","Löschanforderung (Dateinamen: %s)" % namen)
  if not namen:
    return json_fehler(400,"Kein Dateiname angegeben")

  geloescht = [name for name in namen if loesche_aufnahme(name)]
  fehler    = len(namen) - len(geloescht)
  if len(geloescht) == 1:
    msg = "Datei erfolgreich gelöscht"
  else:
    msg = "%d Dateien gelöscht" % len(geloescht)
  if fehler:
    return json_fehler(400,"%s, %d nicht gelöscht" % (msg,fehler))
  return {"msg": msg}

def loesche_aufnahme(dateiname):
  """Datei löschen, wenn sie in der Aufnahme-DB steht.

  Gibt True zurück, wenn die Datei gelöscht wurde.
  """
  if not options.filmDB.read_recs(dateiname):
    Msg.msg("WARN","Dateiname %s nicht in Film-DB" % dateiname)
    return False
  try:
    os.unlink(dateiname)
  except OSError as e:
    Msg.msg("ERROR","Datei %s nicht gelöscht: %s" % (dateiname,e))
    return False
  options.filmDB.delete_recs([(dateiname,)])
  Msg.msg("INFO","Datei %s gelöscht" % dateiname)
  return True

# --- Datei herunterladen   -------------------------------------------------

@route('/get_datei',method='GET')
def get_datei():
  """ Datei herunterladen """

  # get name-parameter
  dateiname = bottle.request.query.getunicode('name')
  Msg.msg("DEBUG", "Downloadanforderung (Dateiname: %s)" % dateiname)

  bottle.response.content_type = 'application/json'

  if dateiname is None:
    msg = '"kein Dateiname angegeben"'
    bottle.response.status       = 400                 # bad request
    return '{"msg": ' + msg +'}'

  # Überprüfen, ob Dateiname in Film-DB existiert
  rows = options.filmDB.read_recs(dateiname)
  if not rows:
    Msg.msg("WARN", "Dateiname %s nicht in Film-DB" % dateiname)
    msg = '"Ungültiger Dateiname"'
    bottle.response.status       = 400                 # bad request
    return '{"msg": ' + msg +'}'

  if not os.path.exists(dateiname):
    msg = '"Dateiname existiert nicht"'
    bottle.response.status       = 404                # not found
    return '{"msg": ' + msg +'}'

  # Datei stückweise ausliefern (nicht komplett in den Speicher laden)
  name = os.path.basename(dateiname)
  response = bottle.static_file(name,
    root=os.path.dirname(os.path.abspath(dateiname)),mimetype='video/mp4')
  if response.status_code < 400:
    # HTTP-Header vertragen keine Unicode-Zeichen, daher RFC 5987
    response.set_header('Content-Disposition',
      "attachment; filename*=UTF-8''%s" % quote(name))
  return response

# --- Vormerken   -----------------------------------------------------------

@route('/vormerken',method='POST')
def vormerken():
  # Auslesen Request-Parameter
  ids = bottle.request.forms.get('ids').split(" ")
  dates = bottle.request.forms.get('dates').split(" ")
  Msg.msg("DEBUG","IDs: " + str(ids))
  Msg.msg("DEBUG","Datum: " + str(dates))

  inserts = []
  i = 0
  for id in ids:
    inserts.append((id,dates[i],'V'))
    i += 1
  Msg.msg("DEBUG","inserts: " + str(inserts))
  changes = options.filmDB.save_downloads(inserts)
  Msg.msg("DEBUG","changes: " + str(changes))

  bottle.response.content_type = 'application/json'
  msg = '"%d von %d Filme vorgemerkt für den Download"' % (changes,len(ids))
  return '{"msg": ' + msg +'}'

# --- Aktualisieren   -------------------------------------------------------

@route('/aktualisieren',method='GET')
def aktualisieren():
  """Filmliste im Hintergrund aktualisieren"""
  # Neues Objekt, damit das Höchstalter ab heute und mit der aktuellen
  # Einstellung berechnet wird
  options.filmDB = FilmDB(options)
  p = Process(target=mtv_cli.do_update,args=(options,))
  p.start()
  bottle.response.content_type = 'application/json'
  return '{"msg": "Aktualisierung angestoßen"}'

# --- Download   ------------------------------------------------------------

@route('/download',method='POST')
def download():
  """Ausgewählte Filme laden, ohne Auswahl alle noch nicht fertigen"""
  neu,laufend = steuerung.starte(get_ids() or None)
  if neu:
    msg = "Download gestartet: %d %s" % (neu,"Film" if neu == 1 else "Filme")
  else:
    msg = "Kein Download gestartet"
  if laufend:
    msg += " (%d schon in Arbeit)" % laufend
  Msg.msg("INFO",msg)
  return {"msg": msg}

# --- Vorgemerkte Downloads löschen   ---------------------------------------

@route('/loeschen',method='POST')
def loeschen():
  """Einträge der Vormerkliste löschen, die Filmdateien bleiben erhalten"""
  ids = get_ids()
  Msg.msg("DEBUG","IDs: " + str(ids))
  if not ids:
    return json_fehler(400,"Keine Einträge angegeben")

  # delete_downloads braucht Array von Tuplen
  changes = options.filmDB.delete_downloads([(id,) for id in ids])
  msg = "%d %s gelöscht" % (changes,"Eintrag" if changes == 1 else "Einträge")
  Msg.msg("INFO",msg)
  return {"msg": msg}

# --- System   --------------------------------------------------------------

@route('/sysinfo')
def sysinfo():
  """Angaben zum Rechner für die Seite System"""
  info = {"host": socket.gethostname(), "uptime": "unbekannt", "frei": "unbekannt"}
  try:
    with open('/proc/uptime') as f:
      minuten = int(float(f.read().split()[0])) // 60
    info["uptime"] = "%d Tage, %d Std., %d Min." % (
      minuten // 1440, minuten // 60 % 24, minuten % 60)
  except OSError:
    pass
  frei = freier_speicher()
  if frei is not None:
    info["frei"] = "%.1f GB" % (frei / 1e9)
  return info

def system_befehl(aktion,meldung):
  """Rechner über systemctl neu starten oder herunterfahren"""
  if not ist_eigene_anfrage():
    return json_fehler(403,"Nicht erlaubt")
  cmd = ['systemctl',aktion]
  if os.geteuid() != 0:
    cmd = ['sudo','-n'] + cmd
  try:
    subprocess.run(cmd,check=True,timeout=10)
  except (OSError, subprocess.SubprocessError) as e:
    Msg.msg("ERROR","%s fehlgeschlagen: %s" % (aktion,e))
    return json_fehler(500,"Fehlgeschlagen. Fehlen dem Dienst die Rechte?")
  return {"msg": meldung}

@route('/reboot',method='POST')
def reboot():
  return system_befehl('reboot',"Neustart wird ausgeführt")

@route('/shutdown',method='POST')
def shutdown():
  return system_befehl('poweroff',"Rechner wird heruntergefahren")

# --- Einstellungen   -------------------------------------------------------

@route('/einstellungen',method='GET')
def einstellungen():
  """Aktuelle Werte der Konfigurationsdatei liefern"""
  try:
    werte = konfiguration.lese_werte()
  except (OSError,ValueError,configparser.Error) as e:
    Msg.msg("ERROR","Konfiguration nicht lesbar: %s" % e)
    return json_fehler(500,"Die Konfigurationsdatei ist nicht lesbar.")
  return {"werte": werte, "schreibbar": konfiguration.ist_schreibbar()}

@route('/einstellungen',method='POST')
def einstellungen_speichern():
  """Geänderte Werte prüfen, speichern und soweit möglich sofort anwenden"""
  if not ist_eigene_anfrage():
    return json_fehler(403,"Nicht erlaubt")
  # decode() liefert die Formularwerte als Unicode
  eingaben = dict(bottle.request.forms.decode())
  try:
    geaendert = konfiguration.speichere(eingaben)
  except UngueltigeWerte as e:
    return json_fehler(400,"Nicht gespeichert. Bitte die markierten Werte prüfen.",
                       fehler=e.fehler)
  except (OSError,ValueError,RuntimeError,configparser.Error) as e:
    Msg.msg("ERROR","Konfiguration nicht gespeichert: %s" % e)
    return json_fehler(500,"Speichern fehlgeschlagen: %s" % e)

  if not geaendert:
    return {"msg": "Keine Änderungen"}
  Msg.msg("INFO","Einstellungen geändert: %s" % ", ".join(geaendert))
  config_anwenden()
  msg = "Einstellungen gespeichert."
  if "PORT" in geaendert or "HOST" in geaendert:
    msg += " Port und Adresse gelten erst nach einem Neustart."
  return {"msg": msg}

def config_anwenden():
  """Gespeicherte Konfiguration in den laufenden Webserver übernehmen"""
  options.config.update(mtv_cli.get_config(konfiguration.lese_parser()))
  if not options.level:
    Msg.level = options.config["MSG_LEVEL"]

# --- Kommandozeilenparser   ------------------------------------------------

def get_parser():
  parser = ArgumentParser(add_help=False,
    description='Simpler Webserver für Mediathekview auf der Kommandozeile')

  parser.add_argument('-d', '--db', metavar='Datei',
    dest='dbfile', default=FILME_SQLITE,
    help='Datenbankdatei')
  parser.add_argument('-l', '--level', metavar='Log-Level',
    dest='level', default=None,
    help='Meldungen ab angegebenen Level ausgeben')
  parser.add_argument('-h', '--hilfe', action='help',
    help='Diese Hilfe ausgeben')
  return parser

# --- Konfiguration auslesen (mtv_web spezifisch)   -------------------------

def get_config(parser,config):
  if parser.has_section('WEB'):
    config["PORT"] = parser.getint('WEB',"PORT")
    config["HOST"] = parser.get('WEB',"HOST")
  else:
    config["PORT"] = 8026
    config["HOST"] = "0.0.0.0"

# --- Hauptprogramm   -------------------------------------------------------

if __name__ == '__main__':
  # Konfiguration lesen
  config_parser = configparser.RawConfigParser()
  config_parser.read(CONFIG_DATEI)
  config = mtv_cli.get_config(config_parser)
  get_config(config_parser,config)

  # Optionen lesen
  opt_parser = get_parser()
  options = opt_parser.parse_args(namespace=Options)

  # Message-Klasse konfigurieren
  if options.level:
    Msg.level = options.level
  else:
    Msg.level = config["MSG_LEVEL"]

  # Verzeichnis HOME/.mediathek3 anlegen
  if not os.path.exists(MTV_CLI_HOME):
    os.mkdir(MTV_CLI_HOME)

  # Globale Objekte anlegen
  options.upd_src = "auto"
  options.config = config
  options.filmDB = FilmDB(options)
  konfiguration  = Konfiguration()
  steuerung      = DownloadSteuerung(options)

  # Server starten
  WEB_ROOT = get_webroot(__file__)
  Msg.msg("DEBUG","Web-Root Verzeichnis: %s" % WEB_ROOT)
  # Der Debug-Modus ist nur lokal erreichbar. Er gilt deshalb nur für die
  # Option --level und nicht für die Einstellung MSG_LEVEL.
  if options.level == "DEBUG":
    Msg.msg("DEBUG","Starte den Webserver im Debug-Modus")
    bottle.run(host='localhost', port=config["PORT"], debug=True,reloader=True)
  else:
    bottle.run(host=config["HOST"], port=config["PORT"], debug=False,reloader=False,
               server_class=ThreadServer)
