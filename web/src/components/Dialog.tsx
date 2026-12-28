import { useEffect, useId, useRef, type ReactNode } from "react";

/** A native modal: the browser keeps focus inside, closes on Escape and gives focus back. */
export function Dialog(props: { title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  const title = useId();
  useEffect(() => {
    const dialog = ref.current;
    dialog?.showModal();
    return () => dialog?.close();
  }, []);
  return (
    <dialog ref={ref} aria-labelledby={title} onClose={props.onClose}>
      <header>
        <h2 id={title}>{props.title}</h2>
        <button type="button" className="quiet" onClick={() => ref.current?.close()}>
          Close
        </button>
      </header>
      {props.children}
    </dialog>
  );
}
