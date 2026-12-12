import type { Metadata } from "next";
import "./globals.css";
import { Providers } from "@/components/Providers";

export const metadata: Metadata = {
  title: "Media Enhancer Studio",
  description:
    "Restore and modernize vintage photos and legacy camcorder videos with classical CV and AI super-resolution.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="bg-[#0f0f11] text-zinc-100 antialiased overflow-hidden h-screen">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
