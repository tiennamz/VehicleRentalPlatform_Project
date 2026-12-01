(function () {
  if (typeof window === "undefined") return;
  if (window.VRP_API_BASE !== undefined && window.VRP_API_BASE !== null) return;

  var override = "";
  try {
    override = localStorage.getItem("vrp_api_base") || "";
  } catch (e) {}
  if (override) {
    window.VRP_API_BASE = override.replace(/\/+$/, "");
    return;
  }

  var host = (window.location && window.location.hostname) || "";
  var port = (window.location && window.location.port) || "";
  var proto = (window.location && window.location.protocol) || "";

  // Chạy local Live Server (5500/3000/file://): trỏ về Backend local cổng 8000
  if (
    proto === "file:" ||
    ((host === "127.0.0.1" || host === "localhost") && port !== "8000")
  ) {
    window.VRP_API_BASE = "http://127.0.0.1:8000";
    return;
  }

  // Khi deploy lên Vercel (hoặc chạy chung domain): dùng prefix /api
  window.VRP_API_BASE = "/api";
})();
