import type { ReactNode } from "react";
import "./globals.css";
import { ModeBanner } from "../components/ModeBanner";
import { Nav } from "../components/Nav";

export const metadata = {
  title: "Plutus",
  description: "Personal investment research OS",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen">
        <ModeBanner />
        <Nav />
        <main className="mx-auto max-w-6xl px-6 py-8">{children}</main>
      </body>
    </html>
  );
}
