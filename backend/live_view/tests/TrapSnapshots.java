// SPDX-License-Identifier: AGPL-3.0-only
// Emit trap actions using the pinned engine's own event writer.
import battlecode.common.Direction;
import battlecode.common.MapLocation;
import battlecode.common.RobotInfo;
import battlecode.common.Team;
import battlecode.common.TrapType;
import battlecode.common.UnitType;
import battlecode.crossplay.CrossPlayLanguage;
import battlecode.server.GameInfo;
import battlecode.server.GameMaker;
import battlecode.server.GameMaker.MatchMaker;
import battlecode.server.NetServer;
import battlecode.world.LiveMap;
import battlecode.world.DominationFactor;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.function.Consumer;

final class TrapSnapshots {
    private static void record(Path snapshot, MatchMaker match, int round, Consumer<MatchMaker> actions)
            throws Exception {
        Thread.sleep(120); // Let the next round pass the transport's 100 ms write interval.
        match.startRound(round);
        match.startTurn(7);
        actions.accept(match);
        match.endTurn(7, 100, 0, 0, 0, 0, 0, new MapLocation(1, 2), Direction.NORTH, true);
        match.endRound();
        System.out.println(Files.readString(snapshot));
    }

    public static void main(String[] args) throws Exception {
        Path snapshot = Path.of(args[0]);
        System.setProperty("bio.live.path", snapshot.toString());
        GameInfo info = new GameInfo("A", CrossPlayLanguage.PYTHON, "bot-a", "",
            "B", CrossPlayLanguage.PYTHON, "bot-b", "", new String[]{"trap-fixture"}, null, false);
        GameMaker game = new GameMaker(info, new NetServer(0, false), false);
        game.makeGameHeader();
        MatchMaker match = game.getMatchMaker();
        match.makeMatchHeader(new LiveMap(8, 6, new MapLocation(0, 0), 1, 100, "trap-fixture", new RobotInfo[0]));
        System.out.println(Files.readString(snapshot));

        MapLocation shared = new MapLocation(2, 3);
        MapLocation catSite = new MapLocation(5, 1);
        MapLocation ratSite = new MapLocation(5, 2);
        record(snapshot, match, 1, actions -> {
            actions.addSpawnAction(7, new MapLocation(1, 2), Direction.NORTH, 0, Team.A, UnitType.RAT_KING);
            actions.addPlaceTrapAction(1, shared, Team.A, TrapType.RAT_TRAP);
            actions.addPlaceTrapAction(2, shared, Team.B, TrapType.CAT_TRAP);
            actions.addPlaceTrapAction(3, catSite, Team.A, TrapType.CAT_TRAP);
            actions.addPlaceTrapAction(4, ratSite, Team.B, TrapType.RAT_TRAP);
        });
        record(snapshot, match, 2, actions -> actions.addTrapTriggerAction(2, shared, Team.NEUTRAL, TrapType.CAT_TRAP));
        record(snapshot, match, 3, actions -> {
            actions.addTrapTriggerAction(1, shared, Team.B, TrapType.RAT_TRAP);
            actions.addRemoveTrapAction(catSite, Team.A);
        });
        if (args.length > 1) {
            match.makeMatchFooter(Team.A, DominationFactor.MORE_CHEESE, 3, List.of());
            game.makeGameFooter(Team.A);
            game.writeGame(Path.of(args[1]).toFile());
        }
    }
}
