import React, { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import { CheckCircle2, ShieldAlert, Sparkles, RotateCcw } from "lucide-react";
import { churnApi, extractErrorMessage } from "../api/client";
import { RiskBadge } from "../components/RiskBadge";
import { useToast } from "../components/Toast";

const DEFAULT_FORM = {
  customerID: "",
  gender: "Female",
  SeniorCitizen: 0,
  Partner: "No",
  Dependents: "No",
  tenure: 12,
  PhoneService: "Yes",
  MultipleLines: "No",
  InternetService: "Fiber optic",
  OnlineSecurity: "No",
  OnlineBackup: "No",
  DeviceProtection: "No",
  TechSupport: "No",
  StreamingTV: "Yes",
  StreamingMovies: "No",
  Contract: "Month-to-month",
  PaperlessBilling: "Yes",
  PaymentMethod: "Electronic check",
  MonthlyCharges: 82.5,
  TotalCharges: 990.0,
};

const HIGH_RISK_PRESET = {
  ...DEFAULT_FORM,
  customerID: "SIM-HIGH-RISK",
  SeniorCitizen: 1,
  tenure: 2,
  InternetService: "Fiber optic",
  OnlineSecurity: "No",
  TechSupport: "No",
  StreamingTV: "Yes",
  StreamingMovies: "Yes",
  Contract: "Month-to-month",
  PaymentMethod: "Electronic check",
  MonthlyCharges: 98.4,
  TotalCharges: 196.8,
};

const LOYAL_PRESET = {
  ...DEFAULT_FORM,
  customerID: "SIM-LOYAL-CUST",
  gender: "Male",
  SeniorCitizen: 0,
  Partner: "Yes",
  Dependents: "Yes",
  tenure: 64,
  MultipleLines: "Yes",
  InternetService: "DSL",
  OnlineSecurity: "Yes",
  OnlineBackup: "Yes",
  DeviceProtection: "Yes",
  TechSupport: "Yes",
  StreamingTV: "No",
  StreamingMovies: "No",
  Contract: "Two year",
  PaperlessBilling: "No",
  PaymentMethod: "Bank transfer (automatic)",
  MonthlyCharges: 64.9,
  TotalCharges: 4153.6,
};

export default function ChurnPrediction() {
  const toast = useToast();
  const location = useLocation();
  const [form, setForm] = useState(DEFAULT_FORM);
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState(null);

  useEffect(() => {
    const c = location.state?.customer;
    if (c) {
      setForm({
        customerID: c.customer_id || "",
        gender: c.gender,
        SeniorCitizen: c.senior_citizen,
        Partner: c.partner,
        Dependents: c.dependents,
        tenure: c.tenure,
        PhoneService: c.phone_service,
        MultipleLines: c.multiple_lines,
        InternetService: c.internet_service,
        OnlineSecurity: c.online_security,
        OnlineBackup: c.online_backup,
        DeviceProtection: c.device_protection,
        TechSupport: c.tech_support,
        StreamingTV: c.streaming_tv,
        StreamingMovies: c.streaming_movies,
        Contract: c.contract,
        PaperlessBilling: c.paperless_billing,
        PaymentMethod: c.payment_method,
        MonthlyCharges: c.monthly_charges,
        TotalCharges: c.total_charges ?? c.tenure * c.monthly_charges,
      });
    }
  }, [location.state]);

  const updateField = (key, value) => {
    setForm((prev) => ({ ...prev, [key]: value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const payload = {
        ...form,
        customerID: form.customerID?.trim() || null,
        SeniorCitizen: Number(form.SeniorCitizen),
        tenure: Number(form.tenure),
        MonthlyCharges: Number(form.MonthlyCharges),
        TotalCharges:
          form.TotalCharges === "" || form.TotalCharges == null
            ? null
            : Number(form.TotalCharges),
      };
      const res = await churnApi.predictSingle(payload);
      setResult(res);
      toast.success(
        `Predicted ${res.risk_category} Risk (${(res.churn_probability * 100).toFixed(1)}%)`,
        "Prediction Saved"
      );
    } catch (err) {
      toast.error(extractErrorMessage(err), "Prediction Failed");
    } finally {
      setSubmitting(false);
    }
  };

  const probPct = result ? Math.round(result.churn_probability * 1000) / 10 : 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Single Customer Prediction</h2>
          <p className="text-sm text-slate-500">
            Generate a real-time churn probability using the persisted Scikit-learn ML pipeline.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => setForm(HIGH_RISK_PRESET)}
            className="btn-secondary text-xs"
          >
            Load High-Risk Preset
          </button>
          <button
            type="button"
            onClick={() => setForm(LOYAL_PRESET)}
            className="btn-secondary text-xs"
          >
            Load Loyal Preset
          </button>
          <button
            type="button"
            onClick={() => {
              setForm(DEFAULT_FORM);
              setResult(null);
            }}
            className="btn-secondary text-xs"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Reset
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        {/* Form */}
        <form onSubmit={handleSubmit} className="xl:col-span-2 card p-6 space-y-6">
          <div>
            <h3 className="text-sm font-bold text-slate-900 mb-3">1. Account & Billing</h3>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div>
                <label className="label-text">Customer ID (optional)</label>
                <input
                  type="text"
                  value={form.customerID}
                  onChange={(e) => updateField("customerID", e.target.value)}
                  placeholder="e.g. 7590-VHVEG"
                  className="input-field"
                />
              </div>
              <div>
                <label className="label-text">Tenure (months)</label>
                <input
                  type="number"
                  min={0}
                  max={120}
                  required
                  value={form.tenure}
                  onChange={(e) => updateField("tenure", e.target.value)}
                  className="input-field"
                />
              </div>
              <div>
                <label className="label-text">Contract Type</label>
                <select
                  value={form.Contract}
                  onChange={(e) => updateField("Contract", e.target.value)}
                  className="input-field"
                >
                  <option>Month-to-month</option>
                  <option>One year</option>
                  <option>Two year</option>
                </select>
              </div>
              <div>
                <label className="label-text">Monthly Charges ($)</label>
                <input
                  type="number"
                  step="0.01"
                  min={0}
                  max={500}
                  required
                  value={form.MonthlyCharges}
                  onChange={(e) => updateField("MonthlyCharges", e.target.value)}
                  className="input-field"
                />
              </div>
              <div>
                <label className="label-text">Total Charges ($)</label>
                <input
                  type="number"
                  step="0.01"
                  min={0}
                  max={50000}
                  value={form.TotalCharges}
                  onChange={(e) => updateField("TotalCharges", e.target.value)}
                  className="input-field"
                />
              </div>
              <div>
                <label className="label-text">Payment Method</label>
                <select
                  value={form.PaymentMethod}
                  onChange={(e) => updateField("PaymentMethod", e.target.value)}
                  className="input-field"
                >
                  <option>Electronic check</option>
                  <option>Mailed check</option>
                  <option>Bank transfer (automatic)</option>
                  <option>Credit card (automatic)</option>
                </select>
              </div>
            </div>
          </div>

          <div className="border-t border-slate-100 pt-5">
            <h3 className="text-sm font-bold text-slate-900 mb-3">2. Demographics</h3>
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-4">
              <div>
                <label className="label-text">Gender</label>
                <select
                  value={form.gender}
                  onChange={(e) => updateField("gender", e.target.value)}
                  className="input-field"
                >
                  <option>Female</option>
                  <option>Male</option>
                </select>
              </div>
              <div>
                <label className="label-text">Senior Citizen</label>
                <select
                  value={form.SeniorCitizen}
                  onChange={(e) => updateField("SeniorCitizen", Number(e.target.value))}
                  className="input-field"
                >
                  <option value={0}>No</option>
                  <option value={1}>Yes</option>
                </select>
              </div>
              <div>
                <label className="label-text">Partner</label>
                <select
                  value={form.Partner}
                  onChange={(e) => updateField("Partner", e.target.value)}
                  className="input-field"
                >
                  <option>Yes</option>
                  <option>No</option>
                </select>
              </div>
              <div>
                <label className="label-text">Dependents</label>
                <select
                  value={form.Dependents}
                  onChange={(e) => updateField("Dependents", e.target.value)}
                  className="input-field"
                >
                  <option>Yes</option>
                  <option>No</option>
                </select>
              </div>
              <div>
                <label className="label-text">Paperless Billing</label>
                <select
                  value={form.PaperlessBilling}
                  onChange={(e) => updateField("PaperlessBilling", e.target.value)}
                  className="input-field"
                >
                  <option>Yes</option>
                  <option>No</option>
                </select>
              </div>
            </div>
          </div>

          <div className="border-t border-slate-100 pt-5">
            <h3 className="text-sm font-bold text-slate-900 mb-3">3. Subscribed Services</h3>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div>
                <label className="label-text">Internet Service</label>
                <select
                  value={form.InternetService}
                  onChange={(e) => updateField("InternetService", e.target.value)}
                  className="input-field"
                >
                  <option>Fiber optic</option>
                  <option>DSL</option>
                  <option>No</option>
                </select>
              </div>
              <div>
                <label className="label-text">Phone Service</label>
                <select
                  value={form.PhoneService}
                  onChange={(e) => updateField("PhoneService", e.target.value)}
                  className="input-field"
                >
                  <option>Yes</option>
                  <option>No</option>
                </select>
              </div>
              <div>
                <label className="label-text">Multiple Lines</label>
                <select
                  value={form.MultipleLines}
                  onChange={(e) => updateField("MultipleLines", e.target.value)}
                  className="input-field"
                >
                  <option>No</option>
                  <option>Yes</option>
                  <option>No phone service</option>
                </select>
              </div>

              {[
                ["OnlineSecurity", "Online Security"],
                ["OnlineBackup", "Online Backup"],
                ["DeviceProtection", "Device Protection"],
                ["TechSupport", "Tech Support"],
                ["StreamingTV", "Streaming TV"],
                ["StreamingMovies", "Streaming Movies"],
              ].map(([key, label]) => (
                <div key={key}>
                  <label className="label-text">{label}</label>
                  <select
                    value={form[key]}
                    onChange={(e) => updateField(key, e.target.value)}
                    className="input-field"
                  >
                    <option>No</option>
                    <option>Yes</option>
                    <option>No internet service</option>
                  </select>
                </div>
              ))}
            </div>
          </div>

          <div className="flex justify-end border-t border-slate-100 pt-4">
            <button type="submit" disabled={submitting} className="btn-primary px-6 py-2.5">
              <Sparkles className="h-4 w-4" />
              {submitting ? "Scoring Customer..." : "Predict Churn Risk"}
            </button>
          </div>
        </form>

        {/* Prediction Result Panel */}
        <div className="space-y-4">
          <div className="card p-6 sticky top-24">
            <h3 className="text-sm font-bold text-slate-900">Prediction Result</h3>
            {!result ? (
              <div className="py-14 text-center">
                <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-50 text-brand-600">
                  <Sparkles className="h-6 w-6" />
                </div>
                <p className="mt-3 text-sm font-semibold text-slate-700">Ready to Score</p>
                <p className="mt-1 text-xs text-slate-500">
                  Fill out the customer attributes and submit to compute the real model probability.
                </p>
              </div>
            ) : (
              <div className="mt-4 space-y-5">
                <div
                  className={`rounded-2xl border p-5 text-center ${
                    result.risk_category === "High"
                      ? "bg-rose-50 border-rose-200"
                      : result.risk_category === "Medium"
                      ? "bg-amber-50 border-amber-200"
                      : "bg-emerald-50 border-emerald-200"
                  }`}
                >
                  <div className="flex justify-center">
                    {result.predicted_churn === "Yes" ? (
                      <ShieldAlert className="h-9 w-9 text-rose-600" />
                    ) : (
                      <CheckCircle2 className="h-9 w-9 text-emerald-600" />
                    )}
                  </div>
                  <p className="mt-2 text-lg font-bold text-slate-900">{result.predicted_label}</p>
                  <div className="mt-2 flex justify-center">
                    <RiskBadge risk={result.risk_category} />
                  </div>
                  <p className="mt-4 text-4xl font-extrabold tracking-tight text-slate-900 tabular-nums">
                    {probPct.toFixed(1)}%
                  </p>
                  <p className="text-xs font-medium text-slate-500 mt-1">Churn Probability</p>

                  {/* Probability bar */}
                  <div className="mt-4 h-2.5 w-full rounded-full bg-white/80 overflow-hidden shadow-inner">
                    <div
                      className={`h-full rounded-full transition-all duration-500 ${
                        result.risk_category === "High"
                          ? "bg-rose-600"
                          : result.risk_category === "Medium"
                          ? "bg-amber-500"
                          : "bg-emerald-500"
                      }`}
                      style={{ width: `${Math.min(probPct, 100)}%` }}
                    />
                  </div>
                </div>

                <div>
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
                    Key Risk Drivers
                  </p>
                  <ul className="space-y-2">
                    {result.key_factors.map((factor, i) => (
                      <li
                        key={i}
                        className="flex items-start gap-2 rounded-lg bg-slate-50 border border-slate-100 p-2.5 text-xs text-slate-700"
                      >
                        <span className="mt-1 h-1.5 w-1.5 rounded-full bg-brand-600 shrink-0" />
                        {factor}
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="border-t border-slate-100 pt-3 text-xs text-slate-500 space-y-1">
                  <div className="flex justify-between">
                    <span>Model Used</span>
                    <span className="font-semibold text-slate-800">{result.model_name}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Record ID</span>
                    <span className="font-semibold text-slate-800">#{result.id}</span>
                  </div>
                  {result.customer_id && (
                    <div className="flex justify-between">
                      <span>Customer ID</span>
                      <span className="font-semibold text-slate-800">{result.customer_id}</span>
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
