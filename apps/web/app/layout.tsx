import type { Metadata } from "next";
import "./globals.css";
export const metadata: Metadata = {
  title: "Delivery Memory · Operations desk",
  description: "Source-linked delivery review and governed shared knowledge.",
};
export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
