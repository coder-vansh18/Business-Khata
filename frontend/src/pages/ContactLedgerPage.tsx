import React, { useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Download, Share2 } from "lucide-react";
import { apiRequest, downloadFile } from "../api/client";
import { useApp } from "../context/AppContext";
import { formatDateIN, formatINR } from "../utils/format";

interface LedgerResponse {
  contact: {
    id: string;
    name: string;
    phone?: string;
    roles: string[];
    current_receivable: string;
    current_payable: string;
    net_balance: string;
  };
  opening_balance: string;
  total_debit: string;
  total_credit: string;
  closing_balance: string;
  entries: Array<{
    date: string;
    transaction_number?: string;
    transaction_type: string;
    description: string;
    debit: string;
    credit: string;
    running_balance: string;
    payment_method?: string;
  }>;
}

export const ContactLedgerPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { t } = useApp();
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");

  const { data, isLoading } = useQuery({
    queryKey: ["ledger", id, startDate, endDate],
    queryFn: () => {
      const p = new URLSearchParams();
      if (startDate) p.set("start_date", startDate);
      if (endDate) p.set("end_date", endDate);
      return apiRequest<LedgerResponse>(`/contacts/${id}/ledger?${p.toString()}`);
    },
    enabled: !!id,
  });

  const handleShare = async () => {
    if (!data) return;
    const text = `${data.contact.name} Khata Statement\nClosing Balance: ${formatINR(
      Math.abs(Number(data.closing_balance))
    )} (${Number(data.closing_balance) >= 0 ? t("toReceive") : t("toPay")})`;
    if (navigator.share) {
      await navigator.share({ title: `${data.contact.name} Khata`, text });
    } else {
      await navigator.clipboard.writeText(text);
      alert("Statement summary copied to clipboard");
    }
  };

  if (isLoading || !data) {
    return <div className="py-10 text-center text-slate-500">Loading khata...</div>;
  }

  const closing = Number(data.closing_balance);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-2">
        <button
          onClick={() => navigate("/contacts")}
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 dark:text-slate-300"
        >
          <ArrowLeft className="w-4 h-4" />
          {t("contacts")}
        </button>
        <div className="flex items-center gap-2">
          <button
            onClick={handleShare}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 text-xs font-semibold"
          >
            <Share2 className="w-3.5 h-3.5" />
            Share
          </button>
          <button
            onClick={() =>
              downloadFile(`/contacts/${id}/ledger/pdf`, `khata-${data.contact.name}.pdf`)
            }
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-blue-700 text-white text-xs font-semibold"
          >
            <Download className="w-3.5 h-3.5" />
            {t("exportPdf")}
          </button>
        </div>
      </div>

      {/* Party Header */}
      <div className="bg-white dark:bg-slate-900 rounded-2xl p-4 border border-slate-200 dark:border-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold">{data.contact.name}</h2>
          <p className="text-xs text-slate-500">
            {data.contact.phone || "No phone"} • {data.contact.roles.join(", ")}
          </p>
        </div>
        <div className="text-left sm:text-right">
          <div className="text-xs text-slate-500">{t("closingBalance")}</div>
          <div
            className={`text-xl font-bold tabular-nums ${
              closing > 0 ? "text-emerald-700" : closing < 0 ? "text-rose-700" : "text-slate-700"
            }`}
          >
            {formatINR(Math.abs(closing))}{" "}
            <span className="text-xs font-medium">
              {closing > 0 ? `(${t("toReceive")})` : closing < 0 ? `(${t("toPay")})` : `(${t("settled")})`}
            </span>
          </div>
        </div>
      </div>

      {/* Date Filters */}
      <div className="grid grid-cols-2 gap-3 bg-white dark:bg-slate-900 p-3 rounded-2xl border border-slate-200 dark:border-slate-800">
        <div>
          <label className="block text-[11px] text-slate-500 mb-1">From</label>
          <input
            type="date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-xs"
          />
        </div>
        <div>
          <label className="block text-[11px] text-slate-500 mb-1">To</label>
          <input
            type="date"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
            className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-xs"
          />
        </div>
      </div>

      {/* Khata Notebook Table */}
      <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 overflow-hidden">
        <div className="px-4 py-2.5 bg-slate-50 dark:bg-slate-800/70 flex justify-between text-xs font-medium">
          <span>{t("openingBalance")}</span>
          <span className="tabular-nums font-semibold">{formatINR(data.opening_balance)}</span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-xs sm:text-sm">
            <thead className="border-b border-slate-200 dark:border-slate-800 text-slate-500">
              <tr>
                <th className="text-left p-3">{t("date")}</th>
                <th className="text-left p-3">{t("description")}</th>
                <th className="text-right p-3">{t("debit")}</th>
                <th className="text-right p-3">{t("creditCol")}</th>
                <th className="text-right p-3">{t("balance")}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {data.entries.length === 0 ? (
                <tr>
                  <td colSpan={5} className="p-6 text-center text-slate-400">
                    {t("noData")}
                  </td>
                </tr>
              ) : (
                data.entries.map((e, idx) => (
                  <tr key={idx}>
                    <td className="p-3 whitespace-nowrap">{formatDateIN(e.date)}</td>
                    <td className="p-3">{e.description}</td>
                    <td className="p-3 text-right tabular-nums text-emerald-700 dark:text-emerald-400">
                      {Number(e.debit) > 0 ? formatINR(e.debit) : "-"}
                    </td>
                    <td className="p-3 text-right tabular-nums text-rose-700 dark:text-rose-400">
                      {Number(e.credit) > 0 ? formatINR(e.credit) : "-"}
                    </td>
                    <td className="p-3 text-right tabular-nums font-semibold">
                      {formatINR(Math.abs(Number(e.running_balance)))}{" "}
                      <span className="text-[10px] font-normal text-slate-500">
                        {Number(e.running_balance) > 0
                          ? "Dr"
                          : Number(e.running_balance) < 0
                          ? "Cr"
                          : ""}
                      </span>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
