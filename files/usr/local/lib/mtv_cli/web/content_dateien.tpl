<!--
# --------------------------------------------------------------------------
# Mediathekview auf der Kommandozeile (Webinterface)
#
# Markup für Dateiliste (Aufnahmen)
#
# Author: Bernhard Bablok
# License: GPL3
#
# Website: https://github.com/bablokb/mtv_cli
#
# --------------------------------------------------------------------------
-->

<div id="content_dateien" class="content">

  <h2>Dateien</h2>
  <div class="aktionen fest" role="group" aria-label="Optionen">
    <button id="dateien_holen" class="pure-button pure-button-primary">Herunterladen</button>
    <button id="dateien_loeschen" class="pure-button gefahr">Löschen</button>
  </div>

  <div class="tabelle"><table id="datei_liste" class="display compact nowrap"
         width="100%" cellspacing="0"></table></div>
</div>
