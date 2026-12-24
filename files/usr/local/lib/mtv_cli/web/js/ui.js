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
    laden:     Funktion, die beim Öffnen die Daten holt
*/

var SEITEN = {
  start:         {abschnitt: "status",        laden: Start.zeige},
  suche:         {abschnitt: "suche"},
  downloads:     {abschnitt: "liste",         laden: Downloads.zeige},
  dateien:       {abschnitt: "dateien",       laden: Dateien.zeige},
  system:        {abschnitt: "system",        laden: showSystem},
  einstellungen: {abschnitt: "einstellungen", laden: Einstellungen.zeige}
};

/**
  Seite aus der Adresse anzeigen
*/

zeige=function() {
  var name  = location.hash.slice(1);
  if (!SEITEN.hasOwnProperty(name)) { name = "start"; }
  var seite = SEITEN[name];

  $("#main > [id^=content_]").hide();
  $("#content_"+seite.abschnitt).show();
  $("#menu a").removeClass("aktiv")
    .filter('[href="#'+name+'"]').addClass("aktiv");
  menue(false);

  // Spaltenbreiten lassen sich nur bei sichtbaren Tabellen berechnen
  $.fn.dataTable.tables({visible: true, api: true}).columns.adjust();
  if (seite.laden) { seite.laden(); }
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
