import { useEffect } from "react";
import { fetchUserProfile } from "features/user/queries";
import { useUserStore } from "store/user.store";

// The native launcher installs a normal JWT session before React starts.
export const useFirebase = () => {
  const setUser = useUserStore((state) => state.setUser);
  useEffect(() => {
    let active = true;
    fetchUserProfile().then((user) => {
      if (active) setUser(user);
    }).catch(() => {});
    return () => { active = false; };
  }, [setUser]);
};
