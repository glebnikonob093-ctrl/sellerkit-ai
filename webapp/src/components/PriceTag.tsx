interface PriceTagProps {
  cost: number;
  free?: boolean;
}

export function PriceTag({ cost, free }: PriceTagProps) {
  if (free) {
    return (
      <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium bg-emerald-50 text-emerald-700">
        Бесплатно сегодня
      </span>
    );
  }
  return (
    <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium bg-amber-50 text-amber-700">
      {cost} ⭐
    </span>
  );
}
