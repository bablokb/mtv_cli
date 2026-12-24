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

  <div class="tabelle"><table id="film_liste" class="display compact nowrap"
         width="100%" cellspacing="0"></table></div>
</section>
