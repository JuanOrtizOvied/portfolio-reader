"use client";

import { type ReactNode, useEffect } from "react";
import { ClerkProvider, useAuth } from "@clerk/nextjs";
import { configureUserId } from "@/lib/chatApi";

const CLERK_KEY = process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY;

function AuthSync({ children }: { children: ReactNode }) {
  const { userId } = useAuth();
  useEffect(() => {
    configureUserId(userId ?? null);
  }, [userId]);
  return <>{children}</>;
}

export function ClerkProviderWrapper({ children }: { children: ReactNode }) {
  if (!CLERK_KEY) return <>{children}</>;
  return (
    <ClerkProvider publishableKey={CLERK_KEY}>
      <AuthSync>{children}</AuthSync>
    </ClerkProvider>
  );
}
