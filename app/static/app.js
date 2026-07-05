let clauses = [];
let rules = [];

const $ = (id) => document.getElementById(id);

function setStatus(text) {
  $("status").textContent = text;
}

async function postJson(url, body) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    throw new Error(await response.text());
  }
  return response.json();
}

function renderClauses() {
  $("clauseCount").textContent = String(clauses.length);
  $("clauses").innerHTML = clauses
    .map(
      (clause) => `
        <div class="clause">
          <strong>${escapeHtml(clause.citation)}</strong>
          <div>${escapeHtml(clause.text)}</div>
        </div>
      `
    )
    .join("");
}

function renderRules(response) {
  rules = response.rules || response;
  $("ruleCount").textContent = String(rules.length);
  $("rulesJson").value = JSON.stringify(rules, null, 2);
  const warnings = response.warnings || rules.flatMap((rule) => rule.mapping_warnings || []);
  $("warnings").innerHTML = warnings.map((warning) => `<div class="warning">${escapeHtml(warning)}</div>`).join("");
}

function drawGraph(graph) {
  const svg = $("graph");
  const nodes = graph.nodes || [];
  const links = graph.links || [];
  $("graphCount").textContent = `${links.length} links`;
  const width = 720;
  const height = 360;
  const cx = width / 2;
  const cy = height / 2;
  const radius = Math.min(260, Math.max(90, nodes.length * 28));
  const positions = new Map();
  nodes.forEach((node, index) => {
    const angle = (Math.PI * 2 * index) / Math.max(nodes.length, 1) - Math.PI / 2;
    positions.set(node.id, {
      x: cx + Math.cos(angle) * radius,
      y: cy + Math.sin(angle) * Math.min(radius, 130),
    });
  });
  svg.innerHTML = `
    ${links
      .map((link) => {
        const source = positions.get(link.source);
        const target = positions.get(link.target);
        if (!source || !target) return "";
        return `<line class="edge" x1="${source.x}" y1="${source.y}" x2="${target.x}" y2="${target.y}"><title>${escapeHtml(link.relationship || "")}</title></line>`;
      })
      .join("")}
    ${nodes
      .map((node) => {
        const pos = positions.get(node.id);
        const klass = String(node.modality || "").toLowerCase();
        return `
          <g>
            <circle class="node ${klass}" cx="${pos.x}" cy="${pos.y}" r="14"><title>${escapeHtml(node.label || node.id)}</title></circle>
            <text class="label" x="${pos.x + 18}" y="${pos.y + 4}">${escapeHtml(node.id)}</text>
          </g>
        `;
      })
      .join("")}
  `;
}

async function renderReport(result) {
  $("reportId").textContent = `Report ${result.report_id}`;
  drawGraph(result.graph || { nodes: [], links: [] });
  const explanations = [];
  for (const contradiction of result.contradictions || []) {
    try {
      const explanation = await postJson("/explain", { contradiction, rules });
      explanations.push({ contradiction, explanation: explanation.explanation, usedLlm: explanation.used_llm });
    } catch (error) {
      explanations.push({ contradiction, explanation: "Explanation call failed.", usedLlm: false });
    }
  }

  const conflicts = explanations
    .map(
      (item) => `
      <div class="finding conflict">
        <strong>${escapeHtml(item.contradiction.citations.join(" and "))} cannot both apply as encoded</strong>
        <span class="badge">${escapeHtml(item.contradiction.confidence)}</span>
        <p>${escapeHtml(item.explanation)}</p>
        <div class="proof">Unsat core: ${escapeHtml(item.contradiction.unsat_core.join(", "))}
Overlap: ${escapeHtml(item.contradiction.overlap_conditions)}</div>
      </div>`
    )
    .join("");

  const redundancies = (result.redundancies || [])
    .map(
      (item) => `
      <div class="finding redundancy">
        <strong>${escapeHtml(item.redundant_rule_id)} is covered by ${escapeHtml(item.covered_by_rule_id)}</strong>
        <p>${escapeHtml(item.reason)}</p>
      </div>`
    )
    .join("");

  const gaps = (result.gaps || [])
    .map(
      (item) => `
      <div class="finding gap">
        <strong>Sampled uncovered case for ${escapeHtml(item.actor)} / ${escapeHtml(item.action)}</strong>
        <div class="proof">${escapeHtml(JSON.stringify(item.example_assignment, null, 2))}</div>
      </div>`
    )
    .join("");

  $("report").innerHTML =
    conflicts + redundancies + gaps ||
    '<div class="finding"><strong>No findings</strong><p>The encoded rules did not produce contradictions, redundancies, or sampled gaps.</p></div>';
}

function currentRulesFromEditor() {
  try {
    rules = JSON.parse($("rulesJson").value || "[]");
    return rules;
  } catch (error) {
    throw new Error("Structured rules JSON is invalid.");
  }
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

$("loadDemo").addEventListener("click", async () => {
  setStatus("Loading demo");
  const response = await fetch("/seed-data");
  const data = await response.json();
  $("lawText").value = data.text;
  setStatus("Demo loaded");
});

$("fileInput").addEventListener("change", async (event) => {
  const file = event.target.files[0];
  if (!file) return;
  if (file.name.toLowerCase().endsWith(".pdf")) {
    setStatus("Extracting PDF clauses");
    const form = new FormData();
    form.append("file", file);
    const response = await fetch("/ingest", { method: "POST", body: form });
    if (!response.ok) {
      setStatus(await response.text());
      return;
    }
    const result = await response.json();
    clauses = result.clauses;
    $("lawText").value = clauses.map((clause) => clause.text).join("\n\n");
    renderClauses();
    setStatus(`Loaded ${file.name}`);
    return;
  }
  $("lawText").value = await file.text();
  setStatus(`Loaded ${file.name}`);
});

$("ingest").addEventListener("click", async () => {
  try {
    setStatus("Splitting clauses");
    const result = await postJson("/ingest", { text: $("lawText").value });
    clauses = result.clauses;
    renderClauses();
    setStatus("Clauses ready");
  } catch (error) {
    setStatus(error.message);
  }
});

$("formalize").addEventListener("click", async () => {
  try {
    if (!clauses.length) {
      const result = await postJson("/ingest", { text: $("lawText").value });
      clauses = result.clauses;
      renderClauses();
    }
    setStatus("Extracting structured rules");
    const result = await postJson("/formalize", { clauses });
    renderRules(result);
    setStatus(result.used_llm ? "LLM extraction complete" : "Demo formalizer complete");
  } catch (error) {
    setStatus(error.message);
  }
});

$("analyze").addEventListener("click", async () => {
  try {
    setStatus("Running Z3");
    const editedRules = currentRulesFromEditor();
    const result = await postJson("/analyze", { rules: editedRules });
    await renderReport(result);
    setStatus("Analysis complete");
  } catch (error) {
    setStatus(error.message);
  }
});
