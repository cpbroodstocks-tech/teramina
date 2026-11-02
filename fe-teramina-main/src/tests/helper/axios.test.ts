import { AxiosError, type AxiosInstance, type AxiosResponse, type InternalAxiosRequestConfig } from "axios";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { getAuth, signOut } from "firebase/auth";

vi.mock("firebase/auth", () => ({ getAuth: vi.fn(), signOut: vi.fn().mockResolvedValue(undefined) }));

const refreshPath = "/user/verify-with-refresh-token";
const renewed = { token: "new-access", refresh_token: "new-refresh" };
const saveTokens = (access = "expired-access", refresh = "valid-refresh") => {
  localStorage.setItem("authentication", JSON.stringify(access));
  localStorage.setItem("refresh_token", JSON.stringify(refresh));
};
const response = (config: InternalAxiosRequestConfig, data: unknown = { ok: true }): AxiosResponse => ({
  config, data, status: 200, statusText: "OK", headers: {},
});
const failure = (config: InternalAxiosRequestConfig, status: number) => new AxiosError("Request failed", "ERR_BAD_RESPONSE", config,
  undefined, { ...response(config), status });
const deferred = <T,>() => {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => { resolve = done; });
  return { promise, resolve };
};
const refreshJwt = (sid = "session-a", user = "user-a", jti = "first", token_type = "refresh") => {
  const payload = btoa(JSON.stringify({ sid, data: { id: user }, jti, token_type })).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  return `header.${payload}.signature`;
};
const sharedRefreshLock = () => {
  let tail = Promise.resolve();
  const request = vi.fn((_name: string, callback: () => Promise<unknown>) => {
    const operation = tail.then(callback);
    tail = operation.then(() => undefined, () => undefined);
    return operation;
  });
  vi.stubGlobal("navigator", { locks: { request } });
  return request;
};

describe("Axios authentication interceptor", () => {
  let client: AxiosInstance;

  beforeEach(async () => {
    vi.stubEnv("VITE_DEV_TOKEN", "");
    localStorage.clear();
    saveTokens();
    vi.mocked(getAuth).mockReset();
    vi.mocked(signOut).mockReset().mockResolvedValue(undefined);
    vi.resetModules();
    client = (await import("helper/axios")).axios;
  });

  afterEach(() => {
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
  });

  it("sends the refresh credential through the real interceptors and replays with the new access token", async () => {
    const calls: Array<[string | undefined, unknown]> = [];
    client.defaults.adapter = async (config) => {
      calls.push([config.url, config.headers.Authorization]);
      if (config.url === refreshPath) return response(config, { payload: renewed });
      if (config.headers.Authorization === "Bearer expired-access") throw failure(config, 401);
      return response(config);
    };
    await expect(client.get("/farm/list-farm")).resolves.toEqual({ ok: true });
    expect(calls).toEqual([
      ["/farm/list-farm", "Bearer expired-access"],
      [refreshPath, "Bearer valid-refresh"],
      ["/farm/list-farm", "Bearer new-access"],
    ]);
    expect(JSON.parse(localStorage.getItem("refresh_token")!)).toBe("new-refresh");
  });

  it("shares one renewal across simultaneous 401s and a late old-token failure", async () => {
    const releaseRefresh = deferred<void>();
    const releaseLate = deferred<void>();
    let refreshCalls = 0;
    let oldCalls = 0;
    client.defaults.adapter = async (config) => {
      if (config.url === refreshPath) {
        refreshCalls += 1;
        await releaseRefresh.promise;
        return response(config, { payload: renewed });
      }
      if (config.headers.Authorization === "Bearer expired-access") {
        oldCalls += 1;
        if (config.url === "/late") await releaseLate.promise;
        throw failure(config, 401);
      }
      return response(config);
    };
    const first = client.get("/first");
    const second = client.get("/second");
    const late = client.get("/late");
    await vi.waitFor(() => expect(oldCalls).toBe(3));
    await vi.waitFor(() => expect(refreshCalls).toBeGreaterThan(0));
    releaseRefresh.resolve();
    await Promise.all([first, second]);
    releaseLate.resolve();
    await late;
    expect(refreshCalls).toBe(1);
  });

  it("retries the original request at most once", async () => {
    let refreshCalls = 0;
    let originalCalls = 0;
    client.defaults.adapter = async (config) => {
      if (config.url === refreshPath) {
        refreshCalls += 1;
        return response(config, { payload: renewed });
      }
      originalCalls += 1;
      throw failure(config, 401);
    };
    await expect(client.get("/farm/list-farm")).rejects.toMatchObject({ response: { status: 401 } });
    expect(refreshCalls).toBe(1);
    expect(originalCalls).toBe(2);
  });

  it.each(["rejects", "hangs"])("rejects invalid renewal and clears credentials even when Firebase signOut %s", async (mode) => {
    if (mode === "rejects") vi.mocked(signOut).mockRejectedValue(new Error("Firebase unavailable"));
    else vi.mocked(signOut).mockReturnValue(new Promise(() => {}));
    let refreshCalls = 0;
    client.defaults.adapter = async (config) => {
      if (config.url === refreshPath) {
        refreshCalls += 1;
        // Bound the broken implementation's recursion so the regression fails promptly.
        throw failure(config, refreshCalls > 1 ? 400 : 401);
      }
      throw failure(config, 401);
    };
    const result = client.get("/farm/list-farm").then(() => "resolved", () => "rejected");
    await expect(Promise.race([result, new Promise((resolve) => setTimeout(() => resolve("hung"), 100))])).resolves.toBe("rejected");
    expect(refreshCalls).toBe(1);
    expect(localStorage.getItem("authentication")).toBeNull();
    expect(localStorage.getItem("refresh_token")).toBeNull();
    expect(signOut).toHaveBeenCalledTimes(1);
  });

  it("does not send a missing refresh credential", async () => {
    localStorage.removeItem("refresh_token");
    const calls: string[] = [];
    client.defaults.adapter = async (config) => {
      calls.push(config.url!);
      throw failure(config, config.url === refreshPath ? 400 : 401);
    };
    await expect(client.get("/farm/list-farm")).rejects.toMatchObject({ response: { status: 401 } });
    expect(calls).toEqual(["/farm/list-farm"]);
    expect(localStorage.getItem("authentication")).toBeNull();
  });

  it("does not renew with a leftover refresh token after logout", async () => {
    localStorage.removeItem("authentication");
    const calls: string[] = [];
    client.defaults.adapter = async (config) => {
      calls.push(config.url!);
      throw failure(config, 401);
    };
    await expect(client.get("/farm/list-farm")).rejects.toMatchObject({ response: { status: 401 } });
    expect(calls).toEqual(["/farm/list-farm"]);
    expect(localStorage.getItem("authentication")).toBeNull();
    expect(localStorage.getItem("refresh_token")).toBeNull();
  });

  it.each([{}, { token: "new-access" }, { token: 42, refresh_token: "new-refresh" }, { token: "", refresh_token: "new-refresh" }])(
    "rejects malformed renewal payload %j without replacing credentials", async (payload) => {
      client.defaults.adapter = async (config) => {
        if (config.url === refreshPath) return response(config, { payload });
        throw failure(config, 401);
      };
      await expect(client.get("/farm/list-farm")).rejects.toThrow("Invalid session renewal response");
      expect(JSON.parse(localStorage.getItem("authentication")!)).toBe("expired-access");
      expect(JSON.parse(localStorage.getItem("refresh_token")!)).toBe("valid-refresh");
      expect(signOut).not.toHaveBeenCalled();
    }
  );

  it.each(["getAuth", "signOut"])("clears credentials when Firebase %s throws synchronously", async (method) => {
    const unavailable = () => { throw new Error("Firebase unavailable"); };
    if (method === "getAuth") vi.mocked(getAuth).mockImplementation(unavailable);
    else vi.mocked(signOut).mockImplementation(unavailable);
    client.defaults.adapter = async (config) => { throw failure(config, 401); };
    await expect(client.get("/farm/list-farm")).rejects.toMatchObject({ response: { status: 401 } });
    expect(localStorage.getItem("authentication")).toBeNull();
    expect(localStorage.getItem("refresh_token")).toBeNull();
  });

  it("does not renew an old request against a newly signed-in account", async () => {
    const release = deferred<void>();
    let started = false;
    const calls: string[] = [];
    client.defaults.adapter = async (config) => {
      calls.push(config.url!);
      started = true;
      await release.promise;
      throw failure(config, 401);
    };
    const rejected = expect(client.get("/farm/list-farm")).rejects.toMatchObject({ response: { status: 401 } });
    await vi.waitFor(() => expect(started).toBe(true));
    saveTokens("other-access", "other-refresh");
    release.resolve();
    await rejected;
    expect(calls).toEqual(["/farm/list-farm"]);
    expect(JSON.parse(localStorage.getItem("authentication")!)).toBe("other-access");
    expect(signOut).not.toHaveBeenCalled();
  });

  it.each([0, 500, 503])("retains credentials after temporary renewal failure %s and permits a subsequent attempt", async (status) => {
    let refreshCalls = 0;
    client.defaults.adapter = async (config) => {
      if (config.url === refreshPath) {
        refreshCalls += 1;
        if (refreshCalls > 1) return response(config, { payload: renewed });
        if (status) throw failure(config, status);
        throw new AxiosError("offline", "ERR_NETWORK", config);
      }
      if (config.headers.Authorization === "Bearer expired-access") throw failure(config, 401);
      return response(config);
    };
    await expect(client.get("/farm/list-farm")).rejects.toBeInstanceOf(Error);
    expect(JSON.parse(localStorage.getItem("authentication")!)).toBe("expired-access");
    expect(JSON.parse(localStorage.getItem("refresh_token")!)).toBe("valid-refresh");
    expect(signOut).not.toHaveBeenCalled();
    await expect(client.get("/farm/list-farm")).resolves.toEqual({ ok: true });
    expect(refreshCalls).toBe(2);
  });

  it.each(["success", "unauthorized"])("does not alter a switched account after late renewal %s", async (outcome) => {
    const release = deferred<void>();
    let started = false;
    let originalCalls = 0;
    client.defaults.adapter = async (config) => {
      if (config.url === refreshPath) {
        started = true;
        await release.promise;
        if (outcome === "unauthorized") throw failure(config, 401);
        return response(config, { payload: renewed });
      }
      originalCalls += 1;
      throw failure(config, 401);
    };
    const pending = client.get("/farm/list-farm");
    const rejected = expect(pending).rejects.toBeInstanceOf(Error);
    await vi.waitFor(() => expect(started).toBe(true));
    saveTokens("other-access", "other-refresh");
    release.resolve();
    await rejected;
    expect(JSON.parse(localStorage.getItem("authentication")!)).toBe("other-access");
    expect(JSON.parse(localStorage.getItem("refresh_token")!)).toBe("other-refresh");
    expect(originalCalls).toBe(1);
    expect(signOut).not.toHaveBeenCalled();
  });

  it("does not resurrect credentials after logout during renewal", async () => {
    const release = deferred<void>();
    let started = false;
    client.defaults.adapter = async (config) => {
      if (config.url === refreshPath) {
        started = true;
        await release.promise;
        return response(config, { payload: renewed });
      }
      throw failure(config, 401);
    };
    const pending = client.get("/farm/list-farm");
    const rejected = expect(pending).rejects.toBeInstanceOf(Error);
    await vi.waitFor(() => expect(started).toBe(true));
    localStorage.removeItem("authentication");
    release.resolve();
    await rejected;
    expect(localStorage.getItem("authentication")).toBeNull();
    expect(JSON.parse(localStorage.getItem("refresh_token")!)).toBe("valid-refresh");
    expect(signOut).not.toHaveBeenCalled();
  });

  it("coordinates two tab instances through a shared lock and reuses one rotated pair", async () => {
    const lock = sharedRefreshLock();
    const oldAccess = refreshJwt("session-a", "user-a", "first", "access");
    saveTokens(oldAccess, refreshJwt());
    vi.resetModules();
    const otherTab = (await import("helper/axios")).axios;
    const release = deferred<void>();
    const pair = { token: refreshJwt("session-a", "user-a", "rotated", "access"), refresh_token: refreshJwt("session-a", "user-a", "rotated") };
    let refreshCalls = 0;
    let originalCalls = 0;
    const replayHeaders: unknown[] = [];
    client.defaults.adapter = otherTab.defaults.adapter = async (config) => {
      if (config.url === refreshPath) {
        refreshCalls += 1;
        if (refreshCalls > 1) throw failure(config, 401);
        expect(config.headers.Authorization).toBe(`Bearer ${refreshJwt()}`);
        await release.promise;
        return response(config, { payload: pair });
      }
      if (config.headers.Authorization === `Bearer ${oldAccess}`) {
        originalCalls += 1;
        throw failure(config, 401);
      }
      replayHeaders.push(config.headers.Authorization);
      return response(config);
    };
    const requests = Promise.allSettled([client.get("/first"), otherTab.get("/second")]);
    await vi.waitFor(() => expect(originalCalls).toBe(2));
    release.resolve();
    const results = await requests;
    expect(results.map((result) => result.status)).toEqual(["fulfilled", "fulfilled"]);
    expect(results).toEqual([{ status: "fulfilled", value: { ok: true } }, { status: "fulfilled", value: { ok: true } }]);
    expect(refreshCalls).toBe(1);
    expect(replayHeaders).toEqual([`Bearer ${pair.token}`, `Bearer ${pair.token}`]);
    expect(lock).toHaveBeenCalledTimes(2);
    expect(lock.mock.calls.every(([name]) => name === "teramina-session-refresh")).toBe(true);
    expect(signOut).not.toHaveBeenCalled();
  });

  it("rejects a partially written pair containing another account's access token", async () => {
    const lock = sharedRefreshLock();
    const release = deferred<void>();
    const blocker = lock("teramina-session-refresh", () => release.promise);
    saveTokens(refreshJwt("session-a", "user-a", "first", "access"), refreshJwt());
    client.defaults.adapter = async (config) => { throw failure(config, 401); };
    const rejected = expect(client.get("/farm/list-farm")).rejects.toThrow("Session changed before renewal");
    await vi.waitFor(() => expect(lock).toHaveBeenCalledTimes(2));
    const otherAccess = refreshJwt("session-b", "user-b", "first", "access");
    localStorage.setItem("authentication", JSON.stringify(otherAccess));
    release.resolve();
    await blocker;
    await rejected;
    expect(JSON.parse(localStorage.getItem("authentication")!)).toBe(otherAccess);
    expect(JSON.parse(localStorage.getItem("refresh_token")!)).toBe(refreshJwt());
    expect(signOut).not.toHaveBeenCalled();
  });

  it.each([false, true])("does not renew an initially mixed pair, including when repaired while queued: %s", async (queued) => {
    const lock = sharedRefreshLock();
    const release = deferred<void>();
    const blocker = queued ? lock("teramina-session-refresh", () => release.promise) : Promise.resolve();
    const otherAccess = refreshJwt("session-b", "user-b", "first", "access");
    saveTokens(otherAccess, refreshJwt());
    const calls: string[] = [];
    client.defaults.adapter = async (config) => {
      calls.push(config.url!);
      throw failure(config, 401);
    };
    const rejected = expect(client.get("/farm/list-farm")).rejects.toThrow("Session credentials do not match");
    if (queued) {
      await vi.waitFor(() => expect(lock).toHaveBeenCalledTimes(2));
      saveTokens(refreshJwt("session-a", "user-a", "second", "access"), refreshJwt("session-a", "user-a", "second"));
      release.resolve();
    }
    await blocker;
    await rejected;
    expect(calls).toEqual(["/farm/list-farm"]);
    expect(JSON.parse(localStorage.getItem("authentication")!)).toBe(queued ? refreshJwt("session-a", "user-a", "second", "access") : otherAccess);
    expect(JSON.parse(localStorage.getItem("refresh_token")!)).toBe(queued ? refreshJwt("session-a", "user-a", "second") : refreshJwt());
    expect(signOut).not.toHaveBeenCalled();
  });

  it.each([
    refreshJwt("session-b"), refreshJwt("session-a", "user-b"), refreshJwt("", "user-a"),
    refreshJwt("session-a", "user-a", "second", "access"), "malformed", "header.invalid%%.signature",
  ])("does not reuse a changed or invalid session while waiting for the lock: %s", async (otherRefresh) => {
    const lock = sharedRefreshLock();
    const release = deferred<void>();
    const blocker = lock("teramina-session-refresh", () => release.promise);
    saveTokens("expired-access", refreshJwt());
    let calls = 0;
    client.defaults.adapter = async (config) => {
      calls += 1;
      throw failure(config, 401);
    };
    const rejected = expect(client.get("/farm/list-farm")).rejects.toThrow("Session changed before renewal");
    await vi.waitFor(() => expect(lock).toHaveBeenCalledTimes(2));
    const currentAccess = refreshJwt("session-a", otherRefresh === refreshJwt("session-a", "user-b") ? "user-b" : "user-a", "second", "access");
    saveTokens(currentAccess, otherRefresh);
    release.resolve();
    await blocker;
    await rejected;
    expect(calls).toBe(1);
    expect(JSON.parse(localStorage.getItem("authentication")!)).toBe(currentAccess);
    expect(JSON.parse(localStorage.getItem("refresh_token")!)).toBe(otherRefresh);
    expect(signOut).not.toHaveBeenCalled();
  });

  it.each(["reject", "throw"])("preserves credentials when the refresh lock fails to %s", async (mode) => {
    const request = vi.fn(() => {
      if (mode === "throw") throw new Error("Lock unavailable");
      return Promise.reject(new Error("Lock unavailable"));
    });
    vi.stubGlobal("navigator", { locks: { request } });
    client.defaults.adapter = async (config) => { throw failure(config, 401); };
    await expect(client.get("/farm/list-farm")).rejects.toThrow("Lock unavailable");
    expect(JSON.parse(localStorage.getItem("authentication")!)).toBe("expired-access");
    expect(JSON.parse(localStorage.getItem("refresh_token")!)).toBe("valid-refresh");
    expect(signOut).not.toHaveBeenCalled();
  });

  it("releases the lock after a temporary refresh failure so another tab can renew", async () => {
    const lock = sharedRefreshLock();
    saveTokens("expired-access", refreshJwt());
    vi.resetModules();
    const otherTab = (await import("helper/axios")).axios;
    let refreshCalls = 0;
    client.defaults.adapter = otherTab.defaults.adapter = async (config) => {
      if (config.url === refreshPath) {
        refreshCalls += 1;
        if (refreshCalls === 1) throw failure(config, 503);
        return response(config, { payload: { token: "new-access", refresh_token: refreshJwt("session-a", "user-a", "second") } });
      }
      if (config.headers.Authorization === "Bearer expired-access") throw failure(config, 401);
      return response(config);
    };
    await expect(client.get("/first")).rejects.toMatchObject({ response: { status: 503 } });
    await expect(otherTab.get("/second")).resolves.toEqual({ ok: true });
    expect(refreshCalls).toBe(2);
    expect(lock).toHaveBeenCalledTimes(2);
    expect(signOut).not.toHaveBeenCalled();
  });
});
