import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, FileSpreadsheet, RefreshCw } from "lucide-react";
import { apiRequest, downloadFile } from "../api/client";
import { useApp } from "../context/AppContext";
import { formatDateIN, formatINR } from "../utils/format";

interface ReportData {
  start_date: string;
  end_date: string;
  summary: Record<string, string>;
  sales_rows: Array<{
    id?: string;
    transaction_number: string;
    date: string;
    contact_name: string;
    total_amount: string;
    cogs: string;
    gross_profit: string;
    has_incomplete_cost: boolean;
    cost_status?: string;
  }>;
  purchase_rows: Array<{
    transaction_number: string;
    date: string;
    contact_name: string;
    total_amount: string;
    paid_amount: string;
    outstanding_amount: string;
  }>;
  product_rows: Array<{
    item_name: string;
    unit: string;
    quantity: string;
    sales_amount: string;
    cogs: string;
    gross_profit: string;
  }>;
  customer_outstanding: Array<{ id: string; name: string; phone?: string; amount: string }>;
  supplier_outstanding: Array<{ id: string; name: string; phone?: string; amount: string }>;
  daily_summary: Array<{
    date: string;
    sales: string;
    purchases: string;
    expenses: string;
    gross_profit: string;
    net_profit: string;
  }>;
}

export const ReportsPage: React.FC = () => {
  const { t } = useApp();
  const qc = useQueryClient();
  const [preset, setPreset] = useState("this_month");
  const [customStart, setCustomStart] = useState("");
  const [customEnd, setCustomEnd] = useState("");
  const [activeTab, setActiveTab] = useState<
    "summary" | "sales" | "purchases" | "products" | "outstanding" | "daily"
  >("summary");

  const queryQS =
    preset === "custom" && customStart && customEnd
      ? `start_date=${customStart}&end_date=${customEnd}`
      : `preset=${preset}`;

  const { data, isLoading } = useQuery({
    queryKey: ["reports", queryQS],
    queryFn: () => apiRequest<ReportData>(`/reports?${queryQS}`),
  });

  const reconcileMutation = useMutation({
    mutationFn: (txId: string) =>
      apiRequest(`/transactions/${txId}/reconcile-cost`, { method: "POST" }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["reports"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });

  const presets = [
    { id: "today", label: t("today") },
    { id: "yesterday", label: t("yesterday") },
    { id: "this_week", label: t("thisWeek") },
    { id: "this_month", label: t("thisMonth") },
    { id: "previous_month", label: t("previousMonth") },
    { id: "financial_year", label: t("financialYear") },
    { id: "custom", label: t("custom") },
  ];

  return (
    <div className="space-y-4">
      {/* Header + Export */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-bold">{t("reports")}</h2>
        <div className="flex items-center gap-2">
          <button
            onClick={() => downloadFile(`/reports/export/pdf?${queryQS}`, `report-${preset}.pdf`)}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-blue-700 text-white text-xs font-semibold"
          >
            <Download className="w-3.5 h-3.5" /> {t("exportPdf")}
          </button>
          <button
            onClick={() => downloadFile(`/reports/export/excel?${queryQS}`, `report-${preset}.xlsx`)}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-emerald-700 text-white text-xs font-semibold"
          >
            <FileSpreadsheet className="w-3.5 h-3.5" /> {t("exportExcel")}
          </button>
        </div>
      </div>

      {/* Period Filters */}
      <div className="flex flex-wrap gap-1.5">
        {presets.map((p) => (
          <button
            key={p.id}
            onClick={() => setPreset(p.id)}
            className={`px-3 py-1.5 rounded-xl text-xs font-semibold ${
              preset === p.id
                ? "bg-blue-700 text-white"
                : "bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
            }`}
          >
            {p.label}
          </button>
        ))}
      </div>

      {preset === "custom" && (
        <div className="grid grid-cols-2 gap-3 bg-white dark:bg-slate-900 p-3 rounded-xl border border-slate-200 dark:border-slate-800">
          <input
            type="date"
            value={customStart}
            onChange={(e) => setCustomStart(e.target.value)}
            className="px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent text-xs"
          />
          <input
            type="date"
            value={customEnd}
            onChange={(e) => setCustomEnd(e.target.value)}
            className="px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent text-xs"
          />
        </div>
      )}

      {/* Report Tabs */}
      <div className="flex overflow-x-auto gap-1.5 pb-1">
        {(
          [
            ["summary", "Summary & P&L"],
            ["sales", "Sales"],
            ["purchases", "Purchases"],
            ["products", "Product Profit"],
            ["outstanding", "Outstanding"],
            ["daily", "Daily Summary"],
          ] as const
        ).map(([id, label]) => (
          <button
            key={id}
            onClick={() => setActiveTab(id)}
            className={`px-3 py-2 rounded-xl text-xs font-semibold whitespace-nowrap ${
              activeTab === id
                ? "bg-slate-900 text-white dark:bg-white dark:text-slate-900"
                : "bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {isLoading || !data ? (
        <div className="py-10 text-center text-slate-500">Loading reports...</div>
      ) : (
        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 overflow-hidden">
          {activeTab === "summary" && (
            <div className="p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
              {Object.entries(data.summary).map(([k, v]) => (
                <div key={k} className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60">
                  <div className="text-xs text-slate-500 capitalize">{k.replace(/_/g, " ")}</div>
                  <div className="text-base font-bold tabular-nums mt-0.5">
                    {k === "incomplete_cost_count" ? String(v) : formatINR(v)}
                  </div>
                </div>
              ))}
            </div>
          )}

          {activeTab === "sales" && (
            <div className="overflow-x-auto">
              <table className="w-full text-xs sm:text-sm">
                <thead className="bg-slate-50 dark:bg-slate-800 text-slate-500">
                  <tr>
                    <th className="text-left p-3">Invoice</th>
                    <th className="text-left p-3">{t("date")}</th>
                    <th className="text-left p-3">Customer</th>
                    <th className="text-right p-3">Sales</th>
                    <th className="text-right p-3">COGS</th>
                    <th className="text-right p-3">Gross Profit</th>
                    <th className="text-right p-3">Cost Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {data.sales_rows.map((r) => (
                    <tr key={r.transaction_number}>
                      <td className="p-3 font-medium">{r.transaction_number}</td>
                      <td className="p-3">{formatDateIN(r.date)}</td>
                      <td className="p-3">{r.contact_name}</td>
                      <td className="p-3 text-right tabular-nums">{formatINR(r.total_amount)}</td>
                      <td className="p-3 text-right tabular-nums">{formatINR(r.cogs)}</td>
                      <td className="p-3 text-right tabular-nums font-semibold text-emerald-700">
                        {formatINR(r.gross_profit)}
                        {r.has_incomplete_cost && <span className="text-amber-600 ml-1">*</span>}
                      </td>
                      <td className="p-3 text-right">
                        {r.has_incomplete_cost && r.id ? (
                          <button
                            onClick={() => reconcileMutation.mutate(r.id!)}
                            disabled={reconcileMutation.isPending}
                            className="inline-flex items-center gap-1 px-2 py-1 rounded-lg bg-amber-100 text-amber-800 text-xs font-semibold"
                          >
                            <RefreshCw className="w-3 h-3" /> Reconcile
                          </button>
                        ) : (
                          <span className="text-xs font-medium capitalize text-emerald-700">
                            {r.cost_status || "complete"}
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {activeTab === "purchases" && (
            <div className="overflow-x-auto">
              <table className="w-full text-xs sm:text-sm">
                <thead className="bg-slate-50 dark:bg-slate-800 text-slate-500">
                  <tr>
                    <th className="text-left p-3">Bill #</th>
                    <th className="text-left p-3">{t("date")}</th>
                    <th className="text-left p-3">Supplier</th>
                    <th className="text-right p-3">Total</th>
                    <th className="text-right p-3">Paid</th>
                    <th className="text-right p-3">Outstanding</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {data.purchase_rows.map((r) => (
                    <tr key={r.transaction_number}>
                      <td className="p-3 font-medium">{r.transaction_number}</td>
                      <td className="p-3">{formatDateIN(r.date)}</td>
                      <td className="p-3">{r.contact_name}</td>
                      <td className="p-3 text-right tabular-nums">{formatINR(r.total_amount)}</td>
                      <td className="p-3 text-right tabular-nums">{formatINR(r.paid_amount)}</td>
                      <td className="p-3 text-right tabular-nums font-semibold text-rose-700">
                        {formatINR(r.outstanding_amount)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {activeTab === "products" && (
            <div className="overflow-x-auto">
              <table className="w-full text-xs sm:text-sm">
                <thead className="bg-slate-50 dark:bg-slate-800 text-slate-500">
                  <tr>
                    <th className="text-left p-3">Product</th>
                    <th className="text-right p-3">Qty</th>
                    <th className="text-right p-3">Sales</th>
                    <th className="text-right p-3">COGS</th>
                    <th className="text-right p-3">Profit</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {data.product_rows.map((r) => (
                    <tr key={r.item_name}>
                      <td className="p-3 font-medium">{r.item_name}</td>
                      <td className="p-3 text-right tabular-nums">
                        {Number(r.quantity)} {r.unit}
                      </td>
                      <td className="p-3 text-right tabular-nums">{formatINR(r.sales_amount)}</td>
                      <td className="p-3 text-right tabular-nums">{formatINR(r.cogs)}</td>
                      <td className="p-3 text-right tabular-nums font-semibold text-emerald-700">
                        {formatINR(r.gross_profit)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {activeTab === "outstanding" && (
            <div className="p-4 grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <h4 className="font-semibold text-sm text-emerald-700 mb-2">{t("receivables")}</h4>
                <div className="divide-y divide-slate-100 dark:divide-slate-800">
                  {data.customer_outstanding.map((c) => (
                    <div key={c.id} className="py-2 flex justify-between text-sm">
                      <span>{c.name}</span>
                      <span className="font-bold tabular-nums">{formatINR(c.amount)}</span>
                    </div>
                  ))}
                </div>
              </div>
              <div>
                <h4 className="font-semibold text-sm text-rose-700 mb-2">{t("payables")}</h4>
                <div className="divide-y divide-slate-100 dark:divide-slate-800">
                  {data.supplier_outstanding.map((c) => (
                    <div key={c.id} className="py-2 flex justify-between text-sm">
                      <span>{c.name}</span>
                      <span className="font-bold tabular-nums">{formatINR(c.amount)}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {activeTab === "daily" && (
            <div className="overflow-x-auto">
              <table className="w-full text-xs sm:text-sm">
                <thead className="bg-slate-50 dark:bg-slate-800 text-slate-500">
                  <tr>
                    <th className="text-left p-3">{t("date")}</th>
                    <th className="text-right p-3">Sales</th>
                    <th className="text-right p-3">Purchases</th>
                    <th className="text-right p-3">Expenses</th>
                    <th className="text-right p-3">Net Profit</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {data.daily_summary.map((d) => (
                    <tr key={d.date}>
                      <td className="p-3">{formatDateIN(d.date)}</td>
                      <td className="p-3 text-right tabular-nums">{formatINR(d.sales)}</td>
                      <td className="p-3 text-right tabular-nums">{formatINR(d.purchases)}</td>
                      <td className="p-3 text-right tabular-nums">{formatINR(d.expenses)}</td>
                      <td className="p-3 text-right tabular-nums font-semibold">{formatINR(d.net_profit)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
