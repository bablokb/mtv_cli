<!--
# --------------------------------------------------------------------------
# Mediathekview auf der Kommandozeile (Webinterface)
#
# Markup für Vormerkliste
#
# Author: Bernhard Bablok
# License: GPL3
#
# Website: https://github.com/bablokb/mtv_cli
#
# --------------------------------------------------------------------------
-->

<div id="content_liste" class="content">

  <h2>Downloads</h2>
  <p class="hinweis warnung speicherwarnung" role="status" hidden></p>
  <p id="zeitfenster" hidden></p>
  <section id="laufende" class="gesamtfortschritt kasten" hidden>
    <h3>Laufende Downloads</h3>
    <progress class="gesamt_balken" max="1" aria-label="Gesamtfortschritt"></progress>
    <p class="gesamt_text"></p>
    <ul id="laufende_filme"></ul>
    <button id="alle_abbrechen" class="pure-button">Alle abbrechen</button>
  </section>
  <h3>Vormerkliste</h3>
  <div class="aktionen fest" role="group" aria-label="Optionen">
    <button id="downloads_starten" class="pure-button pure-button-primary">Alle Downloads starten</button>
    <button id="downloads_loeschen" class="pure-button gefahr">Alle Einträge löschen</button>
  </div>

  <nav id="status_filter" aria-label="Nach Status filtern"></nav>

  <div class="tabelle"><table id="vormerk_liste" class="display compact nowrap"
         width="100%" cellspacing="0"></table></div>
</div>
