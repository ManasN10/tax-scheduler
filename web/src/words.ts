import type { Complexity, Language } from "./api/client";

export const languages: Record<Language, string> = {
  en: "English",
  es: "Spanish",
  vi: "Vietnamese",
  zh: "Chinese",
};
export const languageName = (code: string) => languages[code as Language] ?? code;
export const complexityName: Record<Complexity, string> = { SIMPLE: "Simple", COMPLEX: "Complex" };
export const certName = { BASIC: "Basic", ADVANCED: "Advanced" } as const;
export const roleName = {
  COORDINATOR: "Coordinator",
  CHECK_IN: "Check-in",
  PREPARER: "Preparer",
} as const;
export const shiftName = {
  GREETER: "Greeter",
  PREPARER: "Preparer",
  REVIEWER: "Reviewer",
} as const;
