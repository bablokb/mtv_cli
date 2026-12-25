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

  var bedarf = null;                 // Platzbedarf in Bytes, null unbekannt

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
        kachel("#downloads/offen",Downloads.symbol("V"),
          anzahl.V+anzahl.S+anzahl.P,"Offen"),
        kachel("#downloads/in-arbeit",Downloads.symbol("A"),anzahl.A,"In Arbeit"),
        kachel("#downloads/fehlgeschlagen",Downloads.symbol("F"),
          anzahl.F,"Fehlgeschlagen"),
        kachel("#downloads/abgebrochen",Downloads.symbol("X"),
          anzahl.X,"Abgebrochen"),
        kachel("#downloads/fertig",Downloads.symbol("K"),anzahl.K,"Fertig"));
      $("#start_dateien").empty().append(
        kachel("#dateien","",daten.dateien,"Dateien"),
        kachel("#dateien","",groesse(daten.groesse,"display"),"Belegt"),
        kachel("#system","",
          daten.frei===null ? "unbekannt" : groesse(daten.frei,"display"),"Frei"),
        kachel("#downloads/offen","","","Benötigt für vorgemerkte Downloads")
          .attr("id","start_bedarf"));
      zeigeBedarf();
      $("#status_akt").text(daten._akt);
      $("#status_anzahl").text(Number(daten._anzahl).toLocaleString("de-DE"));
      $("#status_download").text(daten._download);
    }).fail(showFehler);
  }

  /** Platzbedarf in seine Kachel eintragen */
  function zeigeBedarf() {
    $("#start_bedarf strong").text(bedarf===null ? "…" :
      (bedarf ? "etwa " : "")+Tabellen.zeigeGroesse(bedarf,"display"));
  }

  /** Platzbedarf übernehmen, er ändert sich während der Downloads */
  function setzeBedarf(bytes) {
    bedarf = bytes;
    zeigeBedarf();
  }

  /** Fortschritt beim Aktualisieren der Filmliste anzeigen */
  function zeigeListenstand(stand) {
    var laeuft = !!stand && stand.laeuft;
    $("#listenstand").prop("hidden",!laeuft && !(stand && stand.fehler));
    $("#liste_aktualisieren").prop("disabled",laeuft);
    if (!stand) { return; }
    var balken = $("#listenstand progress").prop("hidden",!laeuft);
    if (stand.anteil===null || stand.phase=="eintragen") {
      balken.removeAttr("value");
    } else {
      balken.attr("value",stand.anteil);
    }
    $("#listenstand p").text(
      stand.phase=="fehler" ? "Die letzte Aktualisierung ist fehlgeschlagen: "+
        stand.fehler+". Die bisherige Filmliste gilt weiter." :
      stand.phase=="eintragen" ? "Filmliste wird eingetragen" :
      "Filmliste wird geladen"+
        (stand.anteil===null ? "" : ", "+Math.floor(100*stand.anteil)+" %")+
        ", "+Number(stand.filme).toLocaleString("de-DE")+" Filme übernommen");
  }

  return {zeige: lade, zeigeListenstand: zeigeListenstand,
          setzeBedarf: setzeBedarf};
})();
