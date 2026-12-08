import type { Board, Bot } from "./arena";

const kinds: Record<number, string> = { 1: "Rat", 2: "Rat king", 3: "Cat" };
export const MAX_CHANGES = 60;

type Tile = { x: number; y: number };
const at = (tile: Tile) => `(${tile.x}, ${tile.y})`;

/** Sentences for what differs between two snapshots of one game, most important first. */
export function boardChanges(before: Board, after: Board, teamNames: [string, string]): string[] {
  const teamName = (team: number) => team === 1 ? teamNames[0] : team === 2 ? teamNames[1] : "neutral";
  const robotName = (robot: Bot) => `${kinds[robot.kind] ?? "Robot"} ${robot.id} (${teamName(robot.team)})`;
  const lines: string[] = [];

  for (const team of after.teams ?? []) {
    const past = before.teams?.find((item) => item.team === team.team);
    if (!past) continue;
    const parts = ([
      ["kings", "alive_kings"], ["rats", "alive_rats"], ["cheese in reserve", "cheese_reserve"],
      ["cheese transferred", "cheese_transferred"], ["cat damage", "cat_damage"],
    ] as const).filter(([, key]) => past[key] !== team[key])
      .map(([label, key]) => `${label} ${past[key]} to ${team[key]}`);
    if (parts.length) lines.push(`${teamName(team.team)}: ${parts.join(", ")}.`);
  }

  const earlier = new Map(before.robots.map((robot) => [robot.id, robot]));
  const present = new Set(after.robots.map((robot) => robot.id));
  const kingsFirst = (a: Bot, b: Bot) => Number(b.kind === 2) - Number(a.kind === 2) || a.id - b.id;
  for (const robot of before.robots.filter((item) => !present.has(item.id)).sort(kingsFirst)) {
    lines.push(`${robotName(robot)} is no longer on the board; last seen at ${at(robot)}.`);
  }
  for (const robot of after.robots.filter((item) => !earlier.has(item.id)).sort(kingsFirst)) {
    lines.push(`${robotName(robot)} appeared at ${at(robot)}.`);
  }
  for (const robot of [...after.robots].sort(kingsFirst)) {
    const past = earlier.get(robot.id);
    if (!past) continue;
    const parts: string[] = [];
    if (past.kind !== robot.kind) parts.push(`was a ${(kinds[past.kind] ?? "robot").toLowerCase()}`);
    if (past.x !== robot.x || past.y !== robot.y) parts.push(`moved from ${at(past)} to ${at(robot)}`);
    if (past.health !== robot.health) parts.push(`health ${past.health} to ${robot.health}`);
    if (past.cheese !== robot.cheese) parts.push(`cheese carried ${past.cheese} to ${robot.cheese}`);
    if (parts.length) lines.push(`${robotName(robot)}: ${parts.join(", ")}.`);
  }

  const trapKey = (trap: NonNullable<Board["traps"]>[number]) => `${trap.kind}:${trap.team}:${trap.x}:${trap.y}`;
  const traps = (from: Board, without: Board, verb: string) => {
    const other = new Set((without.traps ?? []).map(trapKey));
    for (const trap of (from.traps ?? []).filter((item) => !other.has(trapKey(item)))) {
      lines.push(`${trap.kind === 0 ? "Rat trap" : "Cat trap"} (${teamName(trap.team)}) ${verb} at ${at(trap)}.`);
    }
  };
  traps(before, after, "is gone");
  traps(after, before, "was placed");

  for (const [label, key] of [["wall", "walls"], ["dirt", "dirt"], ["cheese", "cheese"]] as const) {
    const from = new Set((before[key] ?? []).map(at));
    const to = new Set((after[key] ?? []).map(at));
    for (const [tiles, other, verb] of [[to, from, "appeared"], [from, to, "disappeared"]] as const) {
      const changed = [...tiles].filter((tile) => !other.has(tile));
      if (changed.length === 0) continue;
      const where = changed.length > 4 ? `${changed.length} tiles` : changed.join(", ");
      lines.push(`${label[0].toUpperCase()}${label.slice(1)} ${verb} at ${where}.`);
    }
  }
  return lines;
}
