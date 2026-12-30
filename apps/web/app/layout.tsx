import type { Metadata, Viewport } from "next";
import "@fontsource-variable/inter";
import "@fontsource-variable/space-grotesk";
import "./dark.css";
export const metadata: Metadata = {
  title: "Delivery Memory · Operations desk",
  description: "Source-linked delivery review and governed shared knowledge.",
};
export const viewport: Viewport = {
  colorScheme: "dark",
  themeColor: "#09080c",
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
