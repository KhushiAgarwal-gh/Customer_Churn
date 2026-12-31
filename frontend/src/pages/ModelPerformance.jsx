import React, { useCallback, useEffect, useState } from "react";
import { Award, CheckCircle2, Layers, Target, TrendingUp } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { churnApi, extractErrorMessage } from "../api/client";
import { StatCard } from "../components/StatCard";
import { ErrorState, LoadingState } from "../components/StateViews";

const MODEL_COLORS = {
  "Logistic Regression": "#4f46e5",
  "Decision Tree": "#f59e0b",
  "Random Forest": "#0d9488",
};

export default function ModelPerformance() {
  const [metricsData, setMetricsData] = useState(null);
  const [comparisonData, setComparisonData] = useState(null);
  const [selectedModelName, setSelectedModelName] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [m, c] = await Promise.all([
        churnApi.modelMetrics(),
        churnApi.modelComparison(),
      ]);
      setMetricsData(m);
      setComparisonData(c);
      setSelectedModelName(m.best_model_name);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (loading) return <LoadingState message="Loading real ML evaluation metrics..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!metricsData || !comparisonData) return null;

  const models = comparisonData.models || [];
  const activeModel =
    models.find((m) => m.model_name === selectedModelName) || models[0];

  const comparisonChartData = [
    "accuracy",
    "precision",
    "recall",
    "f1_score",
    "roc_auc",
  ].map((metric) => {
    const labelMap = {
      accuracy: "Accuracy",
      precision: "Precision",
      recall: "Recall",
      f1_score: "F1-Score",
      roc_auc: "ROC-AUC",
    };
    const row = { metric: labelMap[metric] };
    models.forEach((m) => {
      row[m.model_name] = Number((m[metric] * 100).toFixed(2));
    });
    return row;
  });

  // Build unified ROC curve data on shared FPR grid (0..1 step 0.02)
  const rocGrid = [];
  for (let i = 0; i <= 50; i++) {
    const fpr = Number((i / 50).toFixed(2));
    const point = { fpr, baseline: fpr };
    models.forEach((m) => {
      const curve = m.roc_curve || [];
      let bestTpr = 0;
      for (let j = 0; j < curve.length; j++) {
        if (curve[j].fpr <= fpr) bestTpr = curve[j].tpr;
        else break;
      }
      point[m.model_name] = Number(bestTpr.toFixed(4));
    });
    rocGrid.push(point);
  }

  const cm = activeModel?.confusion_matrix || [
    [0, 0],
    [0, 0],
  ];
  const [[tn, fp], [fn, tp]] = cm;
  const featureImportance = (activeModel?.feature_importance || []).slice(0, 12);

  return (
    <div className="space-y-6">
      {/* Best Model Banner */}
      <div className="card p-6 bg-gradient-to-r from-brand-700 to-slate-900 text-white border-0">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <div className="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-3 py-0.5 text-xs font-semibold">
              <Award className="h-3.5 w-3.5 text-amber-300" />
              Selected Production Model
            </div>
            <h2 className="mt-2 text-2xl font-bold">{metricsData.best_model_name}</h2>
            <p className="mt-1 text-xs text-indigo-100">
              Evaluated on {metricsData.test_samples.toLocaleString()} held-out test records
              (trained on {metricsData.train_samples.toLocaleString()} records · criterion:{" "}
              {metricsData.selection_criterion}).
            </p>
          </div>
          <div className="text-right">
            <p className="text-xs text-indigo-200">Held-Out ROC-AUC</p>
            <p className="text-3xl font-extrabold tabular-nums">
              {metricsData.metrics.roc_auc.toFixed(4)}
            </p>
            <p className="text-[11px] text-indigo-200">
              5-Fold CV: {metricsData.metrics.cv_roc_auc_mean.toFixed(4)} ±{" "}
              {metricsData.metrics.cv_roc_auc_std.toFixed(4)}
            </p>
          </div>
        </div>
      </div>

      {/* Best Model Metrics */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <StatCard
          title="Accuracy"
          value={`${(metricsData.metrics.accuracy * 100).toFixed(2)}%`}
          icon={CheckCircle2}
          tone="indigo"
        />
        <StatCard
          title="Precision"
          value={`${(metricsData.metrics.precision * 100).toFixed(2)}%`}
          icon={Target}
          tone="teal"
        />
        <StatCard
          title="Recall"
          value={`${(metricsData.metrics.recall * 100).toFixed(2)}%`}
          icon={TrendingUp}
          tone="amber"
        />
        <StatCard
          title="F1-Score"
          value={`${(metricsData.metrics.f1_score * 100).toFixed(2)}%`}
          icon={Layers}
          tone="emerald"
        />
        <StatCard
          title="ROC-AUC"
          value={metricsData.metrics.roc_auc.toFixed(4)}
          subtitle="Primary ranking metric"
          icon={Award}
          tone="indigo"
        />
      </div>

      {/* Comparison Chart + Table */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <div className="card p-5">
          <div className="mb-4">
            <h3 className="text-sm font-bold text-slate-900">Model Comparison Chart</h3>
            <p className="text-xs text-slate-500">Actual held-out test set scores (%)</p>
          </div>
          <div className="h-80">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={comparisonChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="metric" tick={{ fontSize: 12 }} />
                <YAxis domain={[0, 100]} unit="%" tick={{ fontSize: 12 }} />
                <Tooltip formatter={(val) => [`${val}%`, ""]} />
                <Legend />
                {models.map((m) => (
                  <Bar
                    key={m.model_name}
                    dataKey={m.model_name}
                    fill={MODEL_COLORS[m.model_name] || "#64748b"}
                    radius={[4, 4, 0, 0]}
                  />
                ))}
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card p-5">
          <div className="mb-4">
            <h3 className="text-sm font-bold text-slate-900">ROC Curves Comparison</h3>
            <p className="text-xs text-slate-500">True Positive Rate vs False Positive Rate</p>
          </div>
          <div className="h-80">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={rocGrid}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="fpr" tick={{ fontSize: 11 }} label={{ value: "False Positive Rate", position: "insideBottom", offset: -4, fontSize: 11 }} />
                <YAxis domain={[0, 1]} tick={{ fontSize: 11 }} label={{ value: "TPR", angle: -90, position: "insideLeft", fontSize: 11 }} />
                <Tooltip />
                <Legend />
                {models.map((m) => (
                  <Line
                    key={m.model_name}
                    type="monotone"
                    dataKey={m.model_name}
                    name={`${m.model_name} (${m.roc_auc.toFixed(3)})`}
                    stroke={MODEL_COLORS[m.model_name] || "#64748b"}
                    strokeWidth={m.is_best ? 3 : 2}
                    dot={false}
                  />
                ))}
                <Line
                  type="linear"
                  dataKey="baseline"
                  name="Random Baseline"
                  stroke="#94a3b8"
                  strokeDasharray="5 5"
                  dot={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Metrics Table */}
      <div className="card overflow-hidden">
        <div className="border-b border-slate-200 px-5 py-3.5">
          <h3 className="text-sm font-bold text-slate-900">Evaluation Metrics Matrix</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wider text-slate-500">
              <tr>
                <th className="px-4 py-3 text-left">Model</th>
                <th className="px-4 py-3 text-right">Accuracy</th>
                <th className="px-4 py-3 text-right">Precision</th>
                <th className="px-4 py-3 text-right">Recall</th>
                <th className="px-4 py-3 text-right">F1-Score</th>
                <th className="px-4 py-3 text-right">ROC-AUC</th>
                <th className="px-4 py-3 text-right">5-Fold CV AUC</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 bg-white">
              {models.map((m) => (
                <tr key={m.model_name} className={m.is_best ? "bg-indigo-50/40" : ""}>
                  <td className="px-4 py-3 font-semibold text-slate-900 flex items-center gap-2">
                    {m.model_name}
                    {m.is_best && (
                      <span className="rounded-full bg-brand-600 px-2 py-0.5 text-[10px] font-bold text-white">
                        BEST
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3 text-right tabular-nums">{(m.accuracy * 100).toFixed(2)}%</td>
                  <td className="px-4 py-3 text-right tabular-nums">{(m.precision * 100).toFixed(2)}%</td>
                  <td className="px-4 py-3 text-right tabular-nums">{(m.recall * 100).toFixed(2)}%</td>
                  <td className="px-4 py-3 text-right tabular-nums">{(m.f1_score * 100).toFixed(2)}%</td>
                  <td className="px-4 py-3 text-right font-bold tabular-nums text-brand-700">
                    {m.roc_auc.toFixed(4)}
                  </td>
                  <td className="px-4 py-3 text-right tabular-nums text-slate-600">
                    {m.cv_roc_auc_mean.toFixed(4)} ± {m.cv_roc_auc_std.toFixed(4)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Model Inspector: Confusion Matrix + Feature Importance */}
      <div className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="text-sm font-bold text-slate-900">Detailed Model Diagnostics</h3>
          <div className="flex flex-wrap gap-1.5 rounded-lg bg-slate-100 p-1">
            {models.map((m) => (
              <button
                key={m.model_name}
                onClick={() => setSelectedModelName(m.model_name)}
                className={`rounded-md px-3 py-1.5 text-xs font-semibold transition ${
                  activeModel?.model_name === m.model_name
                    ? "bg-white text-brand-600 shadow-sm"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                {m.model_name}
              </button>
            ))}
          </div>
        </div>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
          {/* Confusion Matrix */}
          <div className="card p-5 lg:col-span-2">
            <h4 className="text-sm font-bold text-slate-900 mb-1">
              Confusion Matrix — {activeModel?.model_name}
            </h4>
            <p className="text-xs text-slate-500 mb-4">Held-out test set counts</p>

            <div className="grid grid-cols-3 gap-2 text-center text-xs">
              <div />
              <div className="font-semibold text-slate-500 py-1">Pred: Retained</div>
              <div className="font-semibold text-slate-500 py-1">Pred: Churned</div>

              <div className="flex items-center justify-end pr-2 font-semibold text-slate-500">
                Actual: Retained
              </div>
              <div className="rounded-xl bg-emerald-100 border border-emerald-200 p-4">
                <p className="text-xl font-extrabold text-emerald-900 tabular-nums">{tn}</p>
                <p className="text-[10px] font-semibold text-emerald-700 mt-0.5">True Negative</p>
              </div>
              <div className="rounded-xl bg-amber-50 border border-amber-200 p-4">
                <p className="text-xl font-extrabold text-amber-900 tabular-nums">{fp}</p>
                <p className="text-[10px] font-semibold text-amber-700 mt-0.5">False Positive</p>
              </div>

              <div className="flex items-center justify-end pr-2 font-semibold text-slate-500">
                Actual: Churned
              </div>
              <div className="rounded-xl bg-rose-50 border border-rose-200 p-4">
                <p className="text-xl font-extrabold text-rose-900 tabular-nums">{fn}</p>
                <p className="text-[10px] font-semibold text-rose-700 mt-0.5">False Negative</p>
              </div>
              <div className="rounded-xl bg-brand-100 border border-brand-200 p-4">
                <p className="text-xl font-extrabold text-brand-900 tabular-nums">{tp}</p>
                <p className="text-[10px] font-semibold text-brand-700 mt-0.5">True Positive</p>
              </div>
            </div>
          </div>

          {/* Feature Importance */}
          <div className="card p-5 lg:col-span-3">
            <h4 className="text-sm font-bold text-slate-900 mb-1">
              Top Feature Importances — {activeModel?.model_name}
            </h4>
            <p className="text-xs text-slate-500 mb-4">
              Normalized {featureImportance[0]?.type === "abs_coefficient" ? "|coefficient| weights" : "Gini importances"}
            </p>
            <div className="h-80">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={featureImportance}
                  layout="vertical"
                  margin={{ left: 14, right: 20, top: 4, bottom: 4 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis type="number" tick={{ fontSize: 11 }} />
                  <YAxis
                    type="category"
                    dataKey="label"
                    width={150}
                    tick={{ fontSize: 11 }}
                  />
                  <Tooltip formatter={(val) => [`${(val * 100).toFixed(2)}%`, "Importance"]} />
                  <Bar
                    dataKey="importance"
                    fill={MODEL_COLORS[activeModel?.model_name] || "#4f46e5"}
                    radius={[0, 4, 4, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      </div>

      {/* Matplotlib / Seaborn Plots */}
      <div className="card p-5">
        <div className="mb-4">
          <h3 className="text-sm font-bold text-slate-900">
            Generated Analysis Plots (Matplotlib & Seaborn)
          </h3>
          <p className="text-xs text-slate-500">
            Static artifacts produced directly by the backend training pipeline.
          </p>
        </div>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {[
            { file: "correlation_heatmap.png", title: "Numeric Correlation Heatmap" },
            { file: "churn_distribution.png", title: "Dataset Churn Distribution" },
          ].map((p) => (
            <div key={p.file} className="rounded-xl border border-slate-200 p-3 bg-slate-50/50">
              <p className="text-xs font-semibold text-slate-700 mb-2">{p.title}</p>
              <img
                src={churnApi.plotUrl(p.file)}
                alt={p.title}
                className="w-full rounded-lg border border-slate-100 bg-white"
                loading="lazy"
              />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
