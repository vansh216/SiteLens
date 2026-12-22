import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "SiteLens — Website Intelligence Agent",
  description: "GraphRAG + MCP chatbot for exploring and comparing company websites.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-slate-950 text-slate-100 antialiased">
        <nav className="border-b border-slate-800 px-6 py-3 flex items-center justify-between">
          <Link href="/" className="font-semibold tracking-tight text-white">
            SiteLens
          </Link>
          <div className="flex items-center gap-5 text-sm text-slate-300">
            <Link href="/chat" className="hover:text-white">
              Chat
            </Link>
            <Link href="/compare" className="hover:text-white">
              Compare
            </Link>
            <Link href="/graph" className="hover:text-white">
              Graph
            </Link>
          </div>
        </nav>
        <main className="max-w-6xl mx-auto p-6">{children}</main>
      </body>
    </html>
  );
}
