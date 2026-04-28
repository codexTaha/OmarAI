"use client";

import { usePathname, useRouter } from "next/navigation";
import { ReactNode, useEffect, useState } from "react";

import { Sidebar } from "@/components/Sidebar";
import { User, getMe } from "@/lib/api";

export function AppShell({ children }: { children: ReactNode }): JSX.Element {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(pathname !== "/login");
  const isLogin = pathname === "/login";

  useEffect(() => {
    let cancelled = false;
    if (isLogin) {
      setLoading(false);
      return;
    }
    setLoading(true);
    getMe()
      .then((result) => {
        if (!cancelled) setUser(result);
      })
      .catch(() => {
        if (!cancelled) router.replace("/login");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [isLogin, router, pathname]);

  if (isLogin) {
    return <>{children}</>;
  }

  if (loading) {
    return (
      <main className="min-h-screen bg-[var(--bg-secondary)] p-8">
        <div className="skeleton h-20 rounded-xl" />
      </main>
    );
  }

  if (!user) {
    return (
      <main className="min-h-screen bg-[var(--bg-secondary)] p-8">
        <div className="skeleton h-20 rounded-xl" />
      </main>
    );
  }

  return (
    <>
      <Sidebar user={user} />
      <main className="min-h-screen bg-[var(--bg-secondary)] lg:ml-[260px]">{children}</main>
    </>
  );
}
