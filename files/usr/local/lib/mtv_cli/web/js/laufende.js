// ---------------------------------------------------------------------------
// Mediathekview auf der Kommandozeile (Webinterface)
//
// Laufende Downloads mit Fortschritt auf den Seiten Downloads und Start
//
// Author: Bernhard Bablok
// License: GPL3
//
// Website: https://github.com/bablokb/mtv_cli
//
// ---------------------------------------------------------------------------

var Laufende = (function() {

  /** Dauer in Sekunden lesbar anzeigen */
  function dauer(sekunden) {
    var minuten = Math.ceil(sekunden/60);
    if (minuten<2)  { return "noch etwa 1 Min."; }
    if (minuten<60) { return "noch etwa "+minuten+" Min."; }
    return "noch etwa "+Math.floor(minuten/60)+" Std. "+minuten%60+" Min.";
  }

  /** Fortschritt eines Films als Text */
  function beschreibe(film) {
    if (film.phase=="pruefen") { return "wird geprüft"; }
    if (film.phase=="start")   { return "wird vorbereitet"; }
    var groesse = Tabellen.zeigeGroesse;
    var teile   = [groesse(film.geladen,"display")];
    if (film.gesamt) { teile[0] += " von "+groesse(film.gesamt,"display"); }
    if (film.rate) {
      teile.push(groesse(film.rate,"display")+"/s");
      if (film.gesamt) {
        teile.push(dauer((film.gesamt-film.geladen)/film.rate));
      }
    }
    return teile.join(", ");
  }

  /** Balken setzen. Ohne bekannten Anteil zeigt der Browser eine Bewegung. */
  function setzeBalken(balken,anteil) {
    if (anteil===null) {
      balken.removeAttr("value");
    } else {
      balken.attr("value",Math.min(1,anteil));
    }
  }

  /** Neue Zeile für einen Film */
  function neueZeile(film) {
    return $("<li>").attr("data-id",film._ID).append(
      $("<strong>").text(film.TITEL),
      $("<progress max='1'>").attr("aria-label","Fortschritt von "+film.TITEL),
      $("<span class='stand'>"),
      $("<button type='button' class='pure-button'>").text("Abbrechen")
        .on("click",function() { brichAb([film._ID]); }));
  }

  /** Zeilen anpassen statt neu aufbauen, damit Knöpfe den Fokus behalten */
  function zeigeFilme(filme) {
    var liste = $("#laufende_filme");
    var ids   = filme.map(function(film) { return film._ID; });
    liste.children().filter(function() {
      return ids.indexOf($(this).attr("data-id"))<0;
    }).remove();
    filme.forEach(function(film) {
      var zeile = liste.children().filter(function() {
        return $(this).attr("data-id")==film._ID;
      });
      if (!zeile.length) { zeile = neueZeile(film).appendTo(liste); }
      setzeBalken(zeile.find("progress"),
        film.gesamt && film.phase!="pruefen" ? film.geladen/film.gesamt : null);
      zeile.find(".stand").text(film.SENDER+", "+beschreibe(film));
    });
  }

  /** Gesamtfortschritt über alle laufenden, wartenden und vorgemerkten Filme */
  function zeigeGesamt(gesamt,wartend) {
    var teile = [gesamt.fertig+" von "+gesamt.filme+" Filmen fertig",
                 Math.floor(100*Math.min(1,gesamt.anteil))+" %"];
    if (wartend)       { teile.push(wartend+" in der Warteschlange"); }
    if (gesamt.vorgemerkt) { teile.push(gesamt.vorgemerkt+" noch nicht gestartet"); }
    if (gesamt.fehler) { teile.push(gesamt.fehler+" fehlgeschlagen"); }
    if (gesamt.rest)   { teile.push(dauer(gesamt.rest)); }
    setzeBalken($(".gesamt_balken"),gesamt.anteil);
    $(".gesamt_text").text(teile.join(", "));
  }

  /** Warnen, wenn der Speicherplatz für die vorgemerkten Downloads knapp wird */
  function zeigeSpeicher(speicher) {
    var groesse = function(bytes) { return Tabellen.zeigeGroesse(bytes,"display"); };
    var uebrig  = speicher.frei-speicher.bedarf;
    var text    = "";
    if (speicher.frei!==null && uebrig<0) {
      text = "Der Speicherplatz reicht nicht für alle vorgemerkten Downloads. Sie brauchen "+
        "noch etwa "+groesse(speicher.bedarf)+", frei sind "+groesse(speicher.frei)+".";
    } else if (speicher.frei!==null && uebrig<speicher.grenze) {
      text = speicher.bedarf ?
        "Der Speicherplatz wird knapp. Nach allen vorgemerkten Downloads bleiben "+
          "etwa "+groesse(uebrig)+" frei." :
        "Der Speicherplatz ist knapp. Es sind nur noch "+groesse(uebrig)+" frei.";
    }
    // Nur bei Änderungen setzen, sonst liest ein Screenreader ständig vor
    if ($(".speicherwarnung").first().text()!==text) {
      $(".speicherwarnung").text(text).prop("hidden",!text);
    }
  }

  /** Antwort von /laufende anzeigen */
  function zeige(daten) {
    $(".gesamtfortschritt").prop("hidden",!daten.gesamt);
    if (daten.gesamt) {
      zeigeFilme(daten.laufend);
      zeigeGesamt(daten.gesamt,daten.wartend);
    }
    zeigeSpeicher(daten.speicher);
    var fenster = daten.zeitfenster;
    $("#zeitfenster").prop("hidden",!fenster).text(!fenster ? "" :
      "Downloadzeitfenster: "+(fenster.offen ? "offen bis " : "öffnet am ")+
      fenster.zeit+" Uhr");
  }

  /** Downloads abbrechen, ohne IDs alle */
  function brichAb(ids) {
    $.post("/abbrechen",{ids: (ids||[]).join(" ")}).done(function(antwort) {
      showMsg(antwort.msg,5000);
      Aktualisierung.frage();
    }).fail(showFehler);
  }

  $(function() {
    $("#alle_abbrechen").on("click",function() { brichAb(); });
  });
  return {zeige: zeige};
})();
