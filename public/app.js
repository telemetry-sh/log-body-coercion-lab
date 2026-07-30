"use strict";

const controls = {
  logsPerMinute: document.querySelector("#logsPerMinute"),
  structuredPercent: document.querySelector("#structuredPercent"),
  fieldsPerEvent: document.querySelector("#fieldsPerEvent"),
};

const outputs = {
  logsPerMinute: document.querySelector("#logsPerMinuteValue"),
  structuredPercent: document.querySelector("#structuredPercentValue"),
  fieldsPerEvent: document.querySelector("#fieldsPerEventValue"),
};

const number = new Intl.NumberFormat("en-US");
let mode = "stringify";
let requestVersion = 0;
let debounceTimer;

function compactBytes(value) {
  if (value >= 1024 * 1024) {
    return `${(value / (1024 * 1024)).toFixed(1)} MiB`;
  }
  if (value >= 1024) {
    return `${Math.round(value / 1024)} KiB`;
  }
  return `${number.format(value)} B`;
}

function updateControlLabels() {
  outputs.logsPerMinute.value = number.format(Number(controls.logsPerMinute.value));
  outputs.structuredPercent.value = `${controls.structuredPercent.value}%`;
  outputs.fieldsPerEvent.value = controls.fieldsPerEvent.value;
}

function renderPipeline(flow) {
  const pipeline = document.querySelector("#pipeline");
  pipeline.replaceChildren(
    ...flow.map((stage) => {
      const item = document.createElement("li");
      if (!stage.nested_queryable) {
        item.classList.add("broken");
      }
      const name = document.createElement("span");
      name.textContent = stage.stage;
      const type = document.createElement("strong");
      type.textContent = stage.body_type.toUpperCase();
      const note = document.createElement("small");
      note.textContent = stage.note;
      item.append(name, type, note);
      return item;
    }),
  );
}

function renderQueries(queries) {
  const list = document.querySelector("#queryList");
  list.replaceChildren(
    ...queries.map((entry) => {
      const row = document.createElement("article");
      row.className = "query";
      const title = document.createElement("span");
      title.textContent = entry.title;
      const query = document.createElement("code");
      query.textContent = entry.query;
      const copy = document.createElement("button");
      copy.className = "query-copy";
      copy.type = "button";
      copy.textContent = "copy";
      copy.setAttribute("aria-label", `Copy query: ${entry.title}`);
      copy.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(entry.query);
          copy.textContent = "copied";
          window.setTimeout(() => {
            copy.textContent = "copy";
          }, 1200);
        } catch {
          copy.textContent = "select";
          const selection = window.getSelection();
          const range = document.createRange();
          range.selectNodeContents(query);
          selection.removeAllRanges();
          selection.addRange(range);
        }
      });
      row.append(title, query, copy);
      return row;
    }),
  );
}

function render(model) {
  const summary = model.summary;
  const coverage = Math.round(summary.structured_coverage_percent);
  document.querySelector("#heroCoverage").textContent = `${coverage}%`;
  document.querySelector("#heroBodyType").textContent =
    summary.body_type_after_pipeline.toUpperCase();
  document.querySelector("#heroVerdict").textContent = summary.verdict;
  document.querySelector("#coverageRadar").style.setProperty("--coverage", coverage);
  document.querySelector("#coverageMetric").textContent = `${coverage}%`;
  document.querySelector("#missesMetric").textContent = number.format(
    summary.query_misses_per_minute,
  );
  document.querySelector("#growthMetric").textContent = compactBytes(
    summary.payload_growth_bytes_per_minute,
  );
  document.querySelector("#cpuMetric").textContent =
    `${number.format(summary.estimated_reparse_cpu_ms_per_minute)} ms`;
  document.querySelector("#structuredSpecimen").textContent = JSON.stringify(
    model.specimen.structured,
    null,
    2,
  );
  document.querySelector("#stringSpecimen").textContent = JSON.stringify(
    model.specimen.stringified,
  );
  document.querySelector(".shape-status strong").style.color =
    summary.query_misses_per_minute === 0 ? "var(--cyan)" : "var(--pink)";
  renderPipeline(model.flow);
  renderQueries(model.queries);
}

async function simulate() {
  const version = ++requestVersion;
  const query = new URLSearchParams({
    logsPerMinute: controls.logsPerMinute.value,
    structuredPercent: controls.structuredPercent.value,
    fieldsPerEvent: controls.fieldsPerEvent.value,
    mode,
  });
  try {
    const response = await fetch(`/api/simulate?${query}`);
    if (!response.ok) {
      throw new Error(`simulation returned ${response.status}`);
    }
    const model = await response.json();
    if (version === requestVersion) {
      render(model);
    }
  } catch (error) {
    if (version === requestVersion) {
      document.querySelector("#heroVerdict").textContent =
        "model unavailable — retrying on next input";
      console.error(error);
    }
  }
}

function queueSimulation() {
  updateControlLabels();
  window.clearTimeout(debounceTimer);
  debounceTimer = window.setTimeout(simulate, 90);
}

Object.values(controls).forEach((control) => {
  control.addEventListener("input", queueSimulation);
});

document.querySelectorAll(".mode-button").forEach((button) => {
  button.addEventListener("click", () => {
    mode = button.dataset.mode;
    document.querySelectorAll(".mode-button").forEach((candidate) => {
      candidate.classList.toggle("active", candidate === button);
      candidate.setAttribute("aria-pressed", candidate === button ? "true" : "false");
    });
    simulate();
  });
  button.setAttribute("aria-pressed", button.classList.contains("active") ? "true" : "false");
});

updateControlLabels();
simulate();
