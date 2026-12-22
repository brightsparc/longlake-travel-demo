import Link from "next/link";
import "./globals.css";

export const metadata = { title: "Longlake travel console" };

const pages = [
  ["/approvals", "Approvals"],
  ["/bookings", "Bookings"],
  ["/flights", "Flights"],
  ["/users", "Users"],
] as const;

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="bg-stone-50 text-stone-900 text-sm">
        <header className="border-b border-stone-200 bg-white">
          <nav className="mx-auto flex max-w-5xl items-center gap-6 px-6 py-3">
            <span className="font-semibold">Longlake travel console</span>
            {pages.map(([href, label]) => (
              <Link key={href} href={href} className="text-stone-600 hover:text-stone-900">
                {label}
              </Link>
            ))}
            <span className="ml-auto text-stone-500">
              Signed in as {process.env.CONSOLE_USER ?? "dana@acme.example"}
            </span>
          </nav>
        </header>
        <main className="mx-auto max-w-5xl px-6 py-6">{children}</main>
      </body>
    </html>
  );
}
