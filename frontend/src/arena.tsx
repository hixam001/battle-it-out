import { useEffect, useRef, useState } from "react";
import { boardChanges, MAX_CHANGES } from "./board-changes";

export type Bot = {
  id: number;
  x: number;
  y: number;
  team: number;
  kind: number;
  health: number;
  cheese: number;
  dir: number;
};
export type Trap = { x: number; y: number; team: 1 | 2; kind: 0 | 1 };
export type Board = {
  width: number;
  height: number;
  round: number;
  delayed: boolean;
  finished: boolean;
  robots: Bot[];
  walls: { x: number; y: number }[];
  dirt: { x: number; y: number }[];
  cheese?: { x: number; y: number }[];
  cheese_mines?: { x: number; y: number }[];
  traps?: Trap[];
  teams?: {
    team: number;
    cheese_transferred: number;
    cheese_reserve: number;
    cat_damage: number;
    alive_kings: number;
    alive_rats: number;
  }[];
};

// Replay and live frames use FlatHelpers.getOrdinalFromDirection in Battlecode 1.2.6.
const robotFacings = [
  null,
  { label: "West", dx: -1, dy: 0 },
  { label: "Southwest", dx: -1, dy: -1 },
  { label: "South", dx: 0, dy: -1 },
  { label: "Southeast", dx: 1, dy: -1 },
  { label: "East", dx: 1, dy: 0 },
  { label: "Northeast", dx: 1, dy: 1 },
  { label: "North", dx: 0, dy: 1 },
  { label: "Northwest", dx: -1, dy: 1 },
] as const;

function facingLabel(direction: number) {
  return robotFacings[direction]?.label ?? (direction === 0 ? "No facing" : "Unknown direction");
}

function drawArena(
  element: HTMLCanvasElement, board: Board | null | undefined, demo: boolean,
  origins?: ReadonlyMap<number, Bot>, progress = 1,
) {
  const ctx = element.getContext("2d");
  if (!ctx) return;
  const width = board?.width || 24,
    height = board?.height || 18;
  const scale = 24;
  if (element.width !== width * scale) element.width = width * scale;
  if (element.height !== height * scale) element.height = height * scale;
  ctx.fillStyle = "#191a2b";
  ctx.fillRect(0, 0, element.width, element.height);
  ctx.strokeStyle = "#27283a";
  ctx.lineWidth = 1;
  for (let x = 0; x <= width; x++) {
    ctx.beginPath();
    ctx.moveTo(x * scale, 0);
    ctx.lineTo(x * scale, element.height);
    ctx.stroke();
  }
  for (let y = 0; y <= height; y++) {
    ctx.beginPath();
    ctx.moveTo(0, y * scale);
    ctx.lineTo(element.width, y * scale);
    ctx.stroke();
  }
  const cell = (x: number, y: number, color: string) => {
    ctx.fillStyle = color;
    ctx.fillRect(
      x * scale + 2,
      (height - 1 - y) * scale + 2,
      scale - 4,
      scale - 4,
    );
  };
  if (board) {
    for (const c of board.walls) cell(c.x, c.y, "#52536b");
    for (const c of board.dirt) cell(c.x, c.y, "#696050");
    for (const c of board.cheese || []) cell(c.x, c.y, "#e8ba55");
    ctx.strokeStyle = "#a3e3e1";
    ctx.lineWidth = 2;
    for (const mine of board.cheese_mines ?? []) {
      ctx.strokeRect(mine.x * scale + 2, (height - 1 - mine.y) * scale + 2, scale - 4, scale - 4);
    }
    for (const robot of board.robots) {
      const origin = origins?.get(robot.id);
      const remaining = 1 - progress;
      const x = (robot.x + 0.5 + (origin ? (origin.x - robot.x) * remaining : 0)) * scale;
      const y = (height - robot.y - 0.5 - (origin ? (origin.y - robot.y) * remaining : 0)) * scale;
      const king = robot.kind === 2;
      const radius = king ? 10 : 7;
      ctx.fillStyle =
        robot.team === 1 ? "#e7f06b" : robot.team === 2 ? "#ff8b7a" : "#a6a8c5";
      ctx.beginPath();
      ctx.arc(x, y, radius, 0, Math.PI * 2);
      ctx.fill();

      ctx.fillStyle = "#191a2b";
      if (king) ctx.fillRect(x - 2, y - 2, 4, 4);
      const facing = robotFacings[robot.dir];
      if (facing) {
        ctx.save();
        ctx.translate(x, y);
        ctx.rotate(Math.atan2(-facing.dy, facing.dx));
        ctx.fillRect(radius - 6, -1, 4, 2);
        ctx.restore();
      }
    }
    for (const trap of board.traps ?? []) {
      const x = (trap.x + (trap.team === 1 ? 0.25 : 0.75)) * scale;
      const y = (height - trap.y - 0.75) * scale;
      ctx.fillStyle = trap.team === 1 ? "#e7f06b" : "#ff8b7a";
      ctx.strokeStyle = "#191a2b";
      ctx.lineWidth = 1;
      ctx.beginPath();
      if (trap.kind === 0) {
        ctx.moveTo(x, y - 4);
        ctx.lineTo(x + 4, y + 3);
        ctx.lineTo(x - 4, y + 3);
      } else {
        ctx.moveTo(x, y - 4);
        ctx.lineTo(x + 4, y);
        ctx.lineTo(x, y + 4);
        ctx.lineTo(x - 4, y);
      }
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    }
  } else if (demo) {
    for (let x = 5; x < 19; x++) {
      if (x < 10 || x > 13) cell(x, 8, "#515268");
    }
    for (const [x, y, color] of [
      [3, 3, "#e7f06b"],
      [4, 5, "#e7f06b"],
      [7, 6, "#e7f06b"],
      [9, 4, "#e7f06b"],
      [19, 14, "#ff8b7a"],
      [17, 12, "#ff8b7a"],
      [14, 13, "#ff8b7a"],
      [13, 10, "#ff8b7a"],
    ] as const) {
      cell(x, y, color);
    }
    ctx.strokeStyle = "#e7f06b80";
    ctx.setLineDash([5, 5]);
    ctx.beginPath();
    ctx.moveTo(4 * scale, 4 * scale);
    ctx.lineTo(10 * scale, 4 * scale);
    ctx.lineTo(10 * scale, 9 * scale);
    ctx.stroke();
    ctx.setLineDash([]);
  }
}

// The pinned engine ships boards up to 60 × 60. Larger snapshots render once.
const MAX_ANIMATED_TILES = 60 * 60;

function movementOrigins(current: Board, previous: Board) {
  const origins = new Map<number, Bot>();
  const pastRobots = new Map(previous.robots.map((robot) => [robot.id, robot]));
  for (const robot of current.robots) {
    const past = pastRobots.get(robot.id);
    if (past && past.kind === robot.kind && past.team === robot.team &&
      Math.max(Math.abs(past.x - robot.x), Math.abs(past.y - robot.y)) === 1) {
      origins.set(robot.id, past);
    }
  }
  return origins;
}

export function Arena({
  board,
  demo = false,
  animate = false,
}: {
  board?: Board | null;
  demo?: boolean;
  animate?: boolean;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const lastBoard = useRef<Board | null>(null);
  useEffect(() => {
    const element = canvas.current;
    if (!element) return;
    const previous = lastBoard.current;
    lastBoard.current = board ?? null;
    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const canAnimate = animate && board && previous && !motion.matches &&
      board.round === previous.round + 1 && board.width === previous.width && board.height === previous.height &&
      board.width * board.height <= MAX_ANIMATED_TILES &&
      !board.finished && !previous.finished && !board.delayed && !previous.delayed;
    const origins = canAnimate ? movementOrigins(board, previous) : undefined;
    if (!origins?.size) {
      drawArena(element, board, demo);
      return;
    }

    const started = performance.now();
    const duration = 160;
    let frame = 0;
    const paint = (now: number) => {
      const progress = motion.matches ? 1 : Math.min(1, Math.max(0, (now - started) / duration));
      drawArena(element, board, demo, origins, progress);
      if (progress < 1) frame = window.requestAnimationFrame(paint);
    };
    paint(started);
    return () => window.cancelAnimationFrame(frame);
  }, [animate, board, demo]);
  return (
    <canvas
      ref={canvas}
      className="arena"
      role="img"
      aria-label={
        demo
          ? "Illustrated example strategy arena, not a live match"
          : `Match board at round ${board?.round || 0}; ${board?.robots.length || 0} robots. Team A is yellow, team B is coral.`
      }
    />
  );
}

const robotKinds: Record<number, string> = { 1: "Rat", 2: "Rat king", 3: "Cat" };

function BoardTileInspector({ board, teamNames }: { board: Board; teamNames: [string, string] }) {
  const [tile, setTile] = useState<{ x: number; y: number } | null>(null);
  const contents: string[] = [];
  if (tile) {
    const atTile = (cell: { x: number; y: number }) => cell.x === tile.x && cell.y === tile.y;
    if (board.walls.some(atTile)) contents.push("wall");
    if (board.dirt.some(atTile)) contents.push("dirt");
    if (board.cheese?.some(atTile)) contents.push("cheese");
    if (board.cheese_mines?.some(atTile)) contents.push("cheese mine");
    for (const trap of board.traps?.filter(atTile) ?? []) {
      contents.push(`${trap.kind === 0 ? "rat trap" : "cat trap"} (${teamNames[trap.team - 1]})`);
    }
    for (const robot of board.robots.filter(atTile)) {
      contents.push(`${robotKinds[robot.kind] ?? "Robot"} ${robot.id} (${facingLabel(robot.dir)})`);
    }
  }
  return (
    <form onSubmit={(event) => {
      event.preventDefault();
      const fields = new FormData(event.currentTarget);
      setTile({ x: Number(fields.get("x")), y: Number(fields.get("y")) });
    }}>
      <div className="two-col">
        <label>Column (x)
          <input type="number" name="x" min={0} max={board.width - 1} defaultValue={0} required />
        </label>
        <label>Row (y)
          <input type="number" name="y" min={0} max={board.height - 1} defaultValue={0} required />
        </label>
      </div>
      <button className="small-button" type="submit">Inspect tile</button>
      <p role="status" aria-label="Tile contents">
        {tile && `Tile (${tile.x}, ${tile.y}) contains ${contents.length ? contents.join(", ") : "open ground"}.`}
      </p>
    </form>
  );
}

function BoardChanges({ before, after, teamNames }: { before: Board; after: Board; teamNames: [string, string] }) {
  const changes = boardChanges(before, after, teamNames);
  const hidden = changes.length - MAX_CHANGES;
  const span = `from round ${before.round} to round ${after.round}`;
  if (changes.length === 0) return <p>No changes {span}.</p>;
  return (
    <>
      <p>{changes.length === 1 ? "1 change" : `${changes.length} changes`} {span}.</p>
      <ul aria-label="Changes since the last snapshot">
        {changes.slice(0, MAX_CHANGES).map((change, index) => <li key={index}>{change}</li>)}
      </ul>
      {hidden > 0 && <p>{hidden} further changes are not listed. The table below has current positions.</p>}
    </>
  );
}

export function BoardTextView({ board, teamNames }: { board: Board; teamNames: [string, string] }) {
  const [[snapshot, previous], setSnapshots] = useState<[Board | null, Board | null]>([null, null]);
  return (
    <details
      className="panel validation-details live-board-text"
      onToggle={(event) => setSnapshots([event.currentTarget.open ? board : null, null])}
    >
      <summary>Read board as text</summary>
      {snapshot && (
        <>
          <p role="status">Snapshot of engine round {snapshot.round}.</p>
          <button className="small-button" onClick={() => setSnapshots([board, snapshot])}>
            Update snapshot
          </button>
          {previous && previous.round !== snapshot.round
            ? <BoardChanges before={previous} after={snapshot} teamNames={teamNames} />
            : <p className="muted">Update the snapshot after play moves on to read what changed.</p>}
          <p>
            {snapshot.width} columns by {snapshot.height} rows. Coordinates start
            at (0, 0) in the lower-left corner.
          </p>
          <p>
            {snapshot.walls.length} wall tiles, {snapshot.dirt.length} dirt tiles,{" "}
            {snapshot.cheese?.length ?? 0} cheese tiles, {snapshot.cheese_mines?.length ?? 0} cheese mines and{" "}
            {snapshot.traps?.length ?? 0} {snapshot.traps?.length === 1 ? "trap" : "traps"}.
          </p>
          <BoardTileInspector board={snapshot} teamNames={teamNames} />
          {snapshot.robots.length === 0 ? (
            <p>No robots on the board.</p>
          ) : (
            <div className="table-wrap" role="region" aria-label="Robot position table" tabIndex={0}>
              <table aria-label="Robots on the board">
                <thead>
                  <tr>
                    <th scope="col">ID</th>
                    <th scope="col">Team</th>
                    <th scope="col">Robot</th>
                    <th scope="col">Position (x, y)</th>
                    <th scope="col">Facing</th>
                    <th scope="col">Health</th>
                    <th scope="col">Cheese</th>
                  </tr>
                </thead>
                <tbody>
                  {snapshot.robots.map((robot) => (
                    <tr key={robot.id}>
                      <th scope="row">{robot.id}</th>
                      <td>{robot.team === 1 ? teamNames[0] : robot.team === 2 ? teamNames[1] : "Neutral"}</td>
                      <td>{robotKinds[robot.kind] ?? "Unknown"}</td>
                      <td>({robot.x}, {robot.y})</td>
                      <td>{facingLabel(robot.dir)}</td>
                      <td>{robot.health}</td>
                      <td>{robot.cheese}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </details>
  );
}
