import type { Board, Bot, Trap } from "./arena";

const maxRounds = 2_000; // Pinned Battlecode 1.2.6 game limit.
const maxBoardSide = 256;
const event = { gameHeader: 1, matchHeader: 2, round: 3, matchFooter: 4, gameFooter: 5 };
const action = {
  placeDirt: 5, breakDirt: 6, cheesePickup: 7, cheeseSpawn: 8, placeTrap: 12,
  removeTrap: 13, triggerTrap: 14, upgrade: 16, spawn: 20, die: 21,
};
type Cell = Board["walls"][number];
type Team = 1 | 2;
type Vector = { start: number; count: number };

class FlatBuffer {
  private readonly view: DataView;

  constructor(data: Uint8Array) {
    this.view = new DataView(data.buffer, data.byteOffset, data.byteLength);
  }

  number(offset: number, width: 1 | 2 | 4): number {
    if (width === 1) return this.view.getUint8(offset);
    if (width === 2) return this.view.getUint16(offset, true);
    return this.view.getUint32(offset, true);
  }

  indirect(offset: number): number {
    const distance = this.number(offset, 4);
    const target = offset + distance;
    if (distance < 4 || target >= this.view.byteLength) throw new Error("Invalid replay reference");
    return target;
  }

  field(table: number, slot: number, width: number): number | undefined {
    const distance = this.view.getInt32(table, true);
    const vtable = table - distance;
    if (!distance || vtable < 0 || vtable + 4 > this.view.byteLength) {
      throw new Error("Invalid replay table");
    }
    const bytes = this.number(vtable, 2);
    const objectBytes = this.number(vtable + 2, 2);
    if (bytes < 4 || vtable + bytes > this.view.byteLength || table + objectBytes > this.view.byteLength) {
      throw new Error("Invalid replay table");
    }
    if (slot + 2 > bytes) return undefined;
    const offset = this.number(vtable + slot, 2);
    if (offset === 0) return undefined; // FlatBuffers omit fields with the default value.
    if (offset < 4 || offset + width > objectBytes) throw new Error("Invalid replay field");
    return table + offset;
  }

  required(table: number, slot: number, width: number): number {
    const result = this.field(table, slot, width);
    if (result === undefined) throw new Error("Missing replay field");
    return result;
  }

  scalar(table: number, slot: number, width: 1 | 2 | 4): number {
    const offset = this.field(table, slot, width);
    return offset === undefined ? 0 : this.number(offset, width);
  }

  signedInt(table: number, slot: number): number {
    const offset = this.field(table, slot, 4);
    return offset === undefined ? 0 : this.view.getInt32(offset, true);
  }

  vector(table: number, slot: number, width: number): Vector {
    const field = this.field(table, slot, 4);
    if (field === undefined) return { start: 0, count: 0 };
    const length = this.indirect(field);
    const count = this.number(length, 4);
    const start = length + 4;
    if (start + count * width > this.view.byteLength) throw new Error("Invalid replay vector");
    return { start, count };
  }
}

/** Read numeric boards only from a completed, single-match Battlecode 1.2.6 replay. */
export class ReplayDecoder {
  readonly rounds: number;
  private readonly data: FlatBuffer;
  private readonly eventStart: number;
  private readonly map: number;
  private readonly width: number;
  private readonly height: number;
  private readonly walls: Cell[];
  private readonly mines: Cell[];
  private readonly initialRobots: Bot[];
  private readonly initialDirt: Set<number>;
  private readonly initialCheese: Set<number>;

  private round = 0;
  private robots = new Map<number, Bot>();
  private dirt = new Set<number>();
  private cheese = new Set<number>();
  private traps = new Map<number, Trap>();
  private teams: Board["teams"] = [];

  constructor(bytes: Uint8Array) {
    const data = this.data = new FlatBuffer(bytes);
    const root = data.indirect(0);
    const events = data.vector(root, 4, 4);
    const headers = data.vector(root, 6, 4);
    const footers = data.vector(root, 8, 4);
    this.eventStart = events.start;
    if (events.count < 5 || events.count > maxRounds + 4 || headers.count !== 1 || data.number(headers.start, 4) !== 1
        || footers.count !== 1 || data.number(footers.start, 4) !== events.count - 2) {
      throw new Error("Replay must contain one completed match");
    }
    const version = data.vector(this.payload(0, event.gameHeader), 4, 1);
    if (version.count !== 1 || data.number(version.start, 1) !== 49) throw new Error("Unsupported replay version");

    const footer = this.payload(events.count - 2, event.matchFooter);
    this.rounds = data.scalar(footer, 8, 4);
    if (this.rounds !== events.count - 4) throw new Error("Incomplete replay rounds");
    this.payload(events.count - 1, event.gameFooter);
    const header = this.payload(1, event.matchHeader);
    this.map = data.indirect(data.required(header, 4, 4));
    const size = data.required(this.map, 6, 8);
    this.width = data.number(size, 4);
    this.height = data.number(size + 4, 4);
    if (this.width < 1 || this.width > maxBoardSide || this.height < 1 || this.height > maxBoardSide) {
      throw new Error("Unsupported replay map size");
    }

    this.walls = this.cells(this.terrain(14));
    this.mines = this.readMines();
    this.initialDirt = this.terrain(16);
    this.initialCheese = this.terrain(18);
    const initialBodies = data.indirect(data.required(this.map, 10, 4));
    const spawns = data.vector(initialBodies, 4, 8);
    if (spawns.count > this.width * this.height) throw new Error("Invalid initial robot count");
    this.initialRobots = Array.from({ length: spawns.count }, (_, index) => this.readSpawn(spawns.start + index * 8));
    this.reset();
  }

  private payload(index: number, kind: number): number {
    const wrapped = this.data.indirect(this.eventStart + index * 4);
    if (this.data.scalar(wrapped, 4, 1) !== kind) throw new Error("Unexpected replay event");
    return this.data.indirect(this.data.required(wrapped, 6, 4));
  }

  private terrain(slot: number) {
    const { start, count } = this.data.vector(this.map, slot, 1);
    if (count > this.width * this.height) throw new Error("Invalid replay terrain");
    const cells = new Set<number>();
    for (let index = 0; index < count; index++) {
      if (this.data.number(start + index, 1) > 0) cells.add(index);
    }
    return cells;
  }

  private readMines(): Cell[] {
    const field = this.data.field(this.map, 20, 4);
    if (field === undefined) return [];
    const mines = this.data.indirect(field);
    const xs = this.data.vector(mines, 4, 4);
    const ys = this.data.vector(mines, 6, 4);
    if (xs.count !== ys.count || xs.count > this.width * this.height) throw new Error("Invalid replay mines");
    return Array.from({ length: xs.count }, (_, index) => {
      const x = this.data.number(xs.start + index * 4, 4);
      const y = this.data.number(ys.start + index * 4, 4);
      if (x >= this.width || y >= this.height) throw new Error("Mine is outside the replay map");
      return { x, y };
    });
  }

  private cells(indices: Iterable<number>): Cell[] {
    return Array.from(indices, (index) => ({ x: index % this.width, y: Math.floor(index / this.width) }));
  }

  private readSpawn(offset: number): Bot {
    const n = (field: number) => this.data.number(offset + field, 1);
    const bot = { id: this.data.number(offset, 2), x: n(2), y: n(3), dir: n(4), team: n(6), kind: n(7),
      health: 0, cheese: 0 };
    if (bot.x >= this.width || bot.y >= this.height || bot.team > 2 || bot.kind < 1 || bot.kind > 3) {
      throw new Error("Invalid replay robot");
    }
    return bot;
  }

  private reset() {
    this.round = 0;
    this.robots = new Map(this.initialRobots.map((bot) => [bot.id, { ...bot }]));
    this.dirt = new Set(this.initialDirt);
    this.cheese = new Set(this.initialCheese);
    this.traps.clear();
    this.teams = [];
  }

  private applyAction(type: number, offset: number, robotId: number) {
    if (type === action.spawn) {
      const bot = this.readSpawn(offset);
      this.robots.set(bot.id, bot);
    } else if (type === action.die) {
      this.robots.delete(this.data.number(offset, 2));
    } else if (type === action.upgrade) {
      const bot = this.robots.get(robotId);
      if (bot) bot.kind = 2;
    } else if ((type >= action.placeDirt && type <= action.cheeseSpawn)
               || (type >= action.placeTrap && type <= action.triggerTrap)) {
      const cell = this.data.number(offset, 2);
      if (cell >= this.width * this.height) throw new Error("Action is outside the replay map");
      switch (type) {
        case action.placeDirt: this.dirt.add(cell); break;
        case action.breakDirt: this.dirt.delete(cell); break;
        case action.cheesePickup: this.cheese.delete(cell); break;
        case action.cheeseSpawn:
          if (this.data.number(offset + 2, 2) > 0) this.cheese.add(cell);
          else this.cheese.delete(cell);
          break;
        default: this.applyTrap(type, offset, cell);
      }
    }
  }

  private applyTrap(type: number, offset: number, cell: number) {
    const owner = this.data.number(offset + 2, 1);
    const key = (team: Team) => cell * 2 + team - 1;
    if (type === action.triggerTrap && owner === 0) {
      for (const team of [1, 2] as const) {
        if (this.traps.get(key(team))?.kind === 1) this.traps.delete(key(team));
      }
      return;
    }
    if (owner !== 1 && owner !== 2) throw new Error("Invalid replay trap team");
    if (type === action.placeTrap) {
      this.traps.set(key(owner), {
        x: cell % this.width, y: Math.floor(cell / this.width), team: owner,
        kind: this.data.number(offset + 3, 1) ? 0 : 1,
      });
    } else if (type === action.removeTrap) {
      this.traps.delete(key(owner));
    } else {
      const opponent = key(owner === 1 ? 2 : 1);
      if (this.traps.get(opponent)?.kind === 0) this.traps.delete(opponent);
    }
  }

  private applyRound(number: number) {
    const data = this.data;
    const round = this.payload(number + 1, event.round);
    if (data.scalar(round, 24, 4) !== number) throw new Error("Invalid replay round order");
    const turns = data.vector(round, 20, 4);
    if (turns.count > maxBoardSide ** 2) throw new Error("Invalid replay turn count");
    for (let index = 0; index < turns.count; index++) {
      const turn = data.indirect(turns.start + index * 4);
      const robotId = data.scalar(turn, 4, 4);
      const types = data.vector(turn, 24, 1);
      const actions = data.vector(turn, 26, 4);
      if (types.count !== actions.count || types.count > maxBoardSide ** 2) {
        throw new Error("Invalid replay action list");
      }
      for (let entry = 0; entry < types.count; entry++) {
        const type = data.number(types.start + entry, 1);
        if (type) this.applyAction(type, data.indirect(actions.start + entry * 4), robotId);
      }

      const bot = this.robots.get(robotId);
      if (bot) {
        const x = data.scalar(turn, 18, 1), y = data.scalar(turn, 20, 1);
        if (x >= this.width || y >= this.height) throw new Error("Robot is outside the replay map");
        Object.assign(bot, { x, y, dir: data.scalar(turn, 22, 1), health: data.signedInt(turn, 6),
          cheese: data.signedInt(turn, 8) });
      }
    }
    const died = data.vector(round, 22, 4);
    if (died.count > maxBoardSide ** 2) throw new Error("Invalid replay death count");
    for (let index = 0; index < died.count; index++) this.robots.delete(data.number(died.start + index * 4, 4));

    const teamVectors = [4, 6, 8, 10, 12].map((slot) => data.vector(round, slot, 4));
    const count = teamVectors[0].count;
    if (count > 2 || teamVectors.some((vector) => vector.count !== count)) {
      throw new Error("Invalid replay team counters");
    }
    const [ids, transferred, damage, packedKings, rats] = teamVectors.map(({ start }) =>
      Array.from({ length: count }, (_, index) => data.number(start + index * 4, 4)));
    if (new Set(ids).size !== ids.length || ids.some((id) => id !== 1 && id !== 2)) {
      throw new Error("Invalid replay team counters");
    }
    this.teams = ids.map((team, index) => ({
      team, cheese_transferred: transferred[index], cat_damage: damage[index], alive_kings: packedKings[index] % 10,
      cheese_reserve: Math.floor(packedKings[index] / 10), alive_rats: rats[index],
    }));
    this.round = number;
  }

  seek(target: number): Board {
    if (!Number.isInteger(target) || target < 0 || target > this.rounds) throw new Error("Invalid replay round");
    if (target < this.round) this.reset();
    while (this.round < target) this.applyRound(this.round + 1);
    return {
      width: this.width, height: this.height, round: this.round, delayed: false, finished: this.round === this.rounds,
      walls: this.walls, dirt: this.cells(this.dirt), cheese: this.cells(this.cheese), cheese_mines: this.mines,
      traps: [...this.traps.values()], robots: Array.from(this.robots.values(), (bot) => ({ ...bot })), teams: this.teams,
    };
  }
}
