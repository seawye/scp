use super::*;
use crate::{HandshakeConfig, RoundConfig};
use hybrid_plugin::{Vec3, WorldHandle};
use scp_protocol::{HandshakeMsg, WarheadStatus, features};

fn player_world(role: RoleId) -> (ScpGameWorld, Uuid) {
    let mut world = ScpGameWorld::new(
        WorldHandle::NONE,
        RoundConfig::default(),
        HandshakeConfig::default(),
    );
    let player = Uuid::from_u128(1);
    let hello = ScpPacket::Handshake(HandshakeMsg::ClientHello {
        protocol_major: 1,
        protocol_minor: 0,
        client_version: "0.1.0-scp".to_owned(),
        supported_features: features::ALL_BASELINE,
        asset_manifest_sha256: [0; 32],
    })
    .encode(1)
    .expect("hello encodes");
    world.handshake.begin_configuration(1, 0);
    world
        .handshake
        .handle_client_hello(1, Some(player), &hello, false);
    world.register_player(
        player,
        "Tester".to_owned(),
        Vec3 {
            x: 0.0,
            y: 80.0,
            z: 0.0,
        },
    );
    world.apply_role(player, role);
    world.phase = RoundPhase::ActiveRound;
    (world, player)
}

#[test]
fn scp_health_survives_one_hundred_damage_and_native_meter_tracks_role_hp() {
    for role in [
        RoleId::Scp173,
        RoleId::Scp096,
        RoleId::Scp049,
        RoleId::Scp106,
        RoleId::Scp939,
    ] {
        let (mut world, player) = player_world(role);
        let max_hp = world.players[&1].role_state.max_hp;
        let effects = world.damage_player(player, 100.0);
        let rec = &world.players[&1];
        assert_eq!(rec.role_state.role, role);
        assert_eq!(rec.role_state.hp, max_hp - 100.0);
        assert!((rec.role_state.native_health() - 20.0 * (max_hp - 100.0) / max_hp).abs() < 0.0001);
        assert!(matches!(
            effects.as_slice(),
            [GameEffect::SyncHealth { .. }]
        ));
    }
}

#[test]
fn lethal_damage_is_one_death_and_nonfinite_or_negative_damage_is_rejected() {
    let (mut world, player) = player_world(RoleId::ClassD);
    for amount in [f32::NAN, f32::INFINITY, f32::NEG_INFINITY, -5.0, 0.0] {
        assert!(world.damage_player(player, amount).is_empty());
        assert_eq!(world.players[&1].role_state.hp, 100.0);
    }
    world.damage_player(player, 99.0);
    assert_eq!(world.players[&1].role_state.hp, 1.0);
    world.damage_player(player, 1.0);
    assert_eq!(world.players[&1].role_state.role, RoleId::Spectator);
    let corpses = world.entities.corpses.len();
    assert!(world.damage_player(player, 100.0).is_empty());
    assert!(world.on_player_death(player).is_empty());
    assert_eq!(world.entities.corpses.len(), corpses);
}

fn authorized_warhead_world() -> (ScpGameWorld, Uuid) {
    let (mut world, player) = player_world(RoleId::Scientist);
    let pos = world
        .facility
        .rooms
        .iter()
        .find(|r| r.kind == RoomKind::WarheadSilo)
        .expect("silo")
        .center_vec3();
    let rec = world.players.get_mut(&1).expect("player");
    rec.pos = pos;
    rec.keycard_tier =
        rec.effects
            .replace_inventory(&[(ScpItemKind::Keycard, 1, KeycardTier::FacilityManager)]);
    (world, player)
}

#[test]
fn warhead_requires_live_human_actual_card_permission_range_round_and_handshake() {
    for case in 0..9 {
        let (mut world, player) = authorized_warhead_world();
        let rec = world.players.get_mut(&1).expect("player");
        match case {
            0 => rec.role_state.role = RoleId::Spectator,
            1 => rec.role_state.role = RoleId::Scp173,
            2 => rec.effects.owned_items.clear(),
            3 => {
                rec.keycard_tier = rec.effects.replace_inventory(&[(
                    ScpItemKind::Keycard,
                    1,
                    KeycardTier::MtfOperative,
                )]);
            }
            4 => rec.pos.x += 5.0,
            5 => rec.role_state.hp = 0.0,
            6 => world.phase = RoundPhase::Lobby,
            7 => {
                world.handshake.remove_connection(1);
            }
            8 => rec.pos.x = f64::NAN,
            _ => unreachable!(),
        }
        assert!(
            world
                .handle_warhead_switch(player, WarheadAction::Arm)
                .is_empty(),
            "case {case}"
        );
        assert_eq!(world.facility.warhead.status, WarheadStatus::Idle);
    }
}

#[test]
fn authorized_warhead_actions_still_obey_state_machine_and_cancel_lock() {
    let (mut world, player) = authorized_warhead_world();
    assert!(
        world
            .handle_warhead_switch(player, WarheadAction::StartDetonation)
            .is_empty()
    );
    assert!(
        !world
            .handle_warhead_switch(player, WarheadAction::Arm)
            .is_empty()
    );
    assert!(
        !world
            .handle_warhead_switch(player, WarheadAction::StartDetonation)
            .is_empty()
    );
    assert!(
        !world
            .handle_warhead_switch(player, WarheadAction::CancelDetonation)
            .is_empty()
    );
    world.handle_warhead_switch(player, WarheadAction::StartDetonation);
    world.facility.warhead.remaining_ticks = 200;
    assert!(
        world
            .handle_warhead_switch(player, WarheadAction::CancelDetonation)
            .is_empty()
    );
}

#[test]
fn round_supplies_existing_cards_and_items_before_their_own_locks() {
    let (mut world, _) = player_world(RoleId::ClassD);
    let effects = world.start_round();
    let supplies = effects
        .iter()
        .filter(|e| matches!(e, GameEffect::SpawnItem { .. }))
        .count();
    assert!(supplies >= 6);
    let manager = effects
        .iter()
        .find_map(|e| match e {
            GameEffect::SpawnItem {
                kind: ScpItemKind::Keycard,
                tier: KeycardTier::FacilityManager,
                pos,
            } => Some(*pos),
            _ => None,
        })
        .expect("warhead card");
    assert!(
        world
            .facility
            .rooms
            .iter()
            .any(|r| r.kind == RoomKind::HczCheckpoint
                && scp_entities::dist_sq(r.center_vec3(), manager) < 4.0)
    );
}

#[test]
fn door_requests_reject_remote_spectator_and_stale_clearance() {
    let (mut world, player) = player_world(RoleId::ClassD);
    let door = world
        .facility
        .doors
        .values()
        .find(|d| d.required_perms == perms::WARHEAD)
        .expect("silo door")
        .clone();
    let rec = world.players.get_mut(&1).expect("player");
    rec.keycard_tier = KeycardTier::O5; // No actual card.
    rec.pos = Vec3 {
        x: f64::from(door.pos.x),
        y: f64::from(door.pos.y),
        z: f64::from(door.pos.z),
    };
    world.handle_door_interact(player, door.pos);
    assert!(!world.facility.doors[&(door.pos.x, door.pos.y, door.pos.z)].open);
    let rec = world.players.get_mut(&1).expect("player");
    rec.effects.grant_keycard(KeycardTier::O5, 1);
    rec.pos.x += 100.0;
    assert!(world.handle_door_interact(player, door.pos).is_empty());
    let rec = world.players.get_mut(&1).expect("player");
    rec.pos.x -= 100.0;
    rec.role_state.role = RoleId::Spectator;
    assert!(world.handle_door_interact(player, door.pos).is_empty());
    world.players.get_mut(&1).expect("player").role_state.role = RoleId::ClassD;
    world.handle_door_interact(player, door.pos);
    assert!(world.facility.doors[&(door.pos.x, door.pos.y, door.pos.z)].open);
}
