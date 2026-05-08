import { useEffect, useState } from "react";

import { Card, CardSection } from "../components/Card";
import { Layout } from "../components/Layout";
import { api, CatalogResponse, MeResponse } from "../lib/api";
import { formatStars } from "../lib/format";

export function Wallet() {
  const [me, setMe] = useState<MeResponse | null>(null);
  const [catalog, setCatalog] = useState<CatalogResponse | null>(null);

  useEffect(() => {
    api.me().then(setMe).catch(() => setMe(null));
    api.catalog().then(setCatalog).catch(() => setCatalog(null));
  }, []);

  const subscriptions = catalog
    ? Object.entries(catalog.subscriptions).filter(([k]) => k !== "free")
    : [];

  return (
    <Layout title="Кошелёк">
      <div className="grid gap-3">
        <Card className="bg-gradient-to-br from-amber-400 to-amber-500 text-white border-0">
          <CardSection>
            <div className="text-xs uppercase tracking-wide opacity-80">
              Баланс
            </div>
            <div className="text-3xl font-bold mt-1">
              {me ? formatStars(me.stars_balance) : "..."}
            </div>
            <div className="opacity-90 text-sm mt-1">
              Тариф: {me?.subscription_tier ?? "free"}
            </div>
          </CardSection>
        </Card>

        <Card>
          <CardSection>
            <div className="font-medium">Пополнить Stars</div>
            <div className="text-sm text-slate-500 mt-1">
              Откройте бота и пришлите команду <code>/buy</code> — Telegram сам
              откроет окно оплаты Stars (XTR). После оплаты баланс пополнится
              автоматически.
            </div>
          </CardSection>
        </Card>

        {subscriptions.length > 0 && (
          <Card>
            <CardSection>
              <div className="font-medium">Подписки</div>
              <div className="text-sm text-slate-500 mb-3">
                Снимают лимиты и дают ежемесячный грант Stars.
              </div>
              <div className="grid gap-3">
                {subscriptions.map(([key, tier]) => {
                  const t = tier as {
                    title: string;
                    stars_cost: number;
                    monthly_stars_grant: number;
                    perks: string[];
                  };
                  return (
                    <div
                      key={key}
                      className="border border-slate-200 rounded-xl p-3"
                    >
                      <div className="flex items-center justify-between">
                        <div className="font-semibold">{t.title}</div>
                        <div className="text-amber-700 font-medium text-sm">
                          {t.stars_cost} ⭐ / мес
                        </div>
                      </div>
                      <ul className="text-xs text-slate-600 mt-1 space-y-0.5 list-disc list-inside">
                        {t.perks.map((p, i) => (
                          <li key={i}>{p}</li>
                        ))}
                      </ul>
                      {t.monthly_stars_grant > 0 && (
                        <div className="text-xs text-emerald-700 mt-1">
                          Включено: {t.monthly_stars_grant} ⭐ / мес
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </CardSection>
          </Card>
        )}
      </div>
    </Layout>
  );
}
