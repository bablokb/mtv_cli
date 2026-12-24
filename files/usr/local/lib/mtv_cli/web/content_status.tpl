<section id="content_status">
  <h2>Start</h2>
  <h3>Downloads</h3>
  <div id="start_downloads" class="kacheln"></div>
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
    <button class="pure-button" onclick="updateListe()">Filmliste aktualisieren</button>
  </p>
</section>
