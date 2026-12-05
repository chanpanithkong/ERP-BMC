import type { Metadata } from 'next';
import localFont from 'next/font/local';
import { NextIntlClientProvider } from 'next-intl';
import { getMessages } from 'next-intl/server';
import { notFound } from 'next/navigation';
import { routing } from '@/i18n/routing';
import { AppShellBoundary } from '@/components/ErpShell';
import { Providers } from '@/components/Providers';

const geistSans = localFont({
  src: [
    { path: '../fonts/geist-latin.woff2', weight: '100 900' },
    { path: '../fonts/geist-latin-ext.woff2', weight: '100 900' },
  ],
  variable: '--font-geist-sans',
  display: 'swap',
  fallback: ['ui-sans-serif', 'system-ui', 'sans-serif'],
});

const geistMono = localFont({
  src: [{ path: '../fonts/geist-mono-latin.woff2', weight: '100 900' }],
  variable: '--font-geist-mono',
  display: 'swap',
  fallback: ['ui-monospace', 'monospace'],
});

const khmer = localFont({
  src: [{ path: '../fonts/kantumruy-pro-khmer.woff2', weight: '100 700' }],
  variable: '--font-khmer',
  display: 'swap',
  fallback: ['Kantumruy Pro', 'Battambang', 'sans-serif'],
  declarations: [
    { prop: 'unicode-range', value: 'U+1780-17FF, U+19E0-19FF, U+200B-200D, U+25CC' },
  ],
});

export const metadata: Metadata = {
  title: { default: 'ICT BMC SME-ERP — Enterprise Resource Planning', template: '%s · ICT BMC SME-ERP' },
  description: 'ICT BMC Enterprise Dual-Currency (USD/KHR), Multi-Branch, Bilingual (EN/KM) ERP Platform',
};

const themeScript = `try{var d=document.documentElement;var t=localStorage.getItem("sme_erp.theme");if(t){d.dataset.theme=t;if(t==="dark")d.classList.add("dark");else d.classList.remove("dark");}var a=localStorage.getItem("sme_erp.accent");if(a&&a!=="emerald")d.dataset.accent=a;var x=localStorage.getItem("sme_erp.text");if(x&&x!=="md")d.dataset.text=x}catch(e){}`;

export default async function LocaleLayout({
  children,
  params: { locale },
}: {
  children: React.ReactNode;
  params: { locale: string };
}) {
  if (!routing.locales.includes(locale as 'en' | 'km')) {
    notFound();
  }
  const messages = await getMessages();

  return (
    <html
      lang={locale}
      className={`${geistSans.variable} ${geistMono.variable} ${khmer.variable} antialiased`}
      suppressHydrationWarning
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body className="min-h-screen font-sans antialiased">
        <NextIntlClientProvider messages={messages}>
          <Providers>
            <AppShellBoundary>{children}</AppShellBoundary>
          </Providers>
        </NextIntlClientProvider>
      </body>
    </html>
  );
}
