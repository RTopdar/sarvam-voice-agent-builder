/** Price per token (decimal string, INR) -> "₹x" per 1M tokens, up to 2 decimals, trimmed. */
export function perMillion(perToken: string | undefined): string {
  if (perToken === undefined) return "-";
  // shortcut: Number is fine for display (<= 2 decimals); never summed, upgrade to a decimal lib if totals are added.
  const n = Number(perToken) * 1_000_000;
  if (n > 0 && n < 0.005) return "<₹0.01";
  return `₹${n.toFixed(2).replace(/\.?0+$/, "")}`;
}
