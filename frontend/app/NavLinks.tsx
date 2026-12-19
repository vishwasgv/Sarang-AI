"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";

const links = [["/", "Assistant"], ["/knowledge", "Knowledge Base"], ["/evaluation", "Evaluation"], ["/observability", "Observability"]];

export default function NavLinks() {
  const path = usePathname();
  return (
    <nav className="flex flex-wrap gap-1" aria-label="Main">
      {links.map(([href, label]) => {
        const active = path === href;
        return (
          <Link key={href} href={href} aria-current={active ? "page" : undefined}
            className={`rounded-full px-4 py-2 text-[15px] font-semibold transition-colors ${active ? "bg-brand-500 text-brand-950" : "text-brand-100 hover:bg-white/10"}`}>
            {label}
          </Link>
        );
      })}
    </nav>
  );
}
