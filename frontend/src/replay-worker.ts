/// <reference lib="webworker" />
import type { Board } from "./arena";
import { ReplayDecoder } from "./replay-decoder";

export type ReplayRequest = { type: "open"; matchId: string } | { type: "seek"; round: number };
export type ReplayReply =
  | { type: "frame"; board: Board; rounds: number }
  | { type: "error"; message: string };

const scope = globalThis as unknown as DedicatedWorkerGlobalScope;
const maxBytes = 64 * 1024 * 1024;
let decoder: ReplayDecoder | undefined;

function bounded() {
  let size = 0;
  return new TransformStream<Uint8Array<ArrayBuffer>, Uint8Array<ArrayBuffer>>({
    transform(chunk, controller) {
      size += chunk.byteLength;
      if (size > maxBytes) throw new Error("Replay is too large for browser playback.");
      controller.enqueue(chunk);
    },
  });
}

async function open(matchId: string) {
  const response = await fetch(`/api/v1/matches/${encodeURIComponent(matchId)}/replay/`, {
    cache: "no-store", credentials: "same-origin",
  });
  if (!response.ok || response.body === null) throw new Error("This replay is unavailable to your account.");
  const compressed: ReadableStream<BufferSource> = response.body.pipeThrough(bounded());
  const decompressed = compressed.pipeThrough(new DecompressionStream("gzip")).pipeThrough(bounded());
  const bytes = new Uint8Array(await new Response(decompressed).arrayBuffer());
  return new ReplayDecoder(bytes);
}

function send(reply: ReplayReply) {
  scope.postMessage(reply);
}

scope.addEventListener("message", async ({ data }: MessageEvent<ReplayRequest>) => {
  try {
    if (data.type === "open") decoder = await open(data.matchId);
    if (!decoder) throw new Error("Replay is not ready.");
    send({ type: "frame", board: decoder.seek(data.type === "open" ? 0 : data.round), rounds: decoder.rounds });
  } catch (error) {
    const message = error instanceof Error ? error.message : "";
    decoder = undefined;
    send({ type: "error", message: ["Replay is too large for browser playback.",
      "This replay is unavailable to your account."].includes(message) ? message : "This file cannot be played in the browser." });
  }
});
