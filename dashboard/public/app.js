// Formatting helpers
const formatPct = (value) => {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "-";
  }
  return `${value.toFixed(2)}%`;
};

const formatNum = (value) => {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "-";
  }
  return value.toFixed(2);
};

// Central in-memory state
const state = {
  sectors: [],
  stocks: [],
  sectorSortBy: "relative_performance",
  sectorSortDir: "desc",
};

// Cached DOM lookups
const elements = {
  totalSectors: document.getElementById("totalSectors"),
  outperformingSectors: document.getElementById("outperformingSectors"),
  totalStocks: document.getElementById("totalStocks"),
  outperformingStocks: document.getElementById("outperformingStocks"),
  sectorTable: document.getElementById("sectorTable"),
  stockTable: document.getElementById("stockTable"),
  sectorSort: document.getElementById("sectorSort"),
  sectorSortDir: document.getElementById("sectorSortDir"),
  stockOutperformingOnly: document.getElementById("stockOutperformingOnly"),
  stockSectorFilter: document.getElementById("stockSectorFilter"),
};

// API fetch wrapper
const fetchJson = async (url) => {
  const res = await fetch(url);
  if (!res.ok) {
    throw new Error(`Failed to load ${url}`);
  }
  return res.json();
};

// Load summary + tables, then render UI
const loadData = async () => {
  const [summary, sectors, stocks] = await Promise.all([
    fetchJson("/api/summary"),
    fetchJson("/api/sectors"),
    fetchJson("/api/stocks"),
  ]);

  state.sectors = sectors.sectors || [];
  state.stocks = stocks.stocks || [];

  elements.totalSectors.textContent = summary.total_sectors || 0;
  elements.outperformingSectors.textContent = summary.outperforming_sectors || 0;
  elements.totalStocks.textContent = summary.total_stocks || 0;
  elements.outperformingStocks.textContent = summary.outperforming_stocks || 0;

  populateSectorFilter();
  renderSectors();
  renderStocks();
  renderCharts();
};

// Fill sector filter options from stock list
const populateSectorFilter = () => {
  const sectors = new Set(state.stocks.map((s) => s.sector || "Unknown"));
  const options = ["All", ...Array.from(sectors).sort()];

  elements.stockSectorFilter.innerHTML = "";
  options.forEach((sector) => {
    const option = document.createElement("option");
    option.value = sector;
    option.textContent = sector;
    elements.stockSectorFilter.appendChild(option);
  });
};

// Generic sorter with asc/desc toggle
const sortData = (data, key, dir) => {
  const sorted = [...data].sort((a, b) => {
    const av = a[key] ?? -Infinity;
    const bv = b[key] ?? -Infinity;
    return av - bv;
  });
  return dir === "asc" ? sorted : sorted.reverse();
};

// Render sector table
const renderSectors = () => {
  const rows = sortData(state.sectors, state.sectorSortBy, state.sectorSortDir)
    .map((sector) => {
      const tr = document.createElement("tr");
      if (sector.outperforming) tr.classList.add("outperforming");
      tr.innerHTML = `
        <td>${sector.sector}</td>
        <td>${formatPct(sector.relative_performance)}</td>
        <td>${formatNum(sector.sector_rsi)}</td>
        <td>${formatNum(sector.nifty_rsi)}</td>
        <td class="status">${sector.outperforming ? "Outperforming" : "Not Outperforming"}</td>
      `;
      return tr;
    });

  elements.sectorTable.innerHTML = "";
  rows.forEach((row) => elements.sectorTable.appendChild(row));
};

// Render stock table with filters
const renderStocks = () => {
  const showOnly = elements.stockOutperformingOnly.checked;
  const sectorFilter = elements.stockSectorFilter.value;

  const filtered = state.stocks.filter((stock) => {
    if (showOnly && !stock.outperforming) return false;
    if (sectorFilter && sectorFilter !== "All" && stock.sector !== sectorFilter) {
      return false;
    }
    return true;
  });

  const rows = filtered.map((stock) => {
    const tr = document.createElement("tr");
    if (stock.outperforming) tr.classList.add("outperforming");
    tr.innerHTML = `
      <td>${stock.stock}</td>
      <td>${stock.sector}</td>
      <td>${formatPct(stock.relative_performance)}</td>
      <td>${formatNum(stock.stock_rsi)}</td>
      <td>${formatNum(stock.nifty_rsi)}</td>
      <td class="status">${stock.outperforming ? "Outperforming" : "Not Outperforming"}</td>
    `;
    return tr;
  });

  elements.stockTable.innerHTML = "";
  rows.forEach((row) => elements.stockTable.appendChild(row));
};

let sectorChart;
let topStocksChart;
let sectorCountChart;

// Render charts (destroy + recreate for clean refresh)
const renderCharts = () => {
  const sectorLabels = state.sectors.map((s) => s.sector);
  const sectorPerf = state.sectors.map((s) => s.relative_performance || 0);

  if (sectorChart) sectorChart.destroy();
  sectorChart = new Chart(document.getElementById("sectorChart"), {
    type: "bar",
    data: {
      labels: sectorLabels,
      datasets: [
        {
          label: "Rel Perf (6M)",
          data: sectorPerf,
          backgroundColor: sectorPerf.map((v) => (v > 0 ? "#29d391" : "#2c3e50")),
          borderRadius: 6,
        },
      ],
    },
    options: {
      responsive: true,
      plugins: {
        legend: { display: false },
        tooltip: { callbacks: { label: (ctx) => `${ctx.raw.toFixed(2)}%` } },
      },
      scales: {
        x: { ticks: { color: "#9aa3b2" }, grid: { display: false } },
        y: { ticks: { color: "#9aa3b2" }, grid: { color: "rgba(148,163,184,0.12)" } },
      },
    },
  });

  const topStocks = state.stocks
    .filter((s) => s.outperforming)
    .sort((a, b) => (b.relative_performance || 0) - (a.relative_performance || 0))
    .slice(0, 20);

  if (topStocksChart) topStocksChart.destroy();
  topStocksChart = new Chart(document.getElementById("topStocksChart"), {
    type: "bar",
    data: {
      labels: topStocks.map((s) => s.stock),
      datasets: [
        {
          label: "Rel Perf (6M)",
          data: topStocks.map((s) => s.relative_performance || 0),
          backgroundColor: "#29d391",
          borderRadius: 6,
        },
      ],
    },
    options: {
      responsive: true,
      plugins: {
        legend: { display: false },
        tooltip: { callbacks: { label: (ctx) => `${ctx.raw.toFixed(2)}%` } },
      },
      scales: {
        x: { ticks: { color: "#9aa3b2", maxRotation: 70, minRotation: 40 } },
        y: { ticks: { color: "#9aa3b2" }, grid: { color: "rgba(148,163,184,0.12)" } },
      },
    },
  });

  const sectorCounts = state.stocks.reduce((acc, stock) => {
    if (!stock.outperforming) return acc;
    acc[stock.sector] = (acc[stock.sector] || 0) + 1;
    return acc;
  }, {});

  const countPairs = Object.entries(sectorCounts).sort((a, b) => b[1] - a[1]);

  if (sectorCountChart) sectorCountChart.destroy();
  sectorCountChart = new Chart(document.getElementById("sectorCountChart"), {
    type: "bar",
    data: {
      labels: countPairs.map(([sector]) => sector),
      datasets: [
        {
          label: "Outperforming stocks",
          data: countPairs.map(([, count]) => count),
          backgroundColor: "#2c3e50",
          borderRadius: 6,
        },
      ],
    },
    options: {
      responsive: true,
      plugins: { legend: { display: false } },
      scales: {
        x: { ticks: { color: "#9aa3b2" }, grid: { display: false } },
        y: { ticks: { color: "#9aa3b2" }, grid: { color: "rgba(148,163,184,0.12)" } },
      },
    },
  });
};

// Wire up handlers and boot the app
const init = () => {
  elements.sectorSort.addEventListener("change", (event) => {
    state.sectorSortBy = event.target.value;
    renderSectors();
  });

  elements.sectorSortDir.addEventListener("click", () => {
    state.sectorSortDir = state.sectorSortDir === "asc" ? "desc" : "asc";
    elements.sectorSortDir.textContent = state.sectorSortDir === "asc" ? "Asc" : "Desc";
    renderSectors();
  });

  elements.stockOutperformingOnly.addEventListener("change", renderStocks);
  elements.stockSectorFilter.addEventListener("change", renderStocks);

  loadData().catch((err) => {
    console.error(err);
    document.body.innerHTML = `<p style="color:#e6eaf0;padding:40px;">Failed to load data. Check the server and data files.</p>`;
  });
};

init();
