import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Portfolio Advisor — Chat",
  description: "Conversacional con tu asesor financiero",
};

export default function ChatLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return <>{children}</>;
}
