import { act, renderHook, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { useFirebase } from "hooks/useFirebase";
import { useUserStore } from "store/user.store";

const authState = vi.hoisted(() => ({
  notify: null as null | ((user: null) => Promise<void>),
  unsubscribe: vi.fn(),
}));

vi.mock("firebase/auth", () => ({
  getAuth: vi.fn(),
  onAuthStateChanged: vi.fn((_auth, notify) => {
    authState.notify = notify;
    return authState.unsubscribe;
  }),
}));
vi.mock("libraries/firebase", () => ({ initializeTeraminaFirebase: vi.fn().mockResolvedValue({}) }));
vi.mock("hooks/useFCM", () => ({ useFCM: vi.fn() }));
vi.mock("react-router-dom", () => ({ useNavigate: () => vi.fn() }));
vi.mock("features/user/queries", () => ({ fetchUserProfile: vi.fn(), verifyFirebaseUser: vi.fn() }));

afterEach(() => {
  localStorage.clear();
  authState.notify = null;
});

describe("Firebase session lifecycle", () => {
  it("forgets both application credentials when Firebase reports a signed-out user", async () => {
    localStorage.setItem("authentication", JSON.stringify("access-token"));
    localStorage.setItem("refresh_token", JSON.stringify("refresh-token"));
    useUserStore.getState().setUser({ name: "Farmer", email: "farmer@example.com", phone: "", picture: "" });
    const { unmount } = renderHook(() => useFirebase());
    await waitFor(() => expect(authState.notify).not.toBeNull());

    await act(async () => { await authState.notify!(null); });

    expect(localStorage.getItem("authentication")).toBeNull();
    expect(localStorage.getItem("refresh_token")).toBeNull();
    expect(useUserStore.getState().user).toEqual({});
    unmount();
    expect(authState.unsubscribe).toHaveBeenCalledTimes(1);
  });
});
