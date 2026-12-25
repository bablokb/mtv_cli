// ---------------------------------------------------------------------------
// Mediathekview auf der Kommandozeile (Webinterface)
//
// Service Worker der Web-App
//
// Laut Dokumentation bietet Chrome die Installation nur dann von sich aus an,
// wenn ein Service Worker Anfragen behandelt. Dieser speichert absichtlich nichts, damit nach
// einem Update nie alte Dateien erscheinen.
//
// Author: Bernhard Bablok
// License: GPL3
//
// Website: https://github.com/bablokb/mtv_cli
//
// ---------------------------------------------------------------------------

var OFFLINE = "<!DOCTYPE html><html lang='de'><meta charset='utf-8'>"+
  "<meta name='viewport' content='width=device-width, initial-scale=1'>"+
  "<title>MediathekView Web</title>"+
  "<body style='font-family: sans-serif; padding: 1em'>"+
  "<h1>Server nicht erreichbar</h1>"+
  "<p>Ist das Gerät im richtigen Netz und der Server eingeschaltet?</p>"+
  "<p><a href='/'>Erneut versuchen</a></p>";

// Neue Fassungen sofort verwenden
self.addEventListener("install",function() { self.skipWaiting(); });
self.addEventListener("activate",function(e) { e.waitUntil(self.clients.claim()); });

self.addEventListener("fetch",function(e) {
  // Alles außer dem Öffnen der Seite lädt der Browser wie gewohnt
  if (e.request.mode!="navigate") { return; }
  // Downloads öffnen ebenfalls eine Adresse, sie sollen nicht hier durchlaufen
  if (new URL(e.request.url).pathname!="/") { return; }
  e.respondWith(fetch(e.request).catch(function() {
    return new Response(OFFLINE,{headers: {"Content-Type": "text/html; charset=utf-8"}});
  }));
});
