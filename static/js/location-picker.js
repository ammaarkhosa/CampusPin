function startPicker() {
  const container = document.getElementById("picker");
  if (!container) return;
  if (!window.L) {
    document.getElementById("picker-state").textContent = "Map unavailable. Enter coordinates below.";
    return;
  }
  const { map } = campusMap(container);
  const latitude = document.getElementById("latitude");
  const longitude = document.getElementById("longitude");
  let preview;

  function updatePreview(center) {
    const lat = latitude.valueAsNumber;
    const lng = longitude.valueAsNumber;
    if (!Number.isFinite(lat) || !Number.isFinite(lng) || Math.abs(lat) > 90 || Math.abs(lng) > 180) {
      if (preview) preview.remove();
      preview = null;
      return;
    }
    const position = [lat, lng];
    if (preview) preview.setLatLng(position);
    else preview = L.marker(position, { alt: "Selected issue location" }).addTo(map);
    if (center) map.panTo(position, { animate: false });
  }
  map.on("click", event => {
    const point = event.latlng.wrap();
    latitude.value = point.lat.toFixed(6);
    longitude.value = point.lng.toFixed(6);
    updatePreview(false);
  });
  for (const field of [latitude, longitude]) {
    field.addEventListener("input", () => updatePreview(true));
  }
  updatePreview(true);
}
startPicker();
