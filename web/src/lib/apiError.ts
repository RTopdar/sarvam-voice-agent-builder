import type { FieldPath, FieldValues, UseFormSetError } from "react-hook-form";

type Detail = string | { loc?: (string | number)[]; msg?: string }[] | undefined;
const parse = (e: unknown) => {
  const x = e as { status?: number | string; data?: { detail?: Detail } } | undefined;
  return { status: x?.status, detail: x?.data?.detail };
};

/** Human message for any RTK Query error (FastAPI `detail` string or first 422 item). */
export function errorMessage(e: unknown, fallback = "Request failed"): string {
  const { detail } = parse(e);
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
