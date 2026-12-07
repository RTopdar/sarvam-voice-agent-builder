// Turns RTK Query and form errors into messages a user can read, and maps server validation errors onto form fields.
import type { FieldPath, FieldValues, UseFormSetError } from "react-hook-form";

type Detail = string | { loc?: (string | number)[]; msg?: string }[] | undefined;
type Envelope = { code?: string; message?: string; request_id?: string };
const parse = (e: unknown) => {
  const x = e as { status?: number | string; data?: { detail?: Detail; error?: Envelope } } | undefined;
  return { status: x?.status, detail: x?.data?.detail, envelope: x?.data?.error };
};

/** Shown when the request never reached the server, or the server failed in a generic way. */
export const UNREACHABLE = "The server is unreachable or busy. Please try again in a moment.";

/** HTTP status of an RTK Query error, or undefined for network failures. */
export const errorStatus = (e: unknown): number | undefined => {
  const { status } = parse(e);
  return typeof status === "number" ? status : undefined;
};

/** Human message for any RTK Query error (FastAPI `detail` string or first 422 item). */
export function errorMessage(e: unknown, fallback = "Request failed"): string {
  const { status, detail, envelope } = parse(e);
  const ref = envelope?.request_id ? ` (ref ${envelope.request_id})` : "";
  const network = status === "FETCH_ERROR" || status === "TIMEOUT_ERROR";
  // Specific 5xx messages (e.g. "Tokenizer unavailable") stay; generic server/DB failures get the friendly text.
  const generic = envelope?.code === "internal_error" || envelope?.code === "service_unavailable" || typeof detail !== "string";
  if (network || (typeof status === "number" && status >= 500 && generic)) return UNREACHABLE + ref;
  if (envelope?.message) return envelope.message + ref;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail[0]?.msg) return detail[0].msg;
  return fallback;
}

/**
 * Put server 409/422 errors on form fields. Returns a message for anything that
 * could not be attached to a known field (show it in an Alert), else null.
 */
export function applyServerError<T extends FieldValues>(
  e: unknown,
  setError: UseFormSetError<T>,
  isField: (path: string) => boolean,
  conflictField?: FieldPath<T>,
): string | null {
  const { status, detail } = parse(e);
  if (status === 409 && conflictField && typeof detail === "string") {
    setError(conflictField, { type: "server", message: detail });
    return null;
  }
  if (status === 422 && Array.isArray(detail)) {
    const rest: string[] = [];
    for (const d of detail) {
      const path = (d.loc ?? []).filter((p) => p !== "body").join(".");
      if (isField(path)) setError(path as FieldPath<T>, { type: "server", message: d.msg });
      else rest.push(d.msg ?? "Invalid input");
    }
    return rest.length ? rest.join("; ") : null;
  }
  return errorMessage(e);
}
