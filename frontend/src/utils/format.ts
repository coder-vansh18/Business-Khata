export function formatINR(value: string | number | undefined | null): string {
  const num = Number(value ?? 0);
  if (Number.isNaN(num)) return "₹0.00";
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(num);
}

export function formatIndianNumber(value: string | number | undefined | null, decimals = 2): string {
  const num = Number(value ?? 0);
  if (Number.isNaN(num)) return "0";
  return new Intl.NumberFormat("en-IN", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(num);
}

export function formatDateIN(isoDate: string | undefined | null): string {
  if (!isoDate) return "";
  const parts = isoDate.slice(0, 10).split("-");
  if (parts.length !== 3) return isoDate;
  return `${parts[2]}/${parts[1]}/${parts[0]}`;
}

export function todayISO(): string {
  const now = new Date();
  const istOffset = 5.5 * 60 * 60 * 1000;
  const ist = new Date(now.getTime() + istOffset + now.getTimezoneOffset() * 60000);
  return ist.toISOString().slice(0, 10);
}

/**
 * Exact decimal multiplication scaled to 2 decimal places (paise) to avoid JS float errors.
 */
export function multiplyDecimalToPaise(qtyStr: string, rateStr: string): number {
  const q = Math.round((parseFloat(qtyStr || "0") || 0) * 10000);
  const r = Math.round((parseFloat(rateStr || "0") || 0) * 100);
  return Math.round((q * r) / 10000);
}

export function paiseToString(paise: number): string {
  return (paise / 100).toFixed(2);
}
