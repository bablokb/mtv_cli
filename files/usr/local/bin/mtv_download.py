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
from subprocess import DEVNULL,STDOUT
from multiprocessing.pool import ThreadPool

# --- eigene Imports   ------------------------------------------------------

from mtv_msg    import Msg as Msg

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

def download_film(options,film):
  """Download eines einzelnen Films"""

  # Infos zusammensuchen
  _id = film._id
  size,url = film.get_url(options.config["QUALITAET"])
  if not url.startswith(("http://","https://")):
    Msg.msg("ERROR","Ungültige URL: %r" % url)
    options.filmDB.update_downloads(_id,'F')
    return 1
  rep_tab = str.maketrans(
    options.config.get("REP_TAB_FROM", REP_TAB_FROM),
    options.config.get("REP_TAB_TO", REP_TAB_TO)
    )
  film.thema = film.thema.translate(rep_tab)
  film.titel = film.titel.translate(rep_tab)
  ext        = url.split(".")[-1].lower()

  # Kommando bei Playlisten anpassen. Die Extension der gespeicherten Datei
  # wird auf mp4 geändert
  if ext.startswith('m3u'):
    cmd   = options.config["CMD_DOWNLOADS_M3U"]
    ext   = 'mp4'
    isM3U = True
  else:
    cmd = options.config["CMD_DOWNLOADS"]
    isM3U = False

  ziel = options.config["ZIEL_DOWNLOADS"].format(ext=ext, **film.asDict())
  if isM3U:
    cmd = build_shell_cmd(cmd,ziel=ziel,url=url)
  else:
    args = build_args(cmd,ziel=ziel,url=url)

  # Zielverzeichnis erstellen
  ziel_dir = os.path.dirname(ziel)
  os.makedirs(ziel_dir,exist_ok=True)

  # Download ausführen
  options.filmDB.update_downloads(_id,'A')
  Msg.msg("INFO","Start Download (%s) %s" % (size,film.titel[0:50]))
  if isM3U:
    Msg.msg("DEBUG","Kommando: %s" % cmd)
    p = subprocess.Popen(cmd,shell=True,stdout=DEVNULL, stderr=STDOUT)
  else:
    Msg.msg("DEBUG","Kommando: %r" % args)
    p = subprocess.Popen(args,stdout=DEVNULL, stderr=STDOUT)
  p.wait()
  rc = p.returncode
  Msg.msg("INFO",
      "Ende  Download (%s) %s (Return-Code: %d)" % (size,film.titel[0:50],rc))

  # Download Check mit ffmpeg
  movie_check = options.config.get("MOVIE_CHECK","false")

  if rc==0 and movie_check == "true":
    Msg.msg("INFO", "Start Film Check %s" % (film.titel[0:50]))
    check = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", ziel, "-f", "null", "-"],
        stdout=DEVNULL,
        stderr=subprocess.PIPE,
        text=True
    )
    Msg.msg("INFO", "Ende Film Check %s" % (film.titel[0:50]))

    if check.stderr:
        Msg.msg("ERROR", "ffmpeg meldet Fehler:\n%s" % check.stderr)
        rc = 1

  if rc==0:
    options.filmDB.update_downloads(_id,'K')
    options.filmDB.save_recs(_id,ziel)
  else:
    options.filmDB.update_downloads(_id,'F')

  return rc

# --- Download aller Filme   -----------------------------------------------

def download_filme(options,status="'V','F','A'",ids=None):
  """Vorgemerkte Filme mit passendem Status herunterladen.

  ids beschränkt den Download auf Filme mit diesen IDs.
  """
  # Filme lesen
  filme = options.filmDB.read_downloads(ui=False,status=status)
  if ids is not None:
    filme = [film for film in filme if film._id in ids]

  if not filme:
    Msg.msg("INFO","Keine vorgemerkten Filme vorhanden")
    return

  if options.config["NUM_DOWNLOADS"] == 1:
    # Spezialbehandlung (erleichtert Debugging)
    for film in filme:
      download_film(options,film)
  else:
    with ThreadPool(options.config["NUM_DOWNLOADS"]) as pool:
      for film in filme:
        pool.apply_async(download_film,(options,film))
      pool.close()
      pool.join()

  options.filmDB.save_status('_download')
