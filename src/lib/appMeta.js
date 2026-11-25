import { useEffect, useState } from "react";
import { apiFetch } from "./api";

// Which integrations the backend runs for real and which it simulates (DEMO_MODE).
// Fetched once per page load and shared by every component that asks.
let metaPromise = null;

export function getAppMeta() {
  if (!metaPromise) {
    metaPromise = apiFetch("/api/meta")
      .then((res) => (res.ok ? res.json() : null))
      .catch(() => null)
      .then((meta) => {
        if (!meta) metaPromise = null; // retry on the next call
        return meta;
      });
  }
  return metaPromise;
}

export function useAppMeta() {
  const [meta, setMeta] = useState(null);
  useEffect(() => {
    let alive = true;
    getAppMeta().then((m) => alive && setMeta(m));
    return () => {
      alive = false;
    };
  }, []);
  return meta;
}
