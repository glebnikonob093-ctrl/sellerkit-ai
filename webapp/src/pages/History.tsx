import { useEffect, useState } from "react";

import { Card, CardSection } from "../components/Card";
import { Layout } from "../components/Layout";
import { api, OperationListItem } from "../lib/api";
import { formatDate } from "../lib/format";

export function History() {
  const [ops, setOps] = useState<OperationListItem[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .operations()
      .then(setOps)
      .catch((err) => setError(err?.message ?? "Не удалось загрузить историю"));
  }, []);

  return (
    <Layout title="История">
      <div className="grid gap-3">
        {error && (
          <Card className="border-red-200 bg-red-50">
            <CardSection className="text-sm text-red-700">{error}</CardSection>
          </Card>
        )}
        {ops.length === 0 && !error && (
          <Card>
            <CardSection className="text-sm text-slate-500">
              Пока пусто. Запустите любую операцию из главного меню.
            </CardSection>
          </Card>
        )}
        {ops.map((op) => (
          <Card key={op.id}>
            <CardSection>
              <div className="flex items-center justify-between gap-2">
                <div className="font-medium text-sm capitalize">
                  {op.module} · {op.action}
                </div>
                <div className="text-xs text-slate-400">
                  {formatDate(op.created_at)}
                </div>
              </div>
              <div className="flex items-center gap-2 mt-1">
                <span
                  className={`text-xs rounded-full px-2 py-0.5 ${
                    op.status === "completed"
                      ? "bg-emerald-50 text-emerald-700"
                      : op.status === "failed"
                        ? "bg-red-50 text-red-700"
                        : "bg-slate-100 text-slate-600"
                  }`}
                >
                  {op.status}
                </span>
                <span className="text-xs text-slate-500">
                  {op.paid_with === "free"
                    ? "бесплатно"
                    : `${op.stars_cost} ⭐`}
                </span>
              </div>
            </CardSection>
          </Card>
        ))}
      </div>
    </Layout>
  );
}
