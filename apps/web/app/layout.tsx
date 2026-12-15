import type { Metadata } from "next";
import "@fontsource/dm-sans/latin-400.css";
import "@fontsource/dm-sans/latin-500.css";
import "@fontsource/dm-sans/latin-600.css";
import "@fontsource/dm-sans/latin-700.css";
import "@fontsource/instrument-serif/latin-400.css";
import "./styles.css";

export const metadata: Metadata = {
  title: "Enterlogue | Shop ledger",
  description:
    "Record purchases and sales, review your shop balances and ask questions about your books.",
  metadataBase: new URL("https://enterlogue.vercel.app"),
  icons: {
    icon: [
      { url: "/favicon.ico", sizes: "16x16 32x32 48x48" },
      { url: "/favicon.svg", type: "image/svg+xml" },
    ],
    apple: "/apple-touch-icon.png",
  },
  manifest: "/manifest.webmanifest",
  openGraph: {
    siteName: "Enterlogue",
    images: [{ url: "/brand/enterlogue-link.png", width: 1200, height: 630, alt: "Enterlogue" }],
  },
  twitter: { card: "summary_large_image" },
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
