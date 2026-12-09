import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { RotateCcw } from "lucide-react";
import { apiRequest } from "../api/client";
import { useApp } from "../context/AppContext";
import { formatDateIN, formatINR, todayISO } from "../utils/format";

interface DailyKhataData {
  date: string;
  opening_cash: string;
  cash_in: string;
  cash_out: string;
  closing_cash: string;
  opening_bank: string;
  bank_in: string;
  bank_out: string;
  closing_bank: string;
  total_sales: string;
  total_purchases: string;
  total_expenses: string;
  total_customer_collections: string;
  total_supplier_payments: string;
  transactions: Array<{
    id: string;
    transaction_number: string;
    transaction_type: string;
    contact_name?: string;
    total_amount: string;
    paid_amount: string;
    payment_method?: string;
    notes?: string;
  }>;
}

export const DailyKhataPage: React.FC = () => {
  const { t } = useApp();
  const qc = useQueryClient();
  const [selectedDate, setSelectedDate] = useState(todayISO());

  const { data, isLoading } = useQuery({
    queryKey: ["daily-khata", selectedDate],
    queryFn: () => apiRequest<DailyKhataData>(`/daily-khata?target_date=${selectedDate}`),
  });

  const reverseMutation = useMutation({
    mutationFn: ({ id, reason }: { id: string; reason: string }) =>
      apiRequest(`/transactions/${id}/reverse`, {
        method: "POST",
        body: JSON.stringify({ reason }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["daily-khata"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      qc.invalidateQueries({ queryKey: ["contacts"] });
    },
  });

  const handleReverse = (id: string, num: string) => {
    const reason = window.prompt(`${t("reversalReason")} (${num}):`);
    if (reason && reason.trim().length >= 3) {
      reverseMutation.mutate({ id, reason: reason.trim() });
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-3 bg-white dark:bg-slate-900 p-4 rounded-2xl border border-slate-200 dark:border-slate-800">
        <div>
          <h2 className="font-bold text-base">{t("dailyKhata")}</h2>
          <p className="text-xs text-slate-500">{formatDateIN(selectedDate)}</p>
        </div>
        <input
          type="date"
          value={selectedDate}
          onChange={(e) => setSelectedDate(e.target.value)}
          className="px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
        />
      </div>

      {isLoading || !data ? (
        <div className="py-10 text-center text-slate-500">Loading...</div>
      ) : (
        <>
          {/* Cash & Bank Boxes */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <div className="bg-white dark:bg-slate-900 rounded-2xl p-4 border border-slate-200 dark:border-slate-800 space-y-2">
              <div className="font-semibold text-sm text-indigo-700 dark:text-indigo-400">
                {t("cashBalance")}
              </div>
              <div className="grid grid-cols-2 gap-2 text-xs">
                <div className="text-slate-500">{t("openingBalance")}:</div>
                <div className="text-right tabular-nums font-medium">{formatINR(data.opening_cash)}</div>
                <div className="text-emerald-600">+ {t("cashIn")}:</div>
                <div className="text-right tabular-nums text-emerald-700">{formatINR(data.cash_in)}</div>
                <div className="text-rose-600">- {t("cashOut")}:</div>
                <div className="text-right tabular-nums text-rose-700">{formatINR(data.cash_out)}</div>
              </div>
              <div className="pt-2 border-t border-slate-100 dark:border-slate-800 flex justify-between font-bold text-sm">
                <span>{t("closingCash")}</span>
                <span className="tabular-nums">{formatINR(data.closing_cash)}</span>
              </div>
            </div>

            <div className="bg-white dark:bg-slate-900 rounded-2xl p-4 border border-slate-200 dark:border-slate-800 space-y-2">
              <div className="font-semibold text-sm text-sky-700 dark:text-sky-400">
                {t("bankBalance")}
              </div>
              <div className="grid grid-cols-2 gap-2 text-xs">
                <div className="text-slate-500">{t("openingBalance")}:</div>
                <div className="text-right tabular-nums font-medium">{formatINR(data.opening_bank)}</div>
                <div className="text-emerald-600">+ {t("bankIn")}:</div>
                <div className="text-right tabular-nums text-emerald-700">{formatINR(data.bank_in)}</div>
                <div className="text-rose-600">- {t("bankOut")}:</div>
                <div className="text-right tabular-nums text-rose-700">{formatINR(data.bank_out)}</div>
              </div>
              <div className="pt-2 border-t border-slate-100 dark:border-slate-800 flex justify-between font-bold text-sm">
                <span>{t("closingBank")}</span>
                <span className="tabular-nums">{formatINR(data.closing_bank)}</span>
              </div>
            </div>
          </div>

          {/* Activity Summary */}
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5">
            {[
              { label: t("addSale"), val: data.total_sales },
              { label: t("addPurchase"), val: data.total_purchases },
              { label: t("collections"), val: data.total_customer_collections },
              { label: t("supplierPayments"), val: data.total_supplier_payments },
              { label: t("expenses"), val: data.total_expenses },
            ].map((item) => (
              <div
                key={item.label}
                className="bg-white dark:bg-slate-900 rounded-xl p-3 border border-slate-200 dark:border-slate-800"
              >
                <div className="text-[11px] text-slate-500 truncate">{item.label}</div>
                <div className="font-bold text-sm tabular-nums mt-0.5">{formatINR(item.val)}</div>
              </div>
            ))}
          </div>

          {/* Day's Entries */}
          <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 divide-y divide-slate-100 dark:divide-slate-800">
            {data.transactions.length === 0 ? (
              <div className="p-6 text-center text-sm text-slate-400">{t("noData")}</div>
            ) : (
              data.transactions.map((tx) => (
                <div key={tx.id} className="p-3.5 flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <div className="text-sm font-semibold truncate">
                      {tx.contact_name || tx.transaction_type.replace("_", " ").toUpperCase()}
                    </div>
                    <div className="text-xs text-slate-500">
                      {tx.transaction_number} • {tx.transaction_type.replace("_", " ")} •{" "}
                      {tx.payment_method || "credit"}
                    </div>
                  </div>
                  <div className="flex items-center gap-3 shrink-0">
                    <div className="text-right">
                      <div className="text-sm font-bold tabular-nums">{formatINR(tx.total_amount)}</div>
                      {Number(tx.paid_amount) > 0 && Number(tx.paid_amount) < Number(tx.total_amount) && (
                        <div className="text-[11px] text-slate-500">Paid: {formatINR(tx.paid_amount)}</div>
                      )}
                    </div>
                    <button
                      onClick={() => handleReverse(tx.id, tx.transaction_number)}
                      title={t("reverse")}
                      className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50"
                    >
                      <RotateCcw className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        </>
      )}
    </div>
  );
};
