import { redirect } from '@/i18n/routing';

export default function LocaleRootPage({ params: { locale } }: { params: { locale: string } }) {
  redirect({ href: '/dashboard', locale });
}
