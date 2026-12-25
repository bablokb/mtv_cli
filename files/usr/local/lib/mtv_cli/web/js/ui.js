// ---------------------------------------------------------------------------
// Mediathekview auf der Kommandozeile (Webinterface)
//
// Navigation zwischen den Seiten
//
// Author: Bernhard Bablok
// License: GPL3
//
// Website: https://github.com/bablokb/mtv_cli
//
// ---------------------------------------------------------------------------

/**
  Alle Seiten nach ihrer Adresse (#name)
    abschnitt: ID des Abschnitts ohne "content_"
    laden:     Funktion, die die Daten holt
    zeigen:    Funktion für das Öffnen, falls sie von laden abweicht. Sie
               bekommt den Teil der Adresse nach dem Schrägstrich.
    live:      true, wenn sich die Seite bei Änderungen selbst aktualisiert
*/

var SEITEN = {
  start:         {abschnitt: "status",        laden: Start.zeige, live: true},
  suche:         {abschnitt: "suche"},
  downloads:     {abschnitt: "liste",         laden: Downloads.laden,
                  zeigen: Downloads.zeige, live: true},
  dateien:       {abschnitt: "dateien",       laden: Dateien.zeige, live: true},
  system:        {abschnitt: "system",        laden: showSystem},
  einstellungen: {abschnitt: "einstellungen", laden: Einstellungen.zeige}
};

/**
  Name der Seite aus der Adresse, zum Beispiel "downloads" bei #downloads/offen
*/

aktuellerName=function() {
  var name = location.hash.slice(1).split("/")[0];
  return SEITEN.hasOwnProperty(name) ? name : "start";
};

aktuelleSeite=function() {
  return SEITEN[aktuellerName()];
};

/**
  Seite aus der Adresse anzeigen
*/

zeige=function() {
  var name  = aktuellerName();
  var seite = SEITEN[name];

  $("#main > [id^=content_]").hide();
  $("#content_"+seite.abschnitt).show();
  $("#menu a").removeClass("aktiv")
    .filter('[href="#'+name+'"]').addClass("aktiv");
  menue(false);

  // Spaltenbreiten lassen sich nur bei sichtbaren Tabellen berechnen
  $.fn.dataTable.tables({visible: true, api: true}).columns.adjust();
  if (seite.zeigen) {
    seite.zeigen(location.hash.split("/")[1]||"");
  } else if (seite.laden) {
    seite.laden();
  }
  Aktualisierung.frage();
};

/**
  Menü auf schmalen Bildschirmen öffnen oder schließen
*/

menue=function(offen) {
  $("#menu").toggleClass("offen",offen);
  $("#menuLink").attr("aria-expanded",offen);
};

$("#menuLink").on("click",function() { menue(!$("#menu").hasClass("offen")); });
$("#menu a").on("click",function() { menue(false); });
$("#dialog_nein").on("click",function() { $("#dialog")[0].close(); });
$(window).on("hashchange",zeige);
$(zeige);
