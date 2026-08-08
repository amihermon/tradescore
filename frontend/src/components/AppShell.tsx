"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { useAuth } from "@/lib/auth-context";

const NAV_ITEMS: { href: string; label: string; roles: string[] }[] = [
  { href: "/queue", label: "Queue", roles: ["admin", "broker", "analyst"] },
  { href: "/audit", label: "Audit", roles: ["admin", "broker", "analyst"] },
  { href: "/admin/pga-triggers", label: "Admin", roles: ["admin"] },
  { href: "/client", label: "Client Portal", roles: ["client_readonly"] },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, loading, role, logout } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (!loading && !isAuthenticated && pathname !== "/login") {
      router.replace("/login");
    }
  }, [loading, isAuthenticated, pathname, router]);

  if (pathname === "/login") {
    return <>{children}</>;
  }

  if (loading) {
    return (
      <div className="flex h-screen items-center justify-center text-slate-500">
        Loading…
      </div>
    );
  }

  if (!isAuthenticated) {
    // Redirect effect above will kick in; render nothing meanwhile.
    return null;
  }

  const visibleItems = NAV_ITEMS.filter((item) => !role || item.roles.includes(role));

  return (
    <div className="flex min-h-screen">
      <aside className="w-56 shrink-0 border-r border-slate-200 bg-slate-50 flex flex-col">
        <div className="px-4 py-4 border-b border-slate-200">
          <span className="font-semibold text-slate-800">TradeScore</span>
          <div className="text-xs text-slate-500 mt-0.5">Broker Compliance Console</div>
        </div>
        <nav className="flex-1 px-2 py-3 space-y-1">
          {visibleItems.map((item) => {
            const active = pathname === item.href || pathname.startsWith(item.href + "/");
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`block rounded-md px-3 py-2 text-sm font-medium ${
                  active ? "bg-slate-900 text-white" : "text-slate-700 hover:bg-slate-200"
                }`}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>
        <div className="px-4 py-3 border-t border-slate-200 text-xs text-slate-500">
          <div className="mb-2">Role: {role ?? "unknown"}</div>
          <button
            onClick={logout}
            className="text-sm font-medium text-red-600 hover:underline"
          >
            Sign out
          </button>
        </div>
      </aside>
      <main className="flex-1 min-w-0 bg-white">
        <div className="mx-auto max-w-7xl px-6 py-6">{children}</div>
      </main>
    </div>
  );
}
