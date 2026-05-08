import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { Card, CardSection } from "../components/Card";
import { Layout } from "../components/Layout";
import { api, MeResponse } from "../lib/api";
import { formatStars } from "../lib/format";

interface Module {
  to: string;
  title: string;
  description: string;
  icon: string;
  daily_key: string;
  badge?: string;
}

const MODULES: Module[] = [
  {
    to: "/photo",
    title: "Фото-студия",
    description: "Фон, апскейл, подгонка под маркетплейс",
    icon: "📸",
    daily_key: "photo",
  },
  {
    to: "/copywriter",
    title: "AI-копирайтер",
    description: "SEO-заголовки, описания, ключи",
    icon: "✍️",
    daily_key: "copywriter",
  },
  {
    to: "/infographic",
    title: "Инфографика",
    description: "Слайды с преимуществами, шаги, бейджи",
    icon: "🧱",
    daily_key: "infographic",
  },
  {
    to: "/video",
    title: "Видео-карточка",
    description: "5-секундное видео из фото",
    icon: "🎬",
    daily_key: "video",
    badge: "beta",
  },
  {
    to: "/tryon",
    title: "Виртуальная примерка",
    description: "Одежда на модели (IDM-VTON)",
    icon: "👕",
    daily_key: "tryon",
    badge: "beta",
  },
  {
    to: "/competitors",
    title: "Анализ конкурентов",
    description: "Снимки карточек WB / Ozon / Авито + AI-резюме",
    icon: "🔍",
    daily_key: "competitors",
  },
];

export function Home() {
  const [me, setMe] = useState<MeResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .me()
      .then(setMe)
      .catch((err) => setError(err?.message ?? "Не удалось загрузить профиль"));
  }, []);

  return (
    <Layout title="SellerKit AI">
      <div className="grid gap-3">
        <Card className="bg-gradient-to-br from-brand-500 to-brand-600 text-white border-0">
          <CardSection>
            <div className="text-xs uppercase tracking-wide opacity-80">
              Ваш баланс
            </div>
            <div className="text-3xl font-bold mt-1">
              {me ? formatStars(me.stars_balance) : "..."}
            </div>
            <div className="opacity-90 text-sm mt-1">
              Тариф: {me?.subscription_tier ?? "free"}
            </div>
            <div className="mt-3 flex gap-2">
              <Link
                to="/wallet"
                className="bg-white/20 hover:bg-white/30 rounded-xl px-3 py-2 text-sm font-medium"
              >
                Пополнить
              </Link>
              <Link
                to="/history"
                className="bg-white/20 hover:bg-white/30 rounded-xl px-3 py-2 text-sm font-medium"
              >
                История
              </Link>
            </div>
          </CardSection>
        </Card>

        {error && (
          <Card className="border-red-200 bg-red-50">
            <CardSection className="text-sm text-red-700">{error}</CardSection>
          </Card>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          {MODULES.map((m) => {
            const used = me?.daily_used[m.daily_key] ?? 0;
            const limit = me?.daily_limits[m.daily_key] ?? 0;
            const free = limit > 0 && used < limit;
            return (
              <Link
                key={m.to}
                to={m.to}
                className="rounded-2xl bg-white border border-slate-200 p-4 hover:border-brand-300 hover:shadow-sm transition-all flex gap-3"
              >
                <div className="text-3xl leading-none">{m.icon}</div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <div className="font-semibold text-slate-900">
                      {m.title}
                    </div>
                    {m.badge && (
                      <span className="text-[10px] uppercase font-semibold bg-amber-100 text-amber-800 px-1.5 py-0.5 rounded">
                        {m.badge}
                      </span>
                    )}
                  </div>
                  <div className="text-sm text-slate-500 mt-0.5">
                    {m.description}
                  </div>
                  {limit > 0 && (
                    <div
                      className={`text-xs mt-1 ${
                        free ? "text-emerald-600" : "text-slate-400"
                      }`}
                    >
                      Бесплатно сегодня: {Math.max(0, limit - used)}/{limit}
                    </div>
                  )}
                </div>
              </Link>
            );
          })}
        </div>
      </div>
    </Layout>
  );
}
