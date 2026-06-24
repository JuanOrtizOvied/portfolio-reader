import { auth } from "@clerk/nextjs/server";

const CLERK_ENABLED = !!process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY;

export function isClerkEnabled(): boolean {
  return CLERK_ENABLED;
}

export async function getAuthToken(): Promise<string | null> {
  if (!CLERK_ENABLED) return null;
  try {
    const { getToken } = await auth();
    return (await getToken()) ?? null;
  } catch {
    return null;
  }
}

export async function getUserId(): Promise<string | null> {
  if (!CLERK_ENABLED) return null;
  try {
    const { userId } = await auth();
    return userId;
  } catch {
    return null;
  }
}
