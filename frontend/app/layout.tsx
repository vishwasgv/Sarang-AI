import "./globals.css";
import type { ReactNode } from "react";
import Logo from "./Logo";
import NavLinks from "./NavLinks";

export const metadata = { title: "Sarang AI — Knowledge & Operations Agent", description: "Evidence-backed answers from your documents and business records" };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen font-sans text-base text-slate-900 antialiased">
        <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-3 focus:top-3 focus:z-50 focus:rounded focus:bg-white focus:p-3">Skip to content</a>
        <header className="bg-gradient-to-r from-brand-950 via-brand-900 to-brand-800 shadow-card">
          <div className="mx-auto flex max-w-5xl flex-wrap items-center gap-x-6 gap-y-3 px-6 py-3.5">
            <div className="flex items-center gap-2.5">
              <Logo />
              <span className="text-lg font-bold tracking-tight text-white">Sarang <span className="text-brand-400">AI</span></span>
            </div>
            <NavLinks />
            <span className="ml-auto rounded-full border border-brand-400/50 px-3 py-1 text-xs font-semibold text-brand-100">Demonstration data</span>
          </div>
        </header>
        <main id="main" className="mx-auto max-w-5xl px-6 py-8">{children}</main>
        <footer className="mx-auto max-w-5xl px-6 pb-8 text-sm text-slate-600">Answers show their evidence. Numbers are checked against it. All data in this demo is synthetic.</footer>
      </body>
    </html>
  );
}
