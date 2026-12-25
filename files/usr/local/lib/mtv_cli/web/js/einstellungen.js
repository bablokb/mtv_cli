// ---------------------------------------------------------------------------
// Mediathekview auf der Kommandozeile (Webinterface)
//
// Seite "Einstellungen": Konfigurationsdatei anzeigen und ändern
//
// Author: Bernhard Bablok
// License: GPL3
//
// Website: https://github.com/bablokb/mtv_cli
//
// ---------------------------------------------------------------------------

var Einstellungen = (function() {

  var gespeichert = {};              // Werte aus der Konfigurationsdatei

  /** Eingabefeld zu einer Einstellung */
  function feld(name) {
    return $("#cfg_"+name);
  }

  /** Fehlertexte an den Feldern anzeigen, ohne Argument alle entfernen */
  function zeigeFehler(fehler) {
    var form = $("#form_einstellungen");
    form.find(".fehler").text("");
    form.find("[aria-invalid]").removeAttr("aria-invalid");
    $.each(fehler||{},function(name,text) {
      feld(name).attr("aria-invalid","true").closest(".einstellung")
        .find(".fehler").text(text);
    });
    form.find("[aria-invalid]").first().focus();
  }

  /** Gespeicherte Werte in das Formular eintragen */
  function fuelle() {
    $.each(gespeichert,function(name,wert) {
      var eingabe = feld(name);
      // Von Hand eingetragene, unbekannte Werte trotzdem anzeigen
      if (eingabe.is("select") && !eingabe.find("option").filter(function() {
            return this.value==wert; }).length) {
        eingabe.append($("<option>").val(wert).text(wert));
      }
      eingabe.val(wert);
    });
    zeigeFehler();
    zeigeGespeicherte();
  }

  /** Neben jedem geänderten Feld den gespeicherten Wert anzeigen */
  function zeigeGespeicherte() {
    var neu = aenderungen();
    $.each(gespeichert,function(name,wert) {
      var eingabe = feld(name);
      // Bei Auswahlfeldern den angezeigten Text nennen, etwa "Nein"
      var text    = eingabe.find("option").filter(function() {
        return this.value==wert; }).text() || wert || "leer";
      eingabe.closest(".einstellung").toggleClass("geaendert",name in neu)
        .find(".gespeichert").text(name in neu ? "(gespeichert: "+text+")" : "");
    });
  }

  /** Werte vom Server laden */
  function lade() {
    $.getJSON("/einstellungen").done(function(antwort) {
      gespeichert = antwort.werte;
      fuelle();
      $("#einstellungen_gesperrt").prop("hidden",antwort.schreibbar);
      $("#form_einstellungen :submit").prop("disabled",!antwort.schreibbar);
    }).fail(showFehler);
  }

  /** Alle im Formular geänderten Werte */
  function aenderungen() {
    var neu = {};
    $.each(gespeichert,function(name,wert) {
      var eingabe = feld(name);
      if (!eingabe.prop("readonly") && eingabe.val()!==wert) {
        neu[name] = eingabe.val();
      }
    });
    return neu;
  }

  /** Änderungen an den Server schicken */
  function sende(neu) {
    $.post("/einstellungen",neu).done(function(antwort) {
      showMsg(antwort.msg,8000);
      lade();
    }).fail(function(xhr) {
      showFehler(xhr);
      zeigeFehler((xhr.responseJSON||{}).fehler);
    });
  }

  /** Speichern, bei Port und Adresse erst nach Bestätigung */
  function speichere() {
    var neu = aenderungen();
    zeigeFehler();
    if ($.isEmptyObject(neu)) {
      showMsg("Keine Änderungen",3000);
    } else if ("PORT" in neu || "HOST" in neu) {
      bestaetigen("Port oder Adresse wirklich ändern? Nach dem nächsten Neustart "+
        "ist diese Seite nur noch unter der neuen Adresse erreichbar.",
        "Speichern",function() { sende(neu); });
    } else {
      sende(neu);
    }
    return false;
  }

  /** Formular einrichten */
  function init() {
    $("#form_einstellungen").on("input change",zeigeGespeicherte)
      .on("submit",speichere).on("reset",function() {
      fuelle();
      return false;
    });
  }

  $(init);
  return {zeige: lade};
})();
