<!--
# --------------------------------------------------------------------------
# Mediathekview auf der Kommandozeile (Webinterface)
#
# Markup für Filmsuche
#
# Author: Bernhard Bablok
# License: GPL3
#
# Website: https://github.com/bablokb/mtv_cli
#
# --------------------------------------------------------------------------
-->

<div id="content_suche" class="content">

  <h2>Suchen</h2>
  <form id="form_suche" method="post" class="pure-form">
    <div class="suchfelder">
      <div>
        <label for="suche_global">Global</label>
        <input id="suche_global" name="global" type="search" placeholder="Sender, Thema, Titel, Beschreibung">
      </div>
      <div>
        <label for="suche_sender">Sender</label>
        <input id="suche_sender" name="sender" type="search" placeholder="z. B. ARD">
      </div>
      <div>
        <label for="suche_thema">Thema</label>
        <input id="suche_thema" name="thema" type="search" placeholder="z. B. Terra X">
      </div>
      <div>
        <label for="suche_datum">Datum</label>
        <input id="suche_datum" name="datum" type="search" placeholder="z. B. 24.12.2026">
      </div>
      <div>
        <label for="suche_titel">Titel</label>
        <input id="suche_titel" name="titel" type="search">
      </div>
      <div>
        <label for="suche_beschreibung">Beschreibung</label>
        <input id="suche_beschreibung" name="beschreibung" type="search">
      </div>
    </div>
    <div class="aktionen">
      <button id="suche_starten" type="submit" class="pure-button pure-button-primary">Suchen</button>
      <button type="reset" class="pure-button">Felder leeren</button>
    </div>
  </form>

  %include('content_filme.tpl')
</div>
