// Money, price-unit and duration formatting. Prices are kept as decimal strings and converted with BigInt, never through floats.
import type { PriceUnit } from "../types/api";

/** Human unit per stored per-unit price: tokens -> per 1M, STT seconds -> per minute, TTS chars -> per 1,000. */
/** Display label per price unit. `factor` multiplies a stored per-unit price into that label's unit (e.g. per 1M tokens, per minute). */
export const UNIT_INFO: Record<PriceUnit, { factor: bigint; label: string }> = {
  token_in: { factor: 1_000_000n, label: "₹ / 1M tokens" },
  token_cached: { factor: 1_000_000n, label: "₹ / 1M tokens" },
  token_out: { factor: 1_000_000n, label: "₹ / 1M tokens" },
  stt_second: { factor: 60n, label: "₹ / min" },
  tts_char: { factor: 1_000n, label: "₹ / 1,000 chars" },
};
export const MAX_PER_UNIT = 1000; // mirrors InrPerUnit le=1000 in src/vap/schemas/price.py
export const PER_UNIT_SCALE = 8; // inr_per_unit is Numeric(18, 8)

const DECIMAL_RE = /^\d+(\.\d+)?$/; // user input only
/** True for a plain non-negative decimal. Signs, exponents and thousands separators are rejected. */
export const isDecimal = (s: string) => DECIMAL_RE.test(s.trim());

const pow10 = (k: number) => 10n ** BigInt(k);
// Decimal strings are handled as BigInt digits plus a scale so nothing passes through floats.
// The API may serialise small decimals in exponent form (e.g. "2.5E-7"), so that is accepted too.
function parse(s: string): { n: bigint; scale: number } {
  const [mantissa = "0", exp = "0"] = s.trim().toLowerCase().split("e");
  const [i = "0", f = ""] = mantissa.split(".");
  const e = Number(exp);
  const scale = f.length - e;
  return scale >= 0 ? { n: BigInt(i + f), scale } : { n: BigInt(i + f) * pow10(-scale), scale: 0 };
}
function show(n: bigint, scale: number): string {
  const d = n.toString().padStart(scale + 1, "0");
  const out = scale ? `${d.slice(0, -scale)}.${d.slice(-scale)}` : d;
  return out.includes(".") ? out.replace(/\.?0+$/, "") : out;
}
/** Divide, rounding half up. */
const divRound = (a: bigint, b: bigint) => (2n * a + b) / (2n * b);

/** Stored per-unit decimal string -> exact human-unit decimal string (e.g. "0.00000025" -> "0.25"). */
export function toHuman(perUnit: string, unit: PriceUnit): string {
  const { n, scale } = parse(perUnit);
  return show(n * UNIT_INFO[unit].factor, scale);
}

/** Human-unit decimal string -> per-unit decimal string at the stored scale (e.g. "0.25" -> "0.00000025"). */
export function toPerUnit(human: string, unit: PriceUnit): string {
  const { n, scale } = parse(human);
  const q = divRound(n * pow10(PER_UNIT_SCALE), pow10(scale) * UNIT_INFO[unit].factor);
  return show(q, PER_UNIT_SCALE);
}

/** Why a human-unit input cannot be stored faithfully (or at all), else null. */
/** Why a human-unit value cannot be stored faithfully, or null when it can. */
export function perUnitIssue(human: string, unit: PriceUnit): string | null {
  if (!isDecimal(human)) return "Enter a non-negative number";
  const per = toPerUnit(human, unit);
  if (parse(human).n > 0n && parse(per).n === 0n) return "Too small: rounds to zero at 8 decimal places per unit";
  if (Number(per) > MAX_PER_UNIT) return "Per-unit price must be at most 1000";
  // Per-minute prices are divided by 60 and inherently rounded, so only exact (power of ten) units are checked.
  const exact = UNIT_INFO[unit].factor !== 60n;
  const { n, scale } = parse(human);
  if (exact && toHuman(per, unit) !== show(n, scale)) return "Too precise: stored with 8 decimal places";
  return null;
}

/** "₹x" with up to 2 decimals trimmed; "<₹0.01" for a tiny non-zero value. */
export function formatInr(decimal: string): string {
  const { n, scale } = parse(decimal);
  const cents = scale <= 2 ? n * pow10(2 - scale) : divRound(n, pow10(scale - 2));
  if (n > 0n && cents === 0n) return "<₹0.01";
  return `₹${show(cents, 2)}`;
}

/** Price per token (decimal string, INR) -> "₹x" per 1M tokens. */
export function perMillion(perToken: string | undefined): string {
  return perToken === undefined ? "-" : formatInr(toHuman(perToken, "token_in"));
}

/** Rupees for a ledger amount; null means some usage row has no price, so we say so instead of showing 0. */
/** Formats a ledger amount in rupees to four decimals. A null amount means a usage row had no price. */
export const inr = (v: string | null) => (v === null ? "price unknown" : `₹${Number(v).toFixed(4)}`);
/** Milliseconds rounded to a whole number, or `empty` text when there is no value. */
export const formatMs = (v: number | null | undefined, empty = "-") => (v == null ? empty : `${Math.round(v)} ms`);
/** Milliseconds shown as seconds with one decimal place. */
export const seconds = (v: number | null) => (v === null ? "-" : `${(v / 1000).toFixed(1)} s`);
