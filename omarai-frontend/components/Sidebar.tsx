"use client";

import { LayoutDashboard, Link2, LogOut, Users } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import { ConnectorStatus, User, getConnectors, logout } from "@/lib/api";

const navItems = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard },
  { href: "/clients", label: "Clients", icon: Users },
  { href: "/settings/connections", label: "Connections", icon: Link2 },
];

export function Sidebar({ user }: { user: User | null }): JSX.Element {
  const pathname = usePathname();
  const router = useRouter();
  const [connectors, setConnectors] = useState<ConnectorStatus[]>([]);

  useEffect(() => {
    let cancelled = false;
    getConnectors()
      .then((result) => {
        if (!cancelled) setConnectors(result);
      })
      .catch(() => {
        if (!cancelled) setConnectors([]);
      });
    return () => {
      cancelled = true;
    };
  }, [pathname]);

  const connectionDot = useMemo(() => {
    const available = connectors.filter((connector) => connector.available);
    if (available.some((connector) => connector.status === "error")) return "bg-[var(--danger)]";
    if (available.length && available.every((connector) => connector.status === "connected")) return "bg-[var(--success)]";
    return "bg-[var(--warning)]";
  }, [connectors]);

  async function handleLogout(): Promise<void> {
    await logout();
    router.replace("/login");
  }

  return (
    <aside className="fixed left-0 top-0 z-40 hidden h-screen w-[260px] flex-col border-r border-[var(--border)] bg-[var(--bg)] lg:flex">
      <div className="flex h-20 items-center gap-3 px-6">
        <div className="flex h-10 w-10 items-center justify-center rounded-full bg-[var(--accent)] text-lg font-bold text-white">
          O
        </div>
        <span className="text-xl font-semibold text-[var(--text-primary)]">OmarAI</span>
      </div>

      <nav className="flex-1 px-4 py-2">
        {navItems.map((item) => {
          const Icon = item.icon;
          const active = item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
          return (
            <Link
              key={item.href}
              href={item.href}
              className={[
                "mb-2 flex h-10 w-full items-center gap-3 rounded-lg border-l-[3px] px-4 text-sm font-medium transition-all duration-200",
                active
                  ? "border-[var(--accent)] bg-[var(--accent-light)] text-[var(--accent)]"
                  : "border-transparent text-[var(--text-secondary)] hover:bg-[var(--bg-tertiary)] hover:text-[var(--text-primary)]",
              ].join(" ")}
            >
              <Icon size={18} />
              {item.label}
              {item.href === "/settings/connections" && connectors.length ? (
                <span className={`ml-auto h-2 w-2 rounded-full ${connectionDot}`} />
              ) : null}
            </Link>
          );
        })}
      </nav>

      <div className="border-t border-[var(--border)] p-5">
        <div className="mb-3 rounded-xl bg-[var(--bg-secondary)] p-3">
          <p className="truncate text-sm font-semibold text-[var(--text-primary)]">{user?.name || "Omar"}</p>
          <p className="truncate text-xs text-[var(--text-muted)]">{user?.email || "Workspace"}</p>
          <p className="mt-2 rounded-md bg-[var(--accent-light)] px-2 py-1 text-xs font-semibold text-[var(--accent)]">
            Workspace: {user?.workspace_id.slice(0, 8) || "active"}
          </p>
        </div>
        <button
          type="button"
          onClick={handleLogout}
          className="flex h-9 w-full items-center justify-center gap-2 rounded-lg border border-[var(--border)] text-sm font-semibold text-[var(--text-secondary)] hover:bg-[var(--bg-tertiary)]"
        >
          <LogOut size={15} />
          Logout
        </button>
      </div>
    </aside>
  );
}
