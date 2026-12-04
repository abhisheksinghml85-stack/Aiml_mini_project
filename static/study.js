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

const libraryFilter = document.querySelector("#library-filter");
if (libraryFilter) setupLibrarySearch(libraryFilter);

for (const checkbox of document.querySelectorAll('.topic-check-form input[type="checkbox"]')) {
  checkbox.addEventListener("change", () => checkbox.form.requestSubmit());
}

const timer = document.querySelector("#study-timer");
if (timer) setupTimer(timer);

window.addEventListener("pageshow", (event) => {
  if (event.persisted && document.querySelector(".topic-check-form")) window.location.reload();
});

function setupLibrarySearch(filter) {
  const input = filter.elements.q;
  const unit = filter.elements.unit;
  const model = filter.elements.model;
  const field = filter.querySelector(".library-search");
  const popup = filter.querySelector("#library-suggestions");
  const results = popup.querySelector(".topic-options");
  const status = popup.querySelector("[role=status]");
  let delay;
  let controller;

  function closeSuggestions() {
    clearTimeout(delay);
    controller?.abort();
    popup.hidden = true;
  }

  function selectTopic(topic) {
    input.value = topic.name;
    unit.value = topic.unit;
    closeSuggestions();
    filter.requestSubmit();
  }

  function showResults(topics, message) {
    results.replaceChildren(...topics.map((topic) => {
      const option = document.createElement("button");
      option.type = "button";
      option.className = "library-suggestion";
      const title = document.createElement("strong");
      const group = document.createElement("small");
      title.textContent = topic.name;
      group.textContent = topic.unit;
      option.append(title, group);
      option.addEventListener("click", () => selectTopic(topic));
      return option;
    }));
    popup.hidden = false;
    status.hidden = !message;
    status.textContent = message;
  }

  function scheduleSuggestions() {
    closeSuggestions();
    const query = input.value.trim();
    if (!query) return;
    delay = setTimeout(async () => {
      controller = new AbortController();
      const { signal } = controller;
      const url = new URL(filter.dataset.suggestionsUrl, window.location.href);
      url.searchParams.set("q", query);
      url.searchParams.set("model", model.value);
      try {
        const response = await fetch(url, { signal });
        if (!response.ok) throw new Error("Suggestions unavailable");
        const topics = await response.json();
        if (!signal.aborted) showResults(topics, topics.length ? "" : "No matching topics.");
      } catch {
        if (!signal.aborted) showResults([], "Suggestions unavailable. Use Search to continue.");
      }
    }, 100);
  }

  input.addEventListener("input", scheduleSuggestions);
  model.addEventListener("change", closeSuggestions);
  input.addEventListener("focus", () => {
    if (popup.hidden) scheduleSuggestions();
  });
  input.addEventListener("click", () => {
    if (popup.hidden) scheduleSuggestions();
  });
  field.addEventListener("focusout", (event) => {
    if (event.relatedTarget && !field.contains(event.relatedTarget)) closeSuggestions();
  });
  document.addEventListener("pointerdown", (event) => {
    if (!field.contains(event.target)) closeSuggestions();
  });
  field.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      event.preventDefault();
      input.focus();
      closeSuggestions();
      return;
    }
    if (popup.hidden) return;

    const options = [...results.querySelectorAll("button")];
    if (!options.length) return;
    const current = options.indexOf(document.activeElement);
    if (event.key === "ArrowDown") {
      event.preventDefault();
      options[Math.min(current + 1, options.length - 1)].focus();
    } else if (event.key === "ArrowUp" && current !== -1) {
      event.preventDefault();
      (options[current - 1] || input).focus();
    } else if (event.key === "Enter" && event.target === input) {
      event.preventDefault();
      options[0].click();
    }
  });
}

function setupStudyForm() {
  const { options, selected } = JSON.parse(document.querySelector("#study-data").textContent);
  const subject = document.querySelector("#subject");
  const picker = document.querySelector("#topic-picker");
  const search = document.querySelector("#topic-search");
  const suggestions = document.querySelector("#topic-suggestions");
  const topicOptions = document.querySelector("#topic-options");
  const feedback = document.querySelector("#topic-feedback");
  const selectedTopics = document.querySelector("#selected-topics");
  const submit = document.querySelector("#start-study");
  const submitLabel = submit.querySelector("span");
  const studyTime = document.querySelector("#study-time");
  const timeUnit = document.querySelector("#time-unit");
  const studyMaterial = document.querySelector("#study-material");
  const pdf = document.querySelector("#study-pdf");
  const pdfStart = document.querySelector("#start-pdf-notes");
  const pdfStartLabel = pdfStart.querySelector("span");
  const validTopics = new Set(options[subject.value].map((topic) => topic.id));
  const picked = new Set(selected.filter((id) => validTopics.has(id)));
  const limit = 12;

  function topicWords(text) {
    return text.toLowerCase().match(/[\p{L}\p{N}]+/gu) || [];
  }

  function toggleTopic(id) {
    if (picked.has(id)) {
      picked.delete(id);
    } else if (picked.size < limit) {
      picked.add(id);
    }
    renderPicked();
    search.focus();
    suggestions.hidden = true;
  }

  function renderOptions() {
    const words = topicWords(search.value);
    const compact = words.join("");
    const matches = options[subject.value].filter((topic) => {
      const names = [topic.name, ...topic.aliases].map(topicWords);
      const terms = [...names.flat(), ...topicWords(topic.unit)];
      return words.every((word) => terms.some((term) => term.includes(word)))
        || names.some((name) => name.join("").startsWith(compact));
    });
    topicOptions.replaceChildren(...matches.map((topic) => {
      const isSelected = picked.has(topic.id);
      const row = document.createElement("button");
      row.type = "button";
      row.className = "topic-option";
      row.setAttribute("aria-pressed", String(isSelected));
      row.disabled = !isSelected && picked.size >= limit;
      row.textContent = topic.name;
      row.addEventListener("click", () => toggleTopic(topic.id));
      return row;
    }));
    feedback.textContent = !matches.length ? "No matching topics." : picked.size >= limit ? "You can select up to 12 topics." : "";
    feedback.hidden = !feedback.textContent;
  }

  function showSuggestions() {
    renderOptions();
    suggestions.hidden = false;
  }

  function renderPicked() {
    const names = new Map(options[subject.value].map((topic) => [topic.id, topic.name]));
    const fields = [...picked].map((id) => {
      const input = document.createElement("input");
      input.type = "hidden";
      input.name = "topic";
      input.value = id;
      const remove = document.createElement("button");
      remove.type = "button";
      remove.textContent = names.get(id) + " ×";
      remove.setAttribute("aria-label", "Remove " + names.get(id));
      remove.addEventListener("click", () => {
        picked.delete(id);
        renderPicked();
        search.focus();
        showSuggestions();
      });
      return [input, remove];
    });
    selectedTopics.replaceChildren(...fields.flat());
    submit.disabled = !picked.size;
  }

  function updateTimeRange() {
    const hours = timeUnit.value === "hours";
    studyTime.min = hours ? "0.01" : "1";
    studyTime.max = hours ? Number(studyTime.dataset.maxMinutes) / 60 : studyTime.dataset.maxMinutes;
    studyTime.step = hours ? "any" : "1";
    validateTimeLimit();
  }

  function validateTimeLimit() {
    studyTime.setCustomValidity(studyTime.validity.rangeOverflow ? "Study time cannot exceed 24 hours (1440 minutes)." : "");
  }

  function openStudyMaterial() {
    studyMaterial.hidden = false;
    pdf.focus();
  }

  function revealSuggestions() {
    if (suggestions.hidden) showSuggestions();
  }

  search.addEventListener("focus", revealSuggestions);
  search.addEventListener("click", revealSuggestions);
  search.addEventListener("input", showSuggestions);
  subject.addEventListener("change", () => {
    picked.clear();
    search.value = "";
    suggestions.hidden = true;
    renderPicked();
  });
  picker.addEventListener("focusout", (event) => {
    if (event.relatedTarget && !picker.contains(event.relatedTarget)) suggestions.hidden = true;
  });
  picker.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      event.preventDefault();
      search.focus();
      suggestions.hidden = true;
    }
    if (event.target === search && event.key === "ArrowDown") {
      event.preventDefault();
      if (suggestions.hidden) showSuggestions();
      topicOptions.querySelector("button:not(:disabled)")?.focus();
    }
    if (event.key === "Enter" && event.target === search) {
      event.preventDefault();
      if (suggestions.hidden) showSuggestions();
      topicOptions.querySelector('button[aria-pressed="false"]:not(:disabled)')?.click();
    }
  });
  document.addEventListener("pointerdown", (event) => {
    if (!picker.contains(event.target)) suggestions.hidden = true;
  });
  studyTime.addEventListener("input", validateTimeLimit);
  timeUnit.addEventListener("change", () => {
    studyTime.value = "";
    updateTimeRange();
  });
  for (const link of document.querySelectorAll("[data-open-pdf]")) {
    link.addEventListener("click", (event) => {
      event.preventDefault();
      openStudyMaterial();
    });
  }
  function updatePdfStart() {
    pdfStart.disabled = !pdf.files.length;
  }
  pdf.addEventListener("change", updatePdfStart);
  updatePdfStart();
  if (window.location.hash === "#pdf") openStudyMaterial();
  form.addEventListener("submit", (event) => {
    if (event.submitter === pdfStart) {
      pdfStart.disabled = true;
      pdfStartLabel.textContent = "Preparing PDF notes…";
      return;
    }
    submit.disabled = true;
    submitLabel.textContent = "Preparing study plan…";
  });
  window.addEventListener("pageshow", (event) => {
    if (event.persisted) {
      submitLabel.textContent = "Start Study";
      pdfStartLabel.textContent = "Start PDF Notes";
      updatePdfStart();
      renderPicked();
    }
  });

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
