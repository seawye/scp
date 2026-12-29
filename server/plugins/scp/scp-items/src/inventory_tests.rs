use super::*;

#[test]
fn server_inventory_refresh_revokes_dropped_card_and_keeps_ammo_and_cooldowns() {
    let mut fx = PlayerItemEffects::new();
    fx.grant_item(ScpItemKind::Com15, 1);
    fx.grant_item(ScpItemKind::Keycard, 1);
    use_item(&mut fx, ScpItemKind::Com15, false).expect("shoot");
    let ammo = fx.weapon_ammo.clone();
    let cooldowns = fx.item_cooldowns_ms.clone();
    let tier = fx.replace_inventory(&[
        (ScpItemKind::Com15, 1, KeycardTier::None),
        (ScpItemKind::Keycard, 1, KeycardTier::Scientist),
        (ScpItemKind::Keycard, 1, KeycardTier::O5),
    ]);
    assert_eq!(tier, KeycardTier::O5);
    assert_eq!(fx.weapon_ammo, ammo);
    assert_eq!(fx.item_cooldowns_ms, cooldowns);
    assert_eq!(fx.replace_inventory(&[]), KeycardTier::None);
    assert!(!fx.has_item(ScpItemKind::Keycard));
    assert!(use_item(&mut fx, ScpItemKind::Com15, false).is_err());
    assert_eq!(
        fx.replace_inventory(&[(ScpItemKind::Keycard, 0, KeycardTier::O5)]),
        KeycardTier::None
    );
}

#[test]
fn consumed_item_cannot_be_reused_without_another_owned_stack() {
    let mut fx = PlayerItemEffects::new();
    fx.replace_inventory(&[(ScpItemKind::Medkit, 1, KeycardTier::None)]);
    assert!(
        use_item(&mut fx, ScpItemKind::Medkit, false)
            .expect("medkit")
            .consumed
    );
    fx.tick(4000);
    assert!(use_item(&mut fx, ScpItemKind::Medkit, false).is_err());
}

#[test]
fn holding_a_guard_card_does_not_hide_an_owned_scientist_cards_permissions() {
    let mut fx = PlayerItemEffects::new();
    fx.replace_inventory(&[
        (ScpItemKind::Keycard, 1, KeycardTier::Scientist),
        (ScpItemKind::Keycard, 1, KeycardTier::Guard),
    ]);
    assert_eq!(
        fx.card_for_permissions(perms::CONTAINMENT_2),
        Some(KeycardTier::Scientist)
    );
    assert_eq!(
        fx.card_for_permissions(perms::ARMORY_1),
        Some(KeycardTier::Guard)
    );
    assert_eq!(fx.card_for_permissions(perms::WARHEAD), None);
    fx.replace_inventory(&[(ScpItemKind::Keycard, 1, KeycardTier::Guard)]);
    assert_eq!(fx.card_for_permissions(perms::CONTAINMENT_2), None);
}
