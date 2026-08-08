"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";

// Root route: bounce to the right default landing page based on auth/role.
export default function RootPage() {
  const { isAuthenticated, loading, role } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (loading) return;
    if (!isAuthenticated) {
      router.replace("/login");
    } else if (role === "client_readonly") {
      router.replace("/client");
    } else {
      router.replace("/queue");
    }
  }, [loading, isAuthenticated, role, router]);

  return null;
}
