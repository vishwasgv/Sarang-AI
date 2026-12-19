import "./globals.css";
import type { ReactNode } from "react";
import NavLinks from "./NavLinks";

export const metadata = { title: "Sarang AI — Knowledge & Operations Agent", description: "Evidence-backed answers from documents and business records" };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-slate-50 text-slate-900 antialiased">
        <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:rounded focus:bg-white focus:p-2">Skip to content</a>
        <header className="border-b bg-white">
          <div className="mx-auto flex max-w-5xl flex-wrap items-center gap-4 px-6 py-3">
            <span className="text-base font-semibold tracking-tight">Sarang <span className="text-blue-700">AI</span></span>
            <NavLinks />
            <span className="ml-auto rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-medium text-amber-800">Demonstration data</span>
          </div>
        </header>
        <main id="main" className="mx-auto max-w-5xl px-6 py-8">{children}</main>
      </body>
    </html>
  );
}
