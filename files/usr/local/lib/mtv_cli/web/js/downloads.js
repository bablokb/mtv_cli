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
    K: {text: "Fertig geladen", symbol: "M4.5 8.5l2.5 2.5 4.5-5"},
    P: {text: "Angehalten",     symbol: "M6 5v6M10 5v6"},
    X: {text: "Abgebrochen",    symbol: "M5 5h6v6H5z"}
  };

  // Filter über der Tabelle, name steht in der Adresse (#downloads/name)
  var FILTER = [
    {name: "",               text: "Alle",           codes: "VSAFKPX"},
    {name: "offen",          text: "Offen",          codes: "VSP", symbol: "V"},
    {name: "in-arbeit",      text: "In Arbeit",      codes: "A",   symbol: "A"},
    {name: "fehlgeschlagen", text: "Fehlgeschlagen", codes: "F",   symbol: "F"},
    {name: "abgebrochen",    text: "Abgebrochen",    codes: "X",   symbol: "X"},
    {name: "fertig",         text: "Fertig",         codes: "K",   symbol: "K"}
  ];
  var filter = FILTER[0];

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

  /** Gibt true zurück, wenn Status- oder Textfilter Einträge ausblenden */
  function istGefiltert() {
    return filter.name!=="" || tabelle.search()!=="";
  }

  /**
    Einträge, für die ein Knopf gilt: die ausgewählten, ohne Auswahl alle
    sichtbaren. codes beschränkt die Einträge ohne Auswahl auf diese Status.
  */
  function betroffene(codes) {
    var ids = Tabellen.auswahl(tabelle);
    if (ids.length) { return ids; }
    return tabelle.rows({search: "applied"}).data().toArray()
      .filter(function(film) { return codes.indexOf(film.STATUS)>=0; })
      .map(function(film) { return film._ID; });
  }

  /** Einträge, die "Alle starten" umfasst. Fertige nur bei Auswahl. */
  function startbare() {
    return betroffene(filter.name=="abgebrochen" ? "X" : "VSFP");
  }

  /** Text und Zustand der Knöpfe an Auswahl und Filter anpassen */
  function aktualisiereKnoepfe() {
    var anzahl  = Tabellen.auswahl(tabelle).length;
    var starten = startbare().length;
    var loesch  = betroffene("VSFKPX").length;
    var text    = anzahl ? ["Download starten","Einträge löschen"] :
      istGefiltert() ? ["Gefilterte starten","Gefilterte löschen"] :
      ["Alle Downloads starten","Alle Einträge löschen"];
    var mitZahl = anzahl || istGefiltert();
    $("#downloads_starten").prop("disabled",!starten)
      .text(text[0]+(mitZahl ? " ("+starten+")" : ""));
    $("#downloads_loeschen").prop("disabled",!loesch)
      .text(text[1]+(mitZahl ? " ("+loesch+")" : ""));
  }

  /** Filterknöpfe mit der Anzahl der Einträge anzeigen */
  function zeigeFilter() {
    var daten = tabelle.rows().data().toArray();
    $("#status_filter").empty().append(FILTER.map(function(eintrag) {
      var anzahl = daten.filter(function(film) {
        return eintrag.codes.indexOf(film.STATUS)>=0;
      }).length;
      return $("<a class='filter'>")
        .attr("href","#downloads"+(eintrag.name ? "/"+eintrag.name : ""))
        .attr("aria-current",eintrag===filter ? "true" : null)
        .append(eintrag.symbol ? symbol(eintrag.symbol) : "",
                document.createTextNode(" "+eintrag.text+" ("+anzahl+")"));
    }));
  }

  /** Liste vom Server laden, die Auswahl bleibt erhalten */
  function lade() {
    $.post("/downloads").done(function(daten) {
      Tabellen.fuelle(tabelle,daten);
      zeigeFilter();
      aktualisiereKnoepfe();
    }).fail(showFehler);
  }

  /** Seite mit dem Filter aus der Adresse öffnen */
  function zeige(name) {
    var neu = FILTER.filter(function(eintrag) {
      return eintrag.name===name; })[0];
    if (neu && neu!==filter) {
      filter = neu;
      // Ausgeblendete Einträge sollen nicht ausgewählt bleiben
      tabelle.rows().deselect();
      var texte = filter.codes.split("").map(function(code) {
        return STATUS[code].text; });
      tabelle.column(0).search(
        filter.name ? "^("+texte.join("|")+")$" : "",true,false).draw();
    }
    lade();
  }

  /** Filme laden: die ausgewählten, sonst alle sichtbaren offenen */
  function starte() {
    $.post("/download",{ids: startbare().join(" ")}).done(function(antwort) {
      showMsg(antwort.msg,5000);
      tabelle.rows().deselect();
      Aktualisierung.frage();
    }).fail(showFehler);
  }

  /** Einträge nach Bestätigung löschen */
  function loesche() {
    var gewaehlt = Tabellen.auswahl(tabelle).length;
    var ids      = betroffene("VSFKPX");
    var frage    = (gewaehlt ? eintraege(ids.length) :
      "Es ist nichts ausgewählt. "+(istGefiltert() ? "Alle gefilterten " : "Alle ")+
      eintraege(ids.length))+
      " aus der Vormerkliste löschen? Fertig geladene Dateien bleiben "+
      "erhalten, unvollständige werden entfernt.";
    bestaetigen(frage,"Löschen",function() {
      $.post("/loeschen",{ids: ids.join(" ")}).done(function(antwort) {
        showMsg(antwort.msg,5000);
        tabelle.rows().deselect();
        lade();
      }).fail(showFehler);
    });
  }

  /** Tabelle und Knöpfe einrichten */
  function init() {
    tabelle = Tabellen.erstelle("#vormerk_liste",{
      order: [],                     // Reihenfolge des Servers: neueste zuerst
      columns: [
        {data: "STATUS",      title: "Status", className: "symbol",
         render: zeigeStatus},
        {data: "DATUMSTATUS", title: "S-Datum",
         className: "dt-center", render: Tabellen.zeigeDatum},
        {data: "SENDER",      title: "Sender", className: "dt-center"},
        {data: "THEMA",       title: "Thema"},
        {data: "DATUM",       title: "Datum", className: "dt-center",
         render: Tabellen.zeigeDatum},
        {data: "DAUER",       title: "Dauer"},
        {data: "TITEL",       title: "Titel", className: "haupt"}
      ]
    },aktualisiereKnoepfe);
    tabelle.on("search.dt",aktualisiereKnoepfe);
    $("#downloads_starten").on("click",starte);
    $("#downloads_loeschen").on("click",loesche);
    aktualisiereKnoepfe();
  }

  $(init);
  return {zeige: zeige, laden: lade, symbol: symbol};
})();
