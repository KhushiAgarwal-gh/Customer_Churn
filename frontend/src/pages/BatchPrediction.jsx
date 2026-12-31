import React, { useMemo, useState } from "react";
import { Download, FileSpreadsheet, Play, Search, AlertTriangle, CheckCircle2 } from "lucide-react";
import { churnApi, extractErrorMessage } from "../api/client";
import { CsvDropzone } from "../components/CsvDropzone";
import { RiskBadge } from "../components/RiskBadge";
import { StatCard } from "../components/StatCard";
import { useToast } from "../components/Toast";

const SAMPLE_BATCH_CSV = `customerID,gender,SeniorCitizen,Partner,Dependents,tenure,PhoneService,MultipleLines,InternetService,OnlineSecurity,OnlineBackup,DeviceProtection,TechSupport,StreamingTV,StreamingMovies,Contract,PaperlessBilling,PaymentMethod,MonthlyCharges,TotalCharges
BATCH-101,Female,1,No,No,2,Yes,No,Fiber optic,No,No,No,No,Yes,Yes,Month-to-month,Yes,Electronic check,96.80,193.60
BATCH-102,Male,0,Yes,Yes,64,Yes,Yes,DSL,Yes,Yes,Yes,Yes,No,No,Two year,No,Bank transfer (automatic),65.20,4172.80
BATCH-103,Female,0,No,No,18,Yes,Yes,Fiber optic,No,Yes,No,No,Yes,No,Month-to-month,Yes,Mailed check,84.10,1513.80
BATCH-104,Male,0,Yes,No,41,Yes,No,No,No internet service,No internet service,No internet service,No internet service,No internet service,No internet service,One year,No,Credit card (automatic),20.40,836.40
BATCH-105,Female,1,No,No,5,Yes,No,Fiber optic,No,No,No,No,No,No,Month-to-month,Yes,Electronic check,71.35,356.75`;

export default function BatchPrediction() {
  const toast = useToast();
  const [file, setFile] = useState(null);
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState(null);
  const [search, setSearch] = useState("");
  const [riskFilter, setRiskFilter] = useState("all");

  const handleRun = async () => {
    if (!file) {
      toast.error("Please upload a CSV file to run batch predictions.");
      return;
    }
    setRunning(true);
    try {
      const res = await churnApi.predictBatch(file);
      setResult(res);
      toast.success(
        `Scored ${res.valid_rows} customers (${res.high_risk_count} high risk).`,
        "Batch Prediction Complete"
      );
    } catch (err) {
      toast.error(extractErrorMessage(err), "Batch Validation Failed");
    } finally {
      setRunning(false);
    }
  };

  const downloadSample = () => {
    const blob = new Blob([SAMPLE_BATCH_CSV], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "churnguard_batch_template.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  const downloadResultsCsv = () => {
    if (!result?.predictions?.length) return;
    const headers = [
      "row_number",
      "customer_id",
      "predicted_churn",
      "predicted_label",
      "churn_probability",
      "risk_category",
      "contract",
      "tenure",
      "monthly_charges",
      "internet_service",
      "payment_method",
    ];
    const escape = (v) => {
      const s = String(v ?? "");
      const safe = /^[=+\-@\t\r]/.test(s) ? `'${s}` : s;
      return `"${safe.replace(/"/g, '""')}"`;
    };
    const lines = [
      headers.join(","),
      ...result.predictions.map((row) => headers.map((h) => escape(row[h])).join(",")),
    ];
    const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `churnguard_batch_predictions_${result.upload_id}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const filteredRows = useMemo(() => {
    if (!result?.predictions) return [];
    return result.predictions.filter((row) => {
      const matchesRisk = riskFilter === "all" || row.risk_category === riskFilter;
      const matchesSearch =
        !search.trim() ||
        row.customer_id.toLowerCase().includes(search.trim().toLowerCase());
      return matchesRisk && matchesSearch;
    });
  }, [result, riskFilter, search]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Batch Churn Prediction</h2>
          <p className="text-sm text-slate-500">
            Upload a CSV of customers to validate columns, score every valid row, and export results.
          </p>
        </div>
        <button onClick={downloadSample} className="btn-secondary">
          <Download className="h-4 w-4" />
          Sample Batch CSV
        </button>
      </div>

      {/* Upload Box */}
      <div className="card p-6 space-y-4">
        <CsvDropzone file={file} onFileSelect={setFile} disabled={running} />
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-xs text-slate-500">
            Required columns: gender, SeniorCitizen, Partner, Dependents, tenure, PhoneService,
            MultipleLines, InternetService, add-on services, Contract, PaperlessBilling, PaymentMethod, MonthlyCharges.
          </p>
          <button
            onClick={handleRun}
            disabled={!file || running}
            className="btn-primary px-5"
          >
            <Play className="h-4 w-4" />
            {running ? "Scoring Records..." : "Run Batch Prediction"}
          </button>
        </div>
      </div>

      {/* Results */}
      {result && (
        <div className="space-y-5">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard
              title="Valid Rows Scored"
              value={result.valid_rows.toLocaleString()}
              subtitle={`${result.invalid_rows} invalid rows skipped`}
              icon={CheckCircle2}
              tone="teal"
            />
            <StatCard
              title="High Risk"
              value={result.high_risk_count.toLocaleString()}
              subtitle="Immediate retention action"
              icon={AlertTriangle}
              tone="rose"
            />
            <StatCard
              title="Medium Risk"
              value={result.medium_risk_count.toLocaleString()}
              subtitle="Monitor engagement closely"
              icon={FileSpreadsheet}
              tone="amber"
            />
            <StatCard
              title="Low Risk"
              value={result.low_risk_count.toLocaleString()}
              subtitle={`Model: ${result.model_name}`}
              icon={CheckCircle2}
              tone="emerald"
            />
          </div>

          {result.errors?.length > 0 && (
            <div className="card p-4 border-amber-200 bg-amber-50/70">
              <p className="text-xs font-bold text-amber-900 mb-1.5">
                Validation Warnings ({result.invalid_rows} invalid rows skipped)
              </p>
              <div className="max-h-32 overflow-y-auto space-y-1 text-xs text-amber-800">
                {result.errors.map((e, i) => (
                  <p key={i}>
                    Row {e.row} ({e.customer_id}): {e.errors.join("; ")}
                  </p>
                ))}
              </div>
            </div>
          )}

          <div className="card overflow-hidden">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between border-b border-slate-200 p-4">
              <div className="flex flex-wrap items-center gap-2.5 flex-1">
                <div className="relative flex-1 min-w-[180px] max-w-xs">
                  <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                  <input
                    type="text"
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Filter by Customer ID..."
                    className="input-field pl-9"
                  />
                </div>
                <select
                  value={riskFilter}
                  onChange={(e) => setRiskFilter(e.target.value)}
                  className="input-field w-40"
                >
                  <option value="all">All Risk Tiers</option>
                  <option value="High">High Risk</option>
                  <option value="Medium">Medium Risk</option>
                  <option value="Low">Low Risk</option>
                </select>
              </div>
              <button onClick={downloadResultsCsv} className="btn-primary text-xs">
                <Download className="h-4 w-4" />
                Download Predictions CSV
              </button>
            </div>

            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wider text-slate-500">
                  <tr>
                    <th className="px-4 py-3 text-left">Customer ID</th>
                    <th className="px-4 py-3 text-left">Contract</th>
                    <th className="px-4 py-3 text-right">Tenure</th>
                    <th className="px-4 py-3 text-right">Monthly</th>
                    <th className="px-4 py-3 text-left">Prediction</th>
                    <th className="px-4 py-3 text-right">Probability</th>
                    <th className="px-4 py-3 text-left">Risk Category</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 bg-white">
                  {filteredRows.map((row) => (
                    <tr key={`${row.row_number}-${row.customer_id}`} className="hover:bg-slate-50">
                      <td className="px-4 py-3 font-semibold text-slate-900">{row.customer_id}</td>
                      <td className="px-4 py-3 text-slate-600">{row.contract}</td>
                      <td className="px-4 py-3 text-right tabular-nums text-slate-700">{row.tenure} mo</td>
                      <td className="px-4 py-3 text-right tabular-nums text-slate-700">
                        ${row.monthly_charges.toFixed(2)}
                      </td>
                      <td className="px-4 py-3 font-medium text-slate-800">{row.predicted_label}</td>
                      <td className="px-4 py-3 text-right font-bold tabular-nums text-slate-900">
                        {(row.churn_probability * 100).toFixed(1)}%
                      </td>
                      <td className="px-4 py-3">
                        <RiskBadge risk={row.risk_category} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
