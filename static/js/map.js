/* Each popup node receives text, including strings supplied by a report author. */
function reportPopup(report, detailPath) {
  const popup = document.createElement("article");
  popup.className = "popup-info";
  const title = document.createElement("h3");
  title.textContent = report.title;
  popup.append(title);
  for (const [label, key] of [["Location", "location_label"], ["Category", "category"],
                               ["Status", "status"], ["Priority", "priority"]]) {
    const line = document.createElement("div");
    line.textContent = label + ": " + report[key];
    popup.append(line);
  }
  const description = document.createElement("p");
  description.textContent = report.description;
  const link = document.createElement("a");
  link.href = detailPath.replace(/0$/, String(report.id));
  link.textContent = "View report";
  popup.append(description, link);
  return popup;
}

async function loadReports() {
  const container = document.getElementById("report-map");
  if (!container) return;
  const state = document.getElementById("map-state");
  if (!window.L) {
    state.textContent = "Map unavailable. Open the filtered list to view your reports.";
    return;
  }
  const panel = container.closest(".map-panel");
  const { map, base } = campusMap(container);
  const points = L.layerGroup().addTo(map);
  L.control.layers({ "Street map": base }, { "Reported issues": points }, { collapsed: false }).addTo(map);
  const filters = new URLSearchParams(new FormData(document.querySelector(".filters")));
  try {
    const response = await fetch(panel.dataset.endpoint + "?" + filters);
    if (!response.ok) throw new Error("Request failed");
    const { reports } = await response.json();
    const bounds = [];
    let focused;
    for (const report of reports) {
      if (!Number.isSafeInteger(report.id) || report.id <= 0) continue;
      const position = [report.latitude, report.longitude];
      const marker = L.marker(position, { title: report.title, alt: report.title }).addTo(points);
      marker.bindPopup(reportPopup(report, panel.dataset.detail));
      bounds.push(position);
      if (report.id === Number(panel.dataset.focus)) focused = marker;
    }
    if (focused) {
      map.setView(focused.getLatLng(), 16);
      focused.openPopup();
    } else if (bounds.length > 1) {
      map.fitBounds(bounds, { padding: [40, 40], maxZoom: 16 });
    } else if (bounds.length === 1) {
      map.setView(bounds[0], 16);
    }
    state.textContent = bounds.length ? bounds.length + (bounds.length === 1 ? " report" : " reports") : "No matching reports.";
  } catch {
    state.textContent = "Report locations could not load. ";
    const retry = document.createElement("a");
    retry.href = location.href;
    retry.textContent = "Retry";
    state.append(retry);
  }
}
loadReports();
