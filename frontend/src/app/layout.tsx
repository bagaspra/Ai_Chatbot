import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Neural Operational Analytics Chatbot",
  description:
    "AI-Powered Data Analytics Chatbot untuk eksplorasi SQL operasional, pencarian dokumen SOP/insiden, dan investigasi akar masalah.",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  colorScheme: "light dark",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="id">
      <body className="min-h-dvh antialiased">{children}</body>
    </html>
  );
}
