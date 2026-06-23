import { authState, clearAuth, restoreAuthSession } from "./auth.js";
import { showToast } from "./toast.js";

restoreAuthSession();

const DEFAULT_TIMEOUT = 60000;
const INTERNAL_ERROR_PATTERNS = [/internal server error/i, /500/];
let handlingUnauthorized = false;

function withTimeout(timeoutMs = DEFAULT_TIMEOUT) {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);
  return { controller, timer };
}

export function friendlyErrorMessage(message, fallback = "服务暂时异常，请稍后重试") {
  const text = String(message || "").trim();
  if (!text) return fallback;
  if (INTERNAL_ERROR_PATTERNS.some((pattern) => pattern.test(text))) return fallback;
  return text;
}

function handleUnauthorized(message) {
  const text = friendlyErrorMessage(message, "登录已失效，请重新登录");
  if (handlingUnauthorized) throw new Error(text);
  handlingUnauthorized = true;
  clearAuth();
  window.location.hash = "#/login";
  showToast(text, "error");
  window.setTimeout(() => {
    handlingUnauthorized = false;
  }, 800);
  throw new Error(text);
}

export async function api(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (!(options.body instanceof FormData) && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  if (authState.token) headers.Authorization = `Bearer ${authState.token}`;

  const { controller, timer } = withTimeout(options.timeoutMs);
  let res;
  let data = {};

  try {
    res = await fetch(`/api${path}`, {
      ...options,
      headers,
      signal: options.signal || controller.signal,
    });
    try {
      data = await res.json();
    } catch {
      data = { code: res.ok ? 0 : res.status, message: res.statusText || "请求失败", data: {} };
    }
  } catch (error) {
    window.clearTimeout(timer);
    console.error("API request failed:", path, error);
    if (error.name === "AbortError") {
      const text = "请求超时，请稍后重试";
      showToast(text, "error");
      throw new Error(text);
    }
    const text = friendlyErrorMessage(error.message, "网络异常，请检查连接后重试");
    showToast(text, "error");
    throw new Error(text);
  }

  window.clearTimeout(timer);

  if (res.status === 401) {
    handleUnauthorized(data.detail || data.message);
  }

  if (!res.ok && typeof data.code === "undefined") {
    console.error("API error response:", path, res.status, data);
    const text = friendlyErrorMessage(data.message || res.statusText);
    showToast(text, "error");
    throw new Error(text);
  }

  if (data.code && data.code !== 0) {
    const text = friendlyErrorMessage(data.message, "操作失败");
    data.message = text;
    showToast(text, "error");
  }

  return data;
}
