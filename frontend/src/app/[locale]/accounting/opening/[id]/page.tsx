import { SrsDetailView } from '@/components/SrsDetailView';

export default function DetailPage({ params }: { params: { id: string } }) {
  return <SrsDetailView route='/accounting/opening' id={params.id} />;
}
