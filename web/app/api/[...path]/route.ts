import { NextRequest, NextResponse } from "next/server";

const LANGGRAPH_URL =
  process.env.LANGGRAPH_API_URL ?? "http://localhost:8000";
const API_KEY = process.env.LANGCHAIN_API_KEY ?? "";

/**
 * Extracts the backend path from the incoming request URL.
 * /api/threads/abc123 -> threads/abc123
 */
function extractBackendPath(req: NextRequest): string {
  return req.nextUrl.pathname.replace(/^\/api\/?/, "");
}

/**
 * Builds headers for the upstream request.
 * Forwards the original content-type and injects the server-side API key.
 */
function buildUpstreamHeaders(req: NextRequest): Headers {
  const headers = new Headers();
  const contentType = req.headers.get("content-type");
  if (contentType) {
    headers.set("content-type", contentType);
  }
  if (API_KEY) {
    headers.set("x-api-key", API_KEY);
  }
  return headers;
}

async function proxyRequest(req: NextRequest): Promise<Response> {
  const path = extractBackendPath(req);
  const search = req.nextUrl.search ?? "";
  const upstreamUrl = `${LANGGRAPH_URL}/${path}${search}`;

  const headers = buildUpstreamHeaders(req);

  const hasBody =
    req.method !== "GET" && req.method !== "HEAD" && req.method !== "DELETE";

  const upstreamResponse = await fetch(upstreamUrl, {
    method: req.method,
    headers,
    body: hasBody ? req.body : undefined,
    // Required to forward a streaming request body
    // @ts-expect-error — duplex is a valid fetch option in Node 18+
    duplex: "half",
  });

  const contentType = upstreamResponse.headers.get("content-type") ?? "";

  // Pass SSE streams straight through without buffering
  if (contentType.includes("text/event-stream")) {
    return new NextResponse(upstreamResponse.body, {
      status: upstreamResponse.status,
      headers: {
        "content-type": "text/event-stream",
        "cache-control": "no-cache",
        connection: "keep-alive",
      },
    });
  }

  // For regular JSON / other responses, forward as-is
  const responseBody = await upstreamResponse.text();
  return new NextResponse(responseBody, {
    status: upstreamResponse.status,
    headers: {
      "content-type": contentType || "application/json",
    },
  });
}

export async function GET(req: NextRequest) {
  return proxyRequest(req);
}

export async function POST(req: NextRequest) {
  return proxyRequest(req);
}

export async function PUT(req: NextRequest) {
  return proxyRequest(req);
}

export async function PATCH(req: NextRequest) {
  return proxyRequest(req);
}

export async function DELETE(req: NextRequest) {
  return proxyRequest(req);
}
