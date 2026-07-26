import "./globals.css";
import SidebarNav from "../components/SidebarNav";
import Link from "next/link";

export const metadata = {
  title: "AlphaTrade — Multi-Account Trading Platform",
  description: "Automated Trading Strategy Platform",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-[#07080d] text-neutral-100 flex flex-col md:flex-row font-sans antialiased selection:bg-indigo-500 selection:text-white">
        {/* Sidebar Nav */}
        <SidebarNav />

        {/* Main Content Area */}
        <div className="flex-1 flex flex-col min-h-screen overflow-x-hidden">
          {/* Mobile Top Header */}
          <header className="md:hidden glass-panel border-b border-white/10 px-4 py-3 flex items-center justify-between sticky top-0 z-40">
            <Link href="/dashboard" className="flex items-center gap-2">
              <div className="w-7 h-7 rounded-lg bg-indigo-600 flex items-center justify-center font-bold text-white text-xs">
                α
              </div>
              <span className="font-extrabold text-sm text-white">AlphaTrade</span>
            </Link>

            <nav className="flex items-center gap-3 text-xs text-neutral-300">
              <Link href="/dashboard" className="hover:text-indigo-400">Dash</Link>
              <Link href="/strategies" className="hover:text-indigo-400">Strategies</Link>
              <Link href="/accounts" className="hover:text-indigo-400">Accounts</Link>
              <Link href="/trade-log" className="hover:text-indigo-400">Logs</Link>
            </nav>
          </header>

          <main className="flex-1 max-w-7xl w-full mx-auto p-4 md:p-8">
            {children}
          </main>
        </div>
      </body>
    </html>
  );
}
