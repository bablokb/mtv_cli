// ---------------------------------------------------------------------------
// JS support functions.
//
// Author: Bernhard Bablok
// License: GPL3
//
// Website: https://github.com/bablokb/pi-imgtank
//
// ---------------------------------------------------------------------------


/**
  Filmliste aktualisieren
*/

updateListe=function() {
  $.ajax({
    type: "GET",
    cache: false,
    url: "/aktualisieren",
    success: function(data){
        showMsg(data.msg,3000);
        Aktualisierung.frage();
    }
  });
   return false;
};

/**
  Meldung im Meldungsbereich anzeigen, time ist die Dauer in Millisekunden
*/

showMsg=function(text,time) {
  clearTimeout(showMsg.timer);
  $("#msgarea").empty().append($("<div class='msg_info'>").text(text));
  showMsg.timer = setTimeout(function() { $("#msgarea").empty(); }, time);
};

/**
  Fehlermeldung einer Server-Antwort anzeigen
*/

showFehler=function(xhr) {
  showMsg((xhr.responseJSON||{}).msg || "Der Server antwortet nicht wie erwartet.",8000);
};

/**
  Aktion nur nach Bestätigung ausführen. knopf ist der Text des
  Bestätigungsknopfs.
*/

bestaetigen=function(text,knopf,aktion) {
  $("#dialog_text").text(text);
  $("#dialog_ja").text(knopf).off("click").on("click",function() {
    $("#dialog")[0].close();
    aktion();
  });
  $("#dialog")[0].showModal();
};

/**
  Rechner neu starten oder herunterfahren
*/

systemBefehl=function(url) {
  $.post(url)
    .done(function(data) { showMsg(data.msg,5000); })
    .fail(showFehler);
};

handleReboot=function() {
  bestaetigen("Rechner wirklich neu starten?","Neu starten",function() { systemBefehl("/reboot"); });
};

handleShutdown=function() {
  bestaetigen("Rechner wirklich herunterfahren? Er muss danach von Hand eingeschaltet werden.",
    "Herunterfahren",function() { systemBefehl("/shutdown"); });
};

/**
  Seite System füllen. Die Serverzeit läuft im Browser weiter, bis die Seite
  neu geöffnet wird.
*/

showSystem=function() {
  $.getJSON("/sysinfo",function(d) {
    $("#sys_host").text(d.host);
    $("#sys_uptime").text(d.uptime);
    $("#sys_frei").text(d.frei);
    $("#sys_version_web").text(d.version_web);
    $("#sys_version_cli").text(d.version_cli);
    starteUhr(d.zeit,d.zone);
  });
};

/**
  Uhr mit der Zeit des Servers anzeigen. zeit ist dessen Ortszeit im
  ISO-Format, sie kann von der Uhr dieses Geräts abweichen.
*/

starteUhr=function(zeit,zone) {
  // Als UTC rechnen, damit die Zeitzone des Browsers keine Rolle spielt
  var abstand = Date.parse(zeit+"Z")-Date.now();
  var zeige   = function() {
    $("#sys_zeit").text(new Date(Date.now()+abstand).toLocaleString("de-DE",
      {timeZone: "UTC", dateStyle: "medium", timeStyle: "medium"})+" ("+zone+")");
  };
  clearInterval(starteUhr.takt);
  starteUhr.takt = setInterval(zeige,1000);
  zeige();
};
