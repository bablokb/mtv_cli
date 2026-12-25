<!--
# --------------------------------------------------------------------------
# Mediathekview auf der Kommandozeile (Webinterface)
#
# Markup für Filme (Suchergebnis, Teil von content_suche.tpl)
#
# Author: Bernhard Bablok
# License: GPL3
#
# Website: https://github.com/bablokb/mtv_cli
#
# --------------------------------------------------------------------------
-->

<section id="treffer" hidden>
  <h3>Treffer</h3>
  <div class="aktionen fest" role="group" aria-label="Optionen">
    <button id="treffer_vormerken" class="pure-button pure-button-primary">Vormerken</button>
  </div>

  <div id="treffer_filter" class="pure-form" role="group" aria-label="Treffer filtern">
    <label>Sender <select data-spalte="SENDER"></select></label>
    <label>Thema <select data-spalte="THEMA"></select></label>
    <label>Dauer <select data-spalte="DAUER">
      <option value="">Alle</option>
      <option value="0-30">bis 30 Min.</option>
      <option value="30-60">30 bis 60 Min.</option>
      <option value="60-100">60 bis 100 Min.</option>
      <option value="100-9999">über 100 Min.</option>
    </select></label>
  </div>

  <div class="tabelle"><table id="film_liste" class="display compact nowrap"
         width="100%" cellspacing="0"></table></div>
</section>
