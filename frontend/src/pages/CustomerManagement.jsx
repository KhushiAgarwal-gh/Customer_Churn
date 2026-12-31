import React, { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  ChevronLeft,
  ChevronRight,
  Download,
  Eye,
  Filter,
  Search,
  Sparkles,
  Upload,
} from "lucide-react";
import { churnApi, extractErrorMessage } from "../api/client";
import { CsvDropzone } from "../components/CsvDropzone";
import { Modal } from "../components/Modal";
import { ChurnBadge, RiskBadge } from "../components/RiskBadge";
import { EmptyState, ErrorState, LoadingState } from "../components/StateViews";
import { useToast } from "../components/Toast";

const SAMPLE_CUSTOMER_CSV = `customerID,gender,SeniorCitizen,Partner,Dependents,tenure,PhoneService,MultipleLines,InternetService,OnlineSecurity,OnlineBackup,DeviceProtection,TechSupport,StreamingTV,StreamingMovies,Contract,PaperlessBilling,PaymentMethod,MonthlyCharges,TotalCharges,Churn
DEMO-1001,Female,0,No,No,3,Yes,No,Fiber optic,No,No,No,No,Yes,Yes,Month-to-month,Yes,Electronic check,92.40,277.20,
DEMO-1002,Male,0,Yes,Yes,54,Yes,Yes,DSL,Yes,Yes,Yes,Yes,No,No,Two year,No,Bank transfer (automatic),68.50,3699.00,No`;

export default function CustomerManagement() {
  const toast = useToast();
  const navigate = useNavigate();

  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [contract, setContract] = useState("all");
  const [churn, setChurn] = useState("all");
  const [risk, setRisk] = useState("all");
  const [tenureFilter, setTenureFilter] = useState("all");
  const [page, setPage] = useState(1);
  const pageSize = 15;

  const [selectedCustomer, setSelectedCustomer] = useState(null);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [uploadFile, setUploadFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [uploadResult, setUploadResult] = useState(null);

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(search);
      setPage(1);
    }, 300);
    return () => clearTimeout(timer);
  }, [search]);

  const fetchCustomers = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = { page, page_size: pageSize, sort_by: "churn_probability", sort_order: "desc" };
      if (debouncedSearch.trim()) params.search = debouncedSearch.trim();
      if (contract !== "all") params.contract = contract;
      if (churn !== "all") params.churn = churn;
      if (risk !== "all") params.risk_category = risk;
      if (tenureFilter === "0-12") {
        params.tenure_min = 0;
        params.tenure_max = 12;
      } else if (tenureFilter === "13-24") {
        params.tenure_min = 13;
        params.tenure_max = 24;
      } else if (tenureFilter === "25-48") {
        params.tenure_min = 25;
        params.tenure_max = 48;
      } else if (tenureFilter === "49+") {
        params.tenure_min = 49;
      }
      const res = await churnApi.customers(params);
      setData(res);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [page, debouncedSearch, contract, churn, risk, tenureFilter]);

  useEffect(() => {
    fetchCustomers();
  }, [fetchCustomers]);

  const handleUpload = async () => {
    if (!uploadFile) {
      toast.error("Please select a CSV file first.");
      return;
    }
    setUploading(true);
    setUploadResult(null);
    try {
      const res = await churnApi.uploadCustomers(uploadFile);
      setUploadResult(res);
      toast.success(
        `Processed ${res.total_rows} rows: ${res.inserted} inserted, ${res.updated} updated.`,
        "CSV Upload Complete"
      );
      setUploadFile(null);
      fetchCustomers();
    } catch (err) {
      toast.error(extractErrorMessage(err), "Upload Validation Failed");
    } finally {
      setUploading(false);
    }
  };

  const downloadSampleCsv = () => {
    const blob = new Blob([SAMPLE_CUSTOMER_CSV], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "churnguard_customer_template.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  const resetFilters = () => {
    setSearch("");
    setContract("all");
    setChurn("all");
    setRisk("all");
    setTenureFilter("all");
    setPage(1);
  };

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Customer Directory</h2>
          <p className="text-sm text-slate-500">
            Search, filter, inspect, and import customer records with live ML risk scores.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button onClick={downloadSampleCsv} className="btn-secondary">
            <Download className="h-4 w-4" />
            CSV Template
          </button>
          <button onClick={() => setUploadOpen(true)} className="btn-primary">
            <Upload className="h-4 w-4" />
            Upload Customers CSV
          </button>
        </div>
      </div>

      {/* Filters */}
      <div className="card p-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-6">
          <div className="lg:col-span-2 relative">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="text"
              placeholder="Search by Customer ID..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="input-field pl-9"
            />
          </div>

          <select
            value={contract}
            onChange={(e) => {
              setContract(e.target.value);
              setPage(1);
            }}
            className="input-field"
            aria-label="Filter by contract"
          >
            <option value="all">All Contracts</option>
            <option value="Month-to-month">Month-to-month</option>
            <option value="One year">One year</option>
            <option value="Two year">Two year</option>
          </select>

          <select
            value={tenureFilter}
            onChange={(e) => {
              setTenureFilter(e.target.value);
              setPage(1);
            }}
            className="input-field"
            aria-label="Filter by tenure"
          >
            <option value="all">All Tenures</option>
            <option value="0-12">0–12 months</option>
            <option value="13-24">13–24 months</option>
            <option value="25-48">25–48 months</option>
            <option value="49+">49+ months</option>
          </select>

          <select
            value={churn}
            onChange={(e) => {
              setChurn(e.target.value);
              setPage(1);
            }}
            className="input-field"
            aria-label="Filter by churn status"
          >
            <option value="all">All Statuses</option>
            <option value="Yes">Churned</option>
            <option value="No">Retained</option>
            <option value="Unknown">Unlabeled</option>
          </select>

          <select
            value={risk}
            onChange={(e) => {
              setRisk(e.target.value);
              setPage(1);
            }}
            className="input-field"
            aria-label="Filter by risk category"
          >
            <option value="all">All Risk Tiers</option>
            <option value="High">High Risk</option>
            <option value="Medium">Medium Risk</option>
            <option value="Low">Low Risk</option>
          </select>
        </div>

        {(search || contract !== "all" || churn !== "all" || risk !== "all" || tenureFilter !== "all") && (
          <div className="mt-3 flex items-center justify-between border-t border-slate-100 pt-2.5 text-xs">
            <span className="text-slate-500 flex items-center gap-1.5">
              <Filter className="h-3.5 w-3.5" />
              Active filters applied
            </span>
            <button onClick={resetFilters} className="font-semibold text-brand-600 hover:text-brand-700">
              Clear all filters
            </button>
          </div>
        )}
      </div>

      {/* Table */}
      {loading ? (
        <LoadingState message="Fetching customers..." />
      ) : error ? (
        <ErrorState message={error} onRetry={fetchCustomers} />
      ) : !data || data.items.length === 0 ? (
        <div className="card">
          <EmptyState
            title="No matching customers"
            description="Adjust your search term or filter criteria to view records."
            action={
              <button onClick={resetFilters} className="btn-secondary">
                Reset Filters
              </button>
            }
          />
        </div>
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-4 py-3 text-left">Customer ID</th>
                  <th className="px-4 py-3 text-left">Contract</th>
                  <th className="px-4 py-3 text-left">Internet</th>
                  <th className="px-4 py-3 text-right">Tenure</th>
                  <th className="px-4 py-3 text-right">Monthly</th>
                  <th className="px-4 py-3 text-left">Actual Status</th>
                  <th className="px-4 py-3 text-right">Churn Prob.</th>
                  <th className="px-4 py-3 text-left">Risk</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {data.items.map((c) => (
                  <tr key={c.id} className="hover:bg-slate-50/80 transition">
                    <td className="px-4 py-3 font-semibold text-slate-900 whitespace-nowrap">
                      {c.customer_id}
                    </td>
                    <td className="px-4 py-3 text-slate-600 whitespace-nowrap">{c.contract}</td>
                    <td className="px-4 py-3 text-slate-600 whitespace-nowrap">{c.internet_service}</td>
                    <td className="px-4 py-3 text-right text-slate-700 tabular-nums whitespace-nowrap">
                      {c.tenure} mo
                    </td>
                    <td className="px-4 py-3 text-right text-slate-700 tabular-nums whitespace-nowrap">
                      ${c.monthly_charges.toFixed(2)}
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      <ChurnBadge churn={c.churn} />
                    </td>
                    <td className="px-4 py-3 text-right font-semibold tabular-nums whitespace-nowrap">
                      {c.churn_probability != null ? `${(c.churn_probability * 100).toFixed(1)}%` : "—"}
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      <RiskBadge risk={c.risk_category} />
                    </td>
                    <td className="px-4 py-3 text-right whitespace-nowrap">
                      <button
                        onClick={() => setSelectedCustomer(c)}
                        className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                      >
                        <Eye className="h-3.5 w-3.5" />
                        View
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Pagination */}
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between border-t border-slate-200 bg-slate-50/70 px-4 py-3 text-xs text-slate-600">
            <p>
              Showing{" "}
              <span className="font-semibold text-slate-900">
                {(data.page - 1) * data.page_size + 1}
              </span>{" "}
              to{" "}
              <span className="font-semibold text-slate-900">
                {Math.min(data.page * data.page_size, data.total)}
              </span>{" "}
              of <span className="font-semibold text-slate-900">{data.total.toLocaleString()}</span>{" "}
              customers
            </p>
            <div className="flex items-center gap-2">
              <button
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                disabled={data.page <= 1}
                className="btn-secondary px-2.5 py-1.5 text-xs"
              >
                <ChevronLeft className="h-3.5 w-3.5" />
                Prev
              </button>
              <span className="px-2 font-medium text-slate-700">
                Page {data.page} of {data.total_pages}
              </span>
              <button
                onClick={() => setPage((p) => Math.min(data.total_pages, p + 1))}
                disabled={data.page >= data.total_pages}
                className="btn-secondary px-2.5 py-1.5 text-xs"
              >
                Next
                <ChevronRight className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Customer Detail Modal */}
      <Modal
        open={Boolean(selectedCustomer)}
        onClose={() => setSelectedCustomer(null)}
        title={`Customer ${selectedCustomer?.customer_id || ""}`}
        subtitle={`Source: ${selectedCustomer?.source || ""} · Last updated ${
          selectedCustomer ? new Date(selectedCustomer.updated_at).toLocaleString() : ""
        }`}
      >
        {selectedCustomer && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-slate-50 border border-slate-200 p-4">
              <div>
                <p className="text-xs font-medium text-slate-500">ML Churn Probability</p>
                <p className="text-2xl font-bold text-slate-900">
                  {selectedCustomer.churn_probability != null
                    ? `${(selectedCustomer.churn_probability * 100).toFixed(1)}%`
                    : "N/A"}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <ChurnBadge churn={selectedCustomer.churn} />
                <RiskBadge risk={selectedCustomer.risk_category} />
              </div>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
              {[
                ["Gender", selectedCustomer.gender],
                ["Senior Citizen", selectedCustomer.senior_citizen ? "Yes" : "No"],
                ["Partner", selectedCustomer.partner],
                ["Dependents", selectedCustomer.dependents],
                ["Tenure", `${selectedCustomer.tenure} months`],
                ["Contract", selectedCustomer.contract],
                ["Monthly Charges", `$${selectedCustomer.monthly_charges.toFixed(2)}`],
                [
                  "Total Charges",
                  selectedCustomer.total_charges != null
                    ? `$${selectedCustomer.total_charges.toFixed(2)}`
                    : "—",
                ],
                ["Payment Method", selectedCustomer.payment_method],
                ["Paperless Billing", selectedCustomer.paperless_billing],
                ["Phone Service", selectedCustomer.phone_service],
                ["Multiple Lines", selectedCustomer.multiple_lines],
                ["Internet Service", selectedCustomer.internet_service],
                ["Online Security", selectedCustomer.online_security],
                ["Online Backup", selectedCustomer.online_backup],
                ["Device Protection", selectedCustomer.device_protection],
                ["Tech Support", selectedCustomer.tech_support],
                ["Streaming TV / Movies", `${selectedCustomer.streaming_tv} / ${selectedCustomer.streaming_movies}`],
              ].map(([label, val]) => (
                <div key={label} className="rounded-lg border border-slate-100 bg-slate-50/70 p-2.5">
                  <p className="text-slate-500">{label}</p>
                  <p className="mt-0.5 font-semibold text-slate-900">{val}</p>
                </div>
              ))}
            </div>

            <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
              <button
                onClick={() => {
                  const c = selectedCustomer;
                  setSelectedCustomer(null);
                  navigate("/predict", { state: { customer: c } });
                }}
                className="btn-primary"
              >
                <Sparkles className="h-4 w-4" />
                Simulate What-If Prediction
              </button>
            </div>
          </div>
        )}
      </Modal>

      {/* CSV Upload Modal */}
      <Modal
        open={uploadOpen}
        onClose={() => {
          setUploadOpen(false);
          setUploadResult(null);
        }}
        title="Upload Customers CSV"
        subtitle="Validates columns, data types, and scores all valid customers with the trained ML model."
      >
        <div className="space-y-4">
          <CsvDropzone file={uploadFile} onFileSelect={setUploadFile} disabled={uploading} />

          {uploadResult && (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-xs space-y-1">
              <p className="font-bold text-emerald-900">Upload Summary ({uploadResult.filename})</p>
              <p className="text-emerald-800">
                Total: {uploadResult.total_rows} · Inserted: {uploadResult.inserted} · Updated:{" "}
                {uploadResult.updated} · Invalid: {uploadResult.invalid_rows}
              </p>
              {uploadResult.errors?.length > 0 && (
                <div className="mt-2 max-h-32 overflow-y-auto rounded bg-white/80 p-2 text-rose-700">
                  {uploadResult.errors.map((e, i) => (
                    <p key={i}>
                      Row {e.row} ({e.customer_id}): {e.errors.join("; ")}
                    </p>
                  ))}
                </div>
              )}
            </div>
          )}

          <div className="flex items-center justify-between pt-2">
            <button onClick={downloadSampleCsv} className="btn-secondary text-xs">
              <Download className="h-3.5 w-3.5" />
              Download Template
            </button>
            <button
              onClick={handleUpload}
              disabled={!uploadFile || uploading}
              className="btn-primary"
            >
              <Upload className="h-4 w-4" />
              {uploading ? "Validating & Uploading..." : "Validate & Import"}
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
