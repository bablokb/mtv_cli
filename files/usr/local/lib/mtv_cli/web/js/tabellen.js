// ---------------------------------------------------------------------------
// Mediathekview auf der Kommandozeile (Webinterface)
//
// Gemeinsame Vorgaben und Funktionen für alle Tabellen
//
// Author: Bernhard Bablok
// License: GPL3
//
// Website: https://github.com/bablokb/mtv_cli
//
// ---------------------------------------------------------------------------

$.extend(true,$.fn.dataTable.defaults,{
  select: {style: "multi"},
  pageLength: 25,
  rowId: "_ID",
  // Texte aus der Filmliste nie als HTML interpretieren
  columnDefs: [{targets: "_all", render: $.fn.dataTable.render.text()}],
  language: {
    "sEmptyTable":      "Keine Daten in der Tabelle vorhanden",
    "sInfo":            "_START_ bis _END_ von _TOTAL_ Einträgen",
    "sInfoEmpty":       "0 bis 0 von 0 Einträgen",
    "sInfoFiltered":    "(gefiltert von _MAX_ Einträgen)",
    "sInfoPostFix":     "",
    "sInfoThousands":   ".",
    "sLengthMenu":      "_MENU_ Einträge anzeigen",
    "sLoadingRecords":  "Wird geladen...",
    "sProcessing":      "Bitte warten...",
    "sSearch":          "Textfilter",
    "sZeroRecords":     "Keine Einträge vorhanden.",
    "oPaginate": {
        "sFirst":       "Erste",
        "sPrevious":    "Zurück",
        "sNext":        "Nächste",
        "sLast":        "Letzte"
    },
    "oAria": {
        "sSortAscending":  ": aktivieren, um Spalte aufsteigend zu sortieren",
        "sSortDescending": ": aktivieren, um Spalte absteigend zu sortieren"
    },
    select: {
      rows: {_: "%d ausgewählt", 0: "", 1: "1 ausgewählt"}
    }
  }
});

var Tabellen = (function() {

  /** Datum "TT.MM.JJ" anzeigen, aber nach Jahr, Monat und Tag sortieren */
  function zeigeDatum(datum,type) {
    if (type=="sort" || type=="type") {
      return String(datum).split(".").reverse().join("");
    }
    return $.fn.dataTable.render.text().display(datum);
  }

  /** Dateigröße in Bytes lesbar anzeigen, aber nach Bytes sortieren */
  function zeigeGroesse(bytes,type) {
    if (type=="sort" || type=="type") { return bytes; }
    var einheiten = ["Bytes","KB","MB","GB","TB"];
    var stufe     = 0;
    while (bytes>=1000 && stufe<einheiten.length-1) { bytes /= 1000; ++stufe; }
    return bytes.toLocaleString("de-DE",{maximumFractionDigits: stufe>2 ? 1 : 0})+
      " "+einheiten[stufe];
  }

  /**
    Auswahlfeld zum Sortieren. Es ist nur auf schmalen Bildschirmen sichtbar,
    weil dort die Spaltenüberschriften fehlen.
  */
  function sortierfeld(tabelle,spalten) {
    var feld = $("<select>").append($("<option value=''>").text("Standard"));
    var start = tabelle.order();
    $.each(spalten,function(nr,spalte) {
      if (spalte.orderable===false) { return; }
      feld.append($("<option>").val(nr+",asc").text(spalte.title+", aufsteigend"),
                  $("<option>").val(nr+",desc").text(spalte.title+", absteigend"));
    });
    feld.on("change",function() {
      var wahl = this.value.split(",");
      // Ohne Sortierung gilt wieder die Reihenfolge des Servers
      tabelle.order(this.value ? [[+wahl[0],wahl[1]]] : start).draw();
    });
    return $("<label class='sortierung'>").text("Sortieren ").append(feld);
  }

  /**
    Tabelle anlegen. Jede Zelle bekommt den Spaltentitel als Attribut, auf
    schmalen Bildschirmen steht er vor dem Wert (siehe app.css).
    beiAuswahl wird nach jeder Änderung der Auswahl aufgerufen.
  */
  function erstelle(selektor,optionen,beiAuswahl) {
    var tabelle = $(selektor).DataTable($.extend({
      createdRow: function(zeile,daten) {
        $(zeile).children().each(function(nr) {
          $(this).attr("data-titel",optionen.columns[nr].title);
        });
        if (daten.BESCHREIBUNG) {
          $(zeile).find(".haupt").attr("title",daten.BESCHREIBUNG);
        }
      }
    },optionen));
    $(selektor).before(sortierfeld(tabelle,optionen.columns));
    tabelle.on("select deselect",beiAuswahl);
    return tabelle;
  }

  /** IDs der ausgewählten Zeilen, auch auf anderen Tabellenseiten */
  function auswahl(tabelle) {
    return tabelle.rows({selected: true}).ids().toArray();
  }

  /** Alle Zeilen ersetzen, die Auswahl bleibt erhalten */
  function fuelle(tabelle,daten) {
    var ids = auswahl(tabelle);
    tabelle.clear().rows.add(daten).draw(false);
    if (ids.length) {
      // Vergleich statt Selektor: IDs können beliebige Zeichen enthalten
      tabelle.rows(function(nr,zeile) {
        return ids.indexOf(tabelle.row(nr).id())>=0;
      }).select();
    }
  }

  return {erstelle: erstelle, auswahl: auswahl, fuelle: fuelle,
          zeigeDatum: zeigeDatum, zeigeGroesse: zeigeGroesse};
})();
