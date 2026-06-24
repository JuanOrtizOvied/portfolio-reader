import { Client } from "@langchain/langgraph-sdk";
import type { LangChainMessage } from "@assistant-ui/react-langgraph";
import type { RemoteThreadListAdapter, ThreadMessage } from "@assistant-ui/react";
import type {
  RemoteThreadListResponse,
  RemoteThreadListPageOptions,
  RemoteThreadInitializeResponse,
  RemoteThreadMetadata,
} from "@assistant-ui/core";
import { createAssistantStream } from "assistant-stream";
import type { AssistantStream } from "assistant-stream";

function getApiUrl() {
  const baseUrl =
    typeof window === "undefined"
      ? process.env.NEXT_PUBLIC_BASE_URL ?? "http://localhost:3000"
      : window.location.origin;

  return new URL("/api", baseUrl).toString();
}

const client = new Client({ apiUrl: getApiUrl() });

const ASSISTANT_ID = process.env.NEXT_PUBLIC_LANGGRAPH_GRAPH_ID ?? "agent";
let _userId: string | null = null;

export function configureUserId(userId: string | null) {
  _userId = userId;
}

export const createThread = () =>
  client.threads.create({
    metadata: _userId ? { user_id: _userId } : undefined,
  });

export const getThreadState = (threadId: string) =>
  client.threads.getState(threadId);

export const sendMessage = ({
  threadId,
  messages,
}: {
  threadId: string;
  messages: LangChainMessage[];
}) =>
  client.runs.stream(threadId, ASSISTANT_ID, {
    input: { messages },
    streamMode: "messages-tuple",
  });

/**
 * Maps a LangGraph thread to the shape expected by RemoteThreadListAdapter.
 * Thread titles are read from `metadata.name` when available.
 */
function toLangGraphThreadMeta(thread: {
  thread_id: string;
  created_at: string;
  updated_at: string;
  metadata?: Record<string, unknown> | null;
  status?: string;
}): RemoteThreadMetadata {
  const title =
    typeof thread.metadata?.name === "string"
      ? thread.metadata.name
      : undefined;

  return {
    status: "regular",
    remoteId: thread.thread_id,
    externalId: thread.thread_id,
    title,
    lastMessageAt: thread.updated_at
      ? new Date(thread.updated_at)
      : undefined,
  };
}

/**
 * A RemoteThreadListAdapter backed by the LangGraph SDK.
 * This wires the assistant-ui ThreadList to the LangGraph thread store.
 */
export const langGraphThreadListAdapter: RemoteThreadListAdapter = {
  async list(
    _params?: RemoteThreadListPageOptions,
  ): Promise<RemoteThreadListResponse> {
    try {
      const threads = await client.threads.search({
        limit: 100,
        metadata: _userId ? { user_id: _userId } : undefined,
      });
      return {
        threads: threads.map((t) =>
          toLangGraphThreadMeta(
            t as Parameters<typeof toLangGraphThreadMeta>[0],
          ),
        ),
      };
    } catch {
      return { threads: [] };
    }
  },

  async initialize(_localId: string): Promise<RemoteThreadInitializeResponse> {
    try {
      const thread = await client.threads.create();
      return { remoteId: thread.thread_id, externalId: thread.thread_id };
    } catch {
      const localId = crypto.randomUUID();
      return { remoteId: localId, externalId: localId };
    }
  },

  async rename(remoteId: string, newTitle: string): Promise<void> {
    try {
      await client.threads.update(remoteId, {
        metadata: { name: newTitle },
      });
    } catch {
      // Backend may not support thread management
    }
  },

  async archive(remoteId: string): Promise<void> {
    try {
      await client.threads.delete(remoteId);
    } catch {
      // Backend may not support thread management
    }
  },

  async unarchive(_remoteId: string): Promise<void> {},

  async delete(remoteId: string): Promise<void> {
    try {
      await client.threads.delete(remoteId);
    } catch {
      // Backend may not support thread management
    }
  },

  async fetch(threadId: string): Promise<RemoteThreadMetadata> {
    try {
      const thread = await client.threads.get(threadId);
      return toLangGraphThreadMeta(
        thread as Parameters<typeof toLangGraphThreadMeta>[0],
      );
    } catch {
      return {
        status: "regular",
        remoteId: threadId,
        externalId: threadId,
        title: undefined,
      };
    }
  },

  /**
   * Generates a thread title from the first message content.
   * assistant-ui calls this after the first assistant reply when no title exists.
   */
  async generateTitle(
    _remoteId: string,
    messages: readonly ThreadMessage[],
  ): Promise<AssistantStream> {
    // Derive a simple title from the first user message text content (max 60 chars)
    const firstUser = messages.find((m) => m.role === "user");
    const rawText =
      firstUser?.role === "user"
        ? firstUser.content
            .filter(
              (p): p is { type: "text"; text: string; parentId?: string } =>
                p.type === "text",
            )
            .map((p) => p.text)
            .join(" ")
        : "";

    const title = rawText.slice(0, 60).trim() || "Nueva conversación";

    return createAssistantStream((controller) => {
      controller.appendText(title);
      controller.close();
    });
  },
};
