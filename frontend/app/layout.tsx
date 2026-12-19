import "./globals.css";
import Link from "next/link";
import type { ReactNode } from "react";

export const metadata = { title: "Sarang AI", description: "Enterprise knowledge & operations agent" };

const links = [["/", "Assistant"], ["/knowledge", "Knowledge Base"], ["/evaluation", "Evaluation"], ["/observability", "Observability"]];

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-slate-50 text-slate-900">
        <nav className="flex flex-wrap items-center gap-6 border-b bg-white px-6 py-3">
          <span className="font-semibold">Sarang AI</span>
          {links.map(([href, label]) => (
            <Link key={href} href={href} className="text-sm text-slate-600 hover:text-slate-900">{label}</Link>
          ))}
          <span className="ml-auto text-xs text-slate-400">Demonstration data only</span>
        </nav>
        <main className="mx-auto max-w-5xl p-6">{children}</main>
      </body>
    </html>
  );
}
