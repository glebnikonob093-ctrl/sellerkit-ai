import { ChangeEvent, useRef, useState } from "react";

interface FileDropProps {
  label?: string;
  hint?: string;
  accept?: string;
  onSelect: (file: File) => void;
  preview?: string | null;
}

export function FileDrop({
  label = "Загрузить фото",
  hint = "JPG/PNG, до 10 МБ",
  accept = "image/png,image/jpeg",
  onSelect,
  preview,
}: FileDropProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [localPreview, setLocalPreview] = useState<string | null>(null);

  const onChange = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const url = URL.createObjectURL(file);
    setLocalPreview(url);
    onSelect(file);
  };

  const shown = preview ?? localPreview;

  return (
    <button
      type="button"
      onClick={() => inputRef.current?.click()}
      className="w-full rounded-2xl border-2 border-dashed border-slate-300 bg-slate-50 hover:bg-slate-100 transition-colors p-4 flex flex-col items-center gap-2"
    >
      {shown ? (
        <img
          src={shown}
          alt="preview"
          className="max-h-64 w-auto rounded-xl object-contain"
        />
      ) : (
        <div className="text-4xl">🖼️</div>
      )}
      <div className="text-sm font-medium text-slate-800">{label}</div>
      <div className="text-xs text-slate-500">{hint}</div>
      <input
        ref={inputRef}
        type="file"
        accept={accept}
        className="hidden"
        onChange={onChange}
      />
    </button>
  );
}
