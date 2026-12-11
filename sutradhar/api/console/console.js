"use strict";

const element = id => document.getElementById(id);
const token = element("token");
const status = element("status");
const input = element("text");
const activity = element("activity");
const question = element("question");
const choices = element("choices");
const form = element("command");
let connected = false;
let pending = false;
let choiceSignature = "";
let refreshSequence = 0;

function show(message, source) {
  const entry = document.createElement("p");
  entry.textContent = message;
  if (source) {
    const url = new URL(source);
    if (url.protocol === "https:" && ["en.wikipedia.org", "hi.wikipedia.org", "mr.wikipedia.org"].includes(url.hostname)) {
      const link = document.createElement("a");
      link.href = url.href;
      link.textContent = "Open article";
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      entry.append(" ", link);
    }
  }
  activity.prepend(entry);
  while (activity.childElementCount > 20) activity.lastElementChild.remove();
}

async function request(path, data) {
  const headers = {"X-Token": token.value.trim()};
  const options = {headers, cache: "no-store"};
  if (data !== undefined) {
    headers["Content-Type"] = "application/json";
    Object.assign(options, {method: "POST", body: JSON.stringify(data)});
  }
  const response = await fetch(path, options);
  if (response.status === 401) throw new Error("Check the local API token.");
  if (!response.ok) throw new Error("The local API request failed.");
  return response.json();
}

function renderQuestion(data) {
  const prompt = data.question?.prompt || (data.pending ? "Review the command in Sutradhar before approving." : "");
  const labels = data.question?.choices || [];
  const signature = JSON.stringify([prompt, labels]);
  if (signature === choiceSignature) return;
  choiceSignature = signature;
  question.textContent = prompt;
  question.hidden = !prompt;
  choices.replaceChildren();
  // Button labels go through the same choice matcher as typed replies.
  for (const label of labels) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = label;
    button.addEventListener("click", () => submit(label));
    choices.append(button);
  }
}

async function refresh() {
  const sequence = ++refreshSequence;
  try {
    const data = await request("/health");
    if (sequence !== refreshSequence) return;
    connected = true;
    status.textContent = `${data.state} · ${data.online ? "Internet available" : "Offline"}`;
    renderQuestion(data);
  } catch (error) {
    if (sequence !== refreshSequence) return;
    connected = false;
    renderQuestion({});
    status.textContent = error.message;
  }
}

async function submit(text) {
  if (!text || pending) return;
  pending = true;
  form.querySelector("[type=submit]").disabled = true;
  try {
    const response = await request("/command", {text});
    show(response.message || (response.pending || response.asking ? "Waiting for a reply." :
      response.ok ? "Command completed." : "Command could not run."), response.url);
    await refresh();
  } catch (error) {
    show(error.message);
  } finally {
    pending = false;
    form.querySelector("[type=submit]").disabled = false;
  }
}

element("connect").addEventListener("click", refresh);
token.addEventListener("input", () => {
  refreshSequence += 1;
  connected = false;
  renderQuestion({});
  status.textContent = "Connect to the local API.";
});
form.addEventListener("submit", event => {
  event.preventDefault();
  const text = input.value.trim();
  if (!text || pending) return;
  input.value = "";
  submit(text);
});
element("stop").addEventListener("click", async () => {
  try {
    await request("/stop", {});
    show("Stop requested.");
    await refresh();
  } catch (error) {
    show(error.message);
  }
});
setInterval(() => { if (connected && !document.hidden) refresh(); }, 2500);
