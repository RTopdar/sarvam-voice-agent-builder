// Hook that returns a value only once it has stopped changing for the given delay, so requests are not sent on every keystroke.
import { useEffect, useState } from "react";

/** Returns `value` once it has stopped changing for `delayMs`. The timer restarts on every change. */
export function useDebouncedValue<T>(value: T, delayMs: number): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setDebounced(value), delayMs);
    return () => clearTimeout(t);
  }, [value, delayMs]);
  return debounced;
}
