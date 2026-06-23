import type { Metadata } from "next";
import { Inter } from "next/font/google";
import { TooltipProvider } from "@/components/ui/tooltip";
import "./globals.css";
import { cn } from "@/lib/utils";
import { ServiceWorkerRegistrar } from "@/components/service-worker-registrar";
import { ClerkProviderWrapper } from "@/components/clerk-provider-wrapper";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

export const metadata: Metadata = {
  title: "Portfolio Advisor — Análisis de portafolios de inversión",
  description:
    "Analiza tu portafolio de fondos de inversión con inteligencia artificial. Sube tus estados de cuenta, confirma tus posiciones y obtén un análisis detallado.",
  metadataBase: new URL(
    process.env.NEXT_PUBLIC_BASE_URL ?? "http://localhost:3000",
  ),
  openGraph: {
    title: "Portfolio Advisor",
    description:
      "Tu asesor financiero conversacional para análisis de portafolios de inversión.",
    type: "website",
  },
  other: {
    "theme-color": "#1A365D",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="es" className={cn("h-full antialiased", inter.variable)}>
      <head>
        <link rel="manifest" href="/manifest.json" />
        <meta name="theme-color" content="#1A365D" />
      </head>
      <body className="min-h-full flex flex-col bg-background text-foreground font-sans">
        <ClerkProviderWrapper>
          <TooltipProvider>{children}</TooltipProvider>
        </ClerkProviderWrapper>
        <ServiceWorkerRegistrar />
      </body>
    </html>
  );
}
