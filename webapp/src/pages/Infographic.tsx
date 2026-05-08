import { useEffect, useState } from "react";

import { Button } from "../components/Button";
import { Card, CardSection } from "../components/Card";
import { FileDrop } from "../components/FileDrop";
import { Layout } from "../components/Layout";
import { PriceTag } from "../components/PriceTag";
import type { CatalogResponse, ProcessResponse } from "../lib/api";
import { api, resolveAssetUrl } from "../lib/api";
import { describeError } from "../lib/format";
import { notifyError, notifySuccess } from "../lib/tg";

export function Infographic() {
  const [catalog, setCatalog] = useState<CatalogResponse | null>(null);
  const [template, setTemplate] = useState("benefits");
  const [title, setTitle] = useState("");
  const [bullets, setBullets] = useState("");
  const [accent, setAccent] = useState("#FF5A1F");
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<ProcessResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.catalog().then(setCatalog).catch(() => setCatalog(null));
  }, []);

  const price = catalog?.prices.find(
    (p) => p.module === "infographic" && p.action === "slide",
  );

  async function run() {
    if (!title.trim()) {
      setError("Введите заголовок слайда");
      return;
    }
    setBusy(true);
    setError(null);
    setResult(null);
    const form = new FormData();
    if (file) form.append("file", file);
    form.append("template_key", template);
    form.append("title", title);
    form.append("bullets", bullets);
    if (accent) form.append("accent_color", accent);
    try {
      const res = await api.infographic(form);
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
    <Layout title="Инфографика" back>
      <div className="grid gap-3">
        <Card>
          <CardSection>
            <div className="font-medium mb-2">Шаблон</div>
            <div className="grid grid-cols-2 gap-2">
              {(catalog?.infographic_templates ?? []).map((t) => (
                <button
                  key={t.key}
                  onClick={() => setTemplate(t.key)}
                  className={`text-left rounded-xl border p-3 ${
                    template === t.key
                      ? "border-brand-400 bg-brand-50"
                      : "border-slate-200 bg-white"
                  }`}
                >
                  <div className="font-medium text-sm">{t.title}</div>
                  <div className="text-xs text-slate-500">{t.description}</div>
                </button>
              ))}
            </div>
          </CardSection>
        </Card>

        <Card>
          <CardSection>
            <FileDrop
              label="Фото-фон (необязательно)"
              hint="Если не загружать, будет светлый фон"
              onSelect={setFile}
            />
          </CardSection>
        </Card>

        <Card>
          <CardSection>
            <div className="text-xs text-slate-500 mb-1">Заголовок слайда</div>
            <input
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm mb-3"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
            />
            <div className="text-xs text-slate-500 mb-1">
              Пункты (по одному на строку)
            </div>
            <textarea
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm mb-3"
              rows={4}
              value={bullets}
              onChange={(e) => setBullets(e.target.value)}
            />
            <div className="flex items-center gap-2">
              <span className="text-xs text-slate-500">Акцентный цвет</span>
              <input
                type="color"
                value={accent}
                onChange={(e) => setAccent(e.target.value)}
                className="h-8 w-12 rounded border border-slate-200"
              />
            </div>
          </CardSection>
        </Card>

        <div className="flex items-center gap-3">
          <Button onClick={run} loading={busy}>
            Сгенерировать
          </Button>
          {price && <PriceTag cost={price.stars_cost} />}
        </div>

        {error && (
          <Card className="border-red-200 bg-red-50">
            <CardSection className="text-sm text-red-700">{error}</CardSection>
          </Card>
        )}

        {result && result.result.asset_url && (
          <Card>
            <CardSection>
              <img
                src={resolveAssetUrl(result.result.asset_url)}
                alt="slide"
                className="w-full rounded-xl"
              />
              <a
                href={resolveAssetUrl(result.result.asset_url)}
                target="_blank"
                rel="noreferrer"
                className="inline-block mt-3 text-sm text-brand-600 underline"
              >
                Скачать
              </a>
            </CardSection>
          </Card>
        )}
      </div>
    </Layout>
  );
}
