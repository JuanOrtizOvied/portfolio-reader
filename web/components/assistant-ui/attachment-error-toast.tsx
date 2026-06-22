"use client";

import { XIcon } from "lucide-react";
import { type FC } from "react";

type AttachmentErrorToastProps = {
  reason: "size" | "type";
  fileName: string;
  onDismiss: () => void;
};

const ERROR_MESSAGES: Record<AttachmentErrorToastProps["reason"], string> = {
  size: "El archivo excede el límite de 20MB",
  type: "Formato no soportado. Usa PNG, JPG, WEBP o PDF.",
};

export const AttachmentErrorToast: FC<AttachmentErrorToastProps> = ({
  reason,
  onDismiss,
}) => {
  return (
    <div
      role="alert"
      aria-live="assertive"
      className="pointer-events-auto flex items-center gap-3 rounded-lg border border-destructive/30 bg-destructive/10 px-4 py-2.5 text-sm text-destructive shadow-md"
    >
      <span>{ERROR_MESSAGES[reason]}</span>
      <button
        type="button"
        onClick={onDismiss}
        className="ml-auto rounded-full p-0.5 hover:bg-destructive/20"
        aria-label="Cerrar"
      >
        <XIcon className="size-3.5" />
      </button>
    </div>
  );
};
