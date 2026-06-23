"use client";

import { useCallback, useMemo, useState } from "react";
import { ErrorBoundary } from "@/components/ui/error-boundary";
import { AssistantRuntimeProvider } from "@assistant-ui/react";
import { useLangGraphRuntime } from "@assistant-ui/react-langgraph";
import { Thread } from "@/components/assistant-ui/thread";
import { ThreadList } from "@/components/assistant-ui/thread-list";
import { PortfolioPanel } from "@/components/portfolio/portfolio-panel";
import {
  PortfolioProvider,
  usePortfolio,
} from "@/components/portfolio/portfolio-context";
import type { PortfolioFund } from "@/components/portfolio/portfolio-context";
import { uiComponents } from "@/components/generative-ui";
import { AttachmentErrorToast } from "@/components/assistant-ui/attachment-error-toast";
import { createFileAttachmentAdapter } from "@/lib/attachmentAdapter";
import type {
  LangChainMessage,
  LangGraphInterruptState,
  UIMessage,
} from "@assistant-ui/react-langgraph";
import {
  getThreadState,
  sendMessage,
  langGraphThreadListAdapter,
  configureUserId,
} from "@/lib/chatApi";

type AttachmentError = {
  id: number;
  reason: "size" | "type";
  fileName: string;
};

// ---------------------------------------------------------------------------
// Raw state shape coming from the LangGraph backend values events
// ---------------------------------------------------------------------------

type BackendValues = {
  portfolio_funds?: PortfolioFund[];
  portfolio_confirmed?: boolean;
  investigation_progress?: Record<string, "pending" | "investigating" | "done">;
};

// ---------------------------------------------------------------------------
// Inner component — needs access to PortfolioContext (must be inside Provider)
// ---------------------------------------------------------------------------

function ChatInner() {
  const { setFunds, setConfirmed, updateInvestigationStatus } = usePortfolio();

  const [attachmentErrors, setAttachmentErrors] = useState<AttachmentError[]>(
    [],
  );

  const dismissError = useCallback((id: number) => {
    setAttachmentErrors((prev) => prev.filter((e) => e.id !== id));
  }, []);

  const attachmentsAdapter = useMemo(
    () =>
      createFileAttachmentAdapter({
        onError: (reason, file) => {
          const id = Date.now();
          setAttachmentErrors((prev) => [
            ...prev,
            { id, reason, fileName: file.name },
          ]);
          // Auto-dismiss after 4 s
          setTimeout(() => {
            setAttachmentErrors((prev) => prev.filter((e) => e.id !== id));
          }, 4000);
        },
      }),
    [],
  );

  /**
   * Sync portfolio state from a LangGraph values snapshot.
   * Called both from `load` (initial load) and `eventHandlers.onValues`
   * (real-time stream updates).
   */
  const syncPortfolioFromValues = useCallback(
    (values: BackendValues) => {
      if (Array.isArray(values.portfolio_funds)) {
        setFunds(values.portfolio_funds as PortfolioFund[]);
      }
      if (typeof values.portfolio_confirmed === "boolean") {
        setConfirmed(values.portfolio_confirmed);
      }
      if (values.investigation_progress) {
        for (const [name, status] of Object.entries(
          values.investigation_progress,
        )) {
          updateInvestigationStatus(name, status);
        }
      }
    },
    [setFunds, setConfirmed, updateInvestigationStatus],
  );

  const runtime = useLangGraphRuntime({
    stream: async function* (messages, { initialize }) {
      const { externalId } = await initialize();
      if (!externalId) throw new Error("Thread not created");
      yield* sendMessage({ threadId: externalId, messages });
    },
    load: async (externalId: string) => {
      const state = await getThreadState(externalId);
      const values = state.values as Record<string, unknown> | undefined;
      const tasks = (state as unknown as Record<string, unknown>).tasks as
        | Array<{ interrupts?: LangGraphInterruptState[] }>
        | undefined;

      // Sync portfolio state on thread load
      if (values) {
        syncPortfolioFromValues(values as BackendValues);
      }

      return {
        messages: (values?.messages as LangChainMessage[]) ?? [],
        uiMessages: (values?.ui as UIMessage[]) ?? [],
        interrupts: tasks?.[0]?.interrupts,
      };
    },
    adapters: {
      attachments: attachmentsAdapter,
    },
    unstable_threadListAdapter: langGraphThreadListAdapter,
    // Generative UI renderers (implemented in Fase 4)
    uiComponents,
    // Real-time portfolio state sync from LangGraph stream values events
    eventHandlers: {
      onValues: (rawValues) => {
        syncPortfolioFromValues(rawValues as BackendValues);
      },
    },
  });

  return (
    <AssistantRuntimeProvider runtime={runtime}>
      {/*
        DESKTOP  (≥1024px): 3 columns — ThreadList (250px) | Chat (flex) | PortfolioPanel (320px)
        TABLET   (768–1023px): 2 columns — Chat (flex) | PortfolioPanel (280px)
        MOBILE   (<768px): single column — Chat full-screen; portfolio as bottom sheet (task 3.7)
      */}
      <div className="relative flex h-dvh overflow-hidden">
        {/*
          ThreadList — hidden on mobile, 250px on desktop.
          On tablet we skip it (hamburger drawer handled inside ThreadList component).
        */}
        <div className="hidden lg:flex lg:w-[250px] lg:shrink-0 lg:flex-col">
          <ThreadList />
        </div>

        {/* Chat — takes all available space on every breakpoint */}
        <div className="flex flex-1 flex-col overflow-hidden">
          <Thread />
        </div>

        {/*
          Portfolio panel — hidden on mobile (bottom sheet overlay), 280px on tablet, 320px on desktop.
        */}
        <div className="hidden md:flex md:w-[280px] md:shrink-0 lg:w-[320px]">
          <PortfolioPanel />
        </div>

        {/*
          MOBILE: bottom-sheet toggle for portfolio panel.
          Implemented as a simple slide-up overlay triggered by a floating action button.
        */}
        <MobilePortfolioSheet />
      </div>

      {/* Attachment validation toasts */}
      <div className="pointer-events-none fixed bottom-4 left-1/2 z-50 flex -translate-x-1/2 flex-col gap-2">
        {attachmentErrors.map((err) => (
          <AttachmentErrorToast
            key={err.id}
            reason={err.reason}
            fileName={err.fileName}
            onDismiss={() => dismissError(err.id)}
          />
        ))}
      </div>
    </AssistantRuntimeProvider>
  );
}

// ---------------------------------------------------------------------------
// Mobile bottom sheet for portfolio panel (visible only on mobile)
// ---------------------------------------------------------------------------

function MobilePortfolioSheet() {
  const [open, setOpen] = useState(false);

  return (
    <>
      {/* Floating action button — visible only on mobile */}
      <button
        type="button"
        aria-label="Ver portafolio"
        onClick={() => setOpen(true)}
        className="fixed bottom-20 right-4 z-40 flex h-12 w-12 items-center justify-center rounded-full bg-[#1A365D] text-white shadow-lg md:hidden"
      >
        📊
      </button>

      {/* Backdrop */}
      {open && (
        <div
          className="fixed inset-0 z-40 bg-black/30 md:hidden"
          onClick={() => setOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* Bottom sheet */}
      <div
        className={`fixed inset-x-0 bottom-0 z-50 flex flex-col rounded-t-2xl bg-[#F8FAFC] shadow-2xl transition-transform duration-300 md:hidden ${open ? "translate-y-0" : "translate-y-full"}`}
        style={{ maxHeight: "80dvh" }}
        role="dialog"
        aria-label="Panel de portafolio"
      >
        {/* Drag handle */}
        <div className="flex justify-center pb-1 pt-3">
          <div
            className="h-1 w-10 rounded-full bg-slate-300 cursor-pointer"
            onClick={() => setOpen(false)}
            role="button"
            tabIndex={0}
            aria-label="Cerrar panel"
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") setOpen(false);
            }}
          />
        </div>
        <div className="flex-1 overflow-y-auto">
          <PortfolioPanel />
        </div>
      </div>
    </>
  );
}

// ---------------------------------------------------------------------------
// Page root — wraps everything in PortfolioProvider
// ---------------------------------------------------------------------------

export default function ChatPage() {
  return (
    <ErrorBoundary>
      <PortfolioProvider>
        <ChatInner />
      </PortfolioProvider>
    </ErrorBoundary>
  );
}
