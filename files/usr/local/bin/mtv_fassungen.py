#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# --------------------------------------------------------------------------
# Mediathekview auf der Kommandozeile
#
# Fassungen eines Films erkennen und zusammenfassen
#
# Die Mediatheken führen Audiodeskription, Originalfassung usw. als eigene
# Filme. Sie unterscheiden sich nur durch einen Zusatz im Titel.
#
# Author: Bernhard Bablok
# License: GPL3
#
# Website: https://github.com/bablokb/mtv_cli
#
# --------------------------------------------------------------------------

# --- System-Imports   -----------------------------------------------------

import re

# --- Wortschatz der Titelzusätze   -----------------------------------------

# Ein Zusatz besteht nur aus Wörtern dieser drei Mengen und enthält
# mindestens eine Fassung oder eine Sprache.
FASSUNGEN = set("""audiodeskription audiodeskriptiv hörfassung hörfilm ad
  gebärdensprache gebärdensprachdolmetscher gebärdendolmetscher
  gebärdenübersetzung dgs originalversion originalfassung originalton
  original originalsprache omu omeu ov of o-ton untertitel untertiteln
  untertitelt ut untertitelte""".split())
SPRACHEN  = set("""deutsch englisch französisch italienisch spanisch polnisch
  türkisch russisch ukrainisch arabisch dänisch schwedisch norwegisch
  niederländisch portugiesisch tschechisch sorbisch plattdeutsch hochdeutsch
  deutsche deutscher deutschen deutschem englische englischer englischen
  englischem französische französischer französischen französischem
  english français""".split())
FUELLWOERTER = set("""mit in und der die das auf fassung version sprache
  klare klarer einfache einfacher leichte leichter für hörgeschädigte
  - / +""".split())
# Mehrteilige Zusätze, die allein aus Füllwörtern bestehen
SPRACHSTUFEN = re.compile(r"\b(klare|einfache|leichte)r? sprache\b")

# (Muster, True falls auch eine Sprache allein als Zusatz gilt)
MUSTER = [
  (re.compile(r"\s*[(\[]([^()\[\]]+)[)\]]"),True),    # Titel (Zusatz)
  (re.compile(r"\s+[-–|]\s+([^-–|]+)$"),False),      # Titel - Zusatz
  (re.compile(r"^([^:]+):\s+"),False),                # Zusatz: Titel
  (re.compile(r"\s+(mit \w+)$"),False)                # Titel mit Zusatz
]

# --- Zusatz erkennen   -----------------------------------------------------

def _ist_zusatz(text,sprache_genuegt):
  """Gibt True zurück, wenn der Text eine Fassung beschreibt"""
  text    = text.lower()
  woerter = set(text.replace(","," ").split())
  if not woerter <= FASSUNGEN | SPRACHEN | FUELLWOERTER:
    return False
  return bool(woerter & FASSUNGEN or SPRACHSTUFEN.search(text) or
              (sprache_genuegt and woerter & SPRACHEN))

def trenne_fassung(titel):
  """Titel in (Titel ohne Zusätze, Fassung) zerlegen.

  Die Fassung ist leer, wenn der Titel keinen bekannten Zusatz hat.
  """
  zusaetze = []
  for muster,sprache_genuegt in MUSTER:
    for treffer in list(muster.finditer(titel)):
      if _ist_zusatz(treffer.group(1),sprache_genuegt):
        zusaetze.append(treffer.group(1).strip())
        titel = titel.replace(treffer.group(0),"",1)
  return titel.strip(),", ".join(zusaetze)

# --- Filme zusammenfassen   ------------------------------------------------

def _minuten(film):
  """Sendezeit in Minuten seit Mitternacht, 0 falls unbekannt"""
  teile = (film['ZEIT'] or "").split(":")
  return 60*int(teile[0]) + int(teile[1]) if len(teile) > 1 else 0

def fasse_zusammen(filme):
  """Fassungen desselben Films zu Gruppen zusammenfassen.

  Zusammen gehören Filme mit gleichem Sender, Thema, Tag und Titel ohne
  Zusatz. Eine Gruppe ist eine Liste von (Film,Fassung), der Film ohne Zusatz
  steht vorn. Die Reihenfolge der Filme bleibt sonst erhalten.
  """
  gruppen = []
  nach_schluessel = {}
  zerlegt = [(film,)+trenne_fassung(film['TITEL']) for film in filme]
  # Filme ohne Zusatz zuerst: Sie sind die Basis einer Gruppe
  for nr,(film,titel,fassung) in sorted(enumerate(zerlegt),
                                        key=lambda e: bool(e[1][2])):
    kandidaten = nach_schluessel.setdefault(
      (film['SENDER'],film['THEMA'],film['DATUM'],titel.lower()),[])
    # Dieselbe Sendung kann mehrmals am Tag laufen, zum Beispiel Nachrichten.
    # Jede Fassung kommt deshalb nur einmal in eine Gruppe.
    passend = [g for g in kandidaten
               if fassung.lower() not in (f.lower() for _,f in g["filme"])]
    if passend:
      gruppe = min(passend,key=lambda g:
                   abs(_minuten(g["filme"][0][0]) - _minuten(film)))
      gruppe["filme"].append((film,fassung))
      gruppe["nr"] = min(gruppe["nr"],nr)
    else:
      gruppe = {"nr": nr, "filme": [(film,fassung)]}
      kandidaten.append(gruppe)
      gruppen.append(gruppe)
  gruppen.sort(key=lambda g: g["nr"])
  return [gruppe["filme"] for gruppe in gruppen]
