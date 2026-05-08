import { useEffect, useState } from "react";

import { Button } from "../components/Button";
import { Card, CardSection } from "../components/Card";
import { FileDrop } from "../components/FileDrop";
import { Layout } from "../components/Layout";
import { PriceTag } from "../components/PriceTag";
import type { CatalogResponse, ProcessResponse } from "../lib/api";
import { api } from "../lib/api";
import { describeError } from "../lib/format";
import { notifyError, notifySuccess } from "../lib/tg";

export function Video() {
  const [catalog, setCatalog] = useState<CatalogResponse | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [prompt, setPrompt] = useState(
    "плавное движение камеры, мягкий студийный свет, обзор товара",
  );
  const [duration, setDuration] = useState(5);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<ProcessResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.catalog().then(setCatalog).catch(() => setCatalog(null));
  }, []);

  const price = catalog?.prices.find(
    (p) => p.module === "video" && p.action === "story",
  );

  async function run() {
    if (!file) {
      setError("Загрузите фото для видео");
      return;
    }
    setBusy(true);
    setError(null);
    setResult(null);
    const form = new FormData();
    form.append("file", file);
    form.append("prompt", prompt);
    form.append("duration_sec", String(duration));
    try {
      const res = await api.video(form);
      setResult(res);
      notifySuccess();
    } catch (err) {
      setError(describeError(err));
      notifyError();
    } finally {
      setBusy(false);
    }
  }

  return (
    <Layout title="Видео-карточка" back>
      <div className="grid gap-3">
        <Card>
          <CardSection>
            <FileDrop label="Стартовый кадр" onSelect={setFile} />
          </CardSection>
        </Card>
        <Card>
          <CardSection>
            <div className="text-xs text-slate-500 mb-1">Промпт</div>
            <textarea
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm mb-3"
              rows={3}
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
            />
            <div className="text-xs text-slate-500 mb-1">
              Длительность (сек)
            </div>
            <div className="flex gap-2">
              {[3, 5, 8].map((d) => (
                <button
                  key={d}
                  onClick={() => setDuration(d)}
                  className={`px-3 py-1.5 rounded-lg text-sm border ${
                    duration === d
                      ? "border-brand-400 bg-brand-50 text-brand-700"
                      : "border-slate-200 bg-white"
                  }`}
                >
                  {d}
                </button>
              ))}
            </div>
          </CardSection>
        </Card>
        <div className="flex items-center gap-3">
          <Button onClick={run} loading={busy}>Сгенерировать</Button>
          {price && <PriceTag cost={price.stars_cost} />}
        </div>
        {error && (
          <Card className="border-red-200 bg-red-50">
            <CardSection className="text-sm text-red-700">{error}</CardSection>
          </Card>
        )}
        {result && (
          <Card>
            <CardSection>
              {result.result.video_url ? (
                <video
                  src={result.result.video_url}
                  controls
                  className="w-full rounded-xl"
                />
              ) : (
                <div className="text-sm text-slate-600">
                  {result.result.note ??
                    "Видео-провайдер пока не настроен. Добавьте FAL_KEY или REPLICATE_API_TOKEN в .env."}
                </div>
              )}
            </CardSection>
          </Card>
        )}
      </div>
    </Layout>
  );
}
