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

export function TryOn() {
  const [catalog, setCatalog] = useState<CatalogResponse | null>(null);
  const [person, setPerson] = useState<File | null>(null);
  const [garment, setGarment] = useState<File | null>(null);
  const [garmentType, setGarmentType] = useState("tops");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<ProcessResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.catalog().then(setCatalog).catch(() => setCatalog(null));
  }, []);

  const price = catalog?.prices.find(
    (p) => p.module === "tryon" && p.action === "single",
  );

  async function run() {
    if (!person || !garment) {
      setError("Загрузите фото модели и одежды");
      return;
    }
    setBusy(true);
    setError(null);
    setResult(null);
    const form = new FormData();
    form.append("person", person);
    form.append("garment", garment);
    form.append("garment_type", garmentType);
    try {
      const res = await api.tryon(form);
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
    <Layout title="Виртуальная примерка" back>
      <div className="grid gap-3">
        <Card>
          <CardSection>
            <div className="font-medium mb-2">Фото модели</div>
            <FileDrop label="Модель" onSelect={setPerson} />
          </CardSection>
        </Card>
        <Card>
          <CardSection>
            <div className="font-medium mb-2">Фото одежды</div>
            <FileDrop label="Одежда" onSelect={setGarment} />
          </CardSection>
        </Card>
        <Card>
          <CardSection>
            <div className="text-xs text-slate-500 mb-1">Тип одежды</div>
            <div className="flex gap-2 flex-wrap">
              {["tops", "bottoms", "dresses"].map((t) => (
                <button
                  key={t}
                  onClick={() => setGarmentType(t)}
                  className={`px-3 py-1.5 rounded-lg text-sm border ${
                    garmentType === t
                      ? "border-brand-400 bg-brand-50 text-brand-700"
                      : "border-slate-200 bg-white"
                  }`}
                >
                  {t}
                </button>
              ))}
            </div>
          </CardSection>
        </Card>
        <div className="flex items-center gap-3">
          <Button onClick={run} loading={busy}>Примерить</Button>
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
              {result.result.image_url ? (
                <img
                  src={result.result.image_url}
                  alt="tryon"
                  className="w-full rounded-xl"
                />
              ) : (
                <div className="text-sm text-slate-600">
                  {result.result.note ??
                    "Try-on пока не настроен — добавьте FAL_KEY в .env."}
                </div>
              )}
            </CardSection>
          </Card>
        )}
      </div>
    </Layout>
  );
}
