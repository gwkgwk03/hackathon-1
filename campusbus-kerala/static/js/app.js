/* CampusBus Kerala interactive navigation, demo-fill, and Leaflet OpenStreetMap rendering */
document.addEventListener("DOMContentLoaded", function () {
  // Mobile navbar toggle
  const toggleBtn = document.getElementById("nav-toggle-btn");
  const navCollapse = document.getElementById("nav-collapse");
  if (toggleBtn && navCollapse) {
    toggleBtn.addEventListener("click", function () {
      const expanded = toggleBtn.getAttribute("aria-expanded") === "true";
      toggleBtn.setAttribute("aria-expanded", String(!expanded));
      navCollapse.classList.toggle("open");
    });
  }

  // Demo admin quick-fill
  document.querySelectorAll("[data-demo-email]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const emailEl = document.getElementById("admin-email");
      const pwEl = document.getElementById("admin-password");
      if (emailEl && pwEl) {
        emailEl.value = btn.getAttribute("data-demo-email") || "";
        pwEl.value = btn.getAttribute("data-demo-password") || "";
      }
    });
  });

  if (typeof L === "undefined") {
    return;
  }

  // Single route map
  const singleMapEl = document.getElementById("route-map");
  if (singleMapEl) {
    const raw = singleMapEl.getAttribute("data-points");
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
          const prefix = idx === 0 ? "Start: " : idx === points.length - 1 ? "Destination: " : "Stop: ";
          L.marker(ll).addTo(map).bindPopup("<strong>" + prefix + pt.name + "</strong>" + (pt.time ? "<br>Scheduled: " + pt.time : ""));
        });
        L.polyline(latlngs, { color: "#1d4ed8", weight: 4, dashArray: "6, 6" }).addTo(map);
        map.fitBounds(latlngs, { padding: [26, 26] });
      }
    }
  }

  // Overview map of all mapped routes
  const allMapEl = document.getElementById("all-routes-map");
  if (allMapEl) {
    const rawRoutes = allMapEl.getAttribute("data-routes");
    if (rawRoutes) {
      const routes = JSON.parse(rawRoutes);
      const map = L.map("all-routes-map").setView([8.5241, 76.9366], 12);
      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 18,
        attribution: "&copy; OpenStreetMap contributors",
      }).addTo(map);

      const colors = ["#1d4ed8", "#0f766e", "#b45309", "#7c3aed"];
      const allBounds = [];

      routes.forEach(function (route, idx) {
        const color = colors[idx % colors.length];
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
        map.fitBounds(allBounds, { padding: [24, 24] });
      }
    }
  }
});
