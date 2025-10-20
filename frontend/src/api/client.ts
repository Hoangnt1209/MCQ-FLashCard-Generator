import axios from "axios";

const sanitizeBaseUrl = (value: string) => value.replace(/\/+$/, "");

const isPrivateIpv4 = (host: string): boolean => {
  if (!/^\d+\.\d+\.\d+\.\d+$/.test(host)) {
    return false;
  }
  const [a, b] = host.split(".").map((segment) => Number.parseInt(segment, 10));
  if (Number.isNaN(a) || Number.isNaN(b)) return false;
  if (a === 10 || a === 127) return true;
  if (a === 192 && b === 168) return true;
  if (a === 172 && b >= 16 && b <= 31) return true;
  return false;
};

const resolveBaseUrl = (): string => {
  const explicit = import.meta.env.VITE_API_BASE_URL;
  if (typeof explicit === "string" && explicit.trim().length > 0) {
    return sanitizeBaseUrl(explicit.trim());
  }

  if (typeof window !== "undefined") {
    const { protocol, hostname, origin } = window.location;
    const normalizedProtocol = protocol === "https:" ? "https" : "http";
    const normalizedOrigin = sanitizeBaseUrl(origin);
    const hostLower = hostname.toLowerCase();
    const localLikeHosts = new Set(["localhost", "127.0.0.1", "0.0.0.0", "[::1]"]);

    if (localLikeHosts.has(hostLower) || isPrivateIpv4(hostLower)) {
      return `${normalizedProtocol}://${hostname}:8000`;
    }

    const tunnelSuffixes = [".pinggy.link", ".free.pinggy.link", ".ngrok-free.app", ".ngrok.app"];
    if (tunnelSuffixes.some((suffix) => hostLower.endsWith(suffix))) {
      return `${normalizedOrigin}/api`;
    }

    return normalizedOrigin;
  }

  return "http://127.0.0.1:8000";
};

const API_BASE_URL = resolveBaseUrl();

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
});

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.data?.detail) {
      return Promise.reject(new Error(error.response.data.detail));
    }
    return Promise.reject(error);
  },
);

export const buildUrl = (...segments: string[]) => segments.join("");
