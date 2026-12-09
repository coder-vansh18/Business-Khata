import React from "react";
import { useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowDownLeft,
  ArrowUpRight,
  Landmark,
  Plus,
  Receipt,
  ShoppingBag,
  TrendingUp,
  Wallet,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiRequest } from "../api/client";
import { useApp } from "../context/AppContext";
import { formatDateIN, formatINR } from "../utils/format";

interface DashboardData {
  total_sales_month: string;
  total_purchases_month: string;
  gross_profit_month: string;
  verified_gross_profit: string;
  provisional_gross_profit: string;
  incomplete_cost_sales: string;
  incomplete_cost_count: number;
  net_profit_month: string;
  customer_receivables: string;
  supplier_payables: string;
  cash_balance: string;
  bank_balance: string;
  recent_transactions: Array<{
    id: string;
    transaction_number: string;
    transaction_type: string;
    transaction_date: string;
    contact_name: string | null;
    total_amount: string;
    paid_amount: string;
    payment_method: string | null;
  }>;
  top_customers: Array<{
    contact_id: string;
    name: string;
    total_amount: string;
    outstanding: string;
  }>;
  top_products: Array<{
    item_name: string;
    quantity: string;
    unit: string;
    revenue: string;
    gross_profit: string;
  }>;
  trends: Array<{
    label: string;
    sales: string;
    purchases: string;
    gross_profit: string;
    net_profit: string;
  }>;
  pending_payments_count: number;
}

export const DashboardPage: React.FC = () => {
  const { t } = useApp();
  const navigate = useNavigate();

  const { data, isLoading, error } = useQuery({
    queryKey: ["dashboard"],
    queryFn: () => apiRequest<DashboardData>("/dashboard"),
  });

  if (isLoading) {
    return <div className="py-12 text-center text-slate-500">Loading dashboard...</div>;
  }

  if (error || !data) {
    return (
      <div className="p-4 rounded-xl bg-rose-50 text-rose-700 text-sm">
        {error instanceof Error ? error.message : "Failed to load dashboard"}
      </div>
    );
  }

  const kpis = [
    {
      label: t("salesThisMonth"),
      value: formatINR(data.total_sales_month),
      icon: TrendingUp,
      color: "text-blue-700 bg-blue-50 dark:bg-blue-950/50 dark:text-blue-300",
    },
    {
      label: t("purchasesThisMonth"),
      value: formatINR(data.total_purchases_month),
      icon: ShoppingBag,
      color: "text-amber-700 bg-amber-50 dark:bg-amber-950/50 dark:text-amber-300",
    },
    {
      label: `${t("grossProfit")} (Verified)`,
      value: formatINR(data.verified_gross_profit ?? data.gross_profit_month),
      icon: TrendingUp,
      color: "text-emerald-700 bg-emerald-50 dark:bg-emerald-950/50 dark:text-emerald-300",
    },
    {
      label: t("netProfit"),
      value: formatINR(data.net_profit_month),
      icon: TrendingUp,
      color: "text-teal-700 bg-teal-50 dark:bg-teal-950/50 dark:text-teal-300",
    },
    {
      label: t("receivables"),
      value: formatINR(data.customer_receivables),
      icon: ArrowDownLeft,
      color: "text-emerald-700 bg-emerald-50 dark:bg-emerald-950/50 dark:text-emerald-300",
    },
    {
      label: t("payables"),
      value: formatINR(data.supplier_payables),
      icon: ArrowUpRight,
      color: "text-rose-700 bg-rose-50 dark:bg-rose-950/50 dark:text-rose-300",
    },
    {
      label: t("cashBalance"),
      value: formatINR(data.cash_balance),
      icon: Wallet,
      color: "text-indigo-700 bg-indigo-50 dark:bg-indigo-950/50 dark:text-indigo-300",
    },
    {
      label: t("bankBalance"),
      value: formatINR(data.bank_balance),
      icon: Landmark,
      color: "text-sky-700 bg-sky-50 dark:bg-sky-950/50 dark:text-sky-300",
    },
  ];

  const chartData = data.trends.map((pt) => ({
    label: pt.label,
    sales: Number(pt.sales),
    purchases: Number(pt.purchases),
    profit: Number(pt.gross_profit),
  }));

  const quickActions = [
    { label: t("addSale"), type: "sale", cls: "bg-blue-700 text-white" },
    { label: t("addPurchase"), type: "purchase", cls: "bg-amber-600 text-white" },
    { label: t("receivePayment"), type: "payment_received", cls: "bg-emerald-600 text-white" },
    { label: t("makePayment"), type: "payment_made", cls: "bg-rose-600 text-white" },
    { label: t("addExpense"), type: "expense", cls: "bg-slate-700 text-white" },
  ];

  return (
    <div className="space-y-6">
      {/* Quick Actions */}
      <section>
        <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-2.5">
          {t("quickActions")}
        </h2>
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-2.5">
          {quickActions.map((qa) => (
            <button
              key={qa.type}
              onClick={() => navigate(`/add?type=${qa.type}`)}
              className={`flex items-center justify-center gap-1.5 px-2.5 py-2.5 rounded-xl text-xs sm:text-sm font-semibold shadow-sm active:scale-[0.98] transition text-center leading-tight ${qa.cls}`}
            >
              <Plus className="w-4 h-4 shrink-0" />
              <span>{qa.label}</span>
            </button>
          ))}
        </div>
      </section>

      {/* KPI Cards */}
      {data.incomplete_cost_count > 0 && (
        <div
          onClick={() => navigate("/reports")}
          className="cursor-pointer p-3.5 rounded-2xl bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-900 flex flex-wrap items-center justify-between gap-2 text-xs"
        >
          <div className="text-amber-900 dark:text-amber-200 font-medium">
            {data.incomplete_cost_count} incomplete-cost sale(s) ({formatINR(data.incomplete_cost_sales)}) — Provisional GP:{" "}
            <span className="font-bold tabular-nums">{formatINR(data.provisional_gross_profit)}</span>
          </div>
          <span className="font-semibold text-amber-800 dark:text-amber-300 underline">Reconcile in Reports →</span>
        </div>
      )}
      <section className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        {kpis.map((k) => (
          <div
            key={k.label}
            className="bg-white dark:bg-slate-900 rounded-2xl p-4 border border-slate-200 dark:border-slate-800 shadow-sm"
          >
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-medium text-slate-500 dark:text-slate-400">{k.label}</span>
              <span className={`p-1.5 rounded-lg ${k.color}`}>
                <k.icon className="w-4 h-4" />
              </span>
            </div>
            <div className="text-lg sm:text-xl font-bold text-slate-900 dark:text-white tabular-nums">
              {k.value}
            </div>
          </div>
        ))}
      </section>

      {/* Chart + Pending Summary */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2 bg-white dark:bg-slate-900 rounded-2xl p-4 border border-slate-200 dark:border-slate-800 shadow-sm">
          <div className="flex items-center justify-between mb-3">
            <h3 className="font-semibold text-sm text-slate-900 dark:text-white">{t("salesTrend")}</h3>
            <span className="text-xs text-slate-500">
              {t("pendingPayments")}: {data.pending_payments_count}
            </span>
          </div>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="sales" name={t("addSale")} fill="#1d4ed8" radius={[4, 4, 0, 0]} />
                <Bar dataKey="purchases" name={t("addPurchase")} fill="#d97706" radius={[4, 4, 0, 0]} />
                <Bar dataKey="profit" name={t("grossProfit")} fill="#059669" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Top Customers & Products */}
        <div className="bg-white dark:bg-slate-900 rounded-2xl p-4 border border-slate-200 dark:border-slate-800 shadow-sm space-y-4">
          <div>
            <h3 className="font-semibold text-sm text-slate-900 dark:text-white mb-2">{t("topCustomers")}</h3>
            {data.top_customers.length === 0 ? (
              <p className="text-xs text-slate-400">{t("noData")}</p>
            ) : (
              <div className="space-y-2">
                {data.top_customers.map((c) => (
                  <div
                    key={c.contact_id}
                    onClick={() => navigate(`/contacts/${c.contact_id}`)}
                    className="flex items-center justify-between text-sm cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800 p-1.5 rounded-lg"
                  >
                    <span className="font-medium truncate">{c.name}</span>
                    <span className="font-semibold tabular-nums text-blue-700 dark:text-blue-400">
                      {formatINR(c.total_amount)}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="border-t border-slate-100 dark:border-slate-800 pt-3">
            <h3 className="font-semibold text-sm text-slate-900 dark:text-white mb-2">{t("topProducts")}</h3>
            {data.top_products.length === 0 ? (
              <p className="text-xs text-slate-400">{t("noData")}</p>
            ) : (
              <div className="space-y-2">
                {data.top_products.map((p) => (
                  <div key={p.item_name} className="flex items-center justify-between text-sm">
                    <div className="min-w-0">
                      <div className="font-medium truncate">{p.item_name}</div>
                      <div className="text-xs text-slate-500">
                        {Number(p.quantity)} {p.unit}
                      </div>
                    </div>
                    <span className="font-semibold tabular-nums">{formatINR(p.revenue)}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Recent Transactions */}
      <section className="bg-white dark:bg-slate-900 rounded-2xl p-4 border border-slate-200 dark:border-slate-800 shadow-sm">
        <h3 className="font-semibold text-sm text-slate-900 dark:text-white mb-3 flex items-center gap-2">
          <Receipt className="w-4 h-4 text-blue-700" />
          {t("recentTransactions")}
        </h3>
        {data.recent_transactions.length === 0 ? (
          <p className="text-sm text-slate-400 py-4 text-center">{t("noData")}</p>
        ) : (
          <div className="divide-y divide-slate-100 dark:divide-slate-800">
            {data.recent_transactions.map((tx) => (
              <div key={tx.id} className="py-2.5 flex items-center justify-between gap-3">
                <div className="min-w-0">
                  <div className="text-sm font-semibold text-slate-900 dark:text-white truncate">
                    {tx.contact_name || tx.transaction_type.replace("_", " ").toUpperCase()}
                  </div>
                  <div className="text-xs text-slate-500">
                    {tx.transaction_number} • {formatDateIN(tx.transaction_date)} •{" "}
                    {tx.transaction_type.replace("_", " ")}
                  </div>
                </div>
                <div className="text-right shrink-0">
                  <div className="text-sm font-bold tabular-nums">{formatINR(tx.total_amount)}</div>
                  <div className="text-[11px] text-slate-500 uppercase">{tx.payment_method || "credit"}</div>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
};
