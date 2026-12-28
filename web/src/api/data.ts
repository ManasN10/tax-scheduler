import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { api, baseUrl, ok } from "./client";

export const useMe = () =>
  useQuery({ queryKey: ["me"], queryFn: () => ok(api.GET("/session")), staleTime: Infinity });

export const useClinic = () =>
  useQuery({ queryKey: ["clinic"], queryFn: () => ok(api.GET("/clinic")) });

export const useShifts = () =>
  useQuery({ queryKey: ["schedule"], queryFn: () => ok(api.GET("/shifts")) });

export const useQueue = () =>
  useQuery({ queryKey: ["queue"], queryFn: () => ok(api.GET("/queue")) });

export const useAppointments = (start?: string, end?: string) =>
  useQuery({
    queryKey: ["booking", start, end],
    enabled: Boolean(start && end),
    queryFn: () =>
      ok(api.GET("/appointments", { params: { query: { start: start ?? "", end: end ?? "" } } })),
  });

/** Keeps every screen current. Events only say what went stale, so a reconnect refetches all. */
export function useLiveUpdates(signedIn: boolean): boolean {
  const cache = useQueryClient();
  const [live, setLive] = useState(true);
  useEffect(() => {
    if (!signedIn) return;
    const source = new EventSource(`${baseUrl}/events`, { withCredentials: true });
    source.addEventListener("ready", () => {
      setLive(true);
      void cache.invalidateQueries();
    });
    source.onerror = () => setLive(false);
    const topics = { queue: ["queue", "clinic"], booking: ["booking"], schedule: ["schedule"] };
    for (const [topic, keys] of Object.entries(topics))
      source.addEventListener(topic, () => {
        for (const key of keys) void cache.invalidateQueries({ queryKey: [key] });
      });
    return () => source.close();
  }, [signedIn, cache]);
  return live;
}
