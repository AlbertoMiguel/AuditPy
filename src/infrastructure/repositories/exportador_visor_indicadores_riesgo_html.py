"""Exporta un visor HTML autónomo para revisar indicadores de riesgo."""

import json
import logging
from collections import Counter
from html import escape
from pathlib import Path

from ...domain.specifications.indicadores_riesgo import IndicadorRiesgo

logger = logging.getLogger(__name__)

_CATEGORIES = (
    ("INDICIO", "Indicios"),
    ("SIN_HALLAZGOS", "Resultados sin hallazgos"),
    ("NO_EVALUABLE", "No evaluables"),
    ("EXPEDIENTE_INCOMPLETO", "Expedientes incompletos"),
)


def _categoria_pestana(indicador: IndicadorRiesgo) -> str:
    if indicador.regla == "expediente_incompleto":
        return "EXPEDIENTE_INCOMPLETO"
    return indicador.estado


_HTML = """<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Visor de revisión de contratación pública</title>
  <style>
     :root {
       --bg: #f3f5f9;
       --bg-card: #ffffff;
       --bg-muted: #f4f6f9;
       --bg-selected: #eaf1ff;
       --text: #172033;
       --text-heading: #344563;
       --text-muted: #666;
       --border: #d0d5e0;
       --border-soft: #dfe4ec;
       --accent: #2563eb;
       color-scheme: light;
      font-family: "Segoe UI", Arial, sans-serif;
      color: var(--text);
      background: var(--bg);
      font-synthesis: none;
    }
    * { box-sizing: border-box; }
    body { margin: 0; color: var(--text); background: var(--bg); }
    header {
      background: #172b4d;
      color: white;
      padding: 0.5rem max(0.5rem, calc((100vw - 1600px) / 2));
    }
    header h1 { margin: 0 0 .4rem; font-size: 1.55rem; }
    header p { margin: 0; color: #d7e2f2; }
    main { max-width: 1600px; margin: 0.5rem auto; padding: 0 0.5rem 1rem; min-height: 100vh; }
    .toolbar {
      display: flex;
      flex-wrap: wrap;
      gap: .75rem;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 1rem;
    }
    .search {
      flex: 1 1 280px;
      min-height: 2.7rem;
      border: 1px solid var(--border);
      border-radius: .55rem;
      background: var(--bg-card);
      color: var(--text);
      padding: .6rem .8rem;
      font: inherit;
    }
    .download {
      color: var(--accent);
      font-weight: 600;
      text-decoration: none;
    }
    .download:hover { text-decoration: underline; }
    .tabs {
      display: flex;
      flex-wrap: wrap;
      gap: .5rem;
      border-bottom: 1px solid var(--border);
      margin-bottom: 1rem;
    }
    .tab {
      display: inline-flex;
      align-items: center;
      gap: .55rem;
      border: 0;
      border-bottom: 3px solid transparent;
      border-radius: .45rem .45rem 0 0;
      background: transparent;
      color: var(--text-muted);
      cursor: pointer;
      font: inherit;
      font-weight: 650;
      padding: .75rem .85rem;
    }
    .tab[aria-selected="true"] {
      border-bottom-color: #2563eb;
      color: var(--accent);
      background: var(--bg-selected);
    }
    .tab:focus-visible, .search:focus-visible, a:focus-visible {
      outline: 3px solid #93c5fd;
      outline-offset: 2px;
    }
    .count {
      display: inline-grid;
      min-width: 1.65rem;
      height: 1.65rem;
      place-items: center;
      border-radius: 999px;
      background: var(--bg-muted);
      color: var(--text-heading);
      font-size: .82rem;
      font-weight: 700;
      padding: 0 .35rem;
    }
    .tab[aria-selected="true"] .count { background: var(--border); }
    .result-count { color: var(--text-muted); font-size: .92rem; margin: .5rem 0 1rem; }
    .cards { display: flex; flex-direction: column; gap: .8rem; }
    .card {
      border: 1px solid var(--border);
      border-radius: .7rem;
      background: var(--bg-card);
      box-shadow: 0 1px 2px #1720330b;
      overflow: hidden;
    }
    .card summary {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: .55rem;
      cursor: pointer;
      list-style: none;
      padding: 1rem;
    }
    .card summary::-webkit-details-marker { display: none; }
    .card summary::after {
      content: "＋";
      color: #64748b;
      font-size: 1.1rem;
      margin-left: auto;
    }
    .card[open] summary::after { content: "−"; }
    .rule { color: var(--text-heading); font-weight: 700; }
    .description { flex: 1 1 360px; }
    .badge {
      border-radius: 999px;
      font-size: .78rem;
      font-weight: 700;
      padding: .28rem .55rem;
      white-space: nowrap;
    }
    .badge-INDICIO { background: #fff0c2; color: #744f00; }
    .badge-SIN_HALLAZGOS { background: #dff5e7; color: #17613a; }
    .badge-NO_EVALUABLE { background: #e7eaf0; color: #445064; }
    .meta { color: var(--text-muted); font-size: .9rem; }
    .detail {
      border-top: 1px solid var(--border);
      display: grid;
      gap: .8rem;
      grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
      padding: 1rem;
    }
    .contract-table-section { grid-column: 1 / -1; }
    .contract-table-wrap { overflow-x: auto; }
    .contract-table {
      border-collapse: collapse;
      font-size: .88rem;
      min-width: 900px;
      width: 100%;
    }
    .contract-table th, .contract-table td {
      border: 1px solid var(--border-soft);
      padding: .6rem .65rem;
      text-align: left;
      vertical-align: top;
    }
    .contract-table th { background: var(--bg-muted); color: var(--text-heading); }
    .contract-table tbody tr { background: var(--bg-card); color: var(--text); }
    .contract-table tbody tr:hover { background: var(--bg); }
    .contract-table td { overflow-wrap: anywhere; }
    .contract-table a { color: var(--accent); white-space: nowrap; }
    .version-item {
      display: inline-block;
      border: 1px solid var(--border);
      border-radius: 999px;
      background: var(--bg-muted);
      color: var(--text-heading);
      cursor: help;
      font-size: .82rem;
      font-weight: 700;
      padding: .18rem .48rem;
      white-space: nowrap;
    }
    .version-item:focus-visible {
      outline: 3px solid #93c5fd;
      outline-offset: 2px;
    }
    .version-tooltip {
      position: fixed;
      z-index: 1000;
      width: min(360px, calc(100vw - 16px));
      max-height: min(70vh, 420px);
      overflow: auto;
      border: 1px solid var(--border);
      border-radius: .7rem;
      background: var(--bg-card);
      box-shadow: 0 12px 30px #17203333;
      color: var(--text);
      padding: .8rem 1rem;
      font-size: .88rem;
    }
    .version-tooltip[hidden] { display: none; }
    .version-tooltip h3 {
      color: var(--text-heading);
      font-size: .9rem;
      margin: 0 0 .45rem;
    }
    .version-tooltip-row {
      display: grid;
      grid-template-columns: minmax(125px, auto) 1fr;
      gap: .35rem .7rem;
      border-top: 1px solid var(--border-soft);
      padding: .35rem 0;
    }
    .version-tooltip-label { color: var(--text-muted); }
    .version-tooltip-value { font-weight: 600; overflow-wrap: anywhere; }
    .detail h3 { color: var(--text-heading); font-size: .82rem; margin: 0 0 .25rem; text-transform: uppercase; }
    .detail p { line-height: 1.45; margin: 0; overflow-wrap: anywhere; white-space: pre-wrap; }
    .sources { display: grid; gap: .35rem; }
    .sources a { color: var(--accent); overflow-wrap: anywhere; }
    .empty {
      border: 1px dashed var(--border);
      border-radius: .7rem;
      color: var(--text-muted);
      background: var(--bg-card);
      padding: 2rem 1rem;
      text-align: center;
    }
    footer { color: var(--text-muted); font-size: .85rem; margin-top: 1.5rem; }
    @media (max-width: 640px) {
      header { padding: 1.2rem 1rem; }
      .tab { flex: 1 1 100%; justify-content: space-between; }
      .card summary { align-items: flex-start; }
    }
     .pagination { display: flex; gap: 8px; justify-content: center; margin: 16px 0; flex-wrap: wrap; }
     .pagination button { padding: 6px 12px; border: 1px solid var(--border); background: var(--bg-card); color: var(--text); border-radius: 6px; cursor: pointer; }
     .pagination button.active { background: var(--accent); color: #fff; border-color: var(--accent); }
     .pagination button:disabled { opacity: 0.4; cursor: not-allowed; }
     .kpi-bar { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; margin-bottom: 16px; }
     .kpi-card { background: var(--bg-card); border: 1px solid var(--border); border-radius: 8px; padding: 12px 16px; }
     .kpi-card .kpi-label { font-size: 12px; color: var(--text-muted); text-transform: uppercase; }
     .kpi-card .kpi-value { font-size: 24px; font-weight: 700; color: var(--text); margin-top: 4px; }
     .kpi-card .kpi-sub { font-size: 11px; color: var(--text-muted); margin-top: 2px; }
     .filter-select, .filter-input { padding: 8px 12px; border: 1px solid var(--border); border-radius: 6px; background: var(--bg-card); color: var(--text); font-size: 13px; }
     .filter-num { width: 110px; }
     .sort-dir { padding: 8px 12px; border: 1px solid var(--border); border-radius: 6px; background: var(--bg-card); color: var(--text); cursor: pointer; font-size: 14px; }
     .theme-toggle { padding: 8px 12px; border: 1px solid var(--border); border-radius: 6px; background: var(--bg-card); color: var(--text); cursor: pointer; font-size: 16px; }
     body.dark {
       --bg: #111827;
       --bg-card: #1f2937;
       --bg-muted: #273449;
       --bg-selected: #273c5c;
       --text: #e5e7eb;
       --text-heading: #dbeafe;
       --text-muted: #b6c2d2;
       --border: #465469;
       --border-soft: #465469;
       --accent: #93c5fd;
       color-scheme: dark;
     }
     @media (max-width: 768px) {
       .toolbar { flex-direction: column; }
       .filter-select, .filter-input, .search { width: 100%; }
       .kpi-bar { grid-template-columns: repeat(2, 1fr); }
     }
   </style>
</head>
<body>
  <header>
    <h1>Visor de revisión de contratación pública</h1>
    <p>Indicadores para revisión humana; no son conclusiones jurídicas.</p>
  </header>
   <main>
     <div class="kpi-bar" id="kpi-bar"></div>
     <div class="toolbar">
       <input id="search" class="search" type="search" placeholder="Buscar regla, expediente, órgano, proveedor o evidencia" aria-label="Buscar indicadores">
       <select id="filter-rule" class="filter-select" aria-label="Filtrar por regla"><option value="">Todas las reglas</option></select>
       <input id="filter-organo" class="filter-input" type="text" placeholder="Órgano" aria-label="Filtrar por órgano">
       <input id="filter-proveedor" class="filter-input" type="text" placeholder="Proveedor" aria-label="Filtrar por proveedor">
       <input id="filter-importe-min" class="filter-input filter-num" type="number" placeholder="Importe mín." aria-label="Importe mínimo">
       <input id="filter-importe-max" class="filter-input filter-num" type="number" placeholder="Importe máx." aria-label="Importe máximo">
       <select id="sort-by" class="filter-select" aria-label="Ordenar por">
         <option value="rule">Regla</option>
         <option value="amount">Importe</option>
         <option value="authority">Órgano</option>
       </select>
       <button id="sort-dir" class="sort-dir" aria-label="Dirección de orden">↓</button>
       <a class="download" href="__CSV_FILENAME__" download>Descargar CSV</a>
       <a class="download" href="__JSON_FILENAME__" download>Descargar JSON</a>
       <button id="group-toggle" class="filter-select" aria-label="Agrupar por expediente">Por expediente</button>
       <button id="theme-toggle" class="theme-toggle" aria-label="Cambiar tema">🌙</button>
     </div>
    </div>
    <div class="tabs" role="tablist" aria-label="Categoría de resultados">__TABS__</div>
    <p id="result-count" class="result-count" aria-live="polite"></p>
     <section id="cards" class="cards" aria-live="polite"></section>
     <div class="pagination" id="pagination"></div>
    <footer>La cifra de cada pestaña cuenta filas de indicadores, no expedientes únicos. Los expedientes incompletos se agrupan aparte, independientemente de su estado. Revisa la evidencia, la configuración, las limitaciones y el anuncio de origen antes de extraer conclusiones.</footer>
  </main>
  <script id="viewer-data" type="application/json">__DATA__</script>
  <script>
    "use strict";
    const records = JSON.parse(document.getElementById("viewer-data").textContent);
    const categories = __CATEGORIES__;
    const cards = document.getElementById("cards");
    const search = document.getElementById("search");
    const resultCount = document.getElementById("result-count");
    let activeCategory = categories[0][0];
    const versionTooltip = document.createElement("div");
    versionTooltip.id = "version-tooltip";
    versionTooltip.className = "version-tooltip";
    versionTooltip.setAttribute("role", "tooltip");
    versionTooltip.hidden = true;
    document.body.appendChild(versionTooltip);
    let activeVersionItem = null;
    let versionTooltipTimer = null;

    function addText(parent, tag, className, value) {
      const element = document.createElement(tag);
      if (className) element.className = className;
      element.textContent = value || "";
      parent.appendChild(element);
      return element;
    }

    function addDetail(parent, label, value) {
      if (!value) return;
      const section = document.createElement("div");
      addText(section, "h3", "", label);
      addText(section, "p", "", value);
      parent.appendChild(section);
    }

    function showVersionTooltip(anchor, version) {
      window.clearTimeout(versionTooltipTimer);
      activeVersionItem = anchor;
      versionTooltip.replaceChildren();
      addText(
        versionTooltip,
        "h3",
        "",
        `Detalles de la versión v${version.numero_version}`,
      );
      const importeValue = version.importe_adjudicado;
      const importe = importeValue === null || importeValue === undefined || importeValue === ""
        ? Number.NaN
        : Number(importeValue);
      const importeText = Number.isFinite(importe)
        ? `${importe.toLocaleString("es-ES", {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2,
          })} ${version.moneda || ""}`.trim()
        : "No informado";
      const updatedAt = version.fecha_actualizacion
        ? new Date(version.fecha_actualizacion)
        : null;
      const updatedAtText = updatedAt && !Number.isNaN(updatedAt.getTime())
        ? updatedAt.toLocaleString("es-ES")
        : version.fecha_actualizacion || "No informada";
      const details = [
        ["Expediente", version.expediente || "No informado"],
        ["Lote", version.lote || "Sin lote"],
        ["Fecha de actualización", updatedAtText],
        ["Estado de adjudicación", version.estado_adjudicacion || "No informado"],
        ["Importe adjudicado", importeText],
        ["Adjudicatario (CIF)", version.adjudicatario_cif || "No informado"],
        ["Órgano de contratación", version.organo || "No informado"],
        ["Versión seleccionada", version.seleccionada ? "Sí" : "No"],
        ["Motivo de selección", version.motivo_seleccion || "No indicado"],
      ];
      for (const [label, value] of details) {
        const row = document.createElement("div");
        row.className = "version-tooltip-row";
        addText(row, "span", "version-tooltip-label", label);
        addText(row, "span", "version-tooltip-value", value);
        versionTooltip.appendChild(row);
      }
      versionTooltip.hidden = false;
      const anchorRect = anchor.getBoundingClientRect();
      const tooltipRect = versionTooltip.getBoundingClientRect();
      const margin = 8;
      const maxLeft = Math.max(margin, window.innerWidth - tooltipRect.width - margin);
      const left = Math.min(Math.max(margin, anchorRect.left), maxLeft);
      let top = anchorRect.bottom + margin;
      if (top + tooltipRect.height > window.innerHeight - margin) {
        top = Math.max(margin, anchorRect.top - tooltipRect.height - margin);
      }
      versionTooltip.style.left = `${left}px`;
      versionTooltip.style.top = `${top}px`;
    }

    function hideVersionTooltipSoon() {
      window.clearTimeout(versionTooltipTimer);
      versionTooltipTimer = window.setTimeout(() => {
        const anchorActive = activeVersionItem
          && (
            activeVersionItem.matches(":hover")
            || activeVersionItem === document.activeElement
          );
        if (!anchorActive && !versionTooltip.matches(":hover")) {
          versionTooltip.hidden = true;
          activeVersionItem = null;
        }
      }, 160);
    }

    versionTooltip.addEventListener("pointerenter", () => {
      window.clearTimeout(versionTooltipTimer);
    });
    versionTooltip.addEventListener("pointerleave", hideVersionTooltipSoon);

    function addSources(parent, urls) {
      const section = document.createElement("div");
      addText(section, "h3", "", "Anuncios de origen");
      const list = document.createElement("div");
      list.className = "sources";
      for (const [index, rawUrl] of (urls || []).entries()) {
        const link = makeSourceLink(rawUrl, `Abrir anuncio de origen ${index + 1}`);
        if (link) list.appendChild(link);
      }
      if (!list.childElementCount) {
        addText(list, "p", "meta", "No hay URL de origen disponible.");
      }
      section.appendChild(list);
      parent.appendChild(section);
    }

    function makeSourceLink(rawUrl, label, text = "Abrir anuncio") {
      let url;
      try {
        url = new URL(rawUrl);
      } catch {
        return null;
      }
      if (
        (url.protocol !== "https:" && url.protocol !== "http:")
        || url.username
        || url.password
      ) return null;
      const link = document.createElement("a");
      link.href = url.href;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = text;
      link.setAttribute("aria-label", label);
      return link;
    }

    function addContractTable(parent, record) {
      const contracts = record.contracts || [];
      if (!contracts.length) {
        addDetail(parent, "Expedientes", (record.expedientes || []).join("; "));
        addSources(parent, record.urls_origen);
        return;
      }

      const section = document.createElement("section");
      section.className = "contract-table-section";
      addText(section, "h3", "", "Contratos vinculados");
      const wrapper = document.createElement("div");
      wrapper.className = "contract-table-wrap";
      const table = document.createElement("table");
      table.className = "contract-table";
      const columns = [
        ["Expediente", "expediente"],
        ["Órgano", "organo"],
        ["Proveedor / adjudicatario", "supplier"],
        ["Objeto", "objeto"],
        ["Fecha adjudicación", "fecha_adjudicacion"],
        ["Tipo / procedimiento", "procedimiento"],
        ["Estado adjudicación", "estado_adjudicacion"],
        ["Importe adjudicado", "importe_adjudicado"],
        ["Valor estimado", "valor_estimado"],
        ["Versiones usadas", "versiones_usadas"],
        ["Anuncio", "url_origen"],
      ];
      const head = document.createElement("thead");
      const headingRow = document.createElement("tr");
      for (const [label] of columns) {
        const cell = addText(headingRow, "th", "", label);
        cell.scope = "col";
      }
      head.appendChild(headingRow);
      table.appendChild(head);

      const body = document.createElement("tbody");
      for (const contract of contracts) {
        const row = document.createElement("tr");
        const values = {
          expediente: contract.expediente,
          organo: contract.organo,
          supplier: [contract.proveedor, contract.adjudicatario].filter(Boolean).join(" · "),
          objeto: contract.objeto,
          fecha_adjudicacion: contract.fecha_adjudicacion,
          procedimiento: [
            contract.categoria,
            contract.codigo_procedimiento,
            contract.etiqueta_procedimiento,
            contract.estado_procedimiento ? `estado ${contract.estado_procedimiento}` : "",
          ].filter(Boolean).join(" · "),
          estado_adjudicacion: contract.estado_adjudicacion,
          importe_adjudicado: contract.importe_adjudicado
            ? `${contract.importe_adjudicado} ${contract.moneda}`.trim()
            : "",
          valor_estimado: contract.valor_estimado
            ? `${contract.valor_estimado} ${contract.moneda}`.trim()
            : "",
        };
        for (const [, key] of columns) {
          const cell = document.createElement("td");
          if (key === "url_origen") {
            const link = makeSourceLink(
              contract.url_origen,
              `Abrir anuncio del expediente ${contract.expediente || ""}`.trim(),
            );
            if (link) {
              cell.appendChild(link);
            } else {
              cell.textContent = "—";
            }
          } else if (key === "versiones_usadas") {
            const versions = contract.versiones_usadas || [];
            for (const [index, version] of versions.entries()) {
              if (index) cell.append(" · ");
              const label = `v${version.numero_version}`;
              const versionItem = addText(cell, "span", "version-item", label);
              versionItem.tabIndex = 0;
              versionItem.setAttribute("aria-describedby", "version-tooltip");
              versionItem.addEventListener("pointerenter", () => {
                showVersionTooltip(versionItem, version);
              });
              versionItem.addEventListener("pointerleave", hideVersionTooltipSoon);
              versionItem.addEventListener("focus", () => {
                showVersionTooltip(versionItem, version);
              });
              versionItem.addEventListener("blur", hideVersionTooltipSoon);
              if (version.seleccionada) cell.append(" \u2705");
            }
            if (!versions.length) cell.textContent = "—";
          } else {
            cell.textContent = values[key] || "—";
          }
          row.appendChild(cell);
        }
        body.appendChild(row);
      }
      table.appendChild(body);
      wrapper.appendChild(table);
      section.appendChild(wrapper);
      parent.appendChild(section);
    }

    function makeCard(record) {
      const card = document.createElement("details");
      card.className = "card";
      const summary = document.createElement("summary");
      const ruleText = record.subrule ? `${record.rule} · ${record.subrule}` : record.rule;
      addText(summary, "span", "rule", ruleText);
      addText(summary, "span", "description", record.description);
      addText(summary, "span", `badge badge-${record.status}`, record.status.replaceAll("_", " "));
      const meta = [
        record.period ? `Periodo: ${record.period}` : "",
        record.category ? `Categoría: ${record.category}` : "",
        record.amount ? `Importe: ${record.amount} EUR` : "",
        record.authority ? `Órgano: ${record.authority}` : "",
        record.supplier ? `Proveedor: ${record.supplier}` : "",
      ].filter(Boolean).join(" · ");
      addText(summary, "span", "meta", meta);
      card.appendChild(summary);

      const detail = document.createElement("div");
      detail.className = "detail";
      addContractTable(detail, record);
      addDetail(detail, "Evidencia", record.evidence);
      addDetail(detail, "Umbral / referencia", record.threshold);
      addDetail(detail, "Configuración aplicada", record.configuration);
      addDetail(detail, "Limitaciones", record.limitations);
      card.appendChild(detail);
      return card;
    }

    function render() {
      const query = search.value.trim().toLocaleLowerCase("es");
      const ruleFilter = document.getElementById("filter-rule").value;
      const organFilter = document.getElementById("filter-organo").value.trim().toLocaleLowerCase("es");
      const providerFilter = document.getElementById("filter-proveedor").value.trim().toLocaleLowerCase("es");
      const minAmount = parseFloat(document.getElementById("filter-importe-min").value) || 0;
      const maxAmount = parseFloat(document.getElementById("filter-importe-max").value) || Infinity;
      const sortBy = document.getElementById("sort-by").value;
      const sortDir = document.getElementById("sort-dir").dataset.dir || "desc";

      // KPIs
      const kpiBar = document.getElementById("kpi-bar");
      const totalRecords = records.length;
      const totalAmount = records.reduce((s, r) => s + (parseFloat(r.amount) || 0), 0);
      const uniqueOrgans = new Set(records.map(r => r.authority)).size;
      const uniqueSuppliers = new Set(records.map(r => r.supplier)).size;
      kpiBar.innerHTML = `
        <div class="kpi-card"><div class="kpi-label">Indicadores</div><div class="kpi-value">${totalRecords}</div></div>
        <div class="kpi-card"><div class="kpi-label">Importe total</div><div class="kpi-value">${totalAmount.toFixed(0)} €</div></div>
        <div class="kpi-card"><div class="kpi-label">Órganos</div><div class="kpi-value">${uniqueOrgans}</div></div>
        <div class="kpi-card"><div class="kpi-label">Proveedores</div><div class="kpi-value">${uniqueSuppliers}</div></div>
      `;

      // Populate rule filter
      const ruleSelect = document.getElementById("filter-rule");
      if (ruleSelect.options.length === 1) {
        const rules = [...new Set(records.map(r => r.rule))].sort();
        for (const rule of rules) {
          const opt = document.createElement("option");
          opt.value = rule;
          opt.textContent = rule;
          ruleSelect.appendChild(opt);
        }
      }

      function matchesFilters(record) {
        if (query) {
          const searchable = [
            record.rule,
            record.subrule,
            record.description,
            record.authority,
            record.supplier,
            record.period,
            record.category,
            (record.expedientes || []).join(" "),
            record._expediente || "",
            record.evidence,
            record.configuration,
            record.limitations,
          ].join(" ").toLocaleLowerCase("es");
          if (!searchable.includes(query)) return false;
        }
        if (ruleFilter && record.rule !== ruleFilter) return false;
        if (organFilter && !(record.authority || "").toLocaleLowerCase("es").includes(organFilter)) return false;
        if (providerFilter && !(record.supplier || "").toLocaleLowerCase("es").includes(providerFilter)) return false;
        const amt = parseFloat(record.amount) || 0;
        if (amt < minAmount || amt > maxAmount) return false;
        return true;
      }

      const inTab = records.filter(record => record.tab_category === activeCategory);
      let visible;
      if (groupByExpediente) {
        const byExpediente = new Map();
        for (const record of inTab) {
          const contracts = record.contracts || [];
          const expedienteIds = [...new Set(
            (record.expedientes || []).filter(Boolean),
          )];
          if (!expedienteIds.length) {
            expedienteIds.push(...new Set(
              contracts.map(contract => contract.expediente).filter(Boolean),
            ));
          }
          const expedienteKeys = expedienteIds.length ? expedienteIds : [null];

          for (const expediente of expedienteKeys) {
            const scopedContracts = contracts.filter(contract =>
              expediente === null
                ? !contract.expediente
                : contract.expediente === expediente
            );
            const scopedRecord = {
              ...record,
              expedientes: expediente === null ? [] : [expediente],
              contracts: scopedContracts,
              urls_origen: contracts.length
                ? [...new Set(scopedContracts.map(contract => contract.url_origen).filter(Boolean))]
                : (record.urls_origen || []),
              _expediente: expediente || "Sin expediente identificable",
            };
            if (!matchesFilters(scopedRecord)) continue;
            if (!byExpediente.has(expediente)) byExpediente.set(expediente, []);
            byExpediente.get(expediente).push(scopedRecord);
          }
        }
        visible = [...byExpediente.entries()].map(([expediente, grouped]) => ({
          ...grouped[0],
          _grouped: grouped,
          _expediente: expediente || "Sin expediente identificable",
        }));
      } else {
        visible = inTab.filter(matchesFilters);
      }

      // Sort
      visible.sort((a, b) => {
        let va, vb;
        if (sortBy === "amount") { va = parseFloat(a.amount) || 0; vb = parseFloat(b.amount) || 0; }
        else if (sortBy === "authority") { va = a.authority; vb = b.authority; }
        else { va = a.rule; vb = b.rule; }
        if (typeof va === "string") return sortDir === "asc" ? va.localeCompare(vb) : vb.localeCompare(va);
        return sortDir === "asc" ? va - vb : vb - va;
      });

      // Pagination
      const pageSize = 25;
      const totalPages = Math.max(1, Math.ceil(visible.length / pageSize));
      if (currentPage > totalPages) currentPage = totalPages;
      if (currentPage < 1) currentPage = 1;
      const start = (currentPage - 1) * pageSize;
      const pageRecords = visible.slice(start, start + pageSize);

      cards.replaceChildren();
      if (!pageRecords.length) {
        addText(cards, "p", "empty", "No hay resultados para esta pestaña y búsqueda.");
      } else {
        for (const record of pageRecords) {
          if (record._grouped) {
            const groupCard = document.createElement("details");
            groupCard.className = "card";
            const gSummary = document.createElement("summary");
            addText(gSummary, "span", "rule", "Expediente: " + record._expediente);
            addText(gSummary, "span", "description", record._grouped.length + " indicador(es)");
            groupCard.appendChild(gSummary);
            const gDetail = document.createElement("div");
            gDetail.className = "detail";
            const hContainer = document.createElement("div");
            hContainer.style.display = "flex";
            hContainer.style.flexDirection = "column";
            hContainer.style.gap = "0.8rem";
            for (const r of record._grouped) {
              hContainer.appendChild(makeCard(r));
            }
            gDetail.appendChild(hContainer);
            groupCard.appendChild(gDetail);
            cards.appendChild(groupCard);
          } else {
            cards.appendChild(makeCard(record));
          }
        }
      }
      const label = categories.find(([category]) => category === activeCategory)?.[1] || activeCategory;
      if (groupByExpediente) {
        const visibleIndicatorCount = visible.reduce(
          (count, record) => count + record._grouped.length,
          0,
        );
        const pageIndicatorCount = pageRecords.reduce(
          (count, record) => count + record._grouped.length,
          0,
        );
        resultCount.textContent = (
          `Mostrando ${pageRecords.length} de ${visible.length} expedientes en "${label}" `
          + `(${pageIndicatorCount} indicadores asociados en esta página; ${visibleIndicatorCount} en total). `
          + `Los indicadores vinculados a varios expedientes aparecen en cada grupo. `
          + `Página ${currentPage}/${totalPages}.`
        );
      } else {
        resultCount.textContent = `Mostrando ${pageRecords.length} de ${visible.length} indicadores en "${label}" (página ${currentPage}/${totalPages}).`;
      }

      // Pagination controls
      const pag = document.getElementById("pagination");
      pag.innerHTML = "";
      for (let p = 1; p <= totalPages; p++) {
        const btn = document.createElement("button");
        btn.textContent = p;
        if (p === currentPage) btn.classList.add("active");
        btn.addEventListener("click", () => { currentPage = p; render(); });
        pag.appendChild(btn);
      }

    }

    let currentPage = 1;
    let groupByExpediente = false;
    document.getElementById("group-toggle").addEventListener("click", () => {
      groupByExpediente = !groupByExpediente;
      document.getElementById("group-toggle").textContent = groupByExpediente ? "Por regla" : "Por expediente";
      currentPage = 1;
      render();
    });
    const themeBtn = document.getElementById("theme-toggle");
    const savedTheme = localStorage.getItem("theme");
    document.body.classList.toggle("dark", savedTheme === "dark");
    themeBtn.textContent = savedTheme === "dark" ? "☀️" : "🌙";
    themeBtn.addEventListener("click", () => {
      const isDark = document.body.classList.toggle("dark");
      themeBtn.textContent = isDark ? "☀️" : "🌙";
      localStorage.setItem("theme", isDark ? "dark" : "light");
    });

    for (const button of document.querySelectorAll("[data-tab-category]")) {
      button.addEventListener("click", () => {
        activeCategory = button.dataset.tabCategory;
        currentPage = 1;
        for (const tab of document.querySelectorAll("[data-tab-category]")) {
          tab.setAttribute("aria-selected", String(tab === button));
          tab.tabIndex = tab === button ? 0 : -1;
        }
        render();
      });
      button.addEventListener("keydown", event => {
        const direction = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
        if (!direction) return;
        event.preventDefault();
        const tabs = Array.from(document.querySelectorAll("[data-tab-category]"));
        const nextIndex = (tabs.indexOf(button) + direction + tabs.length) % tabs.length;
        tabs[nextIndex].focus();
        tabs[nextIndex].click();
      });
    }
    search.addEventListener("input", () => { currentPage = 1; render(); });
    for (const id of ["filter-rule", "filter-organo", "filter-proveedor", "filter-importe-min", "filter-importe-max", "sort-by"]) {
      document.getElementById(id).addEventListener("input", () => { currentPage = 1; render(); });
      document.getElementById(id).addEventListener("change", () => { currentPage = 1; render(); });
    }
    document.getElementById("sort-dir").addEventListener("click", () => {
      const btn = document.getElementById("sort-dir");
      btn.dataset.dir = btn.dataset.dir === "asc" ? "desc" : "asc";
      btn.textContent = btn.dataset.dir === "asc" ? "↑" : "↓";
      render();
    });
    document.getElementById("sort-dir").dataset.dir = "desc";
    render();
  </script>
</body>
</html>
"""


class ExportadorVisorIndicadoresRiesgoHTML:
    """Escribe un visor autónomo, sin servidor ni recursos externos."""

    def exportar(
        self,
        indicadores: list[IndicadorRiesgo],
        ruta_salida: str,
        nombre_archivo: str = "visor_revision.html",
        csv_filename: str = "indicadores_riesgo.csv",
        json_filename: str = "indicadores_riesgo.json",
    ) -> str:
        directorio = Path(ruta_salida)
        directorio.mkdir(parents=True, exist_ok=True)
        ruta = directorio / nombre_archivo
        counts = Counter(_categoria_pestana(indicador) for indicador in indicadores)
        tabs = "\n".join(
            (
                f'<button class="tab" type="button" role="tab" '
                f'data-tab-category="{category}" aria-selected="{str(index == 0).lower()}" '
                f'tabindex="{0 if index == 0 else -1}">'
                f'{label}<span class="count">{counts.get(category, 0)}</span></button>'
            )
            for index, (category, label) in enumerate(_CATEGORIES)
        )
        data = [
            {
                "rule": indicator.regla,
                "subrule": indicator.subregla,
                "status": indicator.estado,
                "tab_category": _categoria_pestana(indicator),
                "description": indicator.descripcion,
                "authority": indicator.organo,
                "supplier": indicator.proveedor,
                "period": indicator.periodo,
                "category": indicator.categoria,
                "expedientes": list(indicator.expedientes),
                "urls_origen": list(indicator.urls_origen),
                "contracts": [
                    {
                        "expediente": contract.expediente,
                        "organo": contract.organo,
                        "proveedor": contract.proveedor,
                        "adjudicatario": contract.adjudicatario,
                        "objeto": contract.objeto,
                        "fecha_adjudicacion": contract.fecha_adjudicacion,
                        "categoria": contract.categoria,
                        "codigo_procedimiento": contract.codigo_procedimiento,
                        "etiqueta_procedimiento": contract.etiqueta_procedimiento,
                        "estado_procedimiento": contract.estado_procedimiento,
                        "estado_adjudicacion": contract.estado_adjudicacion,
                        "importe_adjudicado": (
                            f"{contract.importe_adjudicado:.2f}"
                            if contract.importe_adjudicado is not None
                            else ""
                        ),
                        "valor_estimado": (
                            f"{contract.valor_estimado:.2f}"
                            if contract.valor_estimado is not None
                            else ""
                        ),
                        "moneda": contract.moneda,
                        "url_origen": contract.url_origen,
                        "versiones_usadas": [
                            version.como_dict() for version in contract.versiones
                        ],
                    }
                    for contract in indicator.contratos
                ],
                "amount": (
                    f"{indicator.importe:.2f}"
                    if indicator.importe is not None
                    else ""
                ),
                "threshold": indicator.umbral,
                "evidence": indicator.evidencia,
                "configuration": indicator.configuracion,
                "limitations": indicator.limitaciones,
            }
            for indicator in indicadores
        ]
        serialized = json.dumps(data, ensure_ascii=False)
        serialized = (
            serialized
            .replace("&", "\\u0026")
            .replace("<", "\\u003c")
            .replace(">", "\\u003e")
            .replace("\u2028", "\\u2028")
            .replace("\u2029", "\\u2029")
        )
        html = (
            _HTML
            .replace("__CSV_FILENAME__", escape(Path(csv_filename).name, quote=True))
            .replace("__JSON_FILENAME__", escape(Path(json_filename).name, quote=True))
            .replace("__TABS__", tabs)
            .replace(
                "__CATEGORIES__",
                json.dumps(_CATEGORIES, ensure_ascii=False).replace("<", "\\u003c"),
            )
            .replace("__DATA__", serialized)
        )
        ruta.write_text(html, encoding="utf-8")
        # Escribir también el fichero JSON referenciado por el visor
        ruta_json = directorio / Path(json_filename).name
        ruta_json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        logger.info("Visor HTML de indicadores exportado a %s (%s filas)", ruta, len(indicadores))
        return str(ruta)
