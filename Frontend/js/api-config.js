// Thay link này bằng link Render bạn nhận được khi deploy Backend
const API_BASE_URL = "https://vehiclerental-api.onrender.com";

(function () {
  if (typeof window === "undefined") return;

  var override = "";
  try {
    override = localStorage.getItem("vrp_api_base") || "";
  } catch (e) {}

  var host = (window.location && window.location.hostname) || "";
  var port = (window.location && window.location.port) || "";
  var proto = (window.location && window.location.protocol) || "";

  var resolved = API_BASE_URL;
  if (override) {
    resolved = override;
  } else if (
    proto === "file:" ||
    host === "127.0.0.1" ||
    host === "localhost"
  ) {
    resolved = (port === "8000") ? "" : "http://127.0.0.1:8000";
  }

  resolved = String(resolved || "").replace(/\/+$/, "");
  window.API_BASE_URL = resolved;
  window.VRP_API_BASE = resolved;
})();
