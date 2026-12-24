// ---------------------------------------------------------------------------
// Mediathekview auf der Kommandozeile (Webinterface)
//
// Seite "Downloads": Vormerkliste anzeigen, laden und löschen
//
// Author: Bernhard Bablok
// License: GPL3
//
// Website: https://github.com/bablokb/mtv_cli
//
// ---------------------------------------------------------------------------

var Downloads = (function() {

  // Bedeutung der Status-Codes, siehe read_downloads() in mtv_filmdb.py.
  // Das Symbol ist ein SVG-Pfad in einem Feld von 16x16 Punkten.
  var STATUS = {
    V: {text: "Vorgemerkt",     symbol: "M8 4v4l3 2"},
    S: {text: "Sofort laden",   symbol: "M9 3L5 9h5l-2 4"},
    A: {text: "Wird geladen",   symbol: "M8 4v8M5 9l3 3 3-3"},
    F: {text: "Fehlgeschlagen", symbol: "M5 5l6 6M11 5l-6 6"},
    K: {text: "Fertig geladen", symbol: "M4.5 8.5l2.5 2.5 4.5-5"}
  };

  var tabelle;

  /** Farbiges Symbol mit Tooltip für einen Status-Code */
  function symbol(code) {
    var status = STATUS[code];
    return '<span class="status status-'+code+'" role="img" title="'+status.text+
      '" aria-label="'+status.text+'"><svg viewBox="0 0 16 16" aria-hidden="true">'+
      '<path d="'+status.symbol+'"/></svg></span>';
  }

  /** Statusspalte: Symbol anzeigen, nach dem Text suchen und sortieren */
  function zeigeStatus(code,type) {
    if (!STATUS[code]) { return $.fn.dataTable.render.text().display(code); }
    return type=="display" ? symbol(code) : STATUS[code].text;
  }

  /** "1 Eintrag" oder "5 Einträge" */
  function eintraege(anzahl) {
    return anzahl+(anzahl==1 ? " Eintrag" : " Einträge");
  }

  /** Text und Zustand der Knöpfe an die Auswahl anpassen */
  function aktualisiereKnoepfe() {
    var anzahl = Tabellen.auswahl(tabelle).length;
    var leer   = tabelle.rows().count()===0;
    $("#downloads_starten").prop("disabled",leer).text(
      anzahl ? "Download starten ("+anzahl+")" : "Alle Downloads starten");
    $("#downloads_loeschen").prop("disabled",leer).text(
      anzahl ? "Einträge löschen ("+anzahl+")" : "Alle Einträge löschen");
  }

  /** Liste vom Server laden, die Auswahl bleibt erhalten */
  function lade() {
    $.post("/downloads").done(function(daten) {
      Tabellen.fuelle(tabelle,daten);
      aktualisiereKnoepfe();
    }).fail(showFehler);
  }

  /** Ausgewählte Filme laden, ohne Auswahl alle noch nicht fertigen */
  function starte() {
    $.post("/download",{ids: Tabellen.auswahl(tabelle).join(" ")}).done(function(antwort) {
      showMsg(antwort.msg,5000);
      tabelle.rows().deselect();
      // Der neue Status steht erst kurz nach dem Start in der Datenbank
      setTimeout(lade,1500);
    }).fail(showFehler);
  }

  /** Ausgewählte Einträge nach Bestätigung löschen, ohne Auswahl alle */
  function loesche() {
    var gewaehlt = Tabellen.auswahl(tabelle);
    var ids      = gewaehlt.length ? gewaehlt : tabelle.rows().ids().toArray();
    var frage    = (gewaehlt.length ? "" : "Es ist nichts ausgewählt. ")+
      (gewaehlt.length ? eintraege(ids.length) : "Alle "+eintraege(ids.length))+
      " aus der Vormerkliste löschen? Geladene Dateien bleiben erhalten, "+
      "laufende Downloads werden nicht abgebrochen.";
    bestaetigen(frage,"Löschen",function() {
      $.post("/loeschen",{ids: ids.join(" ")}).done(function(antwort) {
        showMsg(antwort.msg,5000);
        lade();
      }).fail(showFehler);
    });
  }

  /** Tabelle, Legende und Knöpfe einrichten */
  function init() {
    tabelle = Tabellen.erstelle("#vormerk_liste",{
      order: [],                     // Reihenfolge des Servers: neueste zuerst
      columns: [
        {data: "STATUS",      title: "Status", className: "dt-center symbol",
         render: zeigeStatus},
        {data: "DATUMSTATUS", title: "S-Datum",
         render: Tabellen.zeigeDatum},
        {data: "SENDER",      title: "Sender"},
        {data: "THEMA",       title: "Thema"},
        {data: "DATUM",       title: "Datum",
         render: Tabellen.zeigeDatum},
        {data: "DAUER",       title: "Dauer"},
        {data: "TITEL",       title: "Titel", className: "haupt"}
      ]
    },aktualisiereKnoepfe);
    $("#status_legende").html($.map(STATUS,function(status,code) {
      return "<span>"+symbol(code)+" "+status.text+"</span>";
    }).join(""));
    $("#downloads_starten").on("click",starte);
    $("#downloads_loeschen").on("click",loesche);
    aktualisiereKnoepfe();
  }

  $(init);
  return {zeige: lade, symbol: symbol};
})();
