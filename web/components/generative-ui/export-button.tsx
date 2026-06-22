"use client";

/**
 * ExportButton — triggers a GET request to the backend export endpoint
 * and initiates a browser file download.
 *
 * Shows a loading spinner during download.
 * On error: displays a toast "Error al exportar. Intenta de nuevo."
 */

import { useState } from "react";
import { DownloadIcon, LoaderCircleIcon } from "lucide-react";

// ---------------------------------------------------------------------------
// Simple inline toast
// ---------------------------------------------------------------------------

function ErrorToast({
  visible,
  onDismiss,
}: {
  visible: boolean;
  onDismiss: () => void;
}) {
  if (!visible) return null;

  return (
    <div
      role="alert"
      className="mt-2 flex items-center justify-between gap-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
    >
      <span>Error al exportar. Intenta de nuevo.</span>
      <button
        type="button"
        onClick={onDismiss}
        aria-label="Cerrar"
        className="shrink-0 text-red-400 hover:text-red-600"
      >
        ✕
      </button>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

export interface ExportButtonProps {
  sessionId: string;
  downloadUrl: string;
}

export function ExportButton({ downloadUrl }: ExportButtonProps) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(false);

  const handleExport = async () => {
    setLoading(true);
    setError(false);

    try {
      const response = await fetch(downloadUrl, { method: "GET" });
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }

      // Determine filename from Content-Disposition header or use default
      const disposition = response.headers.get("content-disposition");
      let filename = "portafolio.xlsx";
      if (disposition) {
        const match = disposition.match(/filename[^;=\n]*=((['"]).*?\2|[^;\n]*)/);
        if (match?.[1]) {
          filename = match[1].replace(/['"]/g, "");
        }
      }

      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = filename;
      document.body.appendChild(anchor);
      anchor.click();
      document.body.removeChild(anchor);
      URL.revokeObjectURL(url);
    } catch {
      setError(true);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex flex-col">
      <button
        type="button"
        onClick={handleExport}
        disabled={loading}
        className="inline-flex items-center gap-2 rounded-lg bg-[#1A365D] px-4 py-2.5 text-sm font-medium text-white shadow-sm transition-colors hover:bg-[#1e4080] disabled:cursor-not-allowed disabled:opacity-60 focus:outline-none focus:ring-2 focus:ring-[#1A365D] focus:ring-offset-2"
      >
        {loading ? (
          <LoaderCircleIcon className="h-4 w-4 animate-spin" aria-hidden="true" />
        ) : (
          <DownloadIcon className="h-4 w-4" aria-hidden="true" />
        )}
        <span>{loading ? "Descargando..." : "Exportar a Excel"}</span>
      </button>

      <ErrorToast visible={error} onDismiss={() => setError(false)} />
    </div>
  );
}
