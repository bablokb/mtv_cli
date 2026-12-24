// ---------------------------------------------------------------------------
// Mediathekview auf der Kommandozeile (Webinterface)
//
// Startseite: Übersicht über Downloads, Dateien und Filmliste
//
// Author: Bernhard Bablok
// License: GPL3
//
// Website: https://github.com/bablokb/mtv_cli
//
// ---------------------------------------------------------------------------

var Start = (function() {

  /** Kachel mit einer Zahl und einem Link zur passenden Seite */
  function kachel(ziel,symbol,zahl,text) {
    return $("<a class='kachel'>").attr("href",ziel).append(
      $("<strong>").text(zahl),$("<span>").append(symbol," ",document.createTextNode(text)));
  }

  /** Werte vom Server laden und anzeigen */
  function lade() {
    $.getJSON("/status").done(function(daten) {
      var anzahl  = daten.downloads;
      var groesse = Tabellen.zeigeGroesse;
      $("#start_downloads").empty().append(
        kachel("#downloads",Downloads.symbol("V"),anzahl.V+anzahl.S,"Offen"),
        kachel("#downloads",Downloads.symbol("A"),anzahl.A,"In Arbeit"),
        kachel("#downloads",Downloads.symbol("F"),anzahl.F,"Fehlgeschlagen"),
        kachel("#downloads",Downloads.symbol("K"),anzahl.K,"Fertig"));
      $("#start_dateien").empty().append(
        kachel("#dateien","",daten.dateien,"Dateien"),
        kachel("#dateien","",groesse(daten.groesse,"display"),"Belegt"),
        kachel("#system","",
          daten.frei===null ? "unbekannt" : groesse(daten.frei,"display"),"Frei"));
      $("#status_akt").text(daten._akt);
      $("#status_anzahl").text(Number(daten._anzahl).toLocaleString("de-DE"));
      $("#status_download").text(daten._download);
    }).fail(showFehler);
  }

  return {zeige: lade};
})();
