import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { ToastProvider } from "./components/Toast";
import Overview from "./pages/Overview";
import CustomerAnalytics from "./pages/CustomerAnalytics";
import CustomerManagement from "./pages/CustomerManagement";
import ChurnPrediction from "./pages/ChurnPrediction";
import BatchPrediction from "./pages/BatchPrediction";
import ModelPerformance from "./pages/ModelPerformance";
import PredictionHistory from "./pages/PredictionHistory";
import Reports from "./pages/Reports";

export default function App() {
  return (
    <ToastProvider>
      <BrowserRouter>
        <Layout>
          <Routes>
            <Route path="/" element={<Overview />} />
            <Route path="/analytics" element={<CustomerAnalytics />} />
            <Route path="/customers" element={<CustomerManagement />} />
            <Route path="/predict" element={<ChurnPrediction />} />
            <Route path="/batch-predict" element={<BatchPrediction />} />
            <Route path="/model-performance" element={<ModelPerformance />} />
            <Route path="/history" element={<PredictionHistory />} />
            <Route path="/reports" element={<Reports />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Layout>
      </BrowserRouter>
    </ToastProvider>
  );
}
