const stories = [
  "Alarm am Nordpol! Byte hat das Geschenkesystem sabotiert.",
  "Die Rentiere warten auf ihre Flugroute.",
  "Der Weihnachtsmann schaut nervös auf die Uhr.",
  "Byte hat noch einen Fehler versteckt!",
  "Die Geschenke sind fast bereit.",
  "Das System läuft wieder! Weihnachten ist gerettet!",
];
const mathStories = [
  "Papier und Stift bereit? Die Mathe-Runde läuft!",
  "Die Lehrkräfte rechnen konzentriert an den Aufgaben.",
  "Der Weihnachtsmann wartet auf die richtigen Ergebnisse.",
  "Ein Ergebnis stimmt – die Geschenke kommen näher!",
  "Köpfchen gefragt: Wer löst zuerst alle Aufgaben?",
];
const geographyStories = [
  "Alarm am Nordpol! Byte hat die Klimakarte vertauscht.",
  "Das helle Meereis schwindet – welche Route bleibt sicher?",
  "Die Rentiere warten auf verlässliche Daten.",
  "Ein Kartenrätsel entscheidet über den Schlittenkurs!",
  "Die Polarmission läuft – Weihnachten braucht euch!",
];
const historyStories = [
  "Alarm in der Zeitmaschine! Byte hat historische Quellen vertauscht.",
  "Der Weihnachtsmann reist ins 4. Jahrhundert zurück.",
  "Ein Hamburger Adventskranz gibt den nächsten Hinweis.",
  "Im königlichen Archiv wartet ein Weihnachtsbaum-Geheimnis.",
  "Quellen prüfen – wer rettet die Weihnachtsgeschichte zuerst?",
];

const isTeacher = window.location.pathname === "/play";
const pollInterval = 800;
let roomCode = "";
let playerToken = "";
let playerId = "";
let playerName = "";
let currentState = null;
let pollTimer = null;
let activityTimer = null;
let storyTimer = null;
let storyIndex = 0;
let runningRequest = false;
let selectedSubject = "informatik";
let currentStories = stories;

document.querySelector("#host-screen").classList.toggle("hidden", isTeacher);
document.querySelector("#teacher-screen").classList.toggle("hidden", !isTeacher);

if (isTeacher) {
  setupTeacherPage();
} else {
  setupProjectorPage();
}

function setupProjectorPage() {
  document.querySelector("#create-game").addEventListener("click", createGame);
  document.querySelector("#begin-game").addEventListener("click", beginGame);
  for (const option of document.querySelectorAll(".subject-option[data-subject]")) {
    option.addEventListener("click", () => {
      selectedSubject = option.dataset.subject;
      for (const item of document.querySelectorAll(".subject-option[data-subject]")) {
        item.classList.toggle("selected", item === option);
      }
    });
  }
  document.querySelector("#new-game").addEventListener("click", () => {
    clearInterval(pollTimer);
    clearInterval(storyTimer);
    currentState = null;
    document.querySelector("#host-live").classList.add("hidden");
    document.querySelector("#host-lobby").classList.add("hidden");
    document.querySelector("#host-setup").classList.remove("hidden");
  });
}

async function createGame() {
  const button = document.querySelector("#create-game");
  button.disabled = true;
  try {
    const data = await api("/api/game", {
      method: "POST",
      body: JSON.stringify({ subject: selectedSubject }),
    });
    roomCode = data.room_code;
    currentState = data.state;
    currentStories = data.subject === "mathematik"
      ? mathStories
      : data.subject === "geografie"
        ? geographyStories
        : data.subject === "geschichte"
          ? historyStories
          : stories;
    const equipment = document.querySelector("#host-equipment");
    equipment.textContent = data.subject === "mathematik"
      ? "Mathematik: Bitte Papier, Stift und Taschenrechner bereitlegen."
      : data.subject === "geografie"
        ? "Geografie: Die Lehrkräfte brauchen nur ihr Gerät und einen klaren Blick auf die Polarkarte."
        : data.subject === "geschichte"
          ? "Geschichte: Die Lehrkräfte brauchen nur ihr Gerät und einen scharfen Blick auf die Quellen."
        : "";
    equipment.classList.toggle("hidden", !equipment.textContent);
    document.querySelector("#host-subject-name").textContent = subjectLabel(data.subject);
    renderHostTasks(data.state.tasks, data.state.geography_tasks, data.state.history_tasks);
    document.querySelector("#room-code").textContent = roomCode;
    renderJoinUrls(data.join_urls);
    document.querySelector("#host-setup").classList.add("hidden");
    document.querySelector("#host-lobby").classList.remove("hidden");
    renderProjector(currentState);
    pollTimer = setInterval(pollProjector, pollInterval);
  } catch (error) {
    alert(error.message);
  } finally {
    button.disabled = false;
  }
}

function renderJoinUrls(urls) {
  const container = document.querySelector("#join-urls");
  container.replaceChildren();
  if (!urls.length) {
    const hint = document.createElement("p");
    hint.className = "error-message";
    hint.textContent = "Keine LAN-Adresse gefunden. Prüfe, ob der Computer mit dem Schul-WLAN verbunden ist.";
    container.append(hint);
    return;
  }
  for (const url of urls) {
    const address = document.createElement("div");
    address.className = "join-url";
    address.textContent = url;
    container.append(address);
  }
}

function renderHostTasks(tasks, geographyTasks, historyTasks) {
  const mathBoard = document.querySelector("#host-math-tasks");
  const mathList = document.querySelector("#host-math-task-list");
  mathBoard.classList.toggle("hidden", tasks.length === 0);
  mathList.replaceChildren(...tasks.map((task) => {
    const item = document.createElement("li");
    item.textContent = task.prompt;
    return item;
  }));
  renderHostChoiceTasks("#host-geography-tasks", "#host-geography-task-list", geographyTasks);
  renderHostChoiceTasks("#host-history-tasks", "#host-history-task-list", historyTasks);
}

function renderHostChoiceTasks(boardSelector, listSelector, tasks) {
  const board = document.querySelector(boardSelector);
  const list = document.querySelector(listSelector);
  board.classList.toggle("hidden", tasks.length === 0);
  list.replaceChildren(...tasks.map((task) => {
    const item = document.createElement("li");
    const prompt = document.createElement("div");
    prompt.textContent = task.prompt;
    const options = document.createElement("ul");
    options.className = "geo-host-options";
    for (const option of task.options) {
      const choice = document.createElement("li");
      choice.textContent = option.text;
      options.append(choice);
    }
    item.append(prompt, options);
    return item;
  }));
}

async function beginGame() {
  const button = document.querySelector("#begin-game");
  button.disabled = true;
  try {
    await api("/api/begin", {
      method: "POST",
      body: JSON.stringify({ room_code: roomCode }),
    });
    await pollProjector();
  } catch (error) {
    document.querySelector("#host-lobby-status").textContent = error.message;
    button.disabled = false;
  }
}

async function pollProjector() {
  if (!roomCode) return;
  try {
    currentState = await api(`/api/state?room_code=${encodeURIComponent(roomCode)}`);
    renderProjector(currentState);
  } catch (error) {
    document.querySelector("#host-lobby-status").textContent = error.message;
  }
}

function renderProjector(state) {
  const players = state.players;
  for (const player of players) {
    const id = player.id;
    const joined = Boolean(player.name);
    document.querySelector(`#lobby-${id}`).textContent =
      joined ? player.name : "Wartet auf Beitritt …";
    document.querySelector(`#screen-name-${id}`).textContent =
      joined ? player.name : "Wartet …";
    document.querySelector(`#screen-score-${id}`).textContent =
      `${player.repairs}/${player.total}`;
    document.querySelector(`#screen-progress-${id}`).style.width =
      `${100 * player.repairs / player.total}%`;
    document.querySelector(`#screen-activity-${id}`).textContent = player.activity;
    renderChecks(document.querySelector(`#screen-checks-${id}`), player.checks);
    renderDiagnostics(
      document.querySelector(`#screen-errors-${id}`),
      player.diagnostics,
      player.tips,
      player.hints_unlocked,
      player.hint_level,
      player.hint_levels_total,
    );
  }

  const bothJoined = players.every((player) => Boolean(player.name));
  const beginButton = document.querySelector("#begin-game");
  beginButton.disabled = !bothJoined || state.status !== "waiting";
  document.querySelector("#host-lobby-status").textContent = bothJoined
    ? "Beide Lehrkräfte sind bereit. Countdown starten!"
    : "Die Runde startet, sobald beide verbunden sind.";

  if (state.status === "waiting") return;
  document.querySelector("#host-lobby").classList.add("hidden");
  document.querySelector("#host-live").classList.remove("hidden");

  const countdown = document.querySelector("#host-countdown");
  if (state.status === "countdown") {
    const left = Math.max(0, Math.ceil(state.starts_at - Date.now() / 1000));
    countdown.textContent = left ? left : "GO!";
  } else {
    countdown.textContent = state.status === "finished" ? "✓" : "LIVE";
  }

  if (state.status === "playing" && storyTimer === null) {
    storyIndex = 0;
    document.querySelector("#host-story").textContent = currentStories[0];
    storyTimer = setInterval(() => {
      storyIndex = (storyIndex + 1) % currentStories.length;
      document.querySelector("#host-story").textContent = currentStories[storyIndex];
    }, 6500);
  }
  if (state.status === "finished") {
    clearInterval(storyTimer);
    storyTimer = null;
    showProjectorWinner(state);
  }
}

function showProjectorWinner(state) {
  const panel = document.querySelector("#host-winner");
  panel.classList.remove("hidden");
  const title = document.querySelector("#host-winner-title");
  const message = document.querySelector("#host-winner-message");
  const winner = state.winner;
  if (winner === "tie") {
    title.textContent = "Doppelsieg am Nordpol!";
    message.textContent = `${state.players[0].name} und ${state.players[1].name} haben Weihnachten gerettet!`;
  } else {
    const winnerPlayer = state.players.find((player) => player.id === winner);
    const loser = state.players.find((player) => player.id !== winner);
    title.textContent = `Weihnachten ist gerettet: ${winnerPlayer.name}!`;
    message.textContent = loserMessage(loser.name, state.subject);
  }
  const output = document.querySelector("#host-output");
  output.textContent = state.expected_output || "";
  output.classList.toggle("hidden", !output.textContent);
}

function setupTeacherPage() {
  document.querySelector("#join-form").addEventListener("submit", joinGame);
  const editor = document.querySelector("#teacher-code");
  editor.addEventListener("input", () => {
    updateLineNumbers();
    clearTimeout(activityTimer);
    activityTimer = setTimeout(sendActivity, 600);
  });
  editor.addEventListener("scroll", updateLineNumbers);
  editor.addEventListener("keydown", (event) => {
    if (event.key === "Tab") {
      event.preventDefault();
      const start = editor.selectionStart;
      const end = editor.selectionEnd;
      editor.setRangeText("    ", start, end, "end");
    }
  });
  document.querySelector("#run-program").addEventListener("click", runProgram);
  document.querySelector("#math-answer-form").addEventListener("submit", submitMathAnswers);
  document.querySelector("#geography-answer-form").addEventListener("submit", submitGeographyAnswers);
  document.querySelector("#history-answer-form").addEventListener("submit", submitHistoryAnswers);
  document.querySelector("#teacher-math-task-list").addEventListener("input", () => {
    clearTimeout(activityTimer);
    activityTimer = setTimeout(sendMathActivity, 600);
  });
  document.querySelector("#teacher-geography-task-list").addEventListener("change", () => {
    clearTimeout(activityTimer);
    activityTimer = setTimeout(sendGeographyActivity, 400);
  });
  document.querySelector("#teacher-history-task-list").addEventListener("change", () => {
    clearTimeout(activityTimer);
    activityTimer = setTimeout(sendHistoryActivity, 400);
  });
  document.querySelector("#join-code").addEventListener("input", (event) => {
    event.target.value = event.target.value.toUpperCase().replace(/[^A-F0-9]/g, "");
  });
  updateLineNumbers();
}

async function joinGame(event) {
  event.preventDefault();
  const error = document.querySelector("#join-error");
  error.textContent = "";
  try {
    const data = await api("/api/join", {
      method: "POST",
      body: JSON.stringify({
        room_code: document.querySelector("#join-code").value.trim().toUpperCase(),
        name: document.querySelector("#join-name").value.trim(),
      }),
    });
    roomCode = data.room_code;
    playerToken = data.token;
    playerId = data.player;
    playerName = data.name;
    const mathMode = data.state.subject === "mathematik";
    const geographyMode = data.state.subject === "geografie";
    const historyMode = data.state.subject === "geschichte";
    document.querySelector("#teacher-room").textContent = roomCode;
    document.querySelector("#teacher-name").textContent = playerName;
    document.querySelector("#teacher-subject-name").textContent = subjectLabel(data.state.subject);
    document.querySelector("#teacher-code-mode").classList.toggle("hidden", mathMode || geographyMode || historyMode);
    document.querySelector("#teacher-math-mode").classList.toggle("hidden", !mathMode);
    document.querySelector("#teacher-geography-mode").classList.toggle("hidden", !geographyMode);
    document.querySelector("#teacher-history-mode").classList.toggle("hidden", !historyMode);
    if (mathMode) {
      renderMathTasks(data.state.tasks);
    } else if (geographyMode) {
      renderGeographyTasks(data.state.geography_tasks);
    } else if (historyMode) {
      renderHistoryTasks(data.state.history_tasks);
    } else {
      document.querySelector("#teacher-code").value = data.code;
      updateLineNumbers();
    }
    document.querySelector("#teacher-join").classList.add("hidden");
    document.querySelector("#teacher-game").classList.remove("hidden");
    updateLineNumbers();
    currentState = data.state;
    renderTeacher(currentState);
    pollTimer = setInterval(pollTeacher, pollInterval);
  } catch (joinError) {
    error.textContent = joinError.message;
  }
}

async function pollTeacher() {
  try {
    currentState = await api(`/api/state?room_code=${encodeURIComponent(roomCode)}`);
    renderTeacher(currentState);
  } catch (error) {
    document.querySelector("#teacher-status").textContent = error.message;
  }
}

function renderTeacher(state) {
  const ownPlayer = state.players.find((player) => player.id === playerId);
  const opponent = state.players.find((player) => player.id !== playerId);
  document.querySelector("#opponent-name").textContent = opponent.name || "Wartet auf Beitritt";
  document.querySelector("#opponent-score").textContent =
    `${opponent.repairs}/${opponent.total} ${["geografie", "geschichte"].includes(state.subject) ? "Fragen" : "Aufgaben"}`;
  document.querySelector("#teacher-score").textContent =
    `${ownPlayer.repairs}/${ownPlayer.total} ${["geografie", "geschichte"].includes(state.subject) ? "Fragen" : "Aufgaben"}`;
  document.querySelector("#teacher-progress").style.width =
    `${100 * ownPlayer.repairs / ownPlayer.total}%`;
  renderChecks(document.querySelector("#teacher-checks"), ownPlayer.checks);
  renderDiagnostics(
    document.querySelector("#teacher-errors"),
    ownPlayer.diagnostics,
    ownPlayer.tips,
    ownPlayer.hints_unlocked,
    ownPlayer.hint_level,
    ownPlayer.hint_levels_total,
  );
  renderHintTimer(ownPlayer);

  const countdown = document.querySelector("#teacher-countdown");
  const editor = document.querySelector("#teacher-code");
  const runButton = document.querySelector("#run-program");
  const mathSubmit = document.querySelector("#submit-math");
  const geographySubmit = document.querySelector("#submit-geography");
  const historySubmit = document.querySelector("#submit-history");
  if (state.status === "waiting") {
    countdown.textContent = "…";
    document.querySelector("#teacher-story").textContent = "Wartet auf den Start der Leinwand.";
  } else if (state.status === "countdown") {
    const left = Math.max(0, Math.ceil(state.starts_at - Date.now() / 1000));
    countdown.textContent = left ? left : "GO!";
    document.querySelector("#teacher-story").textContent = "Der Countdown läuft!";
  } else if (state.status === "playing") {
    countdown.textContent = "LIVE";
    document.querySelector("#teacher-story").textContent =
      state.subject === "mathematik"
        ? "Rechnet auf Papier – viel Erfolg!"
        : state.subject === "geografie"
          ? "Polarmission läuft – viel Erfolg!"
          : state.subject === "geschichte"
            ? "Die Zeitreise läuft – viel Erfolg!"
            : "Debugging läuft – viel Erfolg!";
  }
  const gameActive = state.status === "playing";
  editor.disabled = !gameActive;
  for (const input of document.querySelectorAll(".math-answer-input")) {
    input.disabled = !gameActive;
  }
  for (const input of document.querySelectorAll(".geo-answer-input")) {
    input.disabled = !gameActive;
  }
  for (const input of document.querySelectorAll(".history-answer-input")) {
    input.disabled = !gameActive;
  }
  runButton.disabled = !gameActive || runningRequest;
  mathSubmit.disabled = !gameActive || runningRequest;
  geographySubmit.disabled = !gameActive || runningRequest;
  historySubmit.disabled = !gameActive || runningRequest;
  if (state.status === "finished") showTeacherWinner(state);
  else document.querySelector("#teacher-status").textContent = ownPlayer.activity;
}

async function sendActivity() {
  if (!currentState || currentState.status !== "playing") return;
  if (currentState.subject === "mathematik") {
    await sendMathActivity();
    return;
  }
  if (currentState.subject === "geografie") {
    await sendGeographyActivity();
    return;
  }
  if (currentState.subject === "geschichte") {
    await sendHistoryActivity();
    return;
  }
  try {
    const result = await api("/api/activity", {
      method: "POST",
      body: JSON.stringify({
        room_code: roomCode,
        token: playerToken,
        code: document.querySelector("#teacher-code").value,
      }),
    });
    updateTeacherFeedback(result);
  } catch (error) {
    document.querySelector("#teacher-status").textContent = error.message;
  }
}

async function sendMathActivity() {
  if (!currentState || currentState.status !== "playing" || currentState.subject !== "mathematik") return;
  try {
    await api("/api/math-activity", {
      method: "POST",
      body: JSON.stringify({
        room_code: roomCode,
        token: playerToken,
        activity: "Trägt Antworten ein",
      }),
    });
  } catch (error) {
    document.querySelector("#teacher-status").textContent = error.message;
  }
}

async function sendGeographyActivity() {
  if (!currentState || currentState.status !== "playing" || currentState.subject !== "geografie") return;
  try {
    await api("/api/geography-activity", {
      method: "POST",
      body: JSON.stringify({
        room_code: roomCode,
        token: playerToken,
        activity: "Wählt Antworten aus",
      }),
    });
  } catch (error) {
    document.querySelector("#teacher-status").textContent = error.message;
  }
}

async function sendHistoryActivity() {
  if (!currentState || currentState.status !== "playing" || currentState.subject !== "geschichte") return;
  try {
    await api("/api/history-activity", {
      method: "POST",
      body: JSON.stringify({
        room_code: roomCode,
        token: playerToken,
        activity: "Ordnet die Geschichte ein",
      }),
    });
  } catch (error) {
    document.querySelector("#teacher-status").textContent = error.message;
  }
}

async function runProgram() {
  if (runningRequest) return;
  runningRequest = true;
  const button = document.querySelector("#run-program");
  const status = document.querySelector("#teacher-status");
  button.disabled = true;
  status.textContent = "Der Nordpol prüft deinen Code …";
  try {
    const result = await api("/api/run", {
      method: "POST",
      body: JSON.stringify({
        room_code: roomCode,
        token: playerToken,
        code: document.querySelector("#teacher-code").value,
      }),
    });
    updateTeacherFeedback(result);
    if (result.status === "finished") {
      currentState = await api(`/api/state?room_code=${encodeURIComponent(roomCode)}`);
      showTeacherWinner(currentState);
    }
  } catch (error) {
    status.textContent = error.message;
  } finally {
    runningRequest = false;
    if (currentState && currentState.status === "playing") button.disabled = false;
  }
}

async function submitMathAnswers(event) {
  event.preventDefault();
  if (runningRequest) return;
  runningRequest = true;
  const button = document.querySelector("#submit-math");
  button.disabled = true;
  document.querySelector("#math-feedback").textContent = "Die Antworten werden geprüft …";
  try {
    const answers = [...document.querySelectorAll(".math-answer-input")].map((input) => ({
      task_id: input.dataset.taskId,
      answer: input.value,
    }));
    const result = await api("/api/math-answers", {
      method: "POST",
      body: JSON.stringify({ room_code: roomCode, token: playerToken, answers }),
    });
    renderMathResults(result.results);
    document.querySelector("#teacher-score").textContent =
      `${result.repairs}/${result.total} Aufgaben`;
    document.querySelector("#teacher-progress").style.width =
      `${100 * result.repairs / result.total}%`;
    document.querySelector("#math-feedback").textContent =
      `${result.repairs} von ${result.total} Antworten richtig.`;
    if (result.status === "finished") {
      currentState = await api(`/api/state?room_code=${encodeURIComponent(roomCode)}`);
      showTeacherWinner(currentState);
    }
  } catch (error) {
    document.querySelector("#math-feedback").textContent = error.message;
  } finally {
    runningRequest = false;
    if (currentState && currentState.status === "playing") button.disabled = false;
  }
}

async function submitGeographyAnswers(event) {
  event.preventDefault();
  if (runningRequest) return;
  runningRequest = true;
  const button = document.querySelector("#submit-geography");
  button.disabled = true;
  document.querySelector("#geography-feedback").textContent = "Die Expeditionsantworten werden geprüft …";
  try {
    const answers = [...document.querySelectorAll("#teacher-geography-task-list .geo-task")].map((task) => ({
      task_id: task.dataset.taskId,
      answer: task.querySelector("input:checked")?.value || "",
    }));
    const result = await api("/api/geography-answers", {
      method: "POST",
      body: JSON.stringify({ room_code: roomCode, token: playerToken, answers }),
    });
    renderChoiceResults(result.results, "geoResult");
    document.querySelector("#teacher-score").textContent =
      `${result.repairs}/${result.total} Fragen richtig`;
    document.querySelector("#teacher-progress").style.width =
      `${100 * result.repairs / result.total}%`;
    document.querySelector("#geography-feedback").textContent =
      `${result.repairs} von ${result.total} Fragen richtig. Falsche Antworten kannst du ändern und erneut prüfen.`;
    if (result.status === "finished") {
      currentState = await api(`/api/state?room_code=${encodeURIComponent(roomCode)}`);
      showTeacherWinner(currentState);
    }
  } catch (error) {
    document.querySelector("#geography-feedback").textContent = error.message;
  } finally {
    runningRequest = false;
    if (currentState && currentState.status === "playing") button.disabled = false;
  }
}

async function submitHistoryAnswers(event) {
  event.preventDefault();
  if (runningRequest) return;
  runningRequest = true;
  const button = document.querySelector("#submit-history");
  button.disabled = true;
  document.querySelector("#history-feedback").textContent = "Die historischen Antworten werden geprüft …";
  try {
    const answers = [...document.querySelectorAll("#teacher-history-task-list .geo-task")].map((task) => ({
      task_id: task.dataset.taskId,
      answer: task.querySelector("input:checked")?.value || "",
    }));
    const result = await api("/api/history-answers", {
      method: "POST",
      body: JSON.stringify({ room_code: roomCode, token: playerToken, answers }),
    });
    renderChoiceResults(result.results, "historyResult");
    document.querySelector("#teacher-score").textContent =
      `${result.repairs}/${result.total} Fragen`;
    document.querySelector("#teacher-progress").style.width =
      `${100 * result.repairs / result.total}%`;
    document.querySelector("#history-feedback").textContent =
      `${result.repairs} von ${result.total} Fragen richtig. Falsche Antworten kannst du korrigieren und erneut prüfen.`;
    if (result.status === "finished") {
      currentState = await api(`/api/state?room_code=${encodeURIComponent(roomCode)}`);
      showTeacherWinner(currentState);
    }
  } catch (error) {
    document.querySelector("#history-feedback").textContent = error.message;
  } finally {
    runningRequest = false;
    if (currentState && currentState.status === "playing") button.disabled = false;
  }
}

function renderMathTasks(tasks) {
  const list = document.querySelector("#teacher-math-task-list");
  list.replaceChildren(...tasks.map((task, index) => {
    const row = document.createElement("div");
    row.className = "math-task";
    const prompt = document.createElement("div");
    prompt.className = "math-task-prompt";
    prompt.textContent = `${index + 1}. ${task.prompt}`;
    const input = document.createElement("input");
    input.className = "math-answer-input";
    input.type = "text";
    input.inputMode = "text";
    input.placeholder = "Ergebnis";
    input.autocomplete = "off";
    input.dataset.taskId = task.id;
    input.setAttribute("aria-label", `Ergebnis für Aufgabe ${index + 1}`);
    const result = document.createElement("span");
    result.className = "math-result";
    result.dataset.mathResult = task.id;
    result.textContent = "Noch offen";
    row.append(prompt, input, result);
    return row;
  }));
}

function renderMathResults(results) {
  for (const result of results) {
    const status = document.querySelector(`[data-math-result="${result.id}"]`);
    status.textContent = result.correct ? "Richtig" : "Noch nicht";
    status.classList.toggle("correct", result.correct);
    status.classList.toggle("incorrect", !result.correct);
  }
}

function renderGeographyTasks(tasks) {
  renderChoiceTasks(tasks, "#teacher-geography-task-list", "geoResult", "geo-answer-input", "geo");
}

function renderHistoryTasks(tasks) {
  renderChoiceTasks(tasks, "#teacher-history-task-list", "historyResult", "history-answer-input", "history");
}

function renderChoiceTasks(tasks, listSelector, resultAttribute, inputClass, inputPrefix) {
  const list = document.querySelector(listSelector);
  list.replaceChildren(...tasks.map((task, index) => {
    const row = document.createElement("fieldset");
    row.className = "geo-task";
    row.dataset.taskId = task.id;
    const legend = document.createElement("legend");
    legend.textContent = `${index + 1}. ${task.prompt}`;
    const options = document.createElement("div");
    options.className = "geo-task-options";
    for (const option of task.options) {
      const label = document.createElement("label");
      const input = document.createElement("input");
      input.className = inputClass;
      input.type = "radio";
      input.name = `${inputPrefix}-${task.id}`;
      input.value = option.id;
      const text = document.createElement("span");
      text.textContent = option.text;
      label.append(input, text);
      options.append(label);
    }
    const result = document.createElement("span");
    result.className = "math-result";
    result.dataset[resultAttribute] = task.id;
    result.textContent = "Noch offen";
    row.append(legend, options, result);
    return row;
  }));
}

function renderChoiceResults(results, resultAttribute) {
  for (const result of results) {
    const status = document.querySelector(`[data-${resultAttribute.replace(/[A-Z]/g, (letter) => `-${letter.toLowerCase()}`)}="${result.id}"]`);
    status.textContent = result.correct ? "Richtig" : "Noch nicht";
    status.classList.toggle("correct", result.correct);
    status.classList.toggle("incorrect", !result.correct);
  }
}

function updateTeacherFeedback(result) {
  const score = document.querySelector("#teacher-score");
  score.textContent = `${result.repairs}/${result.total} Aufgaben`;
  document.querySelector("#teacher-progress").style.width =
    `${100 * result.repairs / result.total}%`;
  renderChecks(document.querySelector("#teacher-checks"), result.checks);
  renderDiagnostics(
    document.querySelector("#teacher-errors"),
    result.diagnostics,
    result.tips,
    result.hints_unlocked,
    result.hint_level,
    result.hint_levels_total,
  );
  document.querySelector("#teacher-status").textContent =
    result.error || (result.syntax_ok
      ? `${result.repairs} von ${result.total} Aufgaben erkannt`
      : "Syntaxfehler – prüfe den Code");
}

function showTeacherWinner(state) {
  document.querySelector("#teacher-game").classList.add("hidden");
  document.querySelector("#teacher-winner").classList.remove("hidden");
  const winner = state.winner;
  const winnerPlayer = state.players.find((player) => player.id === winner);
  const title = document.querySelector("#teacher-winner-title");
  const name = document.querySelector("#teacher-winner-name");
  const message = document.querySelector("#teacher-winner-message");
  if (winner === "tie") {
    title.textContent = "Doppelsieg am Nordpol!";
    name.textContent = state.players.map((player) => player.name).join(" & ");
    message.textContent = "Beide haben Weihnachten gleichzeitig gerettet!";
  } else {
    const loser = state.players.find((player) => player.id !== winner);
    title.textContent = "Weihnachten ist gerettet!";
    name.textContent = `${winnerPlayer.name} gewinnt!`;
    message.textContent = loser.id === playerId
      ? "Das war knapp – Zeit für eine Revanche!"
      : loserMessage(loser.name, state.subject);
  }
  const output = document.querySelector("#teacher-output");
  output.textContent = state.expected_output || "";
  output.classList.toggle("hidden", !output.textContent);
  clearInterval(pollTimer);
}

function renderChecks(container, checks) {
  container.replaceChildren(...checks.map((check) => {
    const item = document.createElement("div");
    item.className = `check-item${check.passed ? " passed" : ""}`;
    const title = document.createElement("strong");
    title.textContent = check.title;
    const message = document.createElement("span");
      message.textContent = check.passed ? "Prüfung bestanden." : "Noch offen.";
    item.append(title, message);
    return item;
  }));
}

function renderDiagnostics(
  container,
  diagnostics = [],
  tips = [],
  hintsUnlocked = false,
  hintLevel = 0,
  hintLevelsTotal = 0,
) {
  const sections = [...diagnostics];
  if (hintsUnlocked && tips.length) {
    sections.push(`TIPPSTUFE ${hintLevel} VON ${hintLevelsTotal}\n${tips.join("\n\n")}`);
  }
  container.textContent = sections.join("\n\n");
  container.classList.toggle("hidden", sections.length === 0);
}

function renderHintTimer(player) {
  const timer = document.querySelector("#teacher-hint-timer");
  if (
    currentState.subject !== "informatik"
    || !player.last_progress_at
    || currentState.status !== "playing"
    || !player.hint_levels_total
  ) {
    timer.textContent = "";
    return;
  }
  if (player.hint_level >= player.hint_levels_total) {
    timer.textContent = `Alle ${player.hint_levels_total} Tippstufen sind eingeblendet. Bei neuem Fortschritt beginnt die Wartezeit erneut.`;
    return;
  }
  const elapsed = Date.now() / 1000 - player.last_progress_at;
  const remaining = Math.max(
    0,
    Math.ceil((player.hint_level + 1) * 60 - elapsed),
  );
  const minutes = Math.floor(remaining / 60);
  const seconds = String(remaining % 60).padStart(2, "0");
  timer.textContent = player.hint_level
    ? `Tippstufe ${player.hint_level} angezeigt. Der nächste, konkretere Tipp kommt in ${minutes}:${seconds}.`
    : `Der erste Tipp erscheint in ${minutes}:${seconds} ohne Fortschritt.`;
}

function subjectLabel(subject) {
  return {
    informatik: "INFORMATIK",
    mathematik: "MATHEMATIK",
    geografie: "GEOGRAFIE",
    geschichte: "GESCHICHTE",
  }[subject] || subject.toUpperCase();
}

function loserMessage(name, subject) {
  if (subject === "mathematik") return `${name} bekommt eine Rechenaufgabe von Byte.`;
  if (subject === "geografie") return `${name} darf Byte beim Entwirren der Polarkarte helfen.`;
  if (subject === "geschichte") return `${name} muss Byte beim Sortieren der Geschichtsbücher helfen.`;
  return `${name} muss Byte beim Aufräumen helfen.`;
}

function updateLineNumbers() {
  const editor = document.querySelector("#teacher-code");
  const gutter = document.querySelector("#teacher-lines");
  gutter.textContent = Array.from(
    { length: editor.value.split("\n").length },
    (_, index) => index + 1,
  ).join("\n");
  gutter.style.transform = `translateY(-${editor.scrollTop}px)`;
}

async function api(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
  });
  if (!response.ok) {
    let message = "Verbindung zum Nordpol fehlgeschlagen.";
    try {
      const body = await response.json();
      message = body.detail || message;
    } catch {
      message = "Ungültige Antwort vom Nordpol-Server.";
    }
    throw new Error(message);
  }
  return response.json();
}
