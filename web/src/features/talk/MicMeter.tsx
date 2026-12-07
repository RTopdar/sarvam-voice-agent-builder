// Microphone level bar. It reads its value from an external store, so level updates do not re-render the talk page.
import { LinearProgress } from "@mui/material";
import { useSyncExternalStore } from "react";

/** Mic level lives outside React state so ~12 updates a second re-render only the meter. */
export function createLevelStore() {
  let value = 0;
  const subs = new Set<() => void>();
  return {
    get: () => value,
    set(v: number) {
      value = v;
      subs.forEach((f) => f());
    },
    subscribe(f: () => void) {
      subs.add(f);
      return () => void subs.delete(f);
    },
  };
}
export type LevelStore = ReturnType<typeof createLevelStore>;

/** Level bar that shows the store's value while the call is live, and zero otherwise. */
export function MicMeter({ store, active }: { store: LevelStore; active: boolean }) {
  const level = useSyncExternalStore(store.subscribe, store.get);
  return <LinearProgress variant="determinate" value={active ? level * 100 : 0} aria-label="Microphone level" sx={{ height: 8, borderRadius: 4 }} />;
}
