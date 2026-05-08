import { useEffect, useState } from "react";

import { Button } from "../components/Button";
import { Card, CardSection } from "../components/Card";
import { FileDrop } from "../components/FileDrop";
import { Layout } from "../components/Layout";
import { PriceTag } from "../components/PriceTag";
import { api, CatalogResponse, ProcessResponse, resolveAssetUrl } from "../lib/api";
import { describeError } from "../lib/format";
import { haptic, notifyError, notifySuccess } from "../lib/tg";

type Action =
  | "bg_remove"
  | "studio_replace"
  | "lifestyle"
  | "upscale"
  | "fit_marketplace"
  | "batch_pack";

const ACTIONS: { value: Action; label: string; description: string }[] = [
  {
    value: "bg_remove",
    label: "Удалить фон",
    description: "Прозрачный PNG для последующей обработки",
  },
  {
    value: "studio_replace",
    label: "Заменить на студию",
    description: "Белый или градиентный фон под WB/Ozon",
  },
  {
    value: "lifestyle",
    label: "Lifestyle-фон",
    description: "Кухня, офис — для контентных карточек",
  },
  {
    value: "upscale",
    label: "Апскейл x2/x4",
    description: "Поднять разрешение размытого фото",
  },
  {
    value: "fit_marketplace",
    label: "Подгон под маркетплейс",
    description: "Обрезка и ресайз под WB / Ozon / Авито",
  },
  {
    value: "batch_pack",
    label: "Пакет: фон + размер",
    description: "Студия + обрезка одним кликом",
  },
];

export function PhotoStudio() {
  const [catalog, setCatalog] = useState<CatalogResponse | null>(null);
  const [action, setAction] = useState<Action>("bg_remove");
  const [file, setFile] = useState<File | null>(null);
  const [preset, setPreset] = useState("white");
  const [marketplace, setMarketplace] = useState("wb");
  const [scale, setScale] = useState(2);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<ProcessResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.catalog().then(setCatalog).catch(() => setCatalog(null));
  }, []);

  const price = catalog?.prices.find(
    (p) => p.module === "photo" && p.action === action,
  );

  async function run() {
    if (!file) {
      setError("Загрузите фото");
      return;
    }
    setBusy(true);
    setError(null);
    setResult(null);
    haptic("light");
    const form = new FormData();
    form.append("file", file);
    form.append("preset", preset);
    form.append("marketplace", marketplace);
    form.append("scale", String(scale));
    try {
      const res = await api.photo(action, form);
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
    <Layout title="Фото-студия" back>
      <div className="grid gap-3">
        <Card>
          <CardSection>
            <FileDrop
              label="Фото товара"
              hint="JPG/PNG, рекомендуем 1500×1500+"
              onSelect={setFile}
            />
          </CardSection>
        </Card>

        <Card>
          <CardSection>
            <div className="font-medium mb-2">Что сделать</div>
            <div className="grid grid-cols-1 gap-2">
              {ACTIONS.map((a) => {
                const pr = catalog?.prices.find(
                  (p) => p.module === "photo" && p.action === a.value,
                );
                const active = action === a.value;
                return (
                  <button
                    key={a.value}
                    onClick={() => setAction(a.value)}
                    className={`text-left rounded-xl border p-3 transition-colors ${
                      active
                        ? "border-brand-400 bg-brand-50"
                        : "border-slate-200 bg-white"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="font-medium">{a.label}</div>
                      {pr && <PriceTag cost={pr.stars_cost} />}
                    </div>
                    <div className="text-xs text-slate-500 mt-0.5">
                      {a.description}
                    </div>
                  </button>
                );
              })}
            </div>
          </CardSection>
        </Card>

        {(action === "studio_replace" ||
          action === "lifestyle" ||
          action === "batch_pack") && (
          <Card>
            <CardSection>
              <div className="font-medium mb-2">Пресет фона</div>
              <div className="flex flex-wrap gap-2">
                {(catalog?.studio_presets ?? []).map((p) => (
                  <button
                    key={p.key}
                    onClick={() => setPreset(p.key)}
                    className={`px-3 py-1.5 rounded-lg text-sm border ${
                      preset === p.key
                        ? "border-brand-400 bg-brand-50 text-brand-700"
                        : "border-slate-200 bg-white"
                    }`}
                  >
                    {p.title}
                  </button>
                ))}
              </div>
            </CardSection>
          </Card>
        )}

        {(action === "fit_marketplace" || action === "batch_pack") && (
          <Card>
            <CardSection>
              <div className="font-medium mb-2">Маркетплейс</div>
              <div className="flex flex-wrap gap-2">
                {["wb", "ozon", "avito"].map((m) => (
                  <button
                    key={m}
                    onClick={() => setMarketplace(m)}
                    className={`px-3 py-1.5 rounded-lg text-sm border uppercase ${
                      marketplace === m
                        ? "border-brand-400 bg-brand-50 text-brand-700"
                        : "border-slate-200 bg-white"
                    }`}
                  >
                    {m}
                  </button>
                ))}
              </div>
            </CardSection>
          </Card>
        )}

        {action === "upscale" && (
          <Card>
            <CardSection>
              <div className="font-medium mb-2">Множитель</div>
              <div className="flex gap-2">
                {[2, 4].map((s) => (
                  <button
                    key={s}
                    onClick={() => setScale(s)}
                    className={`px-3 py-1.5 rounded-lg text-sm border ${
                      scale === s
                        ? "border-brand-400 bg-brand-50 text-brand-700"
                        : "border-slate-200 bg-white"
                    }`}
                  >
                    x{s}
                  </button>
                ))}
              </div>
            </CardSection>
          </Card>
        )}

        <Button onClick={run} loading={busy}>
          Запустить{" "}
          {price ? <span className="opacity-80">· {price.stars_cost} ⭐</span> : null}
        </Button>

        {error && (
          <Card className="border-red-200 bg-red-50">
            <CardSection className="text-sm text-red-700">{error}</CardSection>
          </Card>
        )}

        {result && result.result.asset_url && (
          <Card>
            <CardSection>
              <div className="text-sm text-slate-500 mb-2">
                Результат · {result.paid_with === "free" ? "бесплатно" : `${result.stars_cost} ⭐`}
              </div>
              <img
                src={resolveAssetUrl(result.result.asset_url)}
                alt="result"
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
