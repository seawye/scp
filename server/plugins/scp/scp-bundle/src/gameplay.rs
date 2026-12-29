//! Host inventory and health adapter. Client payloads never grant ownership.

use super::*;
use scp_roles::KeycardTier;

pub(super) fn inventory_slots() -> impl Iterator<Item = String> {
    (0..9)
        .map(|i| format!("hotbar.{i}"))
        .chain((0..27).map(|i| format!("inventory.{i}")))
        .chain(
            [
                "weapon.offhand",
                "armor.head",
                "armor.chest",
                "armor.legs",
                "armor.feet",
            ]
            .map(str::to_owned),
        )
}

pub(super) fn item_identity(stack: &ItemStack) -> Option<(ScpItemKind, KeycardTier)> {
    let (data_type, bytes) = stack.data("scp:item_kind").ok()??;
    if data_type != hybrid_plugin::abi::data_type::BYTE || bytes.len() != 1 {
        return None;
    }
    let kind = ScpItemKind::from_u8(bytes[0]).ok()?;
    let tier = if kind == ScpItemKind::Keycard {
        let (data_type, bytes) = stack.data("scp:keycard_tier").ok()??;
        if data_type != hybrid_plugin::abi::data_type::BYTE || bytes.len() != 1 {
            return None;
        }
        match bytes[0] {
            0 => KeycardTier::None,
            1 => KeycardTier::Janitor,
            2 => KeycardTier::Scientist,
            3 => KeycardTier::ZoneManager,
            4 => KeycardTier::Guard,
            5 => KeycardTier::MtfOperative,
            6 => KeycardTier::FacilityManager,
            7 => KeycardTier::O5,
            _ => return None,
        }
    } else {
        KeycardTier::None
    };
    Some((kind, tier))
}

pub(super) fn refresh_inventory(rt: &RuntimeState, ctx: &Ctx<'_>, player: Uuid) -> bool {
    let entity = ctx.entity(player);
    let handle = rt.lock_world().world_handle;
    let Ok(loc) = entity.location() else {
        return false;
    };
    if loc.world.index != handle.index {
        return false;
    }
    let mut items = Vec::new();
    let mut valid = true;
    for slot in inventory_slots() {
        if let Ok(stack) = entity.slot(&slot) {
            if let Some((kind, tier)) = item_identity(&stack) {
                let count = u8::try_from(stack.count().unwrap_or(0)).unwrap_or(u8::MAX);
                if count > 0 {
                    items.push((kind, count, tier));
                }
            }
        } else {
            valid = false;
            break;
        }
    }
    let mut w = rt.lock_world();
    let Some(rec) = w.players.get_mut(&player.to_u128()) else {
        return false;
    };
    // A partial host read cannot leave stale permissions active.
    if !valid {
        items.clear();
    }
    rec.keycard_tier = rec.effects.replace_inventory(&items);
    rec.pos = loc.pos;
    valid
}

pub(super) fn consume_inventory_item(ctx: &Ctx<'_>, player: Uuid, kind: ScpItemKind) -> Result<()> {
    let entity = ctx.entity(player);
    for slot in inventory_slots() {
        let stack = entity.slot(&slot)?;
        if item_identity(&stack).is_some_and(|(k, _)| k == kind) {
            let count = stack.count()?;
            if count > 0 {
                stack.set_count(count - 1)?;
                return entity.set_slot(&slot, &stack);
            }
        }
    }
    Err(hybrid_plugin::Error::msg(
        "SCP item is no longer in the server inventory",
    ))
}

pub(super) fn sync_health(ctx: &Ctx<'_>, player: Uuid, health: f32) {
    // Keep the standard meter/client ABI. 4000 role HP is not constrained by 20 native HP.
    if let Ok(key) = Key::of("minecraft:max_health")
        && let Err(err) = ctx.entity(player).set_attribute_base(key, 20.0)
    {
        hybrid_plugin::warn!("scp-bundle: could not set native max health: {err}");
    }
    if let Err(err) = ctx
        .entity(player)
        .set_health(f64::from(health.clamp(0.01, 20.0)))
    {
        hybrid_plugin::warn!("scp-bundle: could not synchronize health: {err}");
    }
}

pub(super) fn spawn_item(
    rt: &RuntimeState,
    ctx: &Ctx<'_>,
    handle: WorldHandle,
    kind: ScpItemKind,
    tier: KeycardTier,
    pos: Vec3,
) -> Result<()> {
    let stack = build_item_stack(kind, 1, tier)?;
    let nbt = format!("{{Item:{},PickupDelay:10s,Age:-32768s}}", stack.to_snbt()?);
    let id = ctx
        .world(handle)
        .spawn(Key::of("minecraft:item")?, pos, 0.0, 0.0, &nbt)?;
    rt.lock_world()
        .record_dropped_item(kind, tier, pos, Some(id));
    Ok(())
}

pub(super) fn register_gameplay_events(
    load: &mut Load<ScpBundlePlugin, Concurrent>,
    rt: &Arc<RuntimeState>,
) -> Result<()> {
    let damage = Arc::clone(rt);
    load.on::<event::EntityDamage>().handle(move |_, ctx, e| {
        let victim = e.entity();
        let (next, seq, handle) = {
            let w = damage.lock_world();
            let Some(vic) = w.players.get(&victim.to_u128()) else {
                return Ok(());
            };
            let allowed = w.phase == RoundPhase::ActiveRound
                && vic.role_state.role != RoleId::Spectator
                && w.handshake.status_of_player(victim) != scp_core::HandshakeStatus::PendingLimbo
                && w.players.get(&e.attacker().to_u128()).is_none_or(|att| {
                    are_hostile(
                        profile_for(att.role_state.role).faction,
                        profile_for(vic.role_state.role).faction,
                    )
                });
            // Cancel the native pool even when the damage is rejected.
            e.cancel();
            if !allowed {
                return Ok(());
            }
            (
                vec![GameEffect::DamagePlayer {
                    victim,
                    amount: e.amount() * 5.0,
                    reason: "Native damage".to_owned(),
                }],
                0,
                w.world_handle,
            )
        };
        apply_effects(&damage, Some(ctx), handle, next, seq);
        Ok(())
    })?;
    let regen = Arc::clone(rt);
    load.on::<event::EntityRegainHealth>()
        .handle(move |_, _, e| {
            if regen
                .lock_world()
                .players
                .contains_key(&e.entity().to_u128())
            {
                e.cancel();
            }
            Ok(())
        })?;
    let pickup = Arc::clone(rt);
    load.on::<event::EntityPickupItem>()
        .handle(move |_, _, e| {
            if e.item()
                .to_owned()
                .is_ok_and(|s| item_identity(&s).is_some())
            {
                let w = pickup.lock_world();
                if !w.can_interact(e.entity())
                    || w.players
                        .get(&e.entity().to_u128())
                        .is_none_or(|p| p.role_state.role.is_scp())
                {
                    e.cancel();
                }
            }
            Ok(())
        })?;
    let drop_rt = Arc::clone(rt);
    load.on::<event::PlayerDropItem>().handle(move |_, _, e| {
        if let Some((kind, tier)) = e.item().to_owned().ok().and_then(|s| item_identity(&s)) {
            let mut w = drop_rt.lock_world();
            if let Some(rec) = w.players.get(&e.player().to_u128()) {
                let pos = rec.pos;
                w.record_dropped_item(kind, tier, pos, Some(e.entity()));
            }
        }
        Ok(())
    })?;
    // SCP consumables use the authoritative path, not vanilla food effects.
    load.on::<event::PlayerItemConsume>()
        .handle(move |_, _, e| {
            if e.item()
                .to_owned()
                .is_ok_and(|s| item_identity(&s).is_some())
            {
                e.cancel();
            }
            Ok(())
        })?;
    Ok(())
}

pub(super) fn dispatch_spawn_item(
    rt: &Arc<RuntimeState>,
    handle: WorldHandle,
    kind: ScpItemKind,
    tier: KeycardTier,
    pos: Vec3,
) {
    if handle.index == WorldHandle::NONE.index {
        return;
    }
    let runtime = Arc::clone(rt);
    let seed = rt.lock_world().round_seed;
    if let Err(err) = scheduler::run_on(Owner::World(handle), 0, move |owned| {
        let active = {
            let w = runtime.lock_world();
            w.phase == RoundPhase::ActiveRound && w.round_seed == seed
        };
        if active {
            spawn_item(&runtime, owned, handle, kind, tier, pos)?;
        }
        Ok(())
    }) {
        hybrid_plugin::warn!("scp-bundle: item spawn dispatch failed: {err}");
    }
}

pub(super) fn dispatch_cleanup(handle: WorldHandle, uuids: Vec<Uuid>) {
    if handle.index == WorldHandle::NONE.index || uuids.is_empty() {
        return;
    }
    if let Err(err) = scheduler::run_on(Owner::World(handle), 0, move |owned| {
        for id in uuids {
            let _ = owned.entity(id).remove();
        }
        Ok(())
    }) {
        hybrid_plugin::warn!("scp-bundle: item cleanup dispatch failed: {err}");
    }
}
