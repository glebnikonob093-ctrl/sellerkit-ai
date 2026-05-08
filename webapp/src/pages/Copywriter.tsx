import { useEffect, useState } from "react";

import { Button } from "../components/Button";
import { Card, CardSection } from "../components/Card";
import { Layout } from "../components/Layout";
import { PriceTag } from "../components/PriceTag";
import { api, CatalogResponse, ProcessResponse } from "../lib/api";
import { describeError } from "../lib/format";
import { notifyError, notifySuccess } from "../lib/tg";

type Action = "title" | "description" | "keywords" | "characteristics" | "full_card";

const ACTIONS: { value: Action; label: string }[] = [
  { value: "title", label: "Заголовок" },
  { value: "description", label: "Описание" },
  { value: "keywords", label: "Ключи" },
  { value: "characteristics", label: "Характеристики" },
  { value: "full_card", label: "Вся карточка" },
];

export function Copywriter() {
  const [catalog, setCatalog] = useState<CatalogResponse | null>(null);
  const [action, setAction] = useState<Action>("full_card");
  const [product, setProduct] = useState("");
  const [category, setCategory] = useState("");
  const [brand, setBrand] = useState("");
  const [marketplace, setMarketplace] = useState("wb");
  const [audience, setAudience] = useState("");
  const [features, setFeatures] = useState("");
  const [tone, setTone] = useState("neutral");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<ProcessResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.catalog().then(setCatalog).catch(() => setCatalog(null));
  }, []);

  const price = catalog?.prices.find(
    (p) => p.module === "copywriter" && p.action === action,
  );

  async function run() {
    if (!product.trim()) {
      setError("Заполните название товара");
      return;
    }
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      const res = await api.copywriter({
        action,
        product,
        category: category || null,
        brand: brand || null,
        marketplace,
        audience: audience || null,
        features: features
          .split("\n")
          .map((f) => f.trim())
          .filter(Boolean),
        tone,
      });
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
    <Layout title="AI-копирайтер" back>
      <div className="grid gap-3">
        <Card>
          <CardSection>
            <div className="font-medium mb-2">Что сгенерировать</div>
            <div className="flex flex-wrap gap-2">
              {ACTIONS.map((a) => {
                const pr = catalog?.prices.find(
                  (p) => p.module === "copywriter" && p.action === a.value,
                );
                const active = action === a.value;
                return (
                  <button
                    key={a.value}
                    onClick={() => setAction(a.value)}
                    className={`px-3 py-1.5 rounded-lg text-sm border flex items-center gap-2 ${
                      active
                        ? "border-brand-400 bg-brand-50 text-brand-700"
                        : "border-slate-200 bg-white"
                    }`}
                  >
                    {a.label}
                    {pr && <PriceTag cost={pr.stars_cost} />}
                  </button>
                );
              })}
            </div>
          </CardSection>
        </Card>

        <Card>
          <CardSection>
            <Field label="Товар *" value={product} onChange={setProduct} />
            <Field label="Категория" value={category} onChange={setCategory} />
            <Field label="Бренд" value={brand} onChange={setBrand} />
            <Field
              label="ЦА (например, мамы 25-40, дачники)"
              value={audience}
              onChange={setAudience}
            />
            <div className="mb-3">
              <div className="text-xs text-slate-500 mb-1">
                Преимущества (по одному на строку)
              </div>
              <textarea
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
                rows={3}
                value={features}
                onChange={(e) => setFeatures(e.target.value)}
              />
            </div>
            <div className="mb-3">
              <div className="text-xs text-slate-500 mb-1">Маркетплейс</div>
              <div className="flex gap-2 flex-wrap">
                {["wb", "ozon", "avito", "yandex"].map((m) => (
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
            </div>
            <div>
              <div className="text-xs text-slate-500 mb-1">Тон</div>
              <div className="flex gap-2 flex-wrap">
                {["neutral", "premium", "friendly", "expert"].map((t) => (
                  <button
                    key={t}
                    onClick={() => setTone(t)}
                    className={`px-3 py-1.5 rounded-lg text-sm border ${
                      tone === t
                        ? "border-brand-400 bg-brand-50 text-brand-700"
                        : "border-slate-200 bg-white"
                    }`}
                  >
                    {t}
                  </button>
                ))}
              </div>
            </div>
          </CardSection>
        </Card>

        <Button onClick={run} loading={busy}>
          Сгенерировать{" "}
          {price ? <span className="opacity-80">· {price.stars_cost} ⭐</span> : null}
        </Button>

        {error && (
          <Card className="border-red-200 bg-red-50">
            <CardSection className="text-sm text-red-700">{error}</CardSection>
          </Card>
        )}

        {result && (
          <Card>
            <CardSection>
              <div className="text-sm text-slate-500 mb-2">
                Результат · {result.paid_with === "free" ? "бесплатно" : `${result.stars_cost} ⭐`}
              </div>
              <Result data={result.result} />
            </CardSection>
          </Card>
        )}
      </div>
    </Layout>
  );
}

function Field({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
}) {
  return (
    <div className="mb-3">
      <div className="text-xs text-slate-500 mb-1">{label}</div>
      <input
        className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
    </div>
  );
}

function Result({ data }: { data: ProcessResponse["result"] }) {
  if (data.title || data.description || data.keywords || data.characteristics) {
    return (
      <div className="space-y-3 text-sm">
        {data.title && (
          <div>
            <div className="font-semibold text-slate-700 mb-1">Заголовок</div>
            <div className="bg-slate-50 rounded-lg px-3 py-2">{data.title}</div>
          </div>
        )}
        {data.description && (
          <div>
            <div className="font-semibold text-slate-700 mb-1">Описание</div>
            <div className="bg-slate-50 rounded-lg px-3 py-2 whitespace-pre-wrap">
              {data.description}
            </div>
          </div>
        )}
        {data.keywords && data.keywords.length > 0 && (
          <div>
            <div className="font-semibold text-slate-700 mb-1">Ключевые слова</div>
            <div className="flex flex-wrap gap-1">
              {data.keywords.map((k, i) => (
                <span
                  key={i}
                  className="bg-slate-100 text-slate-700 rounded-full px-2 py-0.5 text-xs"
                >
                  {k}
                </span>
              ))}
            </div>
          </div>
        )}
        {data.characteristics && Object.keys(data.characteristics).length > 0 && (
          <div>
            <div className="font-semibold text-slate-700 mb-1">Характеристики</div>
            <div className="bg-slate-50 rounded-lg px-3 py-2 text-xs grid grid-cols-1 gap-1">
              {Object.entries(data.characteristics).map(([k, v]) => (
                <div key={k} className="flex justify-between gap-2">
                  <span className="text-slate-500">{k}</span>
                  <span className="text-slate-800 text-right">{v}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    );
  }
  return (
    <div className="bg-slate-50 rounded-lg px-3 py-2 whitespace-pre-wrap text-sm">
      {data.text ?? "—"}
    </div>
  );
}
