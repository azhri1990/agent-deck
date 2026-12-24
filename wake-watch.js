// Continuous wake-word watcher: one delegated Pointer Events listener on the panel.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var outputEl = document.getElementById("output");
  var historyEl = document.getElementById("history");
  var phrasesEl = document.getElementById("phrases");
  var inputEl = document.getElementById("transcript");
  var busy = false;

  function render(st) {
    if (!st) return;
    stateEl.textContent = (st.listening ? "LISTENING" : "stopped") +
      " · triggers " + (st.triggers || 0) + " · suppressed " + (st.suppressed || 0) +
      " · captures " + (st.captures || 0) + (st.armed ? " · ARMED " + st.armed_remaining + "s" : "");
    phrasesEl.textContent = (st.phrases || []).join(", ");
    var hist = st.history || [];
    historyEl.textContent = hist.length
      ? hist.map(function (h) { return h.kind + ": " + h.command + " (@" + h.at + "s)"; }).join("\n")
      : "—";
  }

  function refresh() {
    fetch("/api/voice/wake-watch").then(function (r) { return r.json(); }).then(render)
      .catch(function (e) { stateEl.textContent = "error: " + e.message; });
  }

  async function act(action) {
    if (busy) return;
    busy = true;
    try {
      var payload = { action: action, dt: 0.2 };
      if (action === "feed") payload.transcript = inputEl.value || "";
      var res = await fetch("/api/voice/wake-watch", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      var d = await res.json();
      if (d.status) render(d.status);
      outputEl.textContent = d.ok === false
        ? (action + ": " + (d.error || "failed"))
        : JSON.stringify({ reason: d.reason, triggered: d.triggered,
                           captured: d.captured, command: d.command,
                           effect: d.effect }, null, 2);
    } catch (e) {
      outputEl.textContent = "error: " + e.message;
    } finally {
      busy = false;
    }
  }

  // Mic chunk capture: MediaRecorder -> base64 -> /api/voice/wake-watch/feed-audio
  // (the bridge a background mic service would stream chunks into).
  var recorder = null;
  var stream = null;
  var chunks = [];

  function blobToB64(blob) {
    return new Promise(function (resolve, reject) {
      var r = new FileReader();
      r.onloadend = function () {
        var s = String(r.result || "");
        resolve(s.slice(s.indexOf(",") + 1));
      };
      r.onerror = reject;
      r.readAsDataURL(blob);
    });
  }

  function stopTracks() {
    if (stream) {
      stream.getTracks().forEach(function (t) { t.stop(); });
      stream = null;
    }
  }

  async function sendAudio(blob) {
    if (busy) return;
    busy = true;
    try {
      var b64 = await blobToB64(blob);
      var res = await fetch("/api/voice/wake-watch/feed-audio", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ audio_b64: b64,
          format: (blob.type || "audio/webm").split(";")[0], dt: 0.2 })
      });
      var d = await res.json();
      if (d.status) render(d.status);
      outputEl.textContent = JSON.stringify({ ok: d.ok, error: d.error,
        transcript: d.transcript, triggered: d.triggered, captured: d.captured,
        command: d.command, engine: d.engine }, null, 2);
    } catch (e) {
      outputEl.textContent = "error: " + e.message;
    } finally {
      busy = false;
    }
  }

  async function toggleMic(btn) {
    if (busy) return;
    if (recorder && recorder.state === "recording") {
      recorder.stop();
      stateEl.textContent = "transcribing…";
      return;
    }
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (e) {
      outputEl.textContent = "microphone unavailable: " + e.message;
      return;
    }
    var mime = "";
    ["audio/webm;codecs=opus", "audio/webm", "audio/mp4", "audio/ogg"].forEach(function (m) {
      if (!mime && window.MediaRecorder && MediaRecorder.isTypeSupported(m)) mime = m;
    });
    recorder = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
    chunks = [];
    recorder.addEventListener("dataavailable", function (e) {
      if (e.data && e.data.size) chunks.push(e.data);
    });
    recorder.addEventListener("stop", function () {
      stopTracks();
      btn.classList.remove("rec");
      sendAudio(new Blob(chunks, { type: recorder.mimeType || "audio/webm" }));
    });
    recorder.start();
    btn.classList.add("rec");
    stateEl.textContent = "recording… tap again to stop";
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    var action = btn.getAttribute("data-action");
    if (action === "mic") toggleMic(btn);
    else act(action);
  });

  refresh();
  setInterval(refresh, 4000);
})();
