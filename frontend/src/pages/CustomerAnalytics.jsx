import React, { useCallback, useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { churnApi, extractErrorMessage } from "../api/client";
import { ErrorState, LoadingState } from "../components/StateViews";

const DEMO_TABS = [
  { key: "gender", label: "Gender" },
  { key: "senior_citizen", label: "Senior Citizen" },
  { key: "partner", label: "Partner Status" },
  { key: "dependents", label: "Dependents" },
];

export default function CustomerAnalytics() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [demoTab, setDemoTab] = useState("senior_citizen");

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await churnApi.dashboard();
      setData(res);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (loading) return <LoadingState message="Loading customer analytics..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!data) return null;

  const { charts } = data;
  const activeDemo = charts.demographics?.[demoTab] || [];

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Customer Churn Analytics</h2>
        <p className="text-sm text-slate-500">
          Interactive segmentation computed live from the PostgreSQL/SQLite customer database.
        </p>
      </div>

      {/* Monthly Charges vs Churn + Rate */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="card p-5">
          <div className="mb-4">
            <h3 className="text-sm font-bold text-slate-900">Monthly Charges vs Churn Rate</h3>
            <p className="text-xs text-slate-500">Customer volume stacked against churn percentage</p>
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={charts.monthly_charges_vs_churn}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis yAxisId="left" tick={{ fontSize: 12 }} />
                <YAxis yAxisId="right" orientation="right" unit="%" tick={{ fontSize: 12 }} />
                <Tooltip />
                <Legend />
                <Bar yAxisId="left" dataKey="retained" name="Retained" fill="#0d9488" stackId="a" />
                <Bar yAxisId="left" dataKey="churned" name="Churned" fill="#e11d48" stackId="a" radius={[4, 4, 0, 0]} />
                <Line
                  yAxisId="right"
                  type="monotone"
                  dataKey="churn_rate"
                  name="Churn Rate (%)"
                  stroke="#4f46e5"
                  strokeWidth={2.5}
                  dot={{ r: 4 }}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card p-5">
          <div className="mb-4">
            <h3 className="text-sm font-bold text-slate-900">Internet Service vs Churn</h3>
            <p className="text-xs text-slate-500">Compare churn counts and rates by connectivity tier</p>
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={charts.internet_service_vs_churn}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis yAxisId="left" tick={{ fontSize: 12 }} />
                <YAxis yAxisId="right" orientation="right" unit="%" tick={{ fontSize: 12 }} />
                <Tooltip />
                <Legend />
                <Bar yAxisId="left" dataKey="retained" name="Retained" fill="#0d9488" radius={[4, 4, 0, 0]} />
                <Bar yAxisId="left" dataKey="churned" name="Churned" fill="#e11d48" radius={[4, 4, 0, 0]} />
                <Line
                  yAxisId="right"
                  type="monotone"
                  dataKey="churn_rate"
                  name="Churn Rate (%)"
                  stroke="#f59e0b"
                  strokeWidth={2.5}
                  dot={{ r: 4 }}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Payment Method vs Churn */}
      <div className="card p-5">
        <div className="mb-4">
          <h3 className="text-sm font-bold text-slate-900">Payment Method vs Churn</h3>
          <p className="text-xs text-slate-500">
            Electronic check users churn at significantly higher rates than automatic billing cohorts
          </p>
        </div>
        <div className="h-80">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={charts.payment_method_vs_churn} margin={{ bottom: 16 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="name" tick={{ fontSize: 11 }} interval={0} />
              <YAxis yAxisId="left" tick={{ fontSize: 12 }} />
              <YAxis yAxisId="right" orientation="right" unit="%" tick={{ fontSize: 12 }} />
              <Tooltip />
              <Legend />
              <Bar yAxisId="left" dataKey="retained" name="Retained" fill="#0d9488" radius={[4, 4, 0, 0]} />
              <Bar yAxisId="left" dataKey="churned" name="Churned" fill="#e11d48" radius={[4, 4, 0, 0]} />
              <Line
                yAxisId="right"
                type="monotone"
                dataKey="churn_rate"
                name="Churn Rate (%)"
                stroke="#4f46e5"
                strokeWidth={2.5}
                dot={{ r: 5 }}
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Demographics Analysis */}
      <div className="card p-5">
        <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h3 className="text-sm font-bold text-slate-900">Customer Demographics Analysis</h3>
            <p className="text-xs text-slate-500">Select a demographic attribute to inspect churn rates</p>
          </div>
          <div className="flex flex-wrap gap-1.5 rounded-lg bg-slate-100 p-1">
            {DEMO_TABS.map((tab) => (
              <button
                key={tab.key}
                onClick={() => setDemoTab(tab.key)}
                className={`rounded-md px-3 py-1.5 text-xs font-semibold transition ${
                  demoTab === tab.key
                    ? "bg-white text-brand-600 shadow-sm"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <div className="lg:col-span-2 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={activeDemo}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="retained" name="Retained" fill="#0d9488" radius={[4, 4, 0, 0]} maxBarSize={70} />
                <Bar dataKey="churned" name="Churned" fill="#e11d48" radius={[4, 4, 0, 0]} maxBarSize={70} />
              </BarChart>
            </ResponsiveContainer>
          </div>

          <div className="space-y-3 flex flex-col justify-center">
            {activeDemo.map((seg) => (
              <div key={seg.name} className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-semibold text-slate-900">{seg.name}</span>
                  <span className="rounded-full bg-rose-50 px-2.5 py-0.5 text-xs font-bold text-rose-700">
                    {seg.churn_rate}% churn
                  </span>
                </div>
                <div className="mt-2 h-2 w-full rounded-full bg-slate-200 overflow-hidden">
                  <div
                    className="h-full rounded-full bg-rose-500 transition-all"
                    style={{ width: `${Math.min(seg.churn_rate, 100)}%` }}
                  />
                </div>
                <p className="mt-2 text-xs text-slate-500">
                  {seg.churned.toLocaleString()} churned out of {seg.total.toLocaleString()} customers
                </p>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Tenure vs Churn Rate */}
      <div className="card p-5">
        <div className="mb-4">
          <h3 className="text-sm font-bold text-slate-900">Tenure Lifecycle Churn Curve</h3>
          <p className="text-xs text-slate-500">Churn rate across 12-month tenure cohorts</p>
        </div>
        <div className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={charts.tenure_vs_churn}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="name" tick={{ fontSize: 12 }} />
              <YAxis yAxisId="left" tick={{ fontSize: 12 }} />
              <YAxis yAxisId="right" orientation="right" unit="%" tick={{ fontSize: 12 }} />
              <Tooltip />
              <Legend />
              <Bar yAxisId="left" dataKey="total" name="Total Customers" fill="#e0e7ff" stroke="#6366f1" radius={[4, 4, 0, 0]} />
              <Line
                yAxisId="right"
                type="monotone"
                dataKey="churn_rate"
                name="Churn Rate (%)"
                stroke="#e11d48"
                strokeWidth={2.5}
                dot={{ r: 5 }}
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
