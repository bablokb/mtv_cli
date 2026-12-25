// ---------------------------------------------------------------------------
// Mediathekview auf der Kommandozeile (Webinterface)
//
// Regelmäßige Aktualisierung der sichtbaren Seite
//
// Author: Bernhard Bablok
// License: GPL3
//
// Website: https://github.com/bablokb/mtv_cli
//
// ---------------------------------------------------------------------------

var Aktualisierung = (function() {

  var TAKT = 2000;                   // Millisekunden zwischen zwei Abfragen
  var stand;                         // letzte Kennung des Datenstands
  var laeuft = false;

  /**
    Stand der Downloads abfragen. Haben sich Vormerkliste oder Dateien
    geändert, lädt die sichtbare Seite ihre Daten neu.
  */
  function frage() {
    var seite = aktuelleSeite();
    if (laeuft || document.hidden || !seite.live) { return; }
    laeuft = true;
    $.getJSON("/laufende").done(function(daten) {
      Laufende.zeige(daten);
      Start.zeigeListenstand(daten.filmliste);
      Start.setzeBedarf(daten.speicher.bedarf);
      if (stand!==undefined && stand!==daten.stand) { aktuelleSeite().laden(); }
      stand = daten.stand;
    }).always(function() { laeuft = false; });
    // Fehler bleiben ohne Meldung, der nächste Versuch folgt gleich
  }

  $(function() { setInterval(frage,TAKT); });
  return {frage: frage};
})();
