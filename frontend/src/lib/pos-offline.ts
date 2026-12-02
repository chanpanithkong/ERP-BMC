export interface OfflinePosOrder {
  client_uuid: string;
  shift_id: string;
  fx_rate_usd_khr: string;
  paid_usd: string;
  paid_khr: string;
  paid_khqr_usd: string;
  lines: Array<{
    product_id: string;
    qty: string;
    unit_price_usd: string;
    discount_pct: string;
    tax_rate_pct: string;
  }>;
  queued_at: string;
}

const DB_NAME = 'sme_erp_pos_offline';
const STORE_NAME = 'queued_orders';

function openDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB_NAME, 1);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains(STORE_NAME)) {
        db.createObjectStore(STORE_NAME, { keyPath: 'client_uuid' });
      }
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

export async function enqueueOfflinePosOrder(order: OfflinePosOrder): Promise<void> {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, 'readwrite');
    tx.objectStore(STORE_NAME).put(order);
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
}

export async function listQueuedPosOrders(): Promise<OfflinePosOrder[]> {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, 'readonly');
    const req = tx.objectStore(STORE_NAME).getAll();
    req.onsuccess = () => resolve(req.result as OfflinePosOrder[]);
    req.onerror = () => reject(req.error);
  });
}

export async function clearSyncedPosOrders(clientUuids: string[]): Promise<void> {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, 'readwrite');
    const store = tx.objectStore(STORE_NAME);
    for (const id of clientUuids) {
      store.delete(id);
    }
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
}
