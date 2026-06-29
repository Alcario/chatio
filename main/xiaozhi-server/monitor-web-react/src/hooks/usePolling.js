import { useEffect, useRef } from "react";

export function usePolling(callback, interval = 2000) {
  const callbackRef = useRef(callback);

  useEffect(() => {
    callbackRef.current = callback;
  }, [callback]);

  useEffect(() => {
    let timer;
    let cancelled = false;

    const run = async () => {
      if (!document.hidden && !cancelled) {
        await callbackRef.current();
      }
    };

    const schedule = () => {
      clearInterval(timer);
      timer = setInterval(run, interval);
    };

    run();
    schedule();
    document.addEventListener("visibilitychange", run);

    return () => {
      cancelled = true;
      clearInterval(timer);
      document.removeEventListener("visibilitychange", run);
    };
  }, [interval]);
}
