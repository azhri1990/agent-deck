// Agent Deck embedded terminal: xterm.js frontend over the PTY bridge.
// Reconnects with the last byte offset, so output is never duplicated.
(function () {
  "use strict";
  var term = new Terminal({
    cursorBlink: true,
    fontSize: 13,
    fontFamily: "ui-monospace, monospace",
    scrollback: 4000,
    theme: { background: "#0B1220", foreground: "#E6EDF3", cursor: "#60D394",
             selectionBackground: "#2C3C5E" }
  });
  var fit = new FitAddon.FitAddon();
  term.loadAddon(fit);
  term.open(document.getElementById("term"));
  fit.fit();

  var statusEl = document.getElementById("status");
  var id = null;
  var offset = 0;
  var es = null;
  var ended = false;

  function setStatus(s) { statusEl.textContent = s; }

  function post(path, body) {
    return fetch(path, { method: "POST", headers: { "Content-Type": "application/json" },
                         body: JSON.stringify(body || {}) }).then(function (r) { return r.json(); });
  }

  function connect() {
    if (es) { es.close(); es = null; }
    if (!id || ended) return;
    es = new EventSource("/api/remote/pty/stream?id=" + encodeURIComponent(id) + "&offset=" + offset);
    es.onmessage = function (m) {
      var d;
      try { d = JSON.parse(m.data); } catch (e) { return; }
      if (d.data) term.write(d.data);
      if (typeof d.offset === "number") offset = d.offset;
      if (d.done) {
        ended = true;
        es.close();
        es = null;
        setStatus("session ended");
        term.write("\r\n[session ended]\r\n");
      } else {
        setStatus("live");
      }
    };
    es.onerror = function () {
      if (es) { es.close(); es = null; }
      if (!ended) {
        setStatus("reconnecting…");
        setTimeout(connect, 1000); // resumes from the last offset
      }
    };
  }

  function resize() {
    try { fit.fit(); } catch (e) { return; }
    if (id && term.cols && term.rows) {
      post("/api/remote/pty/resize", { id: id, cols: term.cols, rows: term.rows });
    }
  }

  function start() {
    ended = false;
    offset = 0;
    setStatus("starting…");
    post("/api/remote/pty/start", { mode: "local" }).then(function (r) {
      if (!r || !r.ok) {
        setStatus("start failed");
        term.write("\r\n[error: " + ((r && r.error) || "could not start a PTY") + "]\r\n");
        return;
      }
      id = r.id;
      resize();
      connect();
    });
  }

  term.onData(function (d) {
    if (id && !ended) post("/api/remote/pty/input", { id: id, data: d });
  });
  term.onResize(function () { resize(); });
  window.addEventListener("resize", function () { setTimeout(resize, 120); });

  document.getElementById("clear").onclick = function () { term.clear(); };
  document.getElementById("reconnect").onclick = function () {
    if (id && !ended) { connect(); } else { start(); }
  };
  document.getElementById("close").onclick = function () {
    if (id) post("/api/remote/pty/close", { id: id }).then(function () {
      ended = true;
      setStatus("closed");
      if (es) { es.close(); es = null; }
      term.write("\r\n[closed]\r\n");
    });
  };

  start();
})();
