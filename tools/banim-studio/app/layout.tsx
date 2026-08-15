import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "FE8 Battle Sprite Studio",
  description:
    "A local full-motion simulator and palette studio for Fire Emblem: The Sacred Stones battle animations.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
