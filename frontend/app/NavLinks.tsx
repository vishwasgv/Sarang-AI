"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";

const links = [["/", "Assistant"], ["/knowledge", "Knowledge Base"], ["/evaluation", "Evaluation"], ["/observability", "Observability"]];

export default function NavLinks() {
  const path = usePathname();
  return (
    <div className="flex flex-wrap gap-1" role="navigation" aria-label="Main">
      {links.map(([href, label]) => {
        const active = path === href;
        return (
          <Link key={href} href={href} aria-current={active ? "page" : undefined}
            className={`rounded-md px-3 py-1.5 text-sm font-medium focus-visible:outline focus-visible:outline-2 focus-visible:outline-blue-600 ${active ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-100"}`}>
            {label}
          </Link>
        );
      })}
    </div>
  );
}
