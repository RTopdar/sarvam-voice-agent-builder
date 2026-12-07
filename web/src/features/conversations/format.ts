/** Rupees for a ledger amount; null means some usage row has no price, so we say so instead of showing 0. */
export const inr = (v: string | null) => (v === null ? "price unknown" : `₹${Number(v).toFixed(4)}`);
export const msOrDash = (v: number | null) => (v === null ? "-" : `${v} ms`);
export const seconds = (v: number | null) => (v === null ? "-" : `${(v / 1000).toFixed(1)} s`);
