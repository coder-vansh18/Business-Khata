import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Phone, Plus, Search, UserCheck, X } from "lucide-react";
import { apiRequest } from "../api/client";
import { useApp } from "../context/AppContext";
import { khataDb } from "../db/khataDb";
import { formatINR } from "../utils/format";

export interface ContactItem {
  id: string;
  name: string;
  phone?: string;
  address?: string;
  city?: string;
  state?: string;
  notes?: string;
  roles: Array<"customer" | "supplier">;
  opening_receivable: string;
  opening_payable: string;
  current_receivable: string;
  current_payable: string;
  net_balance: string;
}

export const ContactsPage: React.FC = () => {
  const { t, business } = useApp();
  const navigate = useNavigate();
  const qc = useQueryClient();

  const [search, setSearch] = useState("");
  const [roleFilter, setRoleFilter] = useState<"all" | "customer" | "supplier">("all");
  const [showModal, setShowModal] = useState(false);

  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [city, setCity] = useState("");
  const [roles, setRoles] = useState<Array<"customer" | "supplier">>(["customer"]);
  const [openingReceivable, setOpeningReceivable] = useState("0");
  const [openingPayable, setOpeningPayable] = useState("0");
  const [notes, setNotes] = useState("");

  const { data: contacts = [], isLoading } = useQuery({
    queryKey: ["contacts", search, roleFilter],
    queryFn: async () => {
      const params = new URLSearchParams();
      if (search.trim()) params.set("search", search.trim());
      if (roleFilter !== "all") params.set("role", roleFilter);
      const list = await apiRequest<ContactItem[]>(`/contacts?${params.toString()}`);
      if (business?.id && !search && roleFilter === "all") {
        await khataDb.contacts.bulkPut(
          list.map((c) => ({
            id: c.id,
            businessId: business.id,
            name: c.name,
            phone: c.phone,
            roles: c.roles,
            current_receivable: c.current_receivable,
            current_payable: c.current_payable,
          }))
        );
      }
      return list;
    },
  });

  const createMutation = useMutation({
    mutationFn: (payload: Record<string, unknown>) =>
      apiRequest<ContactItem>("/contacts", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["contacts"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      setShowModal(false);
      setName("");
      setPhone("");
      setCity("");
      setOpeningReceivable("0");
      setOpeningPayable("0");
      setNotes("");
    },
  });

  const totalReceivable = contacts.reduce((s, c) => s + Number(c.current_receivable || 0), 0);
  const totalPayable = contacts.reduce((s, c) => s + Number(c.current_payable || 0), 0);

  const toggleRole = (r: "customer" | "supplier") => {
    setRoles((prev) =>
      prev.includes(r) ? (prev.length > 1 ? prev.filter((x) => x !== r) : prev) : [...prev, r]
    );
  };

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault();
    createMutation.mutate({
      name,
      phone: phone || null,
      city: city || null,
      roles,
      opening_receivable: openingReceivable || "0",
      opening_payable: openingPayable || "0",
      notes: notes || null,
    });
  };

  return (
    <div className="space-y-4">
      {/* Totals Summary */}
      <div className="grid grid-cols-2 gap-3">
        <div className="bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-900 rounded-2xl p-3.5">
          <div className="text-xs font-medium text-emerald-700 dark:text-emerald-300">
            {t("receivables")}
          </div>
          <div className="text-lg font-bold text-emerald-800 dark:text-emerald-200 tabular-nums">
            {formatINR(totalReceivable)}
          </div>
        </div>
        <div className="bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900 rounded-2xl p-3.5">
          <div className="text-xs font-medium text-rose-700 dark:text-rose-300">{t("payables")}</div>
          <div className="text-lg font-bold text-rose-800 dark:text-rose-200 tabular-nums">
            {formatINR(totalPayable)}
          </div>
        </div>
      </div>

      {/* Search & Filter */}
      <div className="flex flex-col sm:flex-row gap-2.5">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder={t("searchContacts")}
            className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
          />
        </div>
        <div className="flex items-center gap-1.5">
          {(["all", "customer", "supplier"] as const).map((r) => (
            <button
              key={r}
              onClick={() => setRoleFilter(r)}
              className={`px-3 py-2.5 rounded-xl text-xs font-semibold transition ${
                roleFilter === r
                  ? "bg-blue-700 text-white"
                  : "bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300"
              }`}
            >
              {r === "all" ? t("all") : r === "customer" ? t("customers") : t("suppliers")}
            </button>
          ))}
          <button
            onClick={() => setShowModal(true)}
            className="flex items-center gap-1 px-3.5 py-2.5 rounded-xl bg-blue-700 text-white text-xs font-semibold shrink-0"
          >
            <Plus className="w-4 h-4" />
            <span className="hidden sm:inline">{t("addContact")}</span>
          </button>
        </div>
      </div>

      {/* Contacts List */}
      {isLoading ? (
        <div className="py-10 text-center text-slate-500">Loading...</div>
      ) : contacts.length === 0 ? (
        <div className="bg-white dark:bg-slate-900 rounded-2xl p-8 text-center text-slate-400 border border-slate-200 dark:border-slate-800">
          {t("noData")}
        </div>
      ) : (
        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 divide-y divide-slate-100 dark:divide-slate-800">
          {contacts.map((c) => {
            const net = Number(c.net_balance);
            return (
              <div
                key={c.id}
                onClick={() => navigate(`/contacts/${c.id}`)}
                className="p-4 flex items-center justify-between gap-3 cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800/60 transition"
              >
                <div className="min-w-0">
                  <div className="font-semibold text-slate-900 dark:text-white truncate">{c.name}</div>
                  <div className="flex items-center gap-2 text-xs text-slate-500 mt-0.5">
                    {c.phone && (
                      <span className="inline-flex items-center gap-1">
                        <Phone className="w-3 h-3" /> {c.phone}
                      </span>
                    )}
                    <span className="inline-flex items-center gap-1 capitalize">
                      <UserCheck className="w-3 h-3" />{" "}
                      {c.roles
                        .map((r) => (r === "customer" ? t("customers") : t("suppliers")))
                        .join(" & ")}
                    </span>
                  </div>
                </div>
                <div className="text-right shrink-0">
                  {net > 0 ? (
                    <>
                      <div className="text-sm font-bold text-emerald-700 dark:text-emerald-400 tabular-nums">
                        {formatINR(net)}
                      </div>
                      <div className="text-[11px] text-emerald-600">{t("toReceive")}</div>
                    </>
                  ) : net < 0 ? (
                    <>
                      <div className="text-sm font-bold text-rose-700 dark:text-rose-400 tabular-nums">
                        {formatINR(Math.abs(net))}
                      </div>
                      <div className="text-[11px] text-rose-600">{t("toPay")}</div>
                    </>
                  ) : (
                    <div className="text-xs font-medium text-slate-400">{t("settled")}</div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Add Contact Modal */}
      {showModal && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-end sm:items-center justify-center p-0 sm:p-4">
          <div className="w-full max-w-md bg-white dark:bg-slate-900 rounded-t-2xl sm:rounded-2xl p-5 space-y-4 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between">
              <h3 className="font-bold text-lg">{t("addContact")}</h3>
              <button onClick={() => setShowModal(false)} className="p-1.5 rounded-lg hover:bg-slate-100">
                <X className="w-5 h-5" />
              </button>
            </div>
            <form onSubmit={handleSave} className="space-y-3">
              <div>
                <label className="block text-xs font-medium mb-1">{t("name")} *</label>
                <input
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="w-full px-3 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium mb-1">{t("phone")}</label>
                  <input
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    className="w-full px-3 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">{t("city")}</label>
                  <input
                    value={city}
                    onChange={(e) => setCity(e.target.value)}
                    className="w-full px-3 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Role</label>
                <div className="flex gap-2">
                  {(["customer", "supplier"] as const).map((r) => (
                    <button
                      type="button"
                      key={r}
                      onClick={() => toggleRole(r)}
                      className={`flex-1 py-2 rounded-xl text-xs font-semibold border ${
                        roles.includes(r)
                          ? "bg-blue-700 text-white border-blue-700"
                          : "border-slate-300 dark:border-slate-700"
                      }`}
                    >
                      {r === "customer" ? t("customers") : t("suppliers")}
                    </button>
                  ))}
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium mb-1">{t("openingReceivable")}</label>
                  <input
                    type="number"
                    step="0.01"
                    min="0"
                    value={openingReceivable}
                    onChange={(e) => setOpeningReceivable(e.target.value)}
                    className="w-full px-3 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm tabular-nums"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">{t("openingPayable")}</label>
                  <input
                    type="number"
                    step="0.01"
                    min="0"
                    value={openingPayable}
                    onChange={(e) => setOpeningPayable(e.target.value)}
                    className="w-full px-3 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm tabular-nums"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">{t("notes")}</label>
                <input
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  className="w-full px-3 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
                />
              </div>
              <div className="flex gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowModal(false)}
                  className="flex-1 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 text-sm font-semibold"
                >
                  {t("cancel")}
                </button>
                <button
                  type="submit"
                  disabled={createMutation.isPending}
                  className="flex-1 py-2.5 rounded-xl bg-blue-700 text-white text-sm font-semibold"
                >
                  {t("save")}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
