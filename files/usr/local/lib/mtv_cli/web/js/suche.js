// ---------------------------------------------------------------------------
// Mediathekview auf der Kommandozeile (Webinterface)
//
// Seite "Suchen": Filme suchen und vormerken
//
// Author: Bernhard Bablok
// License: GPL3
//
// Website: https://github.com/bablokb/mtv_cli
//
// ---------------------------------------------------------------------------

var Suche = (function() {

  var tabelle;

  /** Text und Zustand des Knopfs an die Auswahl anpassen */
  function aktualisiereKnopf() {
    var anzahl = Tabellen.auswahl(tabelle).length;
    $("#treffer_vormerken").prop("disabled",!anzahl).text(
      "Vormerken"+(anzahl ? " ("+anzahl+")" : ""));
  }

  /** Filme suchen und die Treffer unter dem Formular anzeigen */
  function suche() {
    var knopf = $("#suche_starten").prop("disabled",true).text("Suche läuft …");
    $.post("/suche",$("#form_suche").serialize()).done(function(daten) {
      $("#treffer").prop("hidden",false);
      tabelle.clear().rows.add(daten).draw();
      tabelle.columns.adjust();
      aktualisiereKnopf();
      $("#treffer")[0].scrollIntoView();
    }).fail(showFehler).always(function() {
      knopf.prop("disabled",false).text("Suchen");
    });
    return false;
  }

  /** Ausgewählte Filme für den Download vormerken */
  function merkeVor() {
    var filme = tabelle.rows({selected: true}).data().toArray();
    $.post("/vormerken",{
      ids:   filme.map(function(film) { return film._ID; }).join(" "),
      dates: filme.map(function(film) { return film.DATUM; }).join(" ")
    }).done(function(antwort) {
      showMsg(antwort.msg,5000);
      tabelle.rows().deselect();
    }).fail(showFehler);
  }

  /** Formular, Tabelle und Knopf einrichten */
  function init() {
    tabelle = Tabellen.erstelle("#film_liste",{
      order: [],                     // Reihenfolge des Servers
      columns: [
        {data: "SENDER", title: "Sender"},
        {data: "THEMA",  title: "Thema"},
        {data: "DATUM",  title: "Datum", render: Tabellen.zeigeDatum},
        {data: "DAUER",  title: "Dauer"},
        {data: "TITEL",  title: "Titel", className: "haupt"}
      ]
    },aktualisiereKnopf);
    $("#form_suche").on("submit",suche);
    $("#treffer_vormerken").on("click",merkeVor);
    aktualisiereKnopf();
  }

  $(init);
})();
