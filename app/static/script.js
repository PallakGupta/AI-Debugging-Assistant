"use strict";
const $ = (id) => document.getElementById(id);
const value = (id) => $(id).value.trim();
const optional = (id) => value(id) || null;
let token = "",
  registering = false,
  projects = [],
  current = null;
let offset = 0,
  busy = false;
const pageSize = 10;
const projectId = () => Number($("projects").value);

function element(tag, text) {
  const el = document.createElement(tag);
  el.textContent = text;
  return el;
}

function notify(text) {
  $("status").textContent = text;
  clearTimeout(notify.timer);
  notify.timer = setTimeout(() => ($("status").textContent = ""), 3500);
}

function authMode(create) {
  registering = create;
  $("nameLabel").hidden = !create;
  $("name").required = create;
  $("password").autocomplete = create ? "new-password" : "current-password";
  $("authTitle").textContent = create ? "Create account" : "Sign in";
  $("authNote").textContent = create
    ? "Save analyses and revisit earlier fixes."
    : "Continue to your projects and saved analyses.";
  $("sign").textContent = create ? "Create account →" : "Sign in →";
  $("toggle").textContent = create
    ? "Already registered? Sign in"
    : "Create an account";
  $("error").hidden = true;
}

function signOut() {
  token = "";
  $("patch").textContent =
    $("check").textContent =
    $("question").textContent =
      "";
  projects = [];
  current = null;
  renderChat([]);
  $("dialog").close();
  document.querySelectorAll("form").forEach((form) => form.reset());
  for (const id of [
    "identity",
    "history",
    "projects",
    "input",
    "comparison",
    "explore",
    "matches",
    "reason",
    "fix",
    "session",
    "summary",
    "meta",
    "status",
  ])
    $(id).replaceChildren();
  $("workspace").hidden = $("logout").hidden = $("result").hidden = true;
  $("welcome").hidden = false;
  authMode(false);
}

async function api(path, body, method) {
  const headers = {};
  if (token) headers.Authorization = "Bearer " + token;
  if (body && !(body instanceof URLSearchParams)) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(body);
  }
  const response = await fetch(path, {
    method: method || (body ? "POST" : "GET"),
    headers,
    body,
    cache: "no-store",
  });
  if (response.status === 401 && token) {
    signOut();
    throw Error("Your session expired. Sign in again to continue.");
  }
  if (response.status === 204) return null;
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data?.detail;
    if (Array.isArray(detail))
      throw Error(
        detail.map((d) => d.loc.slice(1).join(".") + " " + d.msg).join(", "),
      );
    throw Error(
      typeof detail === "string"
        ? detail
        : "Request failed (" +
            response.status +
            "). Check the FastAPI terminal.",
    );
  }
  return data;
}

// Keep project changes and session requests in order.
function action(handler) {
  return async (event) => {
    event.preventDefault();
    if (busy) return;
    busy = true;
    $("error").hidden = true;
    $("projectError").textContent = "";
    const controls = document.querySelectorAll("button,input,textarea,select");
    controls.forEach((c) => (c.disabled = true));
    try {
      await handler();
    } catch (error) {
      const target = $("dialog").open ? $("projectError") : $("error");
      target.hidden = false;
      target.textContent = error.message;
      target.scrollIntoView({ block: "nearest" });
    } finally {
      busy = false;
      controls.forEach((c) => (c.disabled = false));
    }
  };
}

$("toggle").onclick = () => authMode(!registering);
$("logout").onclick = signOut;
$("auth").onsubmit = action(async () => {
  const email = value("email"),
    password = $("password").value;
  if (registering) {
    if (!value("name")) throw Error("Enter your name.");
    await api("/auth/register", { name: value("name"), email, password });
    authMode(false);
  }
  const login = await api(
    "/auth/login",
    new URLSearchParams({ username: email, password }),
  );
  token = login.access_token;
  $("password").value = "";
  try {
    const user = await api("/users/me");
    $("identity").textContent = user.name;
    await loadProjects();
  } catch (e) {
    signOut();
    throw e;
  }
  $("welcome").hidden = true;
  $("workspace").hidden = $("logout").hidden = false;
});

async function loadProjects(selected) {
  projects = await api("/projects");
  if (!projects.length)
    projects = [{ id: 0, name: "Quick fixes", language: "Auto" }];
  $("projects").replaceChildren(
    ...projects.map((p) => new Option(p.name, p.id)),
  );
  if (selected) $("projects").value = selected;
  $("empty").hidden = !!projects.length;
  document.querySelector("aside").hidden = !projects.length;
  $("empty").parentElement.style.gridColumn = projects.length ? "" : "1 / -1";
  $("newProject").hidden = !projects.length;
  await switchProject();
}
function openProject() {
  $("projectError").textContent = "";
  $("dialog").showModal();
}
$("newProject").onclick = openProject;
$("close").onclick = () => $("dialog").close();
$("projectForm").onsubmit = action(async () => {
  if (!value("projectName") || !value("projectLanguage"))
    throw Error("Enter a project name and language.");
  const created = await api("/projects", {
    name: value("projectName"),
    language: value("projectLanguage"),
    framework: optional("projectFramework"),
    description: optional("description"),
  });
  $("dialog").close();
  $("projectForm").reset();
  await loadProjects(created.id);
  notify("Project created");
});

function editor() {
  renderChat([]);
  current = null;
  const project = projects.find((p) => p.id === projectId());
  $("result").hidden = true;
  $("editor").hidden = !project;
  $("editor").reset();
  $("editor").querySelector("details").open = false;
  if (project) {
    $("language").value = project.language === "Auto" ? "" : project.language;
    $("framework").value = project.framework || "";
    $("meta").textContent = [project.language, project.framework]
      .filter(Boolean)
      .join(" · ");
  }
  detect();
  markSelected();
}

async function switchProject() {
  editor();
  await historyPage();
}
$("projects").onchange = action(switchProject);
$("clear").onclick = $("back").onclick = () => {
  editor();
  $("trace").focus();
};
$("example").onclick = () => {
  if (
    (value("code") || value("trace") || value("logs")) &&
    !confirm("Replace your current input with the Python example?")
  )
    return;
  editor();
  $("language").value = "Python";
  $("framework").value = "";
  $("trace").value =
    "employee = {'name': 'Rahul'}\nprint(employee['email'])\n\nKeyError: 'email'";
  detect();
};

function markSelected() {
  for (const button of $("history").children) {
    button.setAttribute(
      "aria-current",
      String(button.dataset.id === String(current?.id)),
    );
  }
}
function sessionButton(id, label) {
  const button = element("button", label);
  button.dataset.id = id;
  button.onclick = action(async () => {
    const row = await api("/analysis/" + id);
    display(row);
  });
  return button;
}
async function historyPage(append = false) {
  if (!append) {
    offset = 0;
    $("history").replaceChildren();
    $("more").hidden = true;
  }
  if (!projectId()) {
    $("history").textContent = "Your first fix will be saved here.";
    return;
  }
  const rows = await api(
    "/analysis/history/" +
      projectId() +
      "?limit=" +
      (pageSize + 1) +
      "&offset=" +
      offset,
  );
  for (const row of rows.slice(0, pageSize)) {
    const button = sessionButton(row.id, "");
    const date = new Date(
      /Z$|[+-]\d\d:\d\d$/.test(row.created_at)
        ? row.created_at
        : row.created_at + "Z",
    );
    button.append(
      element("small", "#" + row.id + " · " + date.toLocaleString()),
      element(
        "span",
        (row.outcome === "worked"
          ? "✓ Worked · "
          : row.outcome === "failed"
            ? "Failed · "
            : "") + row.summary,
      ),
    );
    $("history").append(button);
    offset++;
  }
  if (!offset) $("history").textContent = "No saved analyses yet.";
  $("more").hidden = rows.length <= pageSize;
  markSelected();
}
$("refresh").onclick = action(() => historyPage());
$("more").onclick = action(() => historyPage(true));

function display(row) {
  current = row;
  renderChat(row.conversation || []);
  $("editor").hidden = true;
  $("result").hidden = false;
  $("session").textContent = "Session #" + row.id + " · " + row.language;
  $("summary").textContent = row.summary;
  $("reason").textContent = row.root_cause;
  $("fix").textContent = row.suggested_fix;
  $("input").replaceChildren();
  $("input").closest("details").open = false;
  for (const [label, field] of [
    ["Stack trace", "stack_trace"],
    ["Code", "code"],
    ["Logs", "logs"],
  ]) {
    if (row[field])
      $("input").append(element("b", label), element("pre", row[field]));
  }
  showGuidance(row);
  markSelected();
  $("result").focus();
  $("result").scrollIntoView({ block: "nearest" });
}
$("editor").onsubmit = action(async () => {
  if (!value("trace")) throw Error("Paste a problem to debug.");
  if (!projectId()) {
    const created = await api("/projects", {
      name: "Quick fixes",
      language: "Auto",
    });
    projects = [created];
    $("projects").replaceChildren(new Option(created.name, created.id));
  }
  const input = {
    project_id: projectId(),
    language: value("language") || "Auto",
    mode: value("mode"),
    framework: optional("framework"),
    stack_trace: value("trace"),
    code: value("code") ? $("code").value : null,
    logs: optional("logs"),
  };
  $("run").textContent = "Analyzing…";
  try {
    const result = await api("/analysis", input);
    display({ ...input, ...result });
    await historyPage();
  } finally {
    $("run").textContent = "Find a fix →";
  }
});
$("reuse").onclick = () => {
  const row = current;
  editor();
  for (const [id, key] of [
    ["trace", "stack_trace"],
    ["code", "code"],
    ["logs", "logs"],
    ["language", "language"],
    ["framework", "framework"],
  ]) {
    $(id).value = row[key] || "";
  }
  $("editor").querySelector("details").open = !!(row.logs || row.code);
  $("language").dataset.manual = "1";
  $("framework").dataset.manual = "1";
  $("mode").value = row.guidance?.mode || "feedback";
  detect();
  $("trace").focus();
};
$("delete").onclick = action(async () => {
  if (
    !confirm(
      "Permanently delete session #" + current.id + " including its conversation and embedding?",
    )
  )
    return;
  await api("/analysis/" + current.id, undefined, "DELETE");
  editor();
  notify("Session deleted");
  await historyPage();
});

function detect() {
  const t = value("trace");
  const errors = t.match(/\b[A-Za-z_]\w*(?:Error|Exception)\b/g);
  let lang =
    /Traceback \(most recent call last\)|^\s*(def |from \w+ import |print\()|\b(KeyError|ZeroDivisionError|IndexError|IndentationError)\b/m.test(
      t,
    )
      ? "Python"
      : /\b(console\.log|const |let |ReferenceError)|\.js:\d+/.test(t)
        ? "JavaScript"
        : /java\.lang\.|public static void main/.test(t)
          ? "Java"
          : "";
  const project = projects.find((p) => p.id === projectId());
  if (!$("language").dataset.manual) {
    $("language").value =
      lang || (project?.language === "Auto" ? "" : project?.language || "");
    if (!$("framework").dataset.manual)
      $("framework").value =
        lang && lang.toLowerCase() !== project?.language.toLowerCase()
          ? ""
          : project?.framework || "";
  }
  $("detected").textContent = [value("language") || "Auto", errors?.at(-1)]
    .filter(Boolean)
    .join(" · ");
}
$("trace").oninput = detect;
for (const id of ["language", "framework"])
  $(id).oninput = () => {
    $(id).dataset.manual = "1";
    detect();
  };
$("editor").addEventListener("reset", () => {
  for (const id of ["language", "framework"]) delete $(id).dataset.manual;
});
$("editor").onkeydown = (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
    e.preventDefault();
    $("editor").requestSubmit();
  }
};
function showGuidance(row) {
  const g = row.guidance;
  const result = g?.arithmetic_check;
  renderChecks(result);
  const message = $("comparison");
  message.textContent = result?.status === "mismatch"
    ? "Check the example. The formula gives " + result.actual + ", but the suggested test expects " + result.expected + "."
    : result?.status === "match"
      ? "The formula agrees with this example (" + result.actual + ")."
      : "This example could not be checked automatically.";
  message.style.fontWeight = result?.status === "mismatch" ? "700" : "400";
  for (const [id, section] of [
    ["patch", "change"],
    ["check", "test"],
    ["question", "ask"],
  ]) {
    $(id).textContent = g?.[id] || "";
    $(section).hidden = !g?.[id];
  }
  for (const key of ["worked", "failed"])
    $(key).setAttribute("aria-pressed", String(row.outcome === key));
  $("resetVote").hidden = !row.outcome;
  $("retry").hidden = row.outcome !== "failed";
  $("related").hidden = !g;
  $("matches").replaceChildren();
  if (!g) return;
  const labels = {
    off: "History was off.",
    empty: "First case in this project.",
    no_match: "No eligible matches.",
    unavailable: "Memory search was unavailable.",
    matched: "Earlier cases supplied to the model.",
  };
  $("matches").append(
    element(
      "small",
      labels[g.status] +
        (g.excluded ? " Skipped " + g.excluded + " failed suggestion(s)." : ""),
    ),
  );
  for (const item of g.evidence) {
    const label = [
      "#" + item.id,
      "cosine " + item.score.toFixed(2),
      item.same_error ? "same error type" : "similar text",
      item.outcome === "worked" ? "reported working" : "",
    ]
      .filter(Boolean)
      .join(" · ");
    $("matches").append(sessionButton(item.id, label));
  }
}
for (const [id, outcome] of [
  ["worked", "worked"],
  ["failed", "failed"],
  ["resetVote", null],
]) {
  $(id).onclick = action(async () => {
    const updated = await api(
      "/analysis/" + current.id + "/feedback",
      { outcome },
      "PATCH",
    );
    current = updated;
    renderChat(updated.conversation || [], true);
    showGuidance(updated);
    notify(outcome ? "Feedback saved" : "Feedback cleared");
    await historyPage();
  });
}
$("copy").onclick = action(async () => {
  await navigator.clipboard.writeText($("patch").textContent);
  notify("Code copied");
});
for (const id of ["answer", "rethink"])
  $(id).onclick = () => {
    const g = current.guidance;
    const failed = current.suggested_fix;
    $("reuse").click();
    $("mode").value = "feedback";
    $("trace").value +=
      id === "answer"
        ? "\n\n" + g.question + "\nAnswer: "
        : "\n\nThis approach failed: " +
          failed.slice(0, 600) +
          "\nSuggest a different approach. What happened when I tried it: ";
    $("trace").focus();
    $("trace").selectionStart = $("trace").selectionEnd =
      $("trace").value.length;
    detect();
  };

function renderChecks(result) {
  const box = $("explore");
  box.replaceChildren();
  if (result?.suggestion) {
    const snippet = element("pre", result.suggestion);
    const copy = element("button","Copy assertion");
    copy.type = "button";
    copy.onclick = action(async () => {
      await navigator.clipboard.writeText(result.suggestion);
      notify("Assertion copied");
    });
    box.append(element("h3","Suggested test correction"),
      element("p","Use this only if the formula matches your requirements."),
      snippet, copy);
  }
  if (!result?.cases?.length) return;
  const details = document.createElement("details");
  const flags = result.cases.filter(c=>c.kind!=="value").length;
  details.append(element("summary", "Explore "+result.cases.length+" edge cases"+(flags?" · "+flags+" to review":"")));
  details.append(element("small","One input changes at a time. These are formula predictions. An exception may be intentional."));
  for (const item of result.cases) {
    const line = document.createElement("div");
    line.style.cssText="padding:12px 0;border-bottom:1px solid #ddd";
    const label = item.kind==="limit" ? "Checker precision limit" :
      item.kind==="exception" ? "May raise "+item.output : item.output;
    line.append(element("small",item.label),document.createElement("br"),
       element("code",item.call+" → "),element("strong",label));
    details.append(line);
  }
  box.append(details);
}

function renderChat(turns, keepDraft = false) {
  const thread = $("thread");
  if (!keepDraft) $("message").value = "";
  $("chatStatus").textContent = "Ctrl + Enter to send";
  thread.replaceChildren();
  thread.hidden = turns.length === 0;
  for (const turn of turns) {
    const question = element("p", turn.question);
    question.className = "asked";
    thread.append(question, element("strong", "Assistant"));
    const parts = turn.answer.split(/```[^\n`]*\n([\s\S]*?)```/g);
    parts.forEach((text, index) => {
      if (index % 2) {
        const copy = element("button", "Copy code");
        copy.type = "button";
        copy.onclick = action(async () => {
          await navigator.clipboard.writeText(text);
          notify("Code copied");
        });
        thread.append(element("pre", text), copy);
      } else if (text.trim()) {
        thread.append(element("p", text.trim()));
      }
    });
  }
  thread.scrollTop = thread.scrollHeight;
}

for (const button of $("starters").children) {
  button.onclick = () => {
    const box = $("message");
    box.value = [box.value.trim(), button.textContent].filter(Boolean).join("\n");
    box.focus();
  };
}
$("message").onkeydown = (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
    event.preventDefault();
    $("chatForm").requestSubmit();
  }
};
$("chatForm").onsubmit = action(async () => {
  const message = value("message");
  const row = current;
  if (!row || !message) {
    $("chatStatus").textContent = "Enter a question first.";
    return;
  }
  $("chatStatus").textContent = "Getting a reply…";
  try {
    const turns = await api("/analysis/" + row.id + "/chat", {
      message,
      expected_turns: row.conversation?.length || 0,
    });
    if (current !== row) return;
    row.conversation = turns;
    renderChat(turns);
    $("chatStatus").textContent = "Reply saved";
    $("chat").scrollIntoView({ block: "nearest" });
    setTimeout(() => {
      if (current === row) $("message").focus({ preventScroll: true });
    }, 0);
  } catch (error) {
    if (!token) throw error;
    $("chatStatus").textContent = error.message;
  }
});
