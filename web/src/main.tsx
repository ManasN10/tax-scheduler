import "@fontsource-variable/public-sans/index.css";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, NavLink, Route, Routes } from "react-router";
import { ApiError } from "./api/client";
import { useLiveUpdates, useMe } from "./api/data";
import { For } from "./components/SignIn";
import { CheckIn } from "./pages/CheckIn";
import { Home } from "./pages/Home";
import { Preparer } from "./pages/Preparer";
import { Week } from "./pages/Week";
import "./style.css";
import { roleName } from "./words";

const queries = new QueryClient({
  defaultOptions: {
    queries: { retry: (count, e) => count < 3 && !(e instanceof ApiError && e.status < 500) },
  },
});

function App() {
  const me = useMe().data;
  const live = useLiveUpdates(Boolean(me?.role));
  return (
    <>
      <a className="skip" href="#content">
        Skip to content
      </a>
      <header className="top">
        <NavLink to="/" className="brand">
          Tax Site Scheduler
        </NavLink>
        <nav aria-label="Screens">
          <NavLink to="/week">Week</NavLink>
          <NavLink to="/check-in">Check-in</NavLink>
          <NavLink to="/preparer">Preparer</NavLink>
        </nav>
        <p>
          {me?.role && `${me.display_name ?? roleName[me.role]}. `}
          {live ? "All data is made up." : "Reconnecting to the clinic."}
        </p>
      </header>
      <main id="content" tabIndex={-1}>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route
            path="/week"
            element={
              <For roles={["COORDINATOR"]}>
                <Week />
              </For>
            }
          />
          <Route
            path="/check-in"
            element={
              <For roles={["CHECK_IN", "COORDINATOR"]}>
                <CheckIn />
              </For>
            }
          />
          <Route
            path="/preparer"
            element={
              <For roles={["PREPARER"]}>
                <Preparer />
              </For>
            }
          />
        </Routes>
      </main>
    </>
  );
}

const root = document.getElementById("root");
if (root)
  createRoot(root).render(
    <StrictMode>
      <QueryClientProvider client={queries}>
        <BrowserRouter>
          <App />
        </BrowserRouter>
      </QueryClientProvider>
    </StrictMode>,
  );
