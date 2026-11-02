import axios from "axios";
import { getAuth, signOut } from "firebase/auth";
import { useLocalStorage as getLocalStorage } from "hooks/useLocalStorage";
import { useToastStore } from "store/toast.store";

const getEndpoint = () => {
  const endpoint = import.meta.env.VITE_ENDPOINT;
  if (typeof window === "undefined" || !endpoint) return endpoint;

  try {
    const url = new URL(endpoint);
    if (url.hostname === window.location.hostname && url.port === "8000" && window.location.protocol === "http:") {
      url.protocol = "http:";
      return url.toString().replace(/\/$/, "");
    }
  } catch {
    return endpoint;
  }

  return endpoint;
};

const AXIOS = axios.create({
  withCredentials: true,
  baseURL: getEndpoint(),
  headers: {
    "Content-Type": "application/json",
  }
});

const DEV_TOKEN = import.meta.env.DEV ? import.meta.env.VITE_DEV_TOKEN : undefined;
let refreshFlight = null;

const getSession = () => {
  const { get } = getLocalStorage();
  return { token: get("authentication"), refresh_token: get("refresh_token") };
};
const sameSession = (left, right) => left?.token === right?.token && left?.refresh_token === right?.refresh_token;
const isCurrentSession = (session) => sameSession(session, getSession());
const validToken = (token) => typeof token === "string" && token.trim().length > 0;
const hasRefreshLock = () => typeof navigator !== "undefined" && typeof navigator.locks?.request === "function";
const tokenClaims = (token, purpose) => {
  try {
    const parts = token.split(".");
    if (parts.length !== 3 || !/^[A-Za-z0-9_-]+$/.test(parts[1])) return null;
    const payload = parts[1].replace(/-/g, "+").replace(/_/g, "/");
    const claims = JSON.parse(atob(payload.padEnd(Math.ceil(payload.length / 4) * 4, "=")));
    return claims.token_type === purpose && validToken(claims.data?.id) ? claims : null;
  } catch {
    return null;
  }
};
const sameRefreshIdentity = (left, right) => {
  // Unverified claims only identify continuity; the server still authenticates every request.
  const previous = tokenClaims(left.refresh_token, "refresh");
  const current = tokenClaims(right.refresh_token, "refresh");
  const access = tokenClaims(right.token, "access");
  return previous && current && access && validToken(previous.sid) && previous.sid === current.sid
    && previous.data.id === current.data.id && access.data.id === current.data.id;
};

const endSession = (session) => {
  if (!isCurrentSession(session)) return;
  const { removeItem } = getLocalStorage();
  removeItem("authentication");
  removeItem("refresh_token");
  // Local cleanup and request rejection must not depend on Firebase availability.
  try {
    Promise.resolve(signOut(getAuth())).catch(() => {});
  } catch {
    // Firebase may be unavailable before initialization has completed.
  }
  window.location.href = "/";
};

const renewSession = (session) => {
  const flight = { session, promise: null };
  const renew = async () => {
    const access = tokenClaims(session.token, "access");
    const refresh = tokenClaims(session.refresh_token, "refresh");
    if (access && refresh && access.data.id !== refresh.data.id) throw new Error("Session credentials do not match");
    const current = getSession();
    if (!sameSession(session, current)) {
      if (hasRefreshLock() && sameRefreshIdentity(session, current)) return current;
      throw new Error("Session changed before renewal");
    }
    try {
      const data = await AXIOS.get("/user/verify-with-refresh-token", {
        _refreshRequest: true,
        headers: { Authorization: `Bearer ${session.refresh_token}` },
      });
      const tokens = data?.payload;
      if (!validToken(tokens?.token) || !validToken(tokens?.refresh_token)) throw new Error("Invalid session renewal response");
      if (!isCurrentSession(session)) throw new Error("Session changed during renewal");
      const { set } = getLocalStorage();
      set("authentication", tokens.token);
      set("refresh_token", tokens.refresh_token);
      return tokens;
    } catch (error) {
      if ([401, 403].includes(error.response?.status)) endSession(session);
      throw error;
    }
  };
  // Without Web Locks, renewal remains single-flight within this tab only.
  const renewal = hasRefreshLock() ? navigator.locks.request("teramina-session-refresh", renew) : renew();
  flight.promise = renewal.catch((error) => {
    if (refreshFlight === flight) refreshFlight = null;
    throw error;
  });
  // Retain a successful flight so a late 401 from the old token can reuse it.
  refreshFlight = flight;
  return flight;
};

AXIOS.interceptors.request.use(
  (config) => {
    if (config._refreshRequest) return config;
    if (config._retry && !isCurrentSession(config._authSession)) throw new Error("Session changed before request replay");
    if (!config._retry) config._authSession = getSession();
    const token = DEV_TOKEN || config._authSession.token;
    if (token) {
      config.headers["Authorization"] = "Bearer " + token;
    }
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
)

AXIOS.interceptors.response.use(
  (response) => response.data,
  async (error) => {
    const originalRequest = error.config;
    const showToast = useToastStore.getState().setToast;

    // No response at all — network failure or timeout
    if (!error.response) {
      showToast({ open: true, variant: "error", text: "Network error. Please check your connection." });
      return Promise.reject(error);
    }

    const { status } = error.response;

    if (status === 401 && originalRequest && !originalRequest._retry && !originalRequest._refreshRequest) {
      originalRequest._retry = true;
      const session = originalRequest._authSession;
      let flight = refreshFlight;
      if (!flight || !sameSession(flight.session, session)) {
        if (!isCurrentSession(session) && !hasRefreshLock()) return Promise.reject(error);
        if (!validToken(session?.token) || !validToken(session?.refresh_token)) {
          endSession(session);
          return Promise.reject(error);
        }
        flight = renewSession(session);
      }
      const tokens = await flight.promise;
      if (!isCurrentSession(tokens)) return Promise.reject(error);
      originalRequest._authSession = tokens;
      return AXIOS(originalRequest);
    }

    if (status === 401) return Promise.reject(error);

    if (status === 429) {
      showToast({ open: true, variant: "info", text: "Too many requests. Please wait a moment and try again." });
      return Promise.reject(error);
    }

    if (status >= 500) {
      showToast({ open: true, variant: "error", text: "Something went wrong on the server. Please try again later." });
      return Promise.reject(error);
    }

    return Promise.reject(error);
  }
);


export { AXIOS as axios, getEndpoint }
