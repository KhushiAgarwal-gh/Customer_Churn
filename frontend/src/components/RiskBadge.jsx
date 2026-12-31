import React from "react";

export function RiskBadge({ risk }) {
  const map = {
    High: "bg-rose-50 text-rose-700 border-rose-200",
    Medium: "bg-amber-50 text-amber-700 border-amber-200",
    Low: "bg-emerald-50 text-emerald-700 border-emerald-200",
  };
  const cls = map[risk] || "bg-slate-100 text-slate-600 border-slate-200";
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${cls}`}>
      <span
        className={`h-1.5 w-1.5 rounded-full ${
          risk === "High"
            ? "bg-rose-500"
            : risk === "Medium"
            ? "bg-amber-500"
            : risk === "Low"
            ? "bg-emerald-500"
            : "bg-slate-400"
        }`}
      />
      {risk || "Unknown"}
    </span>
  );
}

export function ChurnBadge({ churn }) {
  if (churn === "Yes") {
    return (
      <span className="inline-flex items-center rounded-full bg-rose-100 px-2.5 py-0.5 text-xs font-semibold text-rose-700">
        Churned
      </span>
    );
  }
  if (churn === "No") {
    return (
      <span className="inline-flex items-center rounded-full bg-teal-100 px-2.5 py-0.5 text-xs font-semibold text-teal-700">
        Retained
      </span>
    );
  }
  return (
    <span className="inline-flex items-center rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-600">
      Unlabeled
    </span>
  );
}
