import { CommercialDocumentWorkspace } from '@/components/CommercialDocumentWorkspace';

export default function NewPurchaseOrderPage() {
  return <CommercialDocumentWorkspace mode="purchase_order" initialCreateOpen />;
}
