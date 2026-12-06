import { useCallback, useEffect, useRef, useState } from "react";
import { Arena, BoardTextView } from "./arena";
import type { ReplayReply, ReplayRequest } from "./replay-worker";

type Frame = Extract<ReplayReply, { type: "frame" }>;

export function BrowserReplay({ matchId }: { matchId: string }) {
  const worker = useRef<Worker>(null);
  const [frame, setFrame] = useState<Frame>();
  const [waiting, setWaiting] = useState(true);
  const [playing, setPlaying] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let source: Worker | undefined;
    try {
      source = new Worker(new URL("./replay-worker.ts", import.meta.url), { type: "module" });
      worker.current = source;
      source.onmessage = ({ data }: MessageEvent<ReplayReply>) => {
        setWaiting(false);
        if (data.type === "frame") setFrame(data);
        else {
          setFrame(undefined);
          setPlaying(false);
          setError(data.message);
        }
      };
      source.onerror = () => {
        setWaiting(false);
        setPlaying(false);
        setFrame(undefined);
        setError("Browser playback could not start.");
      };
      source.postMessage({ type: "open", matchId } satisfies ReplayRequest);
    } catch {
      setWaiting(false);
      setError("Browser playback could not start.");
    }
    return () => {
      source?.terminate();
      worker.current = null;
    };
  }, [matchId]);

  const seek = useCallback((round: number) => {
    setWaiting(true);
    worker.current?.postMessage({ type: "seek", round } satisfies ReplayRequest);
  }, []);

  useEffect(() => {
    if (!playing || waiting || !frame) return;
    if (frame.board.round === frame.rounds) {
      setPlaying(false);
      return;
    }
    const timer = window.setTimeout(() => seek(frame.board.round + 1), 250);
    return () => window.clearTimeout(timer);
  }, [frame, playing, seek, waiting]);

  if (error) return <p className="error" role="alert">{error}</p>;
  if (!frame) return <p role="status">Loading browser replay…</p>;
  const { board, rounds } = frame;
  const jump = (round: number) => {
    if (waiting || round === board.round || !Number.isInteger(round) || round < 0 || round > rounds) return;
    setPlaying(false);
    seek(round);
  };

  return (
    <section className="panel" aria-label="Browser replay playback">
      <p aria-live={playing ? "off" : "polite"}>Round {board.round} of {rounds}</p>
      <div className="notice-actions" role="group" aria-label="Replay playback controls">
        <button className="small-button" aria-disabled={waiting || board.round === 0}
          onClick={() => jump(board.round - 1)}>Previous round</button>
        <button className="small-button" onClick={() => {
          if (playing) {
            setPlaying(false);
            return;
          }
          if (waiting) return;
          if (board.round === rounds) seek(0);
          setPlaying(true);
        }}>{playing ? "Pause" : "Play"}</button>
        <button className="small-button" aria-disabled={waiting || board.round === rounds}
          onClick={() => jump(board.round + 1)}>Next round</button>
      </div>
      <form onSubmit={(event) => {
        event.preventDefault();
        jump(Number(new FormData(event.currentTarget).get("round")));
      }}>
        <label>Round number
          <input name="round" type="number" min={0} max={rounds} required defaultValue={0} />
        </label>
        <button className="small-button" type="submit" aria-disabled={waiting}>Go to round</button>
      </form>
      <Arena board={board} />
      <BoardTextView board={board} teamNames={["Team A", "Team B"]} />
    </section>
  );
}
