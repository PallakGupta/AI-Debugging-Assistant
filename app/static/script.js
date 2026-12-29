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
  projects = [];
  current = null;
  $("dialog").close();
  document.querySelectorAll("form").forEach((form) => form.reset());
  for (const id of [
    "identity",
    "history",
    "projects",
    "input",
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
$("first").onclick = $("newProject").onclick = openProject;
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
  current = null;
  const project = projects.find((p) => p.id === projectId());
  $("result").hidden = true;
  $("editor").hidden = !project;
  $("editor").reset();
  $("editor").querySelector("details").open = false;
  if (project) {
    $("language").value = project.language;
    $("framework").value = project.framework || "";
    $("meta").textContent = [project.language, project.framework]
      .filter(Boolean)
      .join(" · ");
  }
  markSelected();
}

async function switchProject() {
  editor();
  if (projects.length) await historyPage();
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
  $("trace").value = "KeyError: 'email'";
  $("code").value = "employee = {'name': 'Rahul'}\nprint(employee['email'])";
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
      element("span", row.summary),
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
  $("editor").hidden = true;
  $("result").hidden = false;
  $("session").textContent = "Session #" + row.id + " · " + row.language;
  $("summary").textContent = row.summary;
  $("reason").textContent = row.root_cause;
  $("fix").textContent = row.suggested_fix;
  $("input").replaceChildren();
  $("result").querySelector("details").open = false;
  for (const [label, field] of [
    ["Stack trace", "stack_trace"],
    ["Code", "code"],
    ["Logs", "logs"],
  ]) {
    if (row[field])
      $("input").append(element("b", label), element("pre", row[field]));
  }
  // The history endpoint does not return retrieval metadata.
  $("related").hidden = !row.rag_status;
  $("matches").replaceChildren();
  if (row.similar_sessions?.length) {
    for (const id of row.similar_sessions)
      $("matches").append(sessionButton(id, "View #" + id));
  } else {
    $("matches").textContent =
      {
        empty: "This project has no previous cases.",
        unavailable: "Search was unavailable for this analysis.",
        no_match: "No similar errors found.",
      }[row.rag_status] || "";
  }
  markSelected();
  $("result").focus();
  $("result").scrollIntoView({ block: "nearest" });
}
$("editor").onsubmit = action(async () => {
  if (!value("trace") || !value("language"))
    throw Error("Enter a language and an error message.");
  const input = {
    project_id: projectId(),
    language: value("language"),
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
    $("run").textContent = "Analyze error →";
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
  $("editor").querySelector("details").open = !!row.logs;
  $("trace").focus();
};
$("delete").onclick = action(async () => {
  if (
    !confirm(
      "Permanently delete session #" + current.id + " and its saved embedding?",
    )
  )
    return;
  await api("/analysis/" + current.id, undefined, "DELETE");
  editor();
  notify("Session deleted");
  await historyPage();
});
