/* Shared by the report map and the coordinate picker. Leaflet is bundled locally. */
function campusMap(container) {
  const center = [Number(container.dataset.lat), Number(container.dataset.lng)];
  const map = L.map(container).setView(center, Number(container.dataset.zoom));
  const base = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
  });
  base.on("tileerror", () => {
    document.getElementById("tile-warning").hidden = false;
  });
  base.addTo(map);
  return { map, base };
}
