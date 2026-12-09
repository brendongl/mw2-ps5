// MW2 for PS5 builder: the page. It asks the local program for its state once a
// second and draws it; every button is one request to the same program.
(function () {
  "use strict";

  var params = new URLSearchParams(location.search);
  var key = params.get("k");
  try {
    if (key) { sessionStorage.setItem("k", key); history.replaceState(null, "", location.pathname); }
    else { key = sessionStorage.getItem("k"); }
  } catch (e) { /* private mode: the key stays in the address */ }

  var $ = function (id) { return document.getElementById(id); };
  var state = null;
  var misses = 0;
  var closed = false;

  // What the disc's bands are worth: wider where a step takes longer.
  var WEIGHT = { check: 1, update: 1, bots: 1, extract: 4, recompile: 3, prompts: 1, compile: 12, stage: 2 };
  var HINT = {
    check: "Looking at disk space and the builder's own files.",
    update: "One 1.6 MB download, checked before it is used.",
    bots: "Bot Warfare, the bot players mod: a 3 MB download, checked before it is used.",
    extract: "Copying the game's files off your disc image. About 7 GB.",
    recompile: "Turning the Xbox 360 program into source code for the PS5. A few minutes.",
    prompts: "Redrawing the button icons and controller diagrams as PlayStation ones, and adding the Bots menu.",
    compile: "The long one: a minute or two on a fast computer, up to a quarter of an hour on a slow one. It will be busy and loud; that is normal.",
    stage: "Collecting everything into one folder."
  };
  var bands = {};

  function api(path, body) {
    return fetch(path, {
      method: body === undefined ? "GET" : "POST",
      headers: { "X-Key": key || "", "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body)
    }).then(function (response) {
      if (!response.ok) { throw new Error("HTTP " + response.status); }
      return response.json();
    });
  }

  function act(path, body) {
    return api(path, body || {}).then(draw).catch(function () { misses += 1; });
  }

  function duration(seconds) {
    seconds = Math.max(0, Math.round(seconds));
    if (seconds < 60) { return seconds + " s"; }
    var minutes = Math.floor(seconds / 60);
    if (minutes < 60) { return minutes + " min " + (seconds % 60) + " s"; }
    return Math.floor(minutes / 60) + " h " + (minutes % 60) + " min";
  }

  function gigabytes(bytes) { return (bytes / 1e9).toFixed(1) + " GB"; }

  function text(node, value) { if (node.textContent !== value) { node.textContent = value; } }

  // ---- the disc: one band per step, read from the centre outwards ----
  function buildDisc(steps) {
    var group = $("bands");
    var inner = 60, outer = 188, gap = 3;
    var total = steps.reduce(function (sum, step) { return sum + (WEIGHT[step.id] || 1); }, 0);
    var unit = (outer - inner - gap * (steps.length - 1)) / total;
    var at = inner;
    steps.forEach(function (step) {
      var width = unit * (WEIGHT[step.id] || 1);
      var radius = at + width / 2;
      var length = 2 * Math.PI * radius;
      var band = document.createElementNS("http://www.w3.org/2000/svg", "g");
      band.setAttribute("class", "band");
      ["band-track", "band-fill"].forEach(function (name) {
        var circle = document.createElementNS("http://www.w3.org/2000/svg", "circle");
        circle.setAttribute("class", name);
        circle.setAttribute("r", radius.toFixed(2));
        circle.setAttribute("stroke-width", width.toFixed(2));
        band.appendChild(circle);
      });
      var label = document.createElementNS("http://www.w3.org/2000/svg", "title");
      label.textContent = step.title;
      band.insertBefore(label, band.firstChild);
      group.appendChild(band);
      bands[step.id] = { node: band, fill: band.lastChild, length: length };
      at += width + gap;
    });
  }

  function drawDisc(steps) {
    steps.forEach(function (step) {
      var band = bands[step.id];
      var known = typeof step.progress === "number";
      var share = step.state === "done" ? 1 : step.state === "running" ? (known ? step.progress : 0.22)
        : step.state === "failed" ? 1 : 0;
      var sweep = step.state === "running" && !known;
      band.node.setAttribute("class", "band " + step.state + (sweep ? " sweep" : ""));
      band.fill.style.strokeDasharray = band.length.toFixed(1);
      band.fill.style.strokeDashoffset = (band.length * (1 - share)).toFixed(1);
    });
  }

  function drawSteps(steps, now) {
    var list = $("steps");
    if (!list.children.length) {
      steps.forEach(function (step) {
        var item = document.createElement("li");
        var name = document.createElement("span");
        var mark = document.createElement("span");
        name.textContent = step.title;
        mark.className = "state";
        item.appendChild(name);
        item.appendChild(mark);
        list.appendChild(item);
      });
    }
    steps.forEach(function (step, index) {
      var item = list.children[index];
      var label = "";
      if (step.state === "done") { label = step.seconds === null ? "done" : duration(step.seconds); }
      else if (step.state === "running") {
        label = typeof step.progress === "number" ? Math.floor(step.progress * 100) + "%" : "working";
      } else if (step.state === "failed") { label = "stopped here"; }
      if (item.className !== step.state) { item.className = step.state; }
      text(item.lastChild, label);
    });
  }

  // ---- the headline beside the disc ----
  function drawStatus(s) {
    var steps = s.steps, build = s.build;
    var running = steps.filter(function (step) { return step.state === "running"; })[0];
    var failed = steps.filter(function (step) { return step.state === "failed"; })[0];
    var eyebrow = "", headline = "", detail = "", hint = "";
    if (s.send.state === "running" || s.send.state === "stopping") {
      eyebrow = "Sending to " + s.send.host;
      headline = "Copying to your PS5";
      detail = gigabytes(s.send.sent) + " of " + gigabytes(s.send.total);
      hint = "Leave the console on. Over Wi-Fi this can take a while.";
    } else if (build.state === "running" || build.state === "stopping") {
      var index = running ? steps.indexOf(running) : 0;
      eyebrow = "Step " + (index + 1) + " of " + steps.length;
      headline = running ? running.title : "Starting";
      var parts = [];
      if (running && running.note) { parts.push(running.note); }
      parts.push(duration(s.now - build.started) + " so far");
      detail = parts.join(" · ");
      hint = build.state === "stopping" ? "Stopping." : (running ? HINT[running.id] : "");
    } else if (build.state === "failed") {
      eyebrow = "Stopped";
      headline = failed ? failed.title : "The build stopped";
      detail = build.message;
      hint = "What to try is under Build, on the right.";
    } else if (s.send.state === "done") {
      eyebrow = "Finished";
      headline = "It is on your PS5";
      detail = s.send.message;
      hint = "Start the new tile from the home screen. If it is not there yet, restart your homebrew loader.";
    } else if (s.result) {
      eyebrow = build.state === "done" ? "Built in " + duration(build.ended - build.started) : "Built earlier";
      headline = "Ready for your PS5";
      detail = gigabytes(s.result.bytes) + " in " + s.result.files + " files · build " + s.result.build;
      hint = "Send it to the console from here, or copy the folder yourself.";
    } else if (build.state === "stopped") {
      eyebrow = "Paused";
      headline = "Stopped part way";
      detail = "Nothing is lost.";
      hint = "Press Build to carry on from where it was.";
    } else if (s.iso_note && s.iso_note.ok) {
      eyebrow = "Ready";
      headline = "Press Build";
      detail = "About " + s.need_free_gb + " GB of disk and 3 to 20 minutes.";
      hint = "The disc fills in from the centre as each step finishes, the way a disc is read.";
    } else {
      eyebrow = "Start here";
      headline = "Choose your disc image";
      detail = "";
      hint = "Nothing leaves this computer. The game is read from your own disc image and built here.";
    }
    text($("eyebrow"), eyebrow);
    text($("headline"), headline);
    text($("detail"), detail);
    text($("hint"), hint);
    var done = steps.filter(function (step) { return step.state === "done"; }).length;
    $("disc").setAttribute("aria-label", "Build progress: " + done + " of " + steps.length + " steps done"
      + (running ? ", now: " + running.title : ""));
    document.title = (build.state === "running" ? "Building… " : s.result ? "Ready · " : "") + "MW2 for PS5 builder";
  }

  function drawProblem(prefix, show, what, todo) {
    $(prefix + "-problem").hidden = !show;
    if (show) { text($(prefix + "-what"), what); text($(prefix + "-todo"), todo || ""); }
  }

  function draw(s) {
    state = s;
    misses = 0;
    $("gone").hidden = true;
    if (!Object.keys(bands).length) { buildDisc(s.steps); }
    drawDisc(s.steps);
    drawSteps(s.steps, s.now);
    drawStatus(s);

    var building = s.build.state === "running" || s.build.state === "stopping";
    var sending = s.send.state === "running" || s.send.state === "stopping";
    var busy = building || sending;

    // 1. the disc image
    var iso = $("iso");
    if (document.activeElement !== iso && iso.value !== s.iso) { iso.value = s.iso; }
    iso.disabled = busy;
    $("browse").disabled = busy;
    $("browse").hidden = !s.can_browse;
    var note = $("iso-note");
    text(note, (s.iso_note && s.iso_note.text) || "");
    note.className = "note" + (s.iso && s.iso_note && !s.iso_note.ok ? " bad" : "");

    // 2. the build
    var canBuild = !busy && ((s.iso_note && s.iso_note.ok) || s.result);
    $("build").hidden = building;
    $("build").disabled = !canBuild;
    text($("build"), s.build.state === "stopped" || s.build.state === "failed" ? "Build again" : s.result ? "Rebuild" : "Build");
    // Once there is something to send, Send is the main action and Build steps back.
    $("build").classList.toggle("primary", !s.result || s.build.state === "failed" || s.build.state === "stopped");
    $("stop").hidden = !building;
    $("stop").disabled = s.build.state === "stopping";
    text($("facts"), building ? "You can close this page. Keep the builder's window open."
      : "Needs about " + s.need_free_gb + " GB free. Runs " + s.jobs + " compiler jobs at once on this computer.");
    drawProblem("build", s.build.state === "failed", s.build.message, s.build.hint);
    $("stage-build").classList.toggle("later", !canBuild && !building && s.build.state !== "failed" && !s.result);

    // 3. the console
    var ready = !!s.result;
    $("stage-send").classList.toggle("later", !ready);
    text($("send-lead"), ready
      ? "Type the console's address (Settings, Network, View Connection Status on the PS5). Its FTP server has to be running; leave the port empty and the usual ones are tried."
      : "After the build, this copies the app to the console over your home network.");
    var host = $("host"), port = $("port");
    if (document.activeElement !== host && !host.value && s.send.host) { host.value = s.send.host; }
    if (document.activeElement !== port && sending) { port.value = s.send.port; }
    host.disabled = port.disabled = !ready || busy;
    $("send").hidden = sending;
    $("send").disabled = !ready || busy || !host.value.trim();
    text($("send"), s.send.state === "stopped" || s.send.state === "failed" ? "Send again" : "Send");
    $("send-stop").hidden = !sending;
    $("open").disabled = !ready;
    var bar = $("send-bar");
    bar.hidden = !(sending || s.send.state === "done");
    bar.className = "bar" + (s.send.state === "done" ? " done" : "");
    $("send-fill").style.width = (s.send.total ? Math.min(100, 100 * s.send.sent / s.send.total) : 0).toFixed(1) + "%";
    var sendNote = "";
    if (sending) {
      sendNote = gigabytes(s.send.sent) + " of " + gigabytes(s.send.total) + " · " + s.send.file;
    } else if (s.send.state === "done" || s.send.state === "stopped") { sendNote = s.send.message; }
    else if (ready) { sendNote = "Goes to " + s.remote + ". Saves in /data/mw2-ps5 are not touched."; }
    text($("send-note"), sendNote);
    drawProblem("send", s.send.state === "failed", s.send.message, s.send.hint);

    // the log
    var log = $("log");
    var joined = s.log.join("\n");
    if (log.textContent !== joined) {
      var pinned = log.scrollTop + log.clientHeight >= log.scrollHeight - 30;
      log.textContent = joined;
      if (pinned) { log.scrollTop = log.scrollHeight; }
    }
    $("log-save").href = "/api/log?k=" + encodeURIComponent(key || "");
    text($("version"), "Builder " + s.version);
  }

  function poll() {
    if (closed) { return; }
    api("/api/state").then(draw).catch(function () {
      misses += 1;
      if (misses >= 3) { $("gone").hidden = false; }
    }).then(function () { setTimeout(poll, 1000); });
  }

  // ---- the controls ----
  var typing = null;
  $("iso").addEventListener("input", function () {
    clearTimeout(typing);
    var value = this.value;
    typing = setTimeout(function () { act("/api/iso", { path: value }); }, 350);
  });
  $("iso").addEventListener("keydown", function (event) {
    if (event.key === "Enter" && !$("build").disabled) { $("build").click(); }
  });
  $("browse").addEventListener("click", function () {
    var button = this;
    button.disabled = true;
    act("/api/browse").then(function () { button.disabled = false; });
  });
  $("build").addEventListener("click", function () {
    clearTimeout(typing);
    act("/api/iso", { path: $("iso").value }).then(function () { return act("/api/build"); });
  });
  $("stop").addEventListener("click", function () { act("/api/stop"); });
  $("host").addEventListener("input", function () { if (state) { $("send").disabled = !state.result || !this.value.trim(); } });
  $("send").addEventListener("click", function () {
    act("/api/send", { host: $("host").value, port: $("port").value });
  });
  $("host").addEventListener("keydown", function (event) {
    if (event.key === "Enter" && !$("send").disabled) { $("send").click(); }
  });
  $("send-stop").addEventListener("click", function () { act("/api/send-stop"); });
  $("open").addEventListener("click", function () { act("/api/open"); });
  $("quit").addEventListener("click", function () {
    var busy = state && (state.build.state === "running" || state.send.state === "running");
    if (busy && !confirm("The builder is working. Close it anyway? You can carry on later.")) { return; }
    closed = true;
    api("/api/quit", {}).catch(function () {});
    var gone = $("gone");
    gone.textContent = "The builder is closed. You can close this tab.";
    gone.hidden = false;
  });

  if (!key) {
    var gone = $("gone");
    gone.textContent = "Open this page from the builder's own window: it gives the page a key.";
    gone.hidden = false;
  } else {
    poll();
  }
}());
