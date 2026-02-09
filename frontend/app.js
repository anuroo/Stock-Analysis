const API = "";

const qs = (id) => document.getElementById(id);

const setMessage = (el, message, isError = false) => {
  if (!el) return;
  el.textContent = message;
  el.style.color = isError ? "#f87171" : "#9aa6b2";
};

const saveToken = (token) => localStorage.setItem("jwt", token);
const getToken = () => localStorage.getItem("jwt");
const clearToken = () => localStorage.removeItem("jwt");

const signupForm = qs("signupForm");
if (signupForm) {
  signupForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const message = qs("signupMessage");
    setMessage(message, "Creating account...");

    const payload = {
      username: qs("signupUsername").value,
      email: qs("signupEmail").value,
      password: qs("signupPassword").value,
    };

    try {
      const res = await fetch(`${API}/api/signup`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      if (!res.ok) {
        const data = await res.json();
        throw new Error(data.detail || "Signup failed");
      }

      setMessage(message, "Account created. Redirecting to login...");
      setTimeout(() => (window.location.href = "/login.html"), 800);
    } catch (err) {
      setMessage(message, err.message, true);
    }
  });
}

const loginForm = qs("loginForm");
if (loginForm) {
  loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const message = qs("loginMessage");
    setMessage(message, "Signing in...");

    const payload = {
      identifier: qs("loginIdentifier").value,
      password: qs("loginPassword").value,
    };

    try {
      const res = await fetch(`${API}/api/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      if (!res.ok) {
        const data = await res.json();
        throw new Error(data.detail || "Login failed");
      }

      const data = await res.json();
      saveToken(data.access_token);
      setMessage(message, "Success. Redirecting...");
      setTimeout(() => (window.location.href = "/dashboard.html"), 600);
    } catch (err) {
      setMessage(message, err.message, true);
    }
  });
}

const formatPct = (value) => {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "-";
  }
  return `${Number(value).toFixed(2)}%`;
};

const formatNum = (value) => {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "-";
  }
  return Number(value).toFixed(2);
};

const formatTimestamp = (isoString) => {
  if (!isoString) return "-";
  const dt = new Date(isoString);
  if (Number.isNaN(dt.getTime())) return isoString;
  const dd = String(dt.getDate()).padStart(2, "0");
  const months = [
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
  ];
  const mon = months[dt.getMonth()];
  const yyyy = dt.getFullYear();
  const hh = String(dt.getHours()).padStart(2, "0");
  const min = String(dt.getMinutes()).padStart(2, "0");
  const ss = String(dt.getSeconds()).padStart(2, "0");
  return `${dd} ${mon} ${yyyy}, ${hh}:${min}:${ss}`;
};

const dashboardRoot = qs("dashboardRoot");
if (dashboardRoot) {
  const logoutBtn = qs("logoutBtn");
  const stockOutperformingOnly = qs("stockOutperformingOnly");
  const stockSectorFilter = qs("stockSectorFilter");
  const stockTableBody = qs("stockTableBody");
  const sectorWiseFilter = qs("sectorWiseFilter");
  const sectorTopStocksBody = qs("sectorTopStocksBody");
  const sectorOutperformingBody = qs("sectorOutperformingBody");
  let stockData = [];
  let sectorData = [];

  logoutBtn?.addEventListener("click", () => {
    clearToken();
    window.location.href = "/login.html";
  });

  const token = getToken();
  if (!token) {
    window.location.href = "/login.html";
  } else {
    const populateSectorFilter = () => {
      const sectors = new Set(sectorData.map((s) => s.sector));
      stockData.forEach((s) => sectors.add(s.sector || "Unknown"));
      const options = ["All", ...Array.from(sectors).filter(Boolean).sort()];
      stockSectorFilter.innerHTML = "";
      options.forEach((sector) => {
        const option = document.createElement("option");
        option.value = sector;
        option.textContent = sector;
        stockSectorFilter.appendChild(option);
      });
    };

    const populateSectorWiseFilter = () => {
      const sectors = new Set(sectorData.map((s) => s.sector));
      stockData.forEach((s) => sectors.add(s.sector || "Unknown"));
      const options = Array.from(sectors).filter(Boolean).sort();
      sectorWiseFilter.innerHTML = "";
      options.forEach((sector) => {
        const option = document.createElement("option");
        option.value = sector;
        option.textContent = sector;
        sectorWiseFilter.appendChild(option);
      });
    };

    const renderSectorWise = () => {
      const selected = sectorWiseFilter?.value;
      const sectorStocks = stockData
        .filter((s) => (selected ? s.sector === selected : true))
        .sort((a, b) => (b.relative_performance || 0) - (a.relative_performance || 0));

      const topStocks = sectorStocks.slice(0, 10);
      sectorTopStocksBody.innerHTML = "";
      topStocks.forEach((stock) => {
        const tr = document.createElement("tr");
        if (stock.outperforming) tr.classList.add("outperforming");
        tr.innerHTML = `
          <td>${stock.stock}</td>
          <td>${formatPct(stock.relative_performance)}</td>
          <td>${formatNum(stock.stock_rsi)}</td>
          <td>
            <span class="status-pill ${stock.outperforming ? "outperforming" : ""}">
              ${stock.outperforming ? "Outperforming" : "Not Outperforming"}
            </span>
          </td>
        `;
        sectorTopStocksBody.appendChild(tr);
      });

      const outperforming = sectorStocks.filter((s) => s.outperforming);
      sectorOutperformingBody.innerHTML = "";
      outperforming.slice(0, 10).forEach((stock) => {
        const tr = document.createElement("tr");
        tr.innerHTML = `
          <td>${stock.stock}</td>
          <td>${formatPct(stock.relative_performance)}</td>
          <td>${formatNum(stock.stock_rsi)}</td>
        `;
        sectorOutperformingBody.appendChild(tr);
      });
    };

    const renderStocks = () => {
      const showOnly = stockOutperformingOnly?.checked;
      const sector = stockSectorFilter?.value;
      const filtered = stockData.filter((stock) => {
        if (showOnly && !stock.outperforming) return false;
        if (sector && sector !== "All" && stock.sector !== sector) return false;
        return true;
      });

      stockTableBody.innerHTML = "";
      filtered.forEach((stock) => {
        const tr = document.createElement("tr");
        if (stock.outperforming) tr.classList.add("outperforming");
        tr.innerHTML = `
          <td>${stock.stock}</td>
          <td>${stock.sector}</td>
          <td>${formatPct(stock.relative_performance)}</td>
          <td>${formatNum(stock.stock_rsi)}</td>
          <td>${formatNum(stock.nifty_rsi)}</td>
          <td>
            <span class="status-pill ${stock.outperforming ? "outperforming" : ""}">
              ${stock.outperforming ? "Outperforming" : "Not Outperforming"}
            </span>
          </td>
        `;
        stockTableBody.appendChild(tr);
      });
    };

    const loadDashboard = async () => {
      try {
        const [dashboardRes, metaRes, stocksRes, sectorsRes] = await Promise.all([
          fetch(`${API}/api/dashboard`, {
            headers: { Authorization: `Bearer ${token}` },
          }),
          fetch(`${API}/api/metadata`),
          fetch(`${API}/api/stocks`, {
            headers: { Authorization: `Bearer ${token}` },
          }),
          fetch(`${API}/api/sectors`, {
            headers: { Authorization: `Bearer ${token}` },
          }),
        ]);

        if (dashboardRes.status === 401 || stocksRes.status === 401 || sectorsRes.status === 401) {
          clearToken();
          window.location.href = "/login.html";
          return;
        }

        const dashboard = await dashboardRes.json();
        const metadata = await metaRes.json();
        const stocks = await stocksRes.json();
        const sectors = await sectorsRes.json();

        qs("welcomeText").textContent = dashboard.message;
        qs("lastUpdated").textContent = `Last Updated on ${formatTimestamp(metadata.last_updated_utc)}`;

        const cards = qs("cardGrid");
        cards.innerHTML = "";
        dashboard.cards.forEach((card) => {
          const div = document.createElement("div");
          div.className = "card";
          div.innerHTML = `<h3>${card.title}</h3><p class="badge">${card.value}</p>`;
          cards.appendChild(div);
        });

        stockData = stocks.stocks || [];
        sectorData = sectors.sectors || [];
        populateSectorFilter();
        populateSectorWiseFilter();
        renderStocks();
        renderSectorWise();
      } catch (err) {
        qs("welcomeText").textContent = "Failed to load dashboard";
      }
    };

    stockOutperformingOnly?.addEventListener("change", renderStocks);
    stockSectorFilter?.addEventListener("change", renderStocks);
    sectorWiseFilter?.addEventListener("change", renderSectorWise);
    loadDashboard();
  }
}
