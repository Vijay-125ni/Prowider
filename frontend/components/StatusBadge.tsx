import React from "react";

const STYLES: Record<string, string> = {
  allocated: "bg-[#EEF2EC] text-[#2F5238] border-[#CBD8C6]",
  active: "bg-[#EEF2EC] text-[#2F5238] border-[#CBD8C6]",
  approved: "bg-[#EEF2EC] text-[#2F5238] border-[#CBD8C6]",
  succeeded: "bg-[#EEF2EC] text-[#2F5238] border-[#CBD8C6]",
  processed: "bg-[#EEF2EC] text-[#2F5238] border-[#CBD8C6]",
  delivered: "bg-[#EEF2EC] text-[#2F5238] border-[#CBD8C6]",
  mandatory: "bg-sand-soft text-charcoal border-sand-deep/50",
  optional: "bg-slate-100 text-taupe border-slate-300",
  pending: "bg-[#F6F0E2] text-[#6B5427] border-[#DFCFAF]",
  pending_payment: "bg-[#F6F0E2] text-[#6B5427] border-[#DFCFAF]",
  failed: "bg-[#F8ECEB] text-[#8F2D27] border-[#E4C5C2]",
  payment_failed: "bg-[#F8ECEB] text-[#8F2D27] border-[#E4C5C2]",
  rejected: "bg-[#F8ECEB] text-[#8F2D27] border-[#E4C5C2]",
  inactive: "bg-slate-100 text-stonewarm-dark border-slate-200",
  none: "bg-slate-100 text-stonewarm-dark border-slate-200",
  already_processed: "bg-sand-soft text-sand-ink border-sand",
};

export function StatusBadge({
  status,
  label,
}: {
  status: string;
  label?: string;
}) {
  const key = (status || "").toLowerCase();
  const cls = STYLES[key] || "bg-slate-100 text-taupe border-slate-200";
  const text =
    label ||
    key
      .replace(/_/g, " ")
      .replace(/\b\w/g, (c) => c.toUpperCase());
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap ${cls}`}
    >
      {text}
    </span>
  );
}
