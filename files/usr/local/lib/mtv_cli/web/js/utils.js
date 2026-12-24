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

showSystem=function() {
  $.getJSON("/sysinfo",function(d) {
    $("#sys_host").text(d.host);
    $("#sys_uptime").text(d.uptime);
    $("#sys_frei").text(d.frei);
  });
};
