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

  var PAUSE      = 400;              // Millisekunden zwischen Tippen und Suche
  var MIN_LAENGE = 3;                // so viele Zeichen braucht die Live-Suche
  var tabelle;
  var anfrage;                       // laufende Suche
  var wecker, vorschlagswecker;

  /** Text und Zustand des Knopfs an die Auswahl anpassen */
  function aktualisiereKnopf() {
    var anzahl = Tabellen.auswahl(tabelle).length;
    $("#treffer_vormerken").prop("disabled",!anzahl).text(
      "Vormerken"+(anzahl ? " ("+anzahl+")" : ""));
  }

  /** Treffer anzeigen */
  function zeige(daten) {
    var anzahl = daten.treffer.length;
    $("#suche_stand").text(daten.weitere ?
      "Es gibt sehr viele Treffer. Die neuesten "+anzahl+" werden angezeigt." :
      anzahl==1 ? "1 Treffer" : anzahl+" Treffer");
    $("#treffer").prop("hidden",false);
    tabelle.clear().rows.add(daten.treffer);
    fuelleFilter();
    tabelle.draw();
    tabelle.columns.adjust();
    aktualisiereKnopf();
  }

  /** Hinweis am Feld Datum anzeigen, ohne Text entfernen */
  function zeigeDatumshinweis(text) {
    $("#datum_hinweis").text(text||"");
    $("#suche_datum").attr("aria-invalid",text ? "true" : null);
  }

  /** Fehler der Suche anzeigen */
  function zeigeSuchfehler(antwort,live) {
    var daten = antwort.responseJSON||{};
    $("#suche_stand").text("");
    if (daten.feld=="datum") {
      // Beim Tippen ist das Datum noch unvollständig
      if (live && document.activeElement.id=="suche_datum") { return; }
      zeigeDatumshinweis(daten.msg);
      if (!live) { $("#suche_datum").focus(); }
    } else if (live) {
      $("#suche_stand").text(daten.msg||"");
    } else {
      showFehler(antwort);
    }
  }

  /** Filme suchen, live ist true bei der Suche während des Tippens */
  function suche(live) {
    clearTimeout(wecker);
    if (anfrage) { anfrage.abort(); }
    zeigeDatumshinweis();
    $("#suche_stand").text("Suche läuft …");
    anfrage = $.post("/suche",$("#form_suche").serialize());
    anfrage.done(function(daten) {
      zeige(daten);
      if (!live) { $("#treffer")[0].scrollIntoView(); }
    }).fail(function(antwort,grund) {
      if (grund=="abort") { return; }
      zeigeSuchfehler(antwort,live);
    });
  }

  /** Nach einer Tipp-Pause suchen, sobald ein Feld lang genug ist */
  function sucheSpaeter() {
    clearTimeout(wecker);
    var genug = $("#form_suche input[type=search]").toArray().some(function(feld) {
      // Sendernamen sind kurz, zum Beispiel BR
      var minimum = feld.name=="sender" ? 2 : feld.name=="datum" ? 8 : MIN_LAENGE;
      return feld.value.trim().length>=minimum;
    });
    if (genug) {
      wecker = setTimeout(function() { suche(true); },PAUSE);
    } else {
      if (anfrage) { anfrage.abort(); }
      $("#suche_stand").text("");
      zeigeDatumshinweis();
    }
  }

  /** Vorschläge für ein Feld holen */
  function schlageVor() {
    var feld = this;
    clearTimeout(vorschlagswecker);
    if (feld.name=="global") { return; }
    vorschlagswecker = setTimeout(function() {
      $.post("/vorschlaege",$("#form_suche").serialize()+"&feld="+feld.name)
        .done(function(texte) {
          $("#liste_"+feld.name).empty().append(texte.map(function(text) {
            return $("<option>").attr("value",text);
          }));
        });
    },PAUSE/2);
  }

  /** Auswahlfelder für Sender und Thema aus den Treffern füllen */
  function fuelleFilter() {
    $("#treffer_filter select").not("[data-spalte=DAUER]").each(function() {
      var spalte = $(this).data("spalte"), wert = this.value, anzahl = {};
      tabelle.rows().data().each(function(film) {
        anzahl[film[spalte]] = (anzahl[film[spalte]]||0)+1;
      });
      $(this).empty().append($("<option value=''>").text("Alle"),
        Object.keys(anzahl).sort(function(a,b) { return a.localeCompare(b,"de"); })
          .map(function(name) {
            return $("<option>").val(name).text(name+" ("+anzahl[name]+")");
          }));
      // Gewählten Wert behalten, solange es ihn noch gibt
      this.value = anzahl.hasOwnProperty(wert) ? wert : "";
    });
  }

  /** Dauer "HH:MM:SS" in Minuten */
  function minuten(dauer) {
    var teile = String(dauer).split(":");
    return 60*teile[0]+Number(teile[1]||0);
  }

  /** Gibt true zurück, wenn ein Film zu den Filtern passt */
  function passtZumFilter(film) {
    return $("#treffer_filter select").toArray().every(function(feld) {
      var spalte = $(feld).data("spalte");
      if (!feld.value) { return true; }
      if (spalte!="DAUER") { return film[spalte]===feld.value; }
      var grenzen = feld.value.split("-"), dauer = minuten(film.DAUER);
      return dauer>=+grenzen[0] && dauer<+grenzen[1];
    });
  }

  /** Auswahlfeld für die Fassung, leer bei Filmen mit nur einer */
  function zeigeFassung(wert,type,film) {
    if (!film.FASSUNGEN || type!="display") { return ""; }
    var feld = $("<select class='fassung'>").attr("aria-label","Fassung von "+film.TITEL)
      .append(film.FASSUNGEN.map(function(fassung) {
        return $("<option>").val(fassung._ID).text(fassung.NAME)
          .attr("selected",fassung._ID==film._ID);
      }));
    return $("<div>").append(feld).html();
  }

  /** Gewählte Fassung in die Zeile übernehmen, sie wird dann vorgemerkt */
  function waehleFassung() {
    var zeile   = tabelle.row($(this).closest("tr"));
    var film    = zeile.data(), id = this.value;
    var fassung = film.FASSUNGEN.filter(function(f) { return f._ID==id; })[0];
    $.extend(film,{_ID: id, DAUER: fassung.DAUER,
                   BESCHREIBUNG: fassung.BESCHREIBUNG});
    zeile.invalidate();
    $(zeile.node()).find(".haupt").attr("title",film.BESCHREIBUNG);
    $(zeile.node()).find(".fassung").focus();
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
      dom: "lrtip",                  // ohne Textfilter, es gibt eigene Filter
      order: [],                     // Reihenfolge des Servers
      columns: [
        {data: "SENDER", title: "Sender", className: "dt-center"},
        {data: "THEMA",  title: "Thema"},
        {data: "DATUM",  title: "Datum", className: "dt-center",
         render: Tabellen.zeigeDatum},
        {data: "DAUER",  title: "Dauer"},
        {data: "TITEL",  title: "Titel", className: "haupt"},
        {data: null,     title: "Fassung", className: "fassungen",
         orderable: false, render: zeigeFassung}
      ]
    },aktualisiereKnopf);
    $.fn.dataTable.ext.search.push(function(einstellungen,texte,nr,film) {
      return einstellungen.nTable.id!="film_liste" || passtZumFilter(film);
    });
    $("#treffer_filter").on("change",function() { tabelle.draw(); });
    $("#film_liste tbody").on("change",".fassung",waehleFassung)
      // Das Auswahlfeld soll nicht zugleich die Zeile auswählen
      .on("click mousedown",".fassung",function(e) { e.stopPropagation(); });
    $("#form_suche").on("submit",function() { suche(false); return false; })
      .on("input","input[type=search]",sucheSpaeter)
      .on("input focusin","input[type=search]",schlageVor)
      .on("change","input[type=checkbox]",sucheSpaeter)
      // Nach dem Verlassen des Felds auch ein zu kurzes Datum melden
      .on("change","#suche_datum",function() { if (this.value) { suche(true); } })
      .on("reset",function() { setTimeout(sucheSpaeter); });
    $("#treffer_vormerken").on("click",merkeVor);
    aktualisiereKnopf();
  }

  $(init);
})();
