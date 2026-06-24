import {
  CompositeAttachmentAdapter,
  SimpleImageAttachmentAdapter,
  type AttachmentAdapter,
  type PendingAttachment,
  type CompleteAttachment,
  type Attachment,
} from "@assistant-ui/react";

const MAX_FILE_SIZE_BYTES = 20 * 1024 * 1024; // 20 MB

// Accepted MIME types for PDF documents
const PDF_MIME = "application/pdf";
const ACCEPTED_MIME_TYPES = [
  "image/png",
  "image/jpeg",
  "image/webp",
  PDF_MIME,
];

// accept string consumed by the file input
const ACCEPT_STRING = ACCEPTED_MIME_TYPES.join(",");

/**
 * Minimal adapter for PDF attachments.
 * The file is kept as-is and sent as a base64-encoded data URL so the
 * LangGraph backend can forward it to the document-extraction pipeline.
 */
class PdfAttachmentAdapter implements AttachmentAdapter {
  accept = PDF_MIME;

  async add({ file }: { file: File }): Promise<PendingAttachment> {
    return {
      id: crypto.randomUUID(),
      type: "file",
      name: file.name,
      file,
      status: { type: "requires-action", reason: "composer-send" },
    };
  }

  async send(attachment: PendingAttachment): Promise<CompleteAttachment> {
    return {
      id: attachment.id,
      type: "file",
      name: attachment.name,
      status: { type: "complete" },
      // Placeholder text so the message is not empty; the real content is
      // processed server-side from the multipart upload.
      content: [{ type: "text", text: `[PDF: ${attachment.name}]` }],
    };
  }

  async remove(_attachment: Attachment): Promise<void> {
    // nothing to clean up
  }
}

/**
 * Wraps a base adapter to enforce accept-string and max-size constraints.
 * Fires the optional `onError` callback when a file is rejected so callers
 * can display a toast or similar feedback.
 */
class ValidatedAttachmentAdapter implements AttachmentAdapter {
  accept: string;

  constructor(
    private readonly inner: AttachmentAdapter,
    private readonly opts: {
      maxBytes: number;
      onError?: (reason: "size" | "type", file: File) => void;
    },
  ) {
    this.accept = inner.accept;
  }

  async add(state: { file: File }): Promise<PendingAttachment> {
    const { file } = state;

    if (file.size > this.opts.maxBytes) {
      this.opts.onError?.("size", file);
      throw new Error(
        `File exceeds ${this.opts.maxBytes / 1024 / 1024} MB limit`,
      );
    }

    const accepted = ACCEPTED_MIME_TYPES.some(
      (mime) =>
        file.type === mime || file.type.startsWith(mime.replace("*", "")),
    );
    if (!accepted) {
      this.opts.onError?.("type", file);
      throw new Error(`Unsupported file type: ${file.type}`);
    }

    // inner.add may return a Promise or AsyncGenerator.
    const result = this.inner.add(state);
    if (result instanceof Promise) {
      return result;
    }
    // AsyncGenerator path: consume the first yielded value.
    const gen = result as AsyncGenerator<PendingAttachment, void>;
    const next = await gen.next();
    if (next.done || next.value == null) {
      throw new Error("Attachment adapter yielded no value");
    }
    return next.value as PendingAttachment;
  }

  send(attachment: PendingAttachment): Promise<CompleteAttachment> {
    return this.inner.send(attachment);
  }

  remove(attachment: Attachment): Promise<void> {
    return this.inner.remove(attachment);
  }
}

/**
 * Build a combined attachment adapter that:
 *  - Accepts PNG, JPG, WEBP (via SimpleImageAttachmentAdapter)
 *  - Accepts PDF (via PdfAttachmentAdapter)
 *  - Enforces 20 MB max per file
 *  - Calls `onError` with the rejection reason for UI feedback
 */
export function createFileAttachmentAdapter(opts?: {
  onError?: (reason: "size" | "type", file: File) => void;
}): AttachmentAdapter {
  const imageAdapter = new ValidatedAttachmentAdapter(
    new SimpleImageAttachmentAdapter(),
    { maxBytes: MAX_FILE_SIZE_BYTES, onError: opts?.onError },
  );

  const pdfAdapter = new ValidatedAttachmentAdapter(
    new PdfAttachmentAdapter(),
    { maxBytes: MAX_FILE_SIZE_BYTES, onError: opts?.onError },
  );

  return new CompositeAttachmentAdapter([imageAdapter, pdfAdapter]);
}

export { ACCEPT_STRING, MAX_FILE_SIZE_BYTES };
