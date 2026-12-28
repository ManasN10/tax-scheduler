import createClient from "openapi-fetch";
import type { components, paths } from "./schema";

type Schemas = components["schemas"];
export type Clinic = Schemas["ClinicOut"];
export type Volunteer = Schemas["VolunteerOut"];
export type Shift = Schemas["ShiftOut"];
export type Appointment = Schemas["AppointmentOut"];
export type Slot = Schemas["Slot"];
export type QueueEntry = Schemas["QueueEntryOut"];
export type ScheduleResult = Schemas["ScheduleResult"];
export type Me = Schemas["Me"];
export type Role = NonNullable<Me["role"]>;
export type Complexity = Schemas["Complexity"];
export type Language = NonNullable<Schemas["AppointmentIn"]["language"]>;

export const baseUrl = import.meta.env.VITE_API_URL ?? "";
export const api = createClient<paths>({ baseUrl, credentials: "include" });

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly body: unknown,
  ) {
    const detail = (body as { detail?: unknown } | undefined)?.detail;
    super(
      typeof detail === "string" ? detail : "The clinic server didn't answer properly. Try again.",
    );
  }
}

/** Unwraps a reply, or throws what the API said went wrong. */
export async function ok<T>(
  reply: Promise<{ data?: T; error?: unknown; response: Response }>,
): Promise<T> {
  const { data, error, response } = await reply;
  if (!response.ok) throw new ApiError(response.status, error);
  return data as T;
}
