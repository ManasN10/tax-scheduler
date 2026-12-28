import { useCallback, useState, type ReactNode } from "react";

export type Message = { tone: "good" | "bad"; body: ReactNode } | null;

/** Both regions stay on the page, so screen readers notice when text arrives. */
export function Notice({ message }: { message: Message }) {
  return (
    <div className="notices">
      <div role="status" className={message?.tone === "good" ? "notice good" : ""}>
        {message?.tone === "good" && message.body}
      </div>
      <div role="alert" className={message?.tone === "bad" ? "notice bad" : ""}>
        {message?.tone === "bad" && message.body}
      </div>
    </div>
  );
}

export function useNotice() {
  const [message, setMessage] = useState<Message>(null);
  const good = useCallback((body: ReactNode) => setMessage({ tone: "good", body }), []);
  const bad = useCallback(
    (problem: unknown) =>
      setMessage({
        tone: "bad",
        body: problem instanceof Error ? problem.message : (problem as ReactNode),
      }),
    [],
  );
  return { message, good, bad };
}
