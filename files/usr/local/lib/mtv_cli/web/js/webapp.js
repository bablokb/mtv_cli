// ---------------------------------------------------------------------------
// Mediathekview auf der Kommandozeile (Webinterface)
//
// Installation als Web-App (Seite "System" und Hinweis auf der Startseite)
//
// Author: Bernhard Bablok
// License: GPL3
//
// Website: https://github.com/bablokb/mtv_cli
//
// ---------------------------------------------------------------------------

var WebApp = (function() {

  var MERKER = "webapp_hinweis_aus"; // Schlüssel im Speicher des Browsers
  var angebot;                       // Installationsangebot des Browsers

  /** Passende Anleitung für Gerät und Verbindung */
  function anleitung() {
    // iPads melden sich als Mac, haben aber einen Touchscreen
    var istApple = /iPhone|iPad/.test(navigator.userAgent) ||
      (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints>1);
    if (istApp()) {
      return "Das Webinterface läuft gerade als App.";
    }
    if (kannInstallieren()) {
      return "Die App öffnet das Webinterface in einem eigenen Fenster.";
    }
    if (istApple) {
      return "In Safari auf Teilen tippen und „Zum Home-Bildschirm“ wählen.";
    }
    if (!window.isSecureContext) {
      return "Android und Computer installieren Apps nur über eine "+
        "HTTPS-Adresse. Diese Seite ist über HTTP geöffnet. Im Menü des "+
        "Browsers lässt sich trotzdem eine Verknüpfung auf dem "+
        "Startbildschirm anlegen.";
    }
    if (/Android/.test(navigator.userAgent)) {
      return "Im Menü des Browsers (⋮) „Installieren und Verknüpfung "+
        "erstellen“ wählen. Je nach Version heißt der Eintrag auch "+
        "„App installieren“.";
    }
    return "Im Menü des Browsers „App installieren“ wählen."+
      (matchMedia("(pointer: coarse)").matches ? "" :
        " Firefox auf dem Computer bietet das nicht an.");
  }

  /** Gibt true zurück, wenn das Webinterface als App läuft */
  function istApp() {
    return !!navigator.standalone || matchMedia("(display-mode: standalone)").matches;
  }

  /** Gibt true zurück, wenn der Browser die Installation auf Knopfdruck kann */
  function kannInstallieren() {
    return !!angebot || (window.isSecureContext && "install" in navigator);
  }

  /**
    Hinweis auf der Startseite: nur auf Mobilgeräten und nur, bis die App
    installiert oder der Hinweis verborgen ist. Ob die App schon installiert
    ist, verrät der Browser nicht zuverlässig, deshalb merkt er sich das hier.
  */
  function brauchtHinweis() {
    return matchMedia("(pointer: coarse)").matches && !istApp() &&
      !localStorage.getItem(MERKER);
  }

  /** Hinweis auf diesem Gerät nicht mehr anzeigen */
  function verbirgHinweis() {
    localStorage.setItem(MERKER,"1");
    zeige();
  }

  /** Texte und Knöpfe anpassen */
  function zeige() {
    $(".webapp_text").text(anleitung());
    $(".webapp_installieren").prop("hidden",istApp() || !kannInstallieren());
    $("#webapp_hinweis").prop("hidden",!brauchtHinweis());
  }

  /** Service Worker anmelden, Chrome setzt ihn laut Dokumentation voraus */
  function starteDienst() {
    if (!("serviceWorker" in navigator)) { return; }
    navigator.serviceWorker.register("/sw.js").catch(function(fehler) {
      console.warn("Service Worker nicht registriert:",fehler);
    });
  }

  /** Installation starten, bevorzugt über das Angebot des Browsers */
  function installiere() {
    if (angebot) {
      nutzeAngebot();
    } else {
      navigator.install().then(verbirgHinweis).catch(function(fehler) {
        // AbortError kommt auch, wenn der Benutzer selbst abbricht
        showMsg("Nicht installiert ("+fehler.name+"). Über das Menü "+
          "des Browsers geht es ebenfalls.",6000);
      });
    }
  }

  /** Angebot des Browsers annehmen */
  function nutzeAngebot() {
    // Jedes Angebot gilt nur einmal
    var aktuelles = angebot;
    angebot = null;
    aktuelles.prompt();
    aktuelles.userChoice.then(function(wahl) {
      if (wahl.outcome=="accepted") { verbirgHinweis(); }
    });
    zeige();
  }

  $(window).on("beforeinstallprompt",function(e) {
    // Der Browser soll nicht selbst fragen, dafür gibt es den Knopf
    e.preventDefault();
    angebot = e.originalEvent;
    zeige();
  }).on("appinstalled",function() {
    angebot = null;
    verbirgHinweis();
  });

  $(function() {
    $(".webapp_installieren").on("click",installiere);
    $("#webapp_verbergen").on("click",verbirgHinweis);
    starteDienst();
    zeige();
  });
})();
