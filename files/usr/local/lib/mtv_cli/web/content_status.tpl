<section id="content_status">
  <h2>Start</h2>
  <section id="webapp_hinweis" class="hinweis" aria-label="Als App installieren" hidden>
    <strong>Als App installieren</strong>
    <p class="webapp_text"></p>
    <p>Das geht auch später jederzeit unter <a href="#system">System</a>.</p>
    <div class="aktionen">
      <button class="pure-button pure-button-primary webapp_installieren" hidden>Installieren</button>
      <button id="webapp_verbergen" class="pure-button">Hinweis verbergen</button>
    </div>
  </section>
  <p class="hinweis warnung speicherwarnung" role="status" hidden></p>
  <h3>Downloads</h3>
  <div id="start_downloads" class="kacheln"></div>
  <section class="gesamtfortschritt kasten" hidden>
    <h4>Laufende Downloads</h4>
    <progress class="gesamt_balken" max="1" aria-label="Gesamtfortschritt"></progress>
    <p class="gesamt_text"></p>
    <a href="#downloads/in-arbeit">Einzelne Downloads anzeigen</a>
  </section>
  <p>Letzter Downloadvorgang beendet: <span id="status_download"></span></p>
  <h3>Dateien</h3>
  <div id="start_dateien" class="kacheln"></div>
  <h3>Filmliste</h3>
  <table class="pure-table pure-table-horizontal">
    <tr><td>Letzte Aktualisierung</td><td id="status_akt"></td></tr>
    <tr><td>Anzahl Filme</td><td id="status_anzahl"></td></tr>
  </table>
  <p class="aktionen">
    <a href="#suche" class="pure-button pure-button-primary">Filme suchen</a>
    <button id="liste_aktualisieren" class="pure-button" onclick="updateListe()">Filmliste aktualisieren</button>
  </p>
  <div id="listenstand" hidden>
    <progress max="1" aria-label="Fortschritt der Aktualisierung"></progress>
    <p role="status"></p>
  </div>
</section>
