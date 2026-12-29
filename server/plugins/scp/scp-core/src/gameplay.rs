//! Server-side authorization and the single authoritative role-health pool.

use hybrid_plugin::Uuid;
use scp_facility::RoomKind;
use scp_items::perms;
use scp_protocol::{RoleId, RoundPhase, ScpItemKind, ScpPacket, WarheadAction};
use scp_roles::KeycardTier;

use crate::{GameEffect, HandshakeStatus, ScpGameWorld};

impl ScpGameWorld {
    /// Native health is only a meter; every damage source enters this method once.
    pub fn damage_player(&mut self, victim: Uuid, amount: f32) -> Vec<GameEffect> {
        if !amount.is_finite() || amount <= 0.0 {
            return Vec::new();
        }
        let Some(rec) = self.players.get_mut(&victim.to_u128()) else {
            return Vec::new();
        };
        if rec.role_state.role == RoleId::Spectator {
            return Vec::new();
        }
        rec.role_state.hp = (rec.role_state.hp - amount).max(0.0);
        if rec.role_state.hp == 0.0 {
            self.on_player_death(victim)
        } else {
            vec![GameEffect::SyncHealth {
                player: victim,
                health: rec.role_state.native_health(),
            }]
        }
    }

    pub fn can_interact(&self, player: Uuid) -> bool {
        self.phase == RoundPhase::ActiveRound
            && matches!(
                self.handshake.status_of_player(player),
                HandshakeStatus::Negotiated | HandshakeStatus::VanillaFallback
            )
            && self.players.get(&player.to_u128()).is_some_and(|rec| {
                rec.role_state.role != RoleId::Spectator
                    && rec.role_state.hp.is_finite()
                    && rec.role_state.hp > 0.0
            })
    }

    /// No packet-supplied role, card tier or position is accepted.
    pub fn handle_warhead_switch(
        &mut self,
        player: Uuid,
        action: WarheadAction,
    ) -> Vec<GameEffect> {
        if !self.can_interact(player) {
            return Vec::new();
        }
        let Some(rec) = self.players.get(&player.to_u128()) else {
            return Vec::new();
        };
        if rec.role_state.role.is_scp()
            || !rec.effects.has_item(ScpItemKind::Keycard)
            || rec.effects.card_for_permissions(perms::WARHEAD).is_none()
            || !self.facility.rooms.iter().any(|room| {
                room.kind == RoomKind::WarheadSilo
                    && scp_entities::dist_sq(rec.pos, room.center_vec3()) <= 4.0 * 4.0
            })
        {
            return Vec::new();
        }
        if self.facility.warhead.handle_action(action).is_err() {
            return Vec::new();
        }
        vec![GameEffect::BroadcastPacket(ScpPacket::Facility(
            self.facility.warhead.to_wire(),
        ))]
    }

    /// Only existing item kinds; room-relative coordinates survive map replacement.
    pub(crate) fn round_item_spawns(&self) -> Vec<GameEffect> {
        let mut effects = Vec::new();
        for room in &self.facility.rooms {
            let loot: &[(ScpItemKind, KeycardTier)] = match room.kind {
                RoomKind::ScientistOffices => &[
                    (ScpItemKind::Keycard, KeycardTier::Scientist),
                    (ScpItemKind::Medkit, KeycardTier::None),
                ],
                RoomKind::LczArmory => &[
                    (ScpItemKind::Keycard, KeycardTier::Guard),
                    (ScpItemKind::Com15, KeycardTier::None),
                ],
                // Available before the card-locked silo, not behind its own lock.
                RoomKind::HczCheckpoint => &[
                    (ScpItemKind::Keycard, KeycardTier::FacilityManager),
                    (ScpItemKind::Medkit, KeycardTier::None),
                ],
                _ => &[],
            };
            for (index, &(kind, tier)) in loot.iter().enumerate() {
                let mut pos = room.center_vec3();
                pos.x += if index == 0 { -1.5 } else { 1.5 };
                effects.push(GameEffect::SpawnItem { kind, tier, pos });
            }
        }
        effects
    }
}

#[cfg(test)]
mod tests;
