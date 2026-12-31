import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  ArrowRight,
  DollarSign,
  Percent,
  Sparkles,
  UserCheck,
  UserMinus,
  Users,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { churnApi, extractErrorMessage } from "../api/client";
import { StatCard } from "../components/StatCard";
import { ErrorState, LoadingState } from "../components/StateViews";

const PIE_COLORS = ["#0d9488", "#e11d48"];
const RISK_COLORS = {
  "Low Risk": "#10b981",
  "Medium Risk": "#f59e0b",
  "High Risk": "#e11d48",
};

export default function Overview() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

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

  if (loading) return <LoadingState message="Computing live churn metrics from database..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!data) return null;

  const { kpis, charts, best_model_name, recent_predictions_count } = data;

  return (
    <div className="space-y-6">
      {/* Hero Banner */}
      <div className="card p-6 bg-gradient-to-r from-slate-900 via-slate-800 to-brand-900 text-white border-0 shadow-md">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-2.5 py-0.5 text-xs font-medium text-indigo-100">
              Active Model: {best_model_name || "Loading..."}
            </span>
            <h2 className="mt-2 text-2xl font-bold tracking-tight">
              Churn Retention Command Center
            </h2>
            <p className="mt-1 text-sm text-slate-300 max-w-2xl">
              Real-time risk intelligence computed from {kpis.total_customers.toLocaleString()} stored
              customer records. ${kpis.monthly_revenue_at_risk.toLocaleString()} in monthly recurring
              revenue is currently classified as high risk.
            </p>
          </div>
          <div className="flex flex-wrap gap-2.5 shrink-0">
            <Link
              to="/predict"
              className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white shadow hover:bg-brand-500 transition"
            >
              <Sparkles className="h-4 w-4" />
              Run Prediction
            </Link>
            <Link
              to="/batch-predict"
              className="inline-flex items-center gap-2 rounded-lg bg-white/10 px-4 py-2 text-sm font-semibold text-white hover:bg-white/20 transition"
            >
              Batch Score CSV
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>
      </div>

      {/* Primary KPI Grid */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5">
        <StatCard
          title="Total Customers"
          value={kpis.total_customers.toLocaleString()}
          subtitle={`Avg tenure: ${kpis.avg_tenure} mo`}
          icon={Users}
          tone="indigo"
        />
        <StatCard
          title="Churned Customers"
          value={kpis.churned_customers.toLocaleString()}
          subtitle="Historical labeled churn"
          icon={UserMinus}
          tone="rose"
        />
        <StatCard
          title="Retained Customers"
          value={kpis.retained_customers.toLocaleString()}
          subtitle="Active loyal base"
          icon={UserCheck}
          tone="teal"
        />
        <StatCard
          title="Overall Churn Rate"
          value={`${kpis.churn_rate}%`}
          subtitle={`Avg bill: $${kpis.avg_monthly_charges}/mo`}
          icon={Percent}
          tone="amber"
        />
        <StatCard
          title="High-Risk Customers"
          value={kpis.high_risk_customers.toLocaleString()}
          subtitle={`$${kpis.monthly_revenue_at_risk.toLocaleString()}/mo at risk`}
          icon={AlertTriangle}
          tone="rose"
        />
      </div>

      {/* Row 1 Charts: Distribution + Risk */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="card p-5">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h3 className="text-sm font-bold text-slate-900">Churn vs Retention Distribution</h3>
              <p className="text-xs text-slate-500">Breakdown of labeled customers in database</p>
            </div>
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={charts.churn_distribution}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={62}
                  outerRadius={96}
                  paddingAngle={4}
                  label={({ name, percentage }) => `${name} (${percentage}%)`}
                >
                  {charts.churn_distribution.map((entry, idx) => (
                    <Cell key={entry.name} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip formatter={(val) => [val.toLocaleString(), "Customers"]} />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card p-5">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h3 className="text-sm font-bold text-slate-900">ML-Predicted Risk Segments</h3>
              <p className="text-xs text-slate-500">
                Low (&lt;{(data.medium_risk_threshold * 100).toFixed(0)}%), Medium, High (≥
                {(data.high_risk_threshold * 100).toFixed(0)}%)
              </p>
            </div>
            <Link to="/customers" className="text-xs font-semibold text-brand-600 hover:text-brand-700">
              Inspect list →
            </Link>
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.risk_distribution} margin={{ top: 10, right: 20, left: 0, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip formatter={(val) => [val.toLocaleString(), "Customers"]} />
                <Bar dataKey="value" radius={[6, 6, 0, 0]} maxBarSize={72}>
                  {charts.risk_distribution.map((entry) => (
                    <Cell key={entry.name} fill={RISK_COLORS[entry.name] || "#6366f1"} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Row 2 Charts: Contract + Tenure */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="card p-5">
          <div className="mb-4">
            <h3 className="text-sm font-bold text-slate-900">Contract Type vs Churn</h3>
            <p className="text-xs text-slate-500">Month-to-month contracts drive the majority of churn</p>
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.contract_vs_churn}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="retained" name="Retained" fill="#0d9488" radius={[4, 4, 0, 0]} />
                <Bar dataKey="churned" name="Churned" fill="#e11d48" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card p-5">
          <div className="mb-4">
            <h3 className="text-sm font-bold text-slate-900">Tenure Cohorts vs Churn</h3>
            <p className="text-xs text-slate-500">Customer retention improves sharply after the first 12 months</p>
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.tenure_vs_churn}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="retained" name="Retained" fill="#0d9488" radius={[4, 4, 0, 0]} />
                <Bar dataKey="churned" name="Churned" fill="#e11d48" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Quick Footer Summary */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <Link to="/analytics" className="card p-4 hover:border-brand-300 transition flex items-center justify-between">
          <div>
            <p className="text-xs font-medium text-slate-500">Deep-Dive Analytics</p>
            <p className="text-sm font-bold text-slate-900 mt-0.5">Charges, Payment & Demographics</p>
          </div>
          <ArrowRight className="h-4 w-4 text-slate-400" />
        </Link>
        <Link to="/model-performance" className="card p-4 hover:border-brand-300 transition flex items-center justify-between">
          <div>
            <p className="text-xs font-medium text-slate-500">Model Validation</p>
            <p className="text-sm font-bold text-slate-900 mt-0.5">Compare LR, DT & Random Forest</p>
          </div>
          <ArrowRight className="h-4 w-4 text-slate-400" />
        </Link>
        <Link to="/history" className="card p-4 hover:border-brand-300 transition flex items-center justify-between">
          <div className="flex items-center gap-3">
            <DollarSign className="h-5 w-5 text-brand-600 hidden" />
            <div>
              <p className="text-xs font-medium text-slate-500">Prediction Audit Log</p>
              <p className="text-sm font-bold text-slate-900 mt-0.5">
                {recent_predictions_count.toLocaleString()} stored predictions
              </p>
            </div>
          </div>
          <ArrowRight className="h-4 w-4 text-slate-400" />
        </Link>
      </div>
    </div>
  );
}
