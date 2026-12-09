import Dexie, { type Table } from "dexie";

export interface OfflineDraft {
  id?: number;
  localId: string;
  businessId: string;
  operationType: "sale" | "purchase" | "payment_received" | "payment_made" | "expense";
  payload: Record<string, unknown>;
  status: "draft" | "pending_sync" | "synced" | "failed" | "requires_review";
  errorMessage?: string;
  createdAt: string;
  updatedAt: string;
}

export interface CachedContact {
  id: string;
  businessId: string;
  name: string;
  phone?: string;
  roles: string[];
  current_receivable: string;
  current_payable: string;
}

export interface CachedProduct {
  id: string;
  businessId: string;
  name: string;
  specification?: string;
  unit: string;
  default_purchase_rate?: string;
  default_selling_rate?: string;
}

class KhataDatabase extends Dexie {
  drafts!: Table<OfflineDraft, number>;
  contacts!: Table<CachedContact, string>;
  products!: Table<CachedProduct, string>;

  constructor() {
    super("BusinessKhataDB");
    this.version(1).stores({
      drafts: "++id, localId, businessId, status, createdAt",
      contacts: "id, businessId, name",
      products: "id, businessId, name",
    });
  }
}

export const khataDb = new KhataDatabase();
