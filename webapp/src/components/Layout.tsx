import { ReactNode } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";

interface LayoutProps {
  title?: string;
  back?: boolean;
  children: ReactNode;
}

const TABS: { to: string; label: string; icon: string }[] = [
  { to: "/", label: "Модули", icon: "🧰" },
  { to: "/wallet", label: "Кошелёк", icon: "⭐️" },
  { to: "/history", label: "История", icon: "📜" },
];

export function Layout({ title, back, children }: LayoutProps) {
  const navigate = useNavigate();
  const location = useLocation();
  return (
    <div className="min-h-full pb-20">
      <header className="sticky top-0 z-10 backdrop-blur bg-white/80 border-b border-slate-200">
        <div className="px-4 py-3 flex items-center gap-3">
          {back && (
            <button
              onClick={() => navigate(-1)}
              className="text-slate-600 hover:text-slate-900 -ml-2 px-2 py-1 rounded"
              aria-label="Назад"
            >
              ←
            </button>
          )}
          <div className="font-semibold text-slate-900 text-lg">
            {title ?? "SellerKit AI"}
          </div>
        </div>
      </header>
      <main className="px-4 py-4 max-w-2xl mx-auto">{children}</main>
      <nav className="fixed bottom-0 inset-x-0 bg-white border-t border-slate-200">
        <div className="max-w-2xl mx-auto grid grid-cols-3">
          {TABS.map((t) => {
            const active = location.pathname === t.to;
            return (
              <Link
                key={t.to}
                to={t.to}
                className={`flex flex-col items-center py-2 text-xs ${
                  active ? "text-brand-600" : "text-slate-500"
                }`}
              >
                <span className="text-xl leading-none">{t.icon}</span>
                <span>{t.label}</span>
              </Link>
            );
          })}
        </div>
      </nav>
    </div>
  );
}
