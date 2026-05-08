import { useState } from "react";

import { Button } from "../components/Button";
import { Card, CardSection } from "../components/Card";
import { Layout } from "../components/Layout";
import { api, ProcessResponse } from "../lib/api";
import { describeError } from "../lib/format";
import { notifyError, notifySuccess } from "../lib/tg";

interface CardItem {
  marketplace: string;
  external_id: string;
  url: string;
  title: string | null;
  price: number | null;
  rating: number | null;
  review_count: number | null;
  description: string | null;
}

export function Competitors() {
  const [urls, setUrls] = useState("");
  const [summarise, setSummarise] = useState(true);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<ProcessResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function run() {
    const list = urls
      .split("\n")
      .map((s) => s.trim())
      .filter(Boolean);
    if (list.length === 0) {
      setError("Добавьте хотя бы одну ссылку");
      return;
    }
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      const res = await api.competitors({ urls: list, summarise });
      setResult(res);
      notifySuccess();
    } catch (err) {
      setError(describeError(err));
      notifyError();
    } finally {
      setBusy(false);
    }
  }

  const cards = (result?.result.cards as CardItem[] | undefined) ?? [];
  const summary = result?.result.summary ?? null;

  return (
    <Layout title="Анализ конкурентов" back>
      <div className="grid gap-3">
        <Card>
          <CardSection>
            <div className="text-xs text-slate-500 mb-1">
              Ссылки на карточки (по одной на строку, до 10)
            </div>
            <textarea
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm font-mono text-xs"
              rows={6}
              placeholder="https://www.wildberries.ru/catalog/12345/detail.aspx&#10;https://www.ozon.ru/product/...&#10;https://www.avito.ru/..."
              value={urls}
              onChange={(e) => setUrls(e.target.value)}
            />
            <label className="inline-flex items-center gap-2 mt-2 text-sm">
              <input
                type="checkbox"
                checked={summarise}
                onChange={(e) => setSummarise(e.target.checked)}
              />
              AI-резюме
            </label>
          </CardSection>
        </Card>
        <Button onClick={run} loading={busy}>
          Сравнить
        </Button>
        {error && (
          <Card className="border-red-200 bg-red-50">
            <CardSection className="text-sm text-red-700">{error}</CardSection>
          </Card>
        )}
        {summary && (
          <Card>
            <CardSection>
              <div className="font-medium mb-1">Резюме</div>
              <div className="text-sm text-slate-700 whitespace-pre-wrap">
                {summary}
              </div>
            </CardSection>
          </Card>
        )}
        {cards.length > 0 && (
          <div className="grid gap-3">
            {cards.map((c) => (
              <Card key={`${c.marketplace}-${c.external_id}`}>
                <CardSection>
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs uppercase font-semibold text-brand-600">
                      {c.marketplace}
                    </span>
                    {c.rating !== null && (
                      <span className="text-xs text-amber-600">
                        ★ {c.rating}{" "}
                        {c.review_count ? `(${c.review_count})` : ""}
                      </span>
                    )}
                  </div>
                  <div className="font-medium text-sm mt-1 line-clamp-2">
                    {c.title ?? c.url}
                  </div>
                  {c.price !== null && (
                    <div className="text-slate-700 mt-1 font-semibold">
                      {c.price.toLocaleString("ru-RU")} ₽
                    </div>
                  )}
                  <a
                    href={c.url}
                    target="_blank"
                    rel="noreferrer"
                    className="text-xs text-brand-600 underline mt-1 inline-block"
                  >
                    Открыть карточку
                  </a>
                </CardSection>
              </Card>
            ))}
          </div>
        )}
      </div>
    </Layout>
  );
}
