<!--
# --------------------------------------------------------------------------
# Mediathekview auf der Kommandozeile (Webinterface)
#
# Markup für die Einstellungen. Die Felder sind in mtv_config.py beschrieben,
# die Werte trägt einstellungen.js ein.
#
# Author: Bernhard Bablok
# License: GPL3
#
# Website: https://github.com/bablokb/mtv_cli
#
# --------------------------------------------------------------------------
-->

<section id="content_einstellungen">
  <h2>Einstellungen</h2>
  <p>Gespeichert wird in <code>{{config_datei}}</code>.</p>
  <p id="einstellungen_gesperrt" class="upload_msgerr" hidden>
    Der Dienst darf die Datei nicht ändern. Führe <code>mtv_cli-update.sh</code>
    noch einmal aus, damit er die Rechte bekommt.</p>

  <form id="form_einstellungen" class="pure-form pure-form-stacked" novalidate>
    % for gruppe,einleitung,felder in gruppen:
    <fieldset>
      <legend>{{gruppe}}</legend>
      <p>{{einleitung}}</p>
      % for feld in felder:
      <div class="einstellung">
        <label for="cfg_{{feld.name}}">{{feld.titel}} <small>{{feld.name}}</small></label>
        <div class="eingabe">
        % if feld.auswahl:
        <select id="cfg_{{feld.name}}" name="{{feld.name}}"
                aria-describedby="hilfe_{{feld.name}}">
          % for wert in feld.auswahl:
          <option value="{{wert}}">{{ {"true": "Ja", "false": "Nein"}.get(wert,wert) }}</option>
          % end
        </select>
        % else:
        <input id="cfg_{{feld.name}}" name="{{feld.name}}" autocomplete="off"
               aria-describedby="hilfe_{{feld.name}}"
               type="{{feld.feldtyp}}"
               % if feld.bereich:
               min="{{feld.bereich[0]}}" max="{{feld.bereich[1]}}"
               % end
               {{'' if feld.aenderbar else 'readonly'}}>
        % end
          <span class="gespeichert" role="status"></span>
        </div>
        <p id="hilfe_{{feld.name}}" class="hilfe">
          % if feld.bereich:
          <strong>Erlaubt: {{feld.bereich[0]}} bis {{feld.bereich[1]}}.</strong>
          % end
          {{feld.hilfe}}</p>
        <p class="fehler" role="alert"></p>
        <details>
          <summary>Erläuterung</summary>
          % for absatz in feld.erlaeuterung:
          <p>{{absatz}}</p>
          % end
        </details>
      </div>
      % end
    </fieldset>
    % end
    <div class="aktionen">
      <button type="submit" class="pure-button pure-button-primary">Speichern</button>
      <button type="reset" class="pure-button">Verwerfen</button>
    </div>
  </form>
</section>
