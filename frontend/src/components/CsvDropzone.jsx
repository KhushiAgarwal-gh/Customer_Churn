import React, { useRef, useState } from "react";
import { FileSpreadsheet, UploadCloud, X } from "lucide-react";

export function CsvDropzone({ file, onFileSelect, disabled = false, hint = "Max 10 MB · UTF-8 CSV matching IBM Telco schema" }) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);

  const handleFile = (f) => {
    if (!f) return;
    onFileSelect(f);
  };

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        if (!disabled) setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDragging(false);
        if (!disabled && e.dataTransfer.files?.[0]) {
          handleFile(e.dataTransfer.files[0]);
        }
      }}
      onClick={() => !disabled && inputRef.current?.click()}
      className={`cursor-pointer rounded-xl border-2 border-dashed p-6 text-center transition ${
        dragging
          ? "border-brand-500 bg-brand-50/50"
          : file
          ? "border-emerald-300 bg-emerald-50/30"
          : "border-slate-300 bg-slate-50/60 hover:border-brand-400 hover:bg-slate-50"
      } ${disabled ? "opacity-60 cursor-not-allowed" : ""}`}
    >
      <input
        ref={inputRef}
        type="file"
        accept=".csv,text/csv"
        className="hidden"
        disabled={disabled}
        onChange={(e) => handleFile(e.target.files?.[0])}
      />
      {file ? (
        <div className="flex items-center justify-center gap-3">
          <FileSpreadsheet className="h-7 w-7 text-emerald-600 shrink-0" />
          <div className="text-left min-w-0">
            <p className="text-sm font-semibold text-slate-900 truncate">{file.name}</p>
            <p className="text-xs text-slate-500">{(file.size / 1024).toFixed(1)} KB · Ready to upload</p>
          </div>
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              onFileSelect(null);
              if (inputRef.current) inputRef.current.value = "";
            }}
            className="ml-2 rounded-full p-1 text-slate-400 hover:bg-white hover:text-rose-600"
            aria-label="Remove selected file"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      ) : (
        <div>
          <UploadCloud className="mx-auto h-9 w-9 text-slate-400" />
          <p className="mt-2 text-sm font-semibold text-slate-700">
            Drag & drop a CSV file, or <span className="text-brand-600">browse</span>
          </p>
          <p className="mt-1 text-xs text-slate-500">{hint}</p>
        </div>
      )}
    </div>
  );
}
