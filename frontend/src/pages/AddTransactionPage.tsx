import React, { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Trash2 } from "lucide-react";
import { apiRequest } from "../api/client";
import { useApp } from "../context/AppContext";
import { khataDb } from "../db/khataDb";
import { formatINR, multiplyDecimalToPaise, paiseToString, todayISO } from "../utils/format";

type TxType =
  | "sale"
  | "purchase"
  | "payment_received"
  | "payment_made"
  | "sales_return"
  | "purchase_return"
  | "expense";

interface LineItem {
  product_id?: string;
  item_name: string;
  specification: string;
  unit: string;
  quantity: string;
  rate: string;
}

const UNITS = ["Pieces", "Packets", "Grams", "Kilograms", "Sets", "Boxes", "Dozens"];

export const AddTransactionPage: React.FC = () => {
  const { t, business, isOnline, refreshPendingCount } = useApp();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const qc = useQueryClient();

  const initialType = (searchParams.get("type") as TxType) || "sale";
  const [txType, setTxType] = useState<TxType>(initialType);
  const [txDate, setTxDate] = useState(todayISO());
  const [contactId, setContactId] = useState("");
  const [items, setItems] = useState<LineItem[]>([
    { item_name: "", specification: "", unit: "Packets", quantity: "1", rate: "0" },
  ]);
  const [paidAmount, setPaidAmount] = useState("0");
  const [paymentMethod, setPaymentMethod] = useState<"cash" | "upi" | "bank_transfer" | "credit" | "other">("credit");
  const [referenceNo, setReferenceNo] = useState("");
  const [notes, setNotes] = useState("");
  const [expenseCategory, setExpenseCategory] = useState("Transport");
  const [amount, setAmount] = useState("");

  // Return fields
  const [originalTxId, setOriginalTxId] = useState("");
  const [settlementType, setSettlementType] = useState<"adjust_balance" | "cash_refund" | "bank_refund">("adjust_balance");
  const [returnQtys, setReturnQtys] = useState<Record<string, string>>({});

  const [submitting, setSubmitting] = useState(false);
  const [message, setMessage] = useState<{ type: "success" | "error"; text: string } | null>(null);

  useEffect(() => {
    const paramType = searchParams.get("type") as TxType | null;
    if (paramType) setTxType(paramType);
  }, [searchParams]);

  const { data: contacts = [] } = useQuery({
    queryKey: ["contacts-all"],
    queryFn: () => apiRequest<Array<{ id: string; name: string; roles: string[] }>>("/contacts"),
  });

  const { data: products = [] } = useQuery({
    queryKey: ["products-all"],
    queryFn: () =>
      apiRequest<
        Array<{
          id: string;
          name: string;
          specification?: string;
          unit: string;
          default_purchase_rate?: string;
          default_selling_rate?: string;
        }>
      >("/products"),
  });

  const { data: returnableTxs = [] } = useQuery({
    queryKey: ["returnable-txs", txType],
    queryFn: () =>
      apiRequest<
        Array<{
          id: string;
          transaction_number: string;
          transaction_date: string;
          contact_name?: string;
          total_amount: string;
          items: Array<{ id: string; item_name: string; unit: string; quantity: string; returned_quantity: string; rate: string }>;
        }>
      >(`/transactions?transaction_type=${txType === "sales_return" ? "sale" : "purchase"}&status=posted`),
    enabled: txType === "sales_return" || txType === "purchase_return",
  });

  const invoicePaise = items.reduce((sum, it) => sum + multiplyDecimalToPaise(it.quantity, it.rate), 0);
  const invoiceTotalStr = paiseToString(invoicePaise);
  const paidPaise = Math.round((parseFloat(paidAmount || "0") || 0) * 100);
  const outstandingStr = paiseToString(Math.max(0, invoicePaise - paidPaise));

  const handleProductSelect = (idx: number, prodId: string) => {
    const p = products.find((x) => x.id === prodId);
    if (!p) return;
    setItems((prev) =>
      prev.map((it, i) =>
        i === idx
          ? {
              ...it,
              product_id: p.id,
              item_name: p.name,
              specification: p.specification || "",
              unit: p.unit,
              rate:
                txType === "sale"
                  ? p.default_selling_rate || it.rate
                  : p.default_purchase_rate || it.rate,
            }
          : it
      )
    );
  };

  const handleSubmit = async (saveAsDraft: boolean) => {
    setMessage(null);
    setSubmitting(true);
    const idempotencyKey = crypto.randomUUID();

    try {
      if (txType === "sale" || txType === "purchase") {
        const payload = {
          transaction_date: txDate,
          contact_id: contactId || null,
          items: items.map((it) => ({
            product_id: it.product_id || null,
            item_name: it.item_name,
            specification: it.specification || null,
            unit: it.unit,
            quantity: it.quantity,
            rate: it.rate,
          })),
          paid_amount: paidAmount || "0",
          payment_method: Number(paidAmount || 0) === 0 ? "credit" : paymentMethod,
          reference_number: referenceNo || null,
          notes: notes || null,
          status: saveAsDraft ? "draft" : "posted",
          idempotency_key: idempotencyKey,
        };

        if (!isOnline && business?.id) {
          await khataDb.drafts.add({
            localId: idempotencyKey,
            businessId: business.id,
            operationType: txType,
            payload,
            status: saveAsDraft ? "draft" : "pending_sync",
            createdAt: new Date().toISOString(),
            updatedAt: new Date().toISOString(),
          });
          await refreshPendingCount();
          setMessage({ type: "success", text: "Saved offline. Will sync automatically when online." });
          return;
        }

        const endpoint = txType === "sale" ? "/transactions/sales" : "/transactions/purchases";
        await apiRequest(endpoint, { method: "POST", body: JSON.stringify(payload) });
      } else if (txType === "payment_received" || txType === "payment_made") {
        const payload = {
          payment_date: txDate,
          contact_id: contactId,
          amount,
          payment_method: paymentMethod === "credit" ? "cash" : paymentMethod,
          reference_number: referenceNo || null,
          notes: notes || null,
          idempotency_key: idempotencyKey,
        };
        if (!isOnline && business?.id) {
          await khataDb.drafts.add({
            localId: idempotencyKey,
            businessId: business.id,
            operationType: txType,
            payload,
            status: "pending_sync",
            createdAt: new Date().toISOString(),
            updatedAt: new Date().toISOString(),
          });
          await refreshPendingCount();
          setMessage({ type: "success", text: "Payment queued offline." });
          return;
        }
        const endpoint =
          txType === "payment_received" ? "/transactions/payments/received" : "/transactions/payments/made";
        await apiRequest(endpoint, { method: "POST", body: JSON.stringify(payload) });
      } else if (txType === "expense") {
        const payload = {
          expense_date: txDate,
          category: expenseCategory,
          amount,
          payment_method: paymentMethod === "credit" ? "cash" : paymentMethod,
          reference_number: referenceNo || null,
          notes: notes || null,
          idempotency_key: idempotencyKey,
        };
        if (!isOnline && business?.id) {
          await khataDb.drafts.add({
            localId: idempotencyKey,
            businessId: business.id,
            operationType: "expense",
            payload,
            status: "pending_sync",
            createdAt: new Date().toISOString(),
            updatedAt: new Date().toISOString(),
          });
          await refreshPendingCount();
          setMessage({ type: "success", text: "Expense queued offline." });
          return;
        }
        await apiRequest("/transactions/expenses", { method: "POST", body: JSON.stringify(payload) });
      } else {
        // sales_return or purchase_return
        const retItems = Object.entries(returnQtys)
          .filter(([, q]) => Number(q) > 0)
          .map(([id, q]) => ({ original_transaction_item_id: id, returned_quantity: q }));
        await apiRequest("/transactions/returns", {
          method: "POST",
          body: JSON.stringify({
            return_date: txDate,
            original_transaction_id: originalTxId,
            items: retItems,
            settlement_type: settlementType,
            reason: notes || null,
            idempotency_key: idempotencyKey,
          }),
        });
      }

      qc.invalidateQueries({ queryKey: ["dashboard"] });
      qc.invalidateQueries({ queryKey: ["contacts"] });
      qc.invalidateQueries({ queryKey: ["daily-khata"] });
      setMessage({ type: "success", text: "Transaction saved successfully!" });
      setTimeout(() => navigate("/"), 700);
    } catch (err) {
      setMessage({ type: "error", text: err instanceof Error ? err.message : "Failed to save" });
    } finally {
      setSubmitting(false);
    }
  };

  const typeTabs: Array<{ id: TxType; label: string }> = [
    { id: "sale", label: t("addSale") },
    { id: "purchase", label: t("addPurchase") },
    { id: "payment_received", label: t("receivePayment") },
    { id: "payment_made", label: t("makePayment") },
    { id: "expense", label: t("addExpense") },
    { id: "sales_return", label: t("salesReturn") },
    { id: "purchase_return", label: t("purchaseReturn") },
  ];

  const selectedReturnTx = returnableTxs.find((x) => x.id === originalTxId);

  return (
    <div className="space-y-4 max-w-3xl mx-auto">
      {/* Transaction Type Selector */}
      <div className="flex flex-wrap gap-1.5">
        {typeTabs.map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => setTxType(tab.id)}
            className={`px-3 py-2 rounded-xl text-xs font-semibold transition ${
              txType === tab.id
                ? "bg-blue-700 text-white"
                : "bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {message && (
        <div
          className={`p-3 rounded-xl text-sm font-medium ${
            message.type === "success"
              ? "bg-emerald-50 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-200"
              : "bg-rose-50 text-rose-800 dark:bg-rose-950/60 dark:text-rose-200"
          }`}
        >
          {message.text}
        </div>
      )}

      <div className="bg-white dark:bg-slate-900 rounded-2xl p-4 sm:p-5 border border-slate-200 dark:border-slate-800 space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-medium mb-1">{t("date")}</label>
            <input
              type="date"
              value={txDate}
              onChange={(e) => setTxDate(e.target.value)}
              className="w-full px-3 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
            />
          </div>

          {txType !== "expense" && txType !== "sales_return" && txType !== "purchase_return" && (
            <div>
              <label className="block text-xs font-medium mb-1">{t("contact")}</label>
              <select
                value={contactId}
                onChange={(e) => setContactId(e.target.value)}
                required={txType === "payment_received" || txType === "payment_made"}
                className="w-full px-3 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
              >
                <option value="">{t("selectContact")}</option>
                {contacts.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name} ({c.roles.join("/")})
                  </option>
                ))}
              </select>
            </div>
          )}
        </div>

        {/* Sale / Purchase Multi-Item Section */}
        {(txType === "sale" || txType === "purchase") && (
          <>
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase text-slate-500">{t("items")}</span>
                <button
                  type="button"
                  onClick={() =>
                    setItems((prev) => [
                      ...prev,
                      { item_name: "", specification: "", unit: "Packets", quantity: "1", rate: "0" },
                    ])
                  }
                  className="inline-flex items-center gap-1 text-xs font-semibold text-blue-700"
                >
                  <Plus className="w-3.5 h-3.5" /> {t("addItem")}
                </button>
              </div>

              {items.map((it, idx) => (
                <div
                  key={idx}
                  className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 space-y-2.5"
                >
                  <div className="flex items-center gap-2">
                    <select
                      value={it.product_id || ""}
                      onChange={(e) => handleProductSelect(idx, e.target.value)}
                      className="flex-1 px-2.5 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
                    >
                      <option value="">-- Select from Catalogue (Optional) --</option>
                      {products.map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.name} {p.specification ? `(${p.specification})` : ""} - {p.unit}
                        </option>
                      ))}
                    </select>
                    {items.length > 1 && (
                      <button
                        type="button"
                        onClick={() => setItems((prev) => prev.filter((_, i) => i !== idx))}
                        className="p-1.5 text-rose-600"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    )}
                  </div>

                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                    <input
                      placeholder={t("itemName")}
                      value={it.item_name}
                      onChange={(e) =>
                        setItems((prev) =>
                          prev.map((row, i) => (i === idx ? { ...row, item_name: e.target.value } : row))
                        )
                      }
                      className="col-span-2 px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
                    />
                    <input
                      placeholder={t("specification")}
                      value={it.specification}
                      onChange={(e) =>
                        setItems((prev) =>
                          prev.map((row, i) => (i === idx ? { ...row, specification: e.target.value } : row))
                        )
                      }
                      className="px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
                    />
                    <select
                      value={it.unit}
                      onChange={(e) =>
                        setItems((prev) =>
                          prev.map((row, i) => (i === idx ? { ...row, unit: e.target.value } : row))
                        )
                      }
                      className="px-2.5 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
                    >
                      {UNITS.map((u) => (
                        <option key={u} value={u}>
                          {u}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="grid grid-cols-3 gap-2 items-center">
                    <div>
                      <label className="block text-[11px] text-slate-500">{t("qty")}</label>
                      <input
                        type="number"
                        step="0.0001"
                        min="0.0001"
                        value={it.quantity}
                        onChange={(e) =>
                          setItems((prev) =>
                            prev.map((row, i) => (i === idx ? { ...row, quantity: e.target.value } : row))
                          )
                        }
                        className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm tabular-nums"
                      />
                    </div>
                    <div>
                      <label className="block text-[11px] text-slate-500">{t("rate")}</label>
                      <input
                        type="number"
                        step="0.01"
                        min="0"
                        value={it.rate}
                        onChange={(e) =>
                          setItems((prev) =>
                            prev.map((row, i) => (i === idx ? { ...row, rate: e.target.value } : row))
                          )
                        }
                        className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm tabular-nums"
                      />
                    </div>
                    <div className="text-right">
                      <div className="text-[11px] text-slate-500">{t("total")}</div>
                      <div className="font-bold text-sm tabular-nums">
                        {formatINR(paiseToString(multiplyDecimalToPaise(it.quantity, it.rate)))}
                      </div>
                    </div>
                  </div>
                </div>
              ))}
            </div>

            <div className="p-3.5 rounded-xl bg-blue-50 dark:bg-blue-950/40 flex items-center justify-between">
              <span className="font-semibold text-sm">{t("invoiceTotal")}</span>
              <span className="text-lg font-bold tabular-nums text-blue-700 dark:text-blue-300">
                {formatINR(invoiceTotalStr)}
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div>
                <label className="block text-xs font-medium mb-1">{t("paidNow")}</label>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  value={paidAmount}
                  onChange={(e) => setPaidAmount(e.target.value)}
                  className="w-full px-3 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-sm tabular-nums"
                />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">{t("paymentMethod")}</label>
                <select
                  value={paymentMethod}
                  onChange={(e) => setPaymentMethod(e.target.value as typeof paymentMethod)}
                  className="w-full px-3 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
                >
                  <option value="credit">{t("credit")}</option>
                  <option value="cash">{t("cash")}</option>
                  <option value="upi">{t("upi")}</option>
                  <option value="bank_transfer">{t("bankTransfer")}</option>
                  <option value="other">{t("other")}</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">{t("outstanding")}</label>
                <div className="px-3 py-2.5 rounded-xl bg-slate-100 dark:bg-slate-800 text-sm font-bold tabular-nums">
                  {formatINR(outstandingStr)}
                </div>
              </div>
            </div>
          </>
        )}

        {/* Payment Received / Made / Expense */}
        {(txType === "payment_received" || txType === "payment_made" || txType === "expense") && (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {txType === "expense" && (
              <div>
                <label className="block text-xs font-medium mb-1">{t("expenseCategory")}</label>
                <input
                  value={expenseCategory}
                  onChange={(e) => setExpenseCategory(e.target.value)}
                  placeholder="Rent, Transport, Packaging, Tea..."
                  className="w-full px-3 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
                />
              </div>
            )}
            <div>
              <label className="block text-xs font-medium mb-1">{t("amount")}</label>
              <input
                type="number"
                step="0.01"
                min="0.01"
                required
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                className="w-full px-3 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-sm tabular-nums"
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">{t("paymentMethod")}</label>
              <select
                value={paymentMethod === "credit" ? "cash" : paymentMethod}
                onChange={(e) => setPaymentMethod(e.target.value as typeof paymentMethod)}
                className="w-full px-3 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
              >
                <option value="cash">{t("cash")}</option>
                <option value="upi">{t("upi")}</option>
                <option value="bank_transfer">{t("bankTransfer")}</option>
                <option value="other">{t("other")}</option>
              </select>
            </div>
          </div>
        )}

        {/* Sales / Purchase Return */}
        {(txType === "sales_return" || txType === "purchase_return") && (
          <div className="space-y-3">
            <div>
              <label className="block text-xs font-medium mb-1">Original Invoice</label>
              <select
                value={originalTxId}
                onChange={(e) => setOriginalTxId(e.target.value)}
                className="w-full px-3 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
              >
                <option value="">-- Select Invoice --</option>
                {returnableTxs.map((tx) => (
                  <option key={tx.id} value={tx.id}>
                    {tx.transaction_number} • {tx.contact_name || "Party"} • {formatINR(tx.total_amount)}
                  </option>
                ))}
              </select>
            </div>

            {selectedReturnTx && (
              <div className="space-y-2">
                {selectedReturnTx.items.map((it) => {
                  const maxRet = Number(it.quantity) - Number(it.returned_quantity);
                  return (
                    <div
                      key={it.id}
                      className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800 flex items-center justify-between gap-3"
                    >
                      <div className="text-xs">
                        <div className="font-semibold">{it.item_name}</div>
                        <div className="text-slate-500">
                          Max returnable: {maxRet} {it.unit} @ {formatINR(it.rate)}
                        </div>
                      </div>
                      <input
                        type="number"
                        step="0.0001"
                        min="0"
                        max={maxRet}
                        placeholder="Return Qty"
                        value={returnQtys[it.id] || ""}
                        onChange={(e) => setReturnQtys((p) => ({ ...p, [it.id]: e.target.value }))}
                        className="w-28 px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm tabular-nums"
                      />
                    </div>
                  );
                })}
                <div>
                  <label className="block text-xs font-medium mb-1">Settlement</label>
                  <select
                    value={settlementType}
                    onChange={(e) => setSettlementType(e.target.value as typeof settlementType)}
                    className="w-full px-3 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
                  >
                    <option value="adjust_balance">Adjust in Party Khata Balance</option>
                    <option value="cash_refund">Cash Refund</option>
                    <option value="bank_refund">Bank / UPI Refund</option>
                  </select>
                </div>
              </div>
            )}
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <input
            placeholder={t("referenceNo")}
            value={referenceNo}
            onChange={(e) => setReferenceNo(e.target.value)}
            className="px-3 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
          />
          <input
            placeholder={t("notes")}
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            className="px-3 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
          />
        </div>

        <div className="flex gap-3 pt-2">
          {(txType === "sale" || txType === "purchase") && (
            <button
              type="button"
              disabled={submitting}
              onClick={() => handleSubmit(true)}
              className="flex-1 py-3 rounded-xl border border-slate-300 dark:border-slate-700 font-semibold text-sm"
            >
              {t("saveDraft")}
            </button>
          )}
          <button
            type="button"
            disabled={submitting}
            onClick={() => handleSubmit(false)}
            className="flex-1 py-3 rounded-xl bg-blue-700 hover:bg-blue-800 text-white font-semibold text-sm"
          >
            {submitting ? "..." : t("postTransaction")}
          </button>
        </div>
      </div>
    </div>
  );
};
