/* Leaflet + OpenStreetMap renderer (loaded exclusively on CampusBus route/map pages) */
document.addEventListener("DOMContentLoaded", function () {
  if (typeof L === "undefined") {
    return;
  }

  const singleEl = document.getElementById("route-map");
  if (singleEl) {
    const raw = singleEl.getAttribute("data-points");
    if (raw) {
      const points = JSON.parse(raw);
      if (points.length >= 2) {
        const map = L.map("route-map");
        L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
          maxZoom: 18,
          attribution: "&copy; OpenStreetMap contributors",
        }).addTo(map);

        const latlngs = [];
        points.forEach(function (pt, idx) {
          const ll = [pt.lat, pt.lng];
          latlngs.push(ll);
          const label = idx === 0 ? "Start: " + pt.name : idx === points.length - 1 ? "End: " + pt.name : pt.name;
          L.marker(ll).addTo(map).bindPopup("<strong>" + label + "</strong>" + (pt.time ? "<br>Departs: " + pt.time : ""));
        });

        L.polyline(latlngs, { color: "#1d4ed8", weight: 4, dashArray: "6, 6" }).addTo(map);
        map.fitBounds(latlngs, { padding: [28, 28] });
      }
    }
  }

  const allEl = document.getElementById("all-routes-map");
  if (allEl) {
    const rawRoutes = allEl.getAttribute("data-routes");
    if (rawRoutes) {
      const routes = JSON.parse(rawRoutes);
      const map = L.map("all-routes-map").setView([8.5241, 76.9366], 12);
      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 18,
        attribution: "&copy; OpenStreetMap contributors",
      }).addTo(map);

      const colors = ["#1d4ed8", "#0f766e", "#b45309", "#7c3aed"];
      const allBounds = [];

      routes.forEach(function (route, rIdx) {
        const color = colors[rIdx % colors.length];
        const latlngs = route.points.map(function (p) {
          allBounds.push([p.lat, p.lng]);
          return [p.lat, p.lng];
        });
        L.polyline(latlngs, { color: color, weight: 4 }).addTo(map).bindPopup(
          "<strong>" + route.route_name + "</strong><br>" + route.bus_name + " (" + route.category + ")"
        );
        route.points.forEach(function (p) {
          L.circleMarker([p.lat, p.lng], { radius: 5, color: color, fillOpacity: 0.9 })
            .addTo(map)
            .bindPopup(p.name);
        });
      });

      if (allBounds.length > 0) {
        map.fitBounds(allBounds, { padding: [25, 25] });
      }
    }
  }
});
