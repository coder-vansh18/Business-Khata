import React, { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, LogOut, Plus, RefreshCw } from "lucide-react";
import { apiRequest, downloadFile } from "../api/client";
import { useApp } from "../context/AppContext";
import { khataDb, type OfflineDraft } from "../db/khataDb";

export const SettingsPage: React.FC = () => {
  const { user, business, lang, theme, setLanguage, setTheme, logout, syncNow, t } = useApp();
  const qc = useQueryClient();

  const [drafts, setDrafts] = useState<OfflineDraft[]>([]);
  const [prodName, setProdName] = useState("");
  const [prodSpec, setProdSpec] = useState("");
  const [prodUnit, setProdUnit] = useState("Packets");
  const [prodPurRate, setProdPurRate] = useState("");
  const [prodSellRate, setProdSellRate] = useState("");

  useEffect(() => {
    khataDb.drafts.toArray().then(setDrafts);
  }, []);

  const { data: products = [] } = useQuery({
    queryKey: ["products-all"],
    queryFn: () =>
      apiRequest<Array<{ id: string; name: string; specification?: string; unit: string }>>("/products"),
  });

  const addProductMutation = useMutation({
    mutationFn: () =>
      apiRequest("/products", {
        method: "POST",
        body: JSON.stringify({
          name: prodName,
          specification: prodSpec || null,
          unit: prodUnit,
          default_purchase_rate: prodPurRate || null,
          default_selling_rate: prodSellRate || null,
        }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["products-all"] });
      setProdName("");
      setProdSpec("");
      setProdPurRate("");
      setProdSellRate("");
    },
  });

  return (
    <div className="space-y-5 max-w-2xl mx-auto">
      <h2 className="text-lg font-bold">{t("settings")}</h2>

      {/* User & Business Info */}
      <div className="bg-white dark:bg-slate-900 rounded-2xl p-4 border border-slate-200 dark:border-slate-800 space-y-2">
        <div className="font-bold text-base">{business?.name}</div>
        <div className="text-xs text-slate-500">
          {user?.full_name} • {user?.email}
        </div>
      </div>

      {/* Language & Theme */}
      <div className="bg-white dark:bg-slate-900 rounded-2xl p-4 border border-slate-200 dark:border-slate-800 space-y-4">
        <div className="flex items-center justify-between">
          <span className="text-sm font-medium">{t("language")}</span>
          <div className="flex rounded-xl border border-slate-300 dark:border-slate-700 overflow-hidden text-xs">
            <button
              onClick={() => setLanguage("en")}
              className={`px-3.5 py-2 font-semibold ${
                lang === "en" ? "bg-blue-700 text-white" : ""
              }`}
            >
              English
            </button>
            <button
              onClick={() => setLanguage("hi")}
              className={`px-3.5 py-2 font-semibold ${
                lang === "hi" ? "bg-blue-700 text-white" : ""
              }`}
            >
              हिन्दी (Hindi)
            </button>
          </div>
        </div>

        <div className="flex items-center justify-between">
          <span className="text-sm font-medium">{t("theme")}</span>
          <div className="flex rounded-xl border border-slate-300 dark:border-slate-700 overflow-hidden text-xs">
            <button
              onClick={() => setTheme("light")}
              className={`px-3.5 py-2 font-semibold ${
                theme === "light" ? "bg-blue-700 text-white" : ""
              }`}
            >
              {t("light")}
            </button>
            <button
              onClick={() => setTheme("dark")}
              className={`px-3.5 py-2 font-semibold ${
                theme === "dark" ? "bg-blue-700 text-white" : ""
              }`}
            >
              {t("dark")}
            </button>
          </div>
        </div>
      </div>

      {/* Product Catalogue Quick Add */}
      <div className="bg-white dark:bg-slate-900 rounded-2xl p-4 border border-slate-200 dark:border-slate-800 space-y-3">
        <h3 className="font-semibold text-sm">{t("products")} ({products.length})</h3>
        <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
          <input
            placeholder={t("itemName")}
            value={prodName}
            onChange={(e) => setProdName(e.target.value)}
            className="col-span-2 sm:col-span-1 px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-xs"
          />
          <input
            placeholder={t("specification")}
            value={prodSpec}
            onChange={(e) => setProdSpec(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-xs"
          />
          <input
            placeholder={t("unit")}
            value={prodUnit}
            onChange={(e) => setProdUnit(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-xs"
          />
          <input
            type="number"
            placeholder={`${t("addPurchase")} ₹`}
            value={prodPurRate}
            onChange={(e) => setProdPurRate(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-xs"
          />
          <input
            type="number"
            placeholder={`${t("addSale")} ₹`}
            value={prodSellRate}
            onChange={(e) => setProdSellRate(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-xs"
          />
          <button
            type="button"
            disabled={!prodName.trim() || addProductMutation.isPending}
            onClick={() => addProductMutation.mutate()}
            className="inline-flex items-center justify-center gap-1 px-3 py-2 rounded-xl bg-blue-700 text-white text-xs font-semibold disabled:opacity-50"
          >
            <Plus className="w-3.5 h-3.5" /> {t("addProduct")}
          </button>
        </div>
      </div>

      {/* Offline Drafts & Sync Queue */}
      <div className="bg-white dark:bg-slate-900 rounded-2xl p-4 border border-slate-200 dark:border-slate-800 space-y-2">
        <div className="flex items-center justify-between">
          <h3 className="font-semibold text-sm">{t("drafts")} ({drafts.length})</h3>
          <button
            onClick={async () => {
              await syncNow();
              setDrafts(await khataDb.drafts.toArray());
            }}
            className="inline-flex items-center gap-1 text-xs font-semibold text-blue-700"
          >
            <RefreshCw className="w-3.5 h-3.5" /> {t("syncNow")}
          </button>
        </div>
        {drafts.length === 0 ? (
          <p className="text-xs text-slate-400">{t("noData")}</p>
        ) : (
          <div className="divide-y divide-slate-100 dark:divide-slate-800 text-xs">
            {drafts.slice(0, 10).map((d) => (
              <div key={d.localId} className="py-2 flex justify-between">
                <span>{d.operationType}</span>
                <span className="font-semibold uppercase">{d.status}</span>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Backup & Logout */}
      <div className="flex flex-col sm:flex-row gap-3">
        <button
          onClick={() => downloadFile("/businesses/current/backup", "business-khata-backup.json")}
          className="flex-1 inline-flex items-center justify-center gap-2 py-3 rounded-xl border border-slate-300 dark:border-slate-700 text-sm font-semibold"
        >
          <Download className="w-4 h-4" /> {t("exportBackup")}
        </button>
        <button
          onClick={logout}
          className="flex-1 inline-flex items-center justify-center gap-2 py-3 rounded-xl bg-rose-600 text-white text-sm font-semibold"
        >
          <LogOut className="w-4 h-4" /> {t("logout")}
        </button>
      </div>
    </div>
  );
};
