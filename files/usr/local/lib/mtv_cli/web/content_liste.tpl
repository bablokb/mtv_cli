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
  <div class="aktionen fest" role="group" aria-label="Optionen">
    <button id="downloads_starten" class="pure-button pure-button-primary">Alle Downloads starten</button>
    <button id="downloads_loeschen" class="pure-button gefahr">Alle Einträge löschen</button>
  </div>

  <div class="tabelle"><table id="vormerk_liste" class="display compact nowrap"
         width="100%" cellspacing="0"></table></div>
  <p id="status_legende" aria-label="Bedeutung der Symbole"></p>
</div>
