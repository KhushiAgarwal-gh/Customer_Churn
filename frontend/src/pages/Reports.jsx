import React, { useCallback, useEffect, useState } from "react";
import { AlertTriangle, Database, FileDown, FileJson, History, Users, Activity } from "lucide-react";
import { churnApi, extractErrorMessage } from "../api/client";
import { ErrorState, LoadingState } from "../components/StateViews";
import { useToast } from "../components/Toast";

const REPORT_CARDS = [
  {
    type: "customers",
    title: "Full Customer Risk Roster",
    description: "All stored customers with demographics, billing features, actual churn status, and ML risk scores.",
    icon: Users,
    tone: "bg-indigo-50 text-indigo-600",
  },
  {
    type: "high_risk",
    title: "High-Risk Retention Queue",
    description: "Filtered list of high-risk customers sorted by descending churn probability for immediate outreach.",
    icon: AlertTriangle,
    tone: "bg-rose-50 text-rose-600",
  },
  {
    type: "predictions",
    title: "Prediction Audit History",
    description: "Export every single and batch prediction recorded in the database with timestamps and model names.",
    icon: History,
    tone: "bg-teal-50 text-teal-600",
  },
  {
    type: "model_metrics",
    title: "Model Evaluation Summary",
    description: "Actual evaluation metrics (Accuracy, Precision, Recall, F1, ROC-AUC, CV scores) across all trained models.",
    icon: Activity,
    tone: "bg-amber-50 text-amber-600",
  },
];

export default function Reports() {
  const toast = useToast();
  const [uploads, setUploads] = useState([]);
  const [metrics, setMetrics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [exporting, setExporting] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [u, m] = await Promise.all([churnApi.uploads(20), churnApi.modelMetrics()]);
      setUploads(u);
      setMetrics(m);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleExport = async (type, format) => {
    const key = `${type}-${format}`;
    setExporting(key);
    try {
      await churnApi.exportReport(type, format);
      toast.success(`Downloaded ${type} report (${format.toUpperCase()}).`, "Export Complete");
    } catch (err) {
      toast.error(extractErrorMessage(err), "Export Failed");
    } finally {
      setExporting("");
    }
  };

  if (loading) return <LoadingState message="Loading reports and upload audit history..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;

  const eda = metrics?.eda_summary;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Reports & Exports</h2>
        <p className="text-sm text-slate-500">
          Generate live CSV and JSON exports directly from the database and review CSV ingestion history.
        </p>
      </div>

      {/* Export Cards */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {REPORT_CARDS.map((card) => {
          const Icon = card.icon;
          return (
            <div key={card.type} className="card p-5 flex flex-col justify-between gap-4">
              <div className="flex items-start gap-3.5">
                <div className={`rounded-xl p-2.5 shrink-0 ${card.tone}`}>
                  <Icon className="h-5 w-5" />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-slate-900">{card.title}</h3>
                  <p className="mt-1 text-xs text-slate-500 leading-relaxed">{card.description}</p>
                </div>
              </div>
              <div className="flex gap-2 justify-end border-t border-slate-100 pt-3">
                <button
                  onClick={() => handleExport(card.type, "csv")}
                  disabled={Boolean(exporting)}
                  className="btn-primary text-xs py-1.5"
                >
                  <FileDown className="h-3.5 w-3.5" />
                  {exporting === `${card.type}-csv` ? "Exporting..." : "Export CSV"}
                </button>
                <button
                  onClick={() => handleExport(card.type, "json")}
                  disabled={Boolean(exporting)}
                  className="btn-secondary text-xs py-1.5"
                >
                  <FileJson className="h-3.5 w-3.5" />
                  {exporting === `${card.type}-json` ? "Exporting..." : "Export JSON"}
                </button>
              </div>
            </div>
          );
        })}
      </div>

      {/* EDA Summary */}
      {eda && (
        <div className="card p-5">
          <div className="flex items-center gap-2 mb-4">
            <Database className="h-4 w-4 text-brand-600" />
            <h3 className="text-sm font-bold text-slate-900">
              IBM Telco Dataset Quality & EDA Summary
            </h3>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            <div className="rounded-lg bg-slate-50 border border-slate-100 p-3">
              <p className="text-slate-500">Total Records</p>
              <p className="mt-0.5 text-lg font-bold text-slate-900">
                {eda.total_rows.toLocaleString()}
              </p>
            </div>
            <div className="rounded-lg bg-slate-50 border border-slate-100 p-3">
              <p className="text-slate-500">Features</p>
              <p className="mt-0.5 text-lg font-bold text-slate-900">{eda.total_columns}</p>
            </div>
            <div className="rounded-lg bg-slate-50 border border-slate-100 p-3">
              <p className="text-slate-500">Blank TotalCharges Fixed</p>
              <p className="mt-0.5 text-lg font-bold text-amber-700">
                {eda.blank_total_charges_strings}
              </p>
            </div>
            <div className="rounded-lg bg-slate-50 border border-slate-100 p-3">
              <p className="text-slate-500">Duplicate Rows</p>
              <p className="mt-0.5 text-lg font-bold text-emerald-700">{eda.duplicate_rows}</p>
            </div>
          </div>
        </div>
      )}

      {/* Upload History Audit Table */}
      <div className="card overflow-hidden">
        <div className="border-b border-slate-200 px-5 py-3.5">
          <h3 className="text-sm font-bold text-slate-900">CSV Upload History</h3>
        </div>
        {uploads.length === 0 ? (
          <p className="p-8 text-center text-xs text-slate-500">
            No CSV files have been uploaded yet.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-4 py-3 text-left">Filename</th>
                  <th className="px-4 py-3 text-left">Type</th>
                  <th className="px-4 py-3 text-right">Total</th>
                  <th className="px-4 py-3 text-right">Valid</th>
                  <th className="px-4 py-3 text-right">Invalid</th>
                  <th className="px-4 py-3 text-left">Status</th>
                  <th className="px-4 py-3 text-left">Uploaded At</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {uploads.map((u) => (
                  <tr key={u.id}>
                    <td className="px-4 py-3 font-medium text-slate-900">{u.filename}</td>
                    <td className="px-4 py-3 text-slate-600 capitalize">
                      {u.upload_type.replace("_", " ")}
                    </td>
                    <td className="px-4 py-3 text-right tabular-nums">{u.total_rows}</td>
                    <td className="px-4 py-3 text-right tabular-nums text-emerald-700 font-semibold">
                      {u.valid_rows}
                    </td>
                    <td className="px-4 py-3 text-right tabular-nums text-rose-600">
                      {u.invalid_rows}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                          u.status === "completed"
                            ? "bg-emerald-50 text-emerald-700"
                            : u.status === "completed_with_errors"
                            ? "bg-amber-50 text-amber-700"
                            : "bg-rose-50 text-rose-700"
                        }`}
                      >
                        {u.status.replace(/_/g, " ")}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-500 whitespace-nowrap">
                      {new Date(u.created_at).toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
