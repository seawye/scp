//! Generated from the ABI's definition of the events by `tests/generated.rs`: do not edit.

#![allow(clippy::doc_markdown, reason = "the documentation is the definition's")]
#![allow(clippy::elidable_lifetime_names, reason = "generated uniformly for records with and without borrowed fields")]

use hybrid_abi as abi;

use crate::event::Event;

///  `PLAYER_ADVANCEMENT_CRITERION`. Since 1.3.
///
/// The record of [`PlayerAdvancementCriterionRevoke`](super::super::PlayerAdvancementCriterionRevoke), [`PlayerAdvancementCriterion`](super::super::PlayerAdvancementCriterion).
#[derive(Debug)]
pub struct AdvancementCriterionEvent<'a> {
    raw: &'a mut abi::events::AdvancementCriterionEvent,
    lent: crate::event::Lent,
}

impl<'a> Event<'a> for AdvancementCriterionEvent<'a> {
    type Raw = abi::events::AdvancementCriterionEvent;

    fn wrap(raw: &'a mut abi::events::AdvancementCriterionEvent, lent: crate::event::Lent) -> Self {
        Self { raw, lent }
    }

    fn header(&self) -> &abi::EventHeader {
        &self.raw.header
    }

    fn header_mut(&mut self) -> &mut abi::EventHeader {
        &mut self.raw.header
    }
}

impl<'a> AdvancementCriterionEvent<'a> {
    /// The record as the ABI passes it.
    pub fn raw(&self) -> &abi::events::AdvancementCriterionEvent {
        self.raw
    }

    ///  The player.
    pub fn player(&self) -> abi::Uuid {
        self.raw.player
    }

    ///  The advancement, e.g. `minecraft:story/mine_stone`.
    pub fn advancement(&self) -> &'a str {
        self.lent.str(self.raw.advancement)
    }

    ///  The criterion's name.
    pub fn criterion(&self) -> &'a str {
        self.lent.str(self.raw.criterion)
    }
}

///  `CONFIG_START`. Since 1.38.
///
/// The record of [`ConfigStart`](super::super::ConfigStart).
#[derive(Debug)]
pub struct ConfigStartEvent<'a> {
    raw: &'a mut abi::events::ConfigStartEvent,
    lent: crate::event::Lent,
}

impl<'a> Event<'a> for ConfigStartEvent<'a> {
    type Raw = abi::events::ConfigStartEvent;

    fn wrap(raw: &'a mut abi::events::ConfigStartEvent, lent: crate::event::Lent) -> Self {
        Self { raw, lent }
    }

    fn header(&self) -> &abi::EventHeader {
        &self.raw.header
    }

    fn header_mut(&mut self) -> &mut abi::EventHeader {
        &mut self.raw.header
    }
}

impl<'a> ConfigStartEvent<'a> {
    /// The record as the ABI passes it.
    pub fn raw(&self) -> &abi::events::ConfigStartEvent {
        self.raw
    }

    ///  The connection, unique in this server run.
    pub fn connection(&self) -> u64 {
        self.raw.connection
    }

    ///  The player's authenticated UUID.
    pub fn player(&self) -> abi::Uuid {
        self.raw.player
    }

    ///  The player's name.
    pub fn name(&self) -> &'a str {
        self.lent.str(self.raw.name)
    }

    ///  The client's remote address.
    pub fn address(&self) -> &'a str {
        self.lent.str(self.raw.address)
    }

    ///  The client's protocol version.
    pub fn protocol(&self) -> i32 {
        self.raw.protocol
    }

    ///  Non-zero when the player re-entered configuration from play (`reconfigure`).
    pub fn reconfiguring(&self) -> bool {
        self.raw.reconfiguring != 0
    }
}

///  `CONFIG_PLUGIN_MESSAGE`. Since 1.38.
///
/// The record of [`ConfigPluginMessage`](super::super::ConfigPluginMessage).
#[derive(Debug)]
pub struct ConfigPluginMessageEvent<'a> {
    raw: &'a mut abi::events::ConfigPluginMessageEvent,
    lent: crate::event::Lent,
}

impl<'a> Event<'a> for ConfigPluginMessageEvent<'a> {
    type Raw = abi::events::ConfigPluginMessageEvent;

    fn wrap(raw: &'a mut abi::events::ConfigPluginMessageEvent, lent: crate::event::Lent) -> Self {
        Self { raw, lent }
    }

    fn header(&self) -> &abi::EventHeader {
        &self.raw.header
    }

    fn header_mut(&mut self) -> &mut abi::EventHeader {
        &mut self.raw.header
    }
}

impl<'a> ConfigPluginMessageEvent<'a> {
    /// The record as the ABI passes it.
    pub fn raw(&self) -> &abi::events::ConfigPluginMessageEvent {
        self.raw
    }

    ///  The connection, unique in this server run.
    pub fn connection(&self) -> u64 {
        self.raw.connection
    }

    ///  The player's authenticated UUID.
    pub fn player(&self) -> abi::Uuid {
        self.raw.player
    }

    ///  The channel, e.g. `scp:handshake/v1`.
    pub fn channel(&self) -> &'a str {
        self.lent.str(self.raw.channel)
    }

    ///  The payload.
    pub fn data(&self) -> &'a [u8] {
        self.lent.bytes(self.raw.data)
    }
}

///  `PERMISSIONS_CHANGED`. Since 1.30.
///
/// The record of [`PermissionsChanged`](super::super::PermissionsChanged).
#[derive(Debug)]
pub struct PermissionsEvent<'a> {
    raw: &'a mut abi::events::PermissionsEvent,
    lent: crate::event::Lent,
}

impl<'a> Event<'a> for PermissionsEvent<'a> {
    type Raw = abi::events::PermissionsEvent;

    fn wrap(raw: &'a mut abi::events::PermissionsEvent, lent: crate::event::Lent) -> Self {
        Self { raw, lent }
    }

    fn header(&self) -> &abi::EventHeader {
        &self.raw.header
    }

    fn header_mut(&mut self) -> &mut abi::EventHeader {
        &mut self.raw.header
    }
}

impl<'a> PermissionsEvent<'a> {
    /// The record as the ABI passes it.
    pub fn raw(&self) -> &abi::events::PermissionsEvent {
        self.raw
    }

    ///  The player.
    pub fn player(&self) -> abi::Uuid {
        self.raw.player
    }

    ///  The node that changed.
    pub fn node(&self) -> &'a str {
        self.lent.str(self.raw.node)
    }

    ///  One of `permission_change`.
    pub fn change(&self) -> u32 {
        self.raw.change
    }
}

///  `PLAYER_PICK_BLOCK` and `PLAYER_PICK_ENTITY`. Since 1.32.
///
/// The record of [`PlayerPickBlock`](super::super::PlayerPickBlock), [`PlayerPickEntity`](super::super::PlayerPickEntity).
#[derive(Debug)]
pub struct PickItemEvent<'a> {
    raw: &'a mut abi::events::PickItemEvent,
}

impl<'a> Event<'a> for PickItemEvent<'a> {
    type Raw = abi::events::PickItemEvent;

    fn wrap(raw: &'a mut abi::events::PickItemEvent, _lent: crate::event::Lent) -> Self {
        Self { raw }
    }

    fn header(&self) -> &abi::EventHeader {
        &self.raw.header
    }

    fn header_mut(&mut self) -> &mut abi::EventHeader {
        &mut self.raw.header
    }
}

impl<'a> PickItemEvent<'a> {
    /// The record as the ABI passes it.
    pub fn raw(&self) -> &abi::events::PickItemEvent {
        self.raw
    }

    ///  The world.
    pub fn world(&self) -> abi::WorldHandle {
        self.raw.world
    }

    ///  The player.
    pub fn player(&self) -> abi::Uuid {
        self.raw.player
    }

    ///  `PLAYER_PICK_BLOCK`: the block.
    pub fn pos(&self) -> abi::BlockPos {
        self.raw.pos
    }

    ///  `PLAYER_PICK_ENTITY`: the entity.
    pub fn entity(&self) -> abi::Uuid {
        self.raw.entity
    }

    ///  The stack the player picks.
    pub fn item(&self) -> crate::event::ItemRef<'a> {
        crate::event::ItemRef::new(self.raw.item)
    }

    ///  Whether the client asked for the block's or entity's data with it.
    pub fn include_data(&self) -> bool {
        self.raw.include_data != 0
    }

    ///  The hotbar slot (0 to 8) the stack goes to and that is selected; changeable.
    pub fn target_slot(&self) -> i32 {
        self.raw.target_slot
    }

    /// Changes `target_slot`.
    pub fn set_target_slot(&mut self, value: i32) {
        self.raw.target_slot = value;
    }

    ///  The inventory slot (0 to 35) that holds the stack, -1 for none (a player with
    ///  infinite materials gets a new one); changeable.
    pub fn source_slot(&self) -> i32 {
        self.raw.source_slot
    }

    /// Changes `source_slot`.
    pub fn set_source_slot(&mut self, value: i32) {
        self.raw.source_slot = value;
    }
}
