import { SrsDetailView } from '@/components/SrsDetailView';

export default function DetailPage({ params }: { params: { id: string } }) {
  return <SrsDetailView route='/payroll/payslips' id={params.id} />;
}
