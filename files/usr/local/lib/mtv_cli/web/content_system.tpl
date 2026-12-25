<section id="content_system">
  <h2>System</h2>
  <table class="pure-table pure-table-horizontal">
    <tr><td>Rechnername</td><td id="sys_host"></td></tr>
    <tr><td>Serverzeit</td><td id="sys_zeit"></td></tr>
    <tr><td>Laufzeit</td><td id="sys_uptime"></td></tr>
    <tr><td>Freier Speicher (Downloads)</td><td id="sys_frei"></td></tr>
    <tr><td>Version Webinterface (mtv_web)</td><td id="sys_version_web"></td></tr>
    <tr><td>Version Kommandozeile (mtv_cli)</td><td id="sys_version_cli"></td></tr>
  </table>
  <p class="aktionen">
    <a href="#einstellungen" class="pure-button pure-button-primary">Einstellungen</a>
    <button class="pure-button gefahr" onclick="handleReboot()">Neustart</button>
    <button class="pure-button gefahr" onclick="handleShutdown()">Herunterfahren</button>
  </p>
  <h3>Als App installieren</h3>
  <p class="webapp_text"></p>
  <p>Chrome und Edge installieren Apps nur über eine HTTPS-Adresse. iPhone und iPad brauchen das nicht.</p>
  <p class="aktionen">
    <button class="pure-button pure-button-primary webapp_installieren" hidden>App installieren</button>
  </p>
  <h3>Über</h3>
  <p>Copyright Bernhard Bablok (bablokb@gmx.de), Lizenz GPL3.<br>
     <a href="https://github.com/bablokb/mtv_cli" target="_blank">Projektseite</a></p>
</section>
