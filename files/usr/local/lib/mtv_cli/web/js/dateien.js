// ---------------------------------------------------------------------------
// Mediathekview auf der Kommandozeile (Webinterface)
//
// Seite "Dateien": Aufnahmen anzeigen, herunterladen und löschen
//
// Author: Bernhard Bablok
// License: GPL3
//
// Website: https://github.com/bablokb/mtv_cli
//
// ---------------------------------------------------------------------------

var Dateien = (function() {

  var MAX_NAMEN = 5;                 // so viele Namen nennt die Rückfrage
  var tabelle;

  /** Daten der ausgewählten Dateien */
  function gewaehlte() {
    return tabelle.rows({selected: true}).data().toArray();
  }

  /** Text und Zustand der Knöpfe an die Auswahl anpassen */
  function aktualisiereKnoepfe() {
    var anzahl = gewaehlte().length;
    var zusatz = anzahl ? " ("+anzahl+")" : "";
    $("#dateien_holen").prop("disabled",!anzahl).text("Herunterladen"+zusatz);
    $("#dateien_loeschen").prop("disabled",!anzahl).text("Löschen"+zusatz);
  }

  /** Liste vom Server laden, die Auswahl bleibt erhalten */
  function lade() {
    $.post("/dateien").done(function(daten) {
      Tabellen.fuelle(tabelle,daten);
      aktualisiereKnoepfe();
    }).fail(showFehler);
  }

  /** Rückfrage vor dem Löschen formulieren */
  function frage(dateien) {
    if (dateien.length==1) {
      return "Datei „"+dateien[0].DATEI+"“ endgültig löschen?";
    }
    var namen = dateien.slice(0,MAX_NAMEN).map(function(datei) {
      return "• "+datei.DATEI;
    });
    if (dateien.length>MAX_NAMEN) {
      namen.push("und "+(dateien.length-MAX_NAMEN)+" weitere");
    }
    return dateien.length+" Dateien endgültig löschen?\n\n"+namen.join("\n");
  }

  /** Ausgewählte Dateien auf dem Server nach Bestätigung löschen */
  function loesche() {
    var dateien = gewaehlte();
    bestaetigen(frage(dateien),"Löschen",function() {
      var namen = dateien.map(function(datei) { return datei.DATEINAME; });
      // traditional: mehrere Werte unter demselben Namen senden
      $.post("/del_datei",$.param({name: namen},true)).done(function(antwort) {
        showMsg(antwort.msg,5000);
      }).fail(showFehler).always(lade);
    });
  }

  /** Ausgewählte Dateien nacheinander an den Browser übergeben */
  function hole() {
    gewaehlte().forEach(function(datei,nr) {
      // Ohne Abstand verwerfen Browser alle Downloads bis auf den letzten
      setTimeout(function() {
        var link = document.createElement("a");
        link.href = "/get_datei?name="+encodeURIComponent(datei.DATEINAME);
        link.download = datei.DATEI;
        document.body.appendChild(link);
        link.click();
        link.remove();
      },nr*1000);
    });
    tabelle.rows().deselect();
  }

  /** Tabelle und Knöpfe einrichten */
  function init() {
    tabelle = Tabellen.erstelle("#datei_liste",{
      rowId: "DATEINAME",
      order: [[0,"asc"]],
      columns: [
        {data: "DATEI",     title: "Dateiname", className: "dateiname"},
        {data: "GROESSE",   title: "Größe",     className: "dt-right",
         render: Tabellen.zeigeGroesse},
        {data: "SENDER",    title: "Sender"},
        {data: "DATUMFILM", title: "Datum",     render: Tabellen.zeigeDatum},
        {data: "TITEL",     title: "Titel",     className: "haupt"}
      ]
    },aktualisiereKnoepfe);
    $("#dateien_holen").on("click",hole);
    $("#dateien_loeschen").on("click",loesche);
    aktualisiereKnoepfe();
  }

  $(init);
  return {zeige: lade};
})();
