import { redirect } from "next/navigation";

/**
 * Root page: immediately redirect to the chat interface.
 */
export default function RootPage() {
  redirect("/chat");
}
