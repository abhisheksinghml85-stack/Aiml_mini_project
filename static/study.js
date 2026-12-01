const menu = document.querySelector(".menu-toggle");
const navigation = document.querySelector("#navigation");

menu.addEventListener("click", () => {
  const open = navigation.classList.toggle("open");
  menu.setAttribute("aria-expanded", String(open));
});

const form = document.querySelector("#study-form");
if (form) {
  setupStudyForm();
}

for (const checkbox of document.querySelectorAll('.topic-check-form input[type="checkbox"]')) {
  checkbox.addEventListener("change", () => checkbox.form.requestSubmit());
}

const timer = document.querySelector("#study-timer");
if (timer) setupTimer(timer);

window.addEventListener("pageshow", (event) => {
  if (event.persisted && document.querySelector(".topic-check-form")) window.location.reload();
});

function setupStudyForm() {
  const { options, selected } = JSON.parse(document.querySelector("#study-data").textContent);
  const subject = document.querySelector("#subject");
  const picker = document.querySelector("#topic-picker");
  const search = document.querySelector("#topic-search");
  const topicOptions = document.querySelector("#topic-options");
  const feedback = document.querySelector("#topic-feedback");
  const selectedTopics = document.querySelector("#selected-topics");
  const summary = document.querySelector("#topic-summary");
  const summaryLabel = document.querySelector("#topic-summary-label");
  const submit = document.querySelector("#start-study");
  const submitLabel = submit.querySelector("span");
  const studyTime = document.querySelector("#study-time");
  const timeUnit = document.querySelector("#time-unit");
  const studyMaterial = document.querySelector("#study-material");
  const pdf = document.querySelector("#study-pdf");
  const validTopics = new Set(options[subject.value].map((topic) => topic.id));
  const picked = new Set(selected.filter((id) => validTopics.has(id)));
  const limit = 12;

  function renderOptions() {
    const words = search.value.trim().toLowerCase().split(/\s+/);
    const matches = options[subject.value].filter((topic) => {
      const text = [topic.name, topic.unit, ...topic.aliases].join(" ").toLowerCase();
      return words.every((word) => text.includes(word));
    });
    topicOptions.replaceChildren(...matches.map((topic) => {
      const row = document.createElement("label");
      row.className = "topic-option";
      const checkbox = document.createElement("input");
      checkbox.type = "checkbox";
      checkbox.value = topic.id;
      checkbox.checked = picked.has(topic.id);
      row.append(checkbox, topic.name);
      return row;
    }));
    updateFeedback();
  }

  function updateFeedback() {
    if (!topicOptions.childElementCount) {
      feedback.textContent = "No matching topics.";
    } else if (picked.size >= limit) {
      feedback.textContent = "You can select up to 12 topics.";
    } else {
      feedback.textContent = "";
    }
    for (const item of topicOptions.querySelectorAll("input")) {
      item.disabled = !item.checked && picked.size >= limit;
    }
  }

  function renderPicked() {
    const fields = [...picked].map((id) => {
      const input = document.createElement("input");
      input.type = "hidden";
      input.name = "topic";
      input.value = id;
      return input;
    });
    selectedTopics.replaceChildren(...fields);
    summaryLabel.textContent = picked.size ? picked.size + " selected" : "Select topics…";
    submit.disabled = !picked.size;
  }

  function updateTimeRange() {
    const hours = timeUnit.value === "hours";
    studyTime.min = hours ? "0.01" : "1";
    studyTime.max = hours ? Number(studyTime.dataset.maxMinutes) / 60 : studyTime.dataset.maxMinutes;
    studyTime.step = hours ? "any" : "1";
  }

  function openStudyMaterial() {
    studyMaterial.hidden = false;
    pdf.focus();
  }

  topicOptions.addEventListener("change", (event) => {
    const { value, checked } = event.target;
    if (checked && picked.size < limit) {
      picked.add(value);
    } else {
      picked.delete(value);
    }
    renderPicked();
    updateFeedback();
  });
  search.addEventListener("input", renderOptions);
  subject.addEventListener("change", () => {
    picked.clear();
    search.value = "";
    renderOptions();
    renderPicked();
  });
  picker.addEventListener("toggle", () => {
    if (picker.open) search.focus();
  });
  document.querySelector("#close-topics").addEventListener("click", () => {
    picker.open = false;
    summary.focus();
  });
  picker.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && picker.open) {
      picker.open = false;
      summary.focus();
    }
    if (event.key === "Enter" && event.target === search) event.preventDefault();
  });
  document.addEventListener("click", (event) => {
    if (!picker.contains(event.target)) picker.open = false;
  });
  timeUnit.addEventListener("change", () => {
    const amount = studyTime.valueAsNumber;
    if (Number.isFinite(amount)) {
      studyTime.value = timeUnit.value === "hours" ? Number((amount / 60).toFixed(4)) : Math.round(amount * 60);
    }
    updateTimeRange();
  });
  document.querySelector("#open-pdf").addEventListener("click", (event) => {
    event.preventDefault();
    openStudyMaterial();
  });
  if (window.location.hash === "#pdf") openStudyMaterial();
  form.addEventListener("submit", () => {
    submit.disabled = true;
    submitLabel.textContent = "Preparing study plan…";
  });
  window.addEventListener("pageshow", (event) => {
    if (event.persisted) {
      submitLabel.textContent = "Start Study";
      renderPicked();
    }
  });

  renderOptions();
  renderPicked();
  updateTimeRange();
}

async function setupTimer(timer) {
  const display = timer.querySelector("#timer-value");
  const status = timer.querySelector("#timer-status");
  let deadline = timer.dataset.deadline;
  try {
    if (!deadline) {
      const result = await fetch(timer.dataset.start, {
        method: "POST",
        body: new URLSearchParams({ csrf_token: timer.dataset.token }),
      });
      if (!result.ok) throw new Error("Could not start timer");
      ({ deadline } = await result.json());
    }
    const endsAt = Date.parse(deadline);
    if (!Number.isFinite(endsAt)) throw new Error("Invalid timer deadline");
    let interval;
    function tick() {
      const seconds = Math.max(0, Math.ceil((endsAt - Date.now()) / 1000));
      if (seconds === 0) {
        display.textContent = "Time’s up";
        status.textContent = "Study time is up.";
        timer.classList.add("expired");
        clearInterval(interval);
        return;
      }
      const parts = [Math.floor(seconds / 60) % 60, seconds % 60];
      if (seconds >= 3600) parts.unshift(Math.floor(seconds / 3600));
      display.textContent = parts.map((part) => String(part).padStart(2, "0")).join(":");
    }
    interval = setInterval(tick, 250);
    tick();
  } catch {
    display.textContent = "Timer unavailable";
  }
}
