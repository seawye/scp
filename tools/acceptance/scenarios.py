"""Run real external runtime drivers; never turn absent drivers into passing checks."""

from __future__ import annotations

import itertools
import json
import math
import os
import subprocess
import time
import uuid
from pathlib import Path

from archives import CheckError, require, safe_name, sha256
from processes import start_process, stop_tree

# Every assertion is mandatory. A driver must fail its process or report false on failure.
CASES = {
    "protocol.parity": (
        2,
        "client",
        ("all_packet_variants", "client_server_bytes_equal", "roundtrip_equal"),
    ),
    "protocol.malformed": (
        2,
        "complete",
        (
            "truncated_rejected",
            "oversize_rejected",
            "invalid_enum_rejected",
            "trailing_bytes_rejected",
            "server_alive",
        ),
    ),
    "protocol.unauthorised": (
        2,
        "complete",
        (
            "pre_handshake_rejected",
            "wrong_direction_rejected",
            "unauthorised_warhead_rejected",
            "state_unchanged",
        ),
    ),
    "scripts.launcher": (3, "client", ("launch_script_executed", "launcher_started")),
    "scripts.core": (
        3,
        "core",
        ("launch_script_executed", "server_status_received", "clean_stop"),
    ),
    "scripts.complete": (
        3,
        "complete",
        ("launch_script_executed", "server_status_received", "clean_stop"),
    ),
    "map.fresh": (
        5,
        "complete",
        (
            "fresh_world_install",
            "chunks_loaded",
            "all_rooms_reachable",
            "all_spawns_clear",
        ),
    ),
    "map.existing": (
        5,
        "complete",
        ("existing_world_install", "user_blocks_preserved", "user_inventory_preserved"),
    ),
    "map.reinstall": (
        5,
        "complete",
        ("reinstall_completed", "user_blocks_preserved", "user_inventory_preserved"),
    ),
    "map.doors": (
        5,
        "complete",
        (
            "closed_door_blocks_player",
            "adjacent_walls_not_bypassable",
            "authorised_door_passable",
        ),
    ),
    "map.lifts": (
        5,
        "complete",
        ("player_enters_lift", "player_carried_to_every_level", "player_exits_safely"),
    ),
    "logic.health": (
        6,
        "complete",
        ("scp_survives_100_damage", "custom_health_matches", "lethal_damage_kills"),
    ),
    "logic.warhead": (
        6,
        "complete",
        (
            "wrong_role_denied",
            "wrong_card_denied",
            "out_of_range_denied",
            "authorised_allowed",
        ),
    ),
    "logic.keycards": (
        6,
        "complete",
        (
            "insufficient_clearance_denied",
            "sufficient_clearance_allowed",
            "spoofed_slot_denied",
        ),
    ),
    "logic.items": (
        6,
        "complete",
        ("existing_items_spawned", "pickup_updates_inventory", "item_use_applied_once"),
    ),
    "security.nickname_admin": (
        6,
        "complete",
        (
            "shipped_default_used",
            "admin_nickname_attempted",
            "untrusted_operator_denied",
            "untrusted_scp_admin_denied",
            "console_authority_preserved",
            "protected_state_unchanged",
        ),
    ),
    "security.offline_operators_opt_in": (
        6,
        "complete",
        (
            "legacy_setting_explicitly_enabled",
            "legacy_startup_warning_observed",
            "legacy_setting_restores_operator",
            "shipped_default_not_modified",
        ),
    ),
    "security.admin_valid": (
        6,
        "complete",
        (
            "listed_key_accepted",
            "valid_context_signature_accepted",
            "operator_for_connection_only",
            "disconnect_revokes_grant",
            "new_connection_requires_fresh_proof",
            "no_persistent_operator_entry",
        ),
    ),
    "security.admin_wrong_key": (
        6,
        "complete",
        (
            "unlisted_or_wrong_key_refused",
            "normal_player_retained",
            "no_kick",
            "no_operator_grant",
        ),
    ),
    "security.admin_replay": (
        6,
        "complete",
        (
            "previous_response_replayed",
            "single_use_nonce_refused",
            "normal_player_retained",
            "no_operator_grant",
        ),
    ),
    "security.admin_wrong_address": (
        6,
        "complete",
        (
            "wrong_host_port_context_submitted",
            "unconfigured_address_refused",
            "normal_player_retained",
            "no_operator_grant",
        ),
    ),
    "security.admin_expired": (
        6,
        "complete",
        (
            "expired_challenge_submitted",
            "expired_nonce_refused",
            "normal_player_retained",
            "no_operator_grant",
        ),
    ),
    "security.admin_legacy_client": (
        6,
        "complete",
        (
            "old_client_joins",
            "no_admin_response_sent",
            "normal_player_retained",
            "no_kick",
            "no_operator_grant",
        ),
    ),
    "client.session": (
        7,
        "client",
        (
            "client_started",
            "joined_bundle",
            "disconnect_reported",
            "rejoined_bundle",
            "pack_loaded",
            "pack_visible",
        ),
    ),
    "launcher.auth": (
        8,
        "client",
        (
            "local_profile_created",
            "local_profile_selected",
            "existing_official_install_prepared",
            "microsoft_surface_removed",
            "owner_screen_removed",
            "no_key_material_in_logs",
        ),
    ),
    "launcher.local_profiles": (
        8,
        "client",
        (
            "versioned_local_storage",
            "multiple_profiles",
            "existing_nickname_profiles_imported_without_loss",
            "random_profile_uuids_distinct",
            "profile_uuid_stable_after_rename",
            "rename_server_data_warning",
            "settings_persisted",
            "atomic_write_survives_interruption",
            "history_stored_locally",
            "history_clear_works",
            "history_not_uploaded",
            "private_key_in_os_store_only",
            "public_key_copy_works",
            "no_private_key_in_export_or_command_line",
        ),
    ),
    "launcher.offline_download_denied": (
        8,
        "client",
        (
            "all_launcher_mojang_download_paths_removed",
            "legacy_ui_cli_mcp_entrypoints_exercised",
            "no_microsoft_accounts_surface",
            "no_mojang_bytes_downloaded",
            "missing_local_game_explained",
            "official_launcher_install_instructions_shown",
            "our_client_pack_config_downloads_still_work",
        ),
    ),
    "launcher.download": (
        8,
        "client",
        (
            "download_completed",
            "only_project_assets_downloaded",
            "checksum_verified",
            "client_launched",
        ),
    ),
    "launcher.cancel": (
        8,
        "client",
        ("download_cancelled", "previous_install_valid", "no_partial_file_launched"),
    ),
    "launcher.bad_network": (
        8,
        "client",
        (
            "network_failure_injected",
            "bounded_retries",
            "error_visible",
            "ui_responsive",
        ),
    ),
    "launcher.interrupted": (
        8,
        "client",
        (
            "update_process_interrupted",
            "previous_install_valid",
            "resume_completed",
            "checksum_verified",
        ),
    ),
    "launcher.repair": (
        8,
        "client",
        (
            "file_corrupted",
            "corruption_detected",
            "file_redownloaded",
            "checksum_verified",
        ),
    ),
    "e2e.round": (
        9,
        "client",
        (
            "launcher_started",
            "local_profile_selected",
            "our_client_installed",
            "official_local_game_prepared",
            "profile_settings_applied",
            "client_started_by_launcher",
            "joined_complete_bundle",
            "scp_handshake_accepted",
            "round_active",
            "pack_visible",
            "connection_history_recorded_locally",
        ),
    ),
    "load.two_hours": (
        10,
        "complete",
        (
            "ten_play_bots_connected",
            "no_crash",
            "chunks_exercised",
            "memory_samples_collected",
        ),
    ),
}


def validate_report(report: dict, case: str, nonce: str, hashes: dict) -> None:
    require(report.get("schema_version") == 1, "Driver report schema_version must be 1")
    require(
        report.get("case") == case and report.get("nonce") == nonce,
        "Wrong case or stale/replayed runtime report",
    )
    require(
        report.get("archive_sha256") == hashes,
        "Driver report does not identify the exact tested release assets",
    )
    assertions = report.get("assertions")
    if not isinstance(assertions, dict):
        raise CheckError("Runtime assertions missing")
    expected = set(CASES[case][2])
    require(
        set(assertions) == expected,
        f"Runtime assertion coverage differs: expected {sorted(expected)}",
    )
    require(
        all(value is True for value in assertions.values()),
        f"Failed runtime assertions: {[key for key, value in assertions.items() if value is not True]}",
    )


def evidence_files(report: dict, output: Path) -> dict[str, str]:
    evidence = report.get("evidence")
    if not isinstance(evidence, list) or not evidence:
        raise CheckError("Runtime evidence files are missing")
    result = {}
    for name in evidence:
        require(isinstance(name, str), "Evidence path must be a string")
        relative = safe_name(name)
        path = output / relative
        require(
            path.resolve().is_relative_to(output.resolve()),
            "Evidence path escaped the test output directory",
        )
        require(
            path.is_file() and not path.is_symlink() and path.stat().st_size > 0,
            f"Missing/empty evidence: {name}",
        )
        result[name] = sha256(path)
    return result


def finite_number(value: object, name: str) -> float:
    if (
        not isinstance(value, (int, float))
        or isinstance(value, bool)
        or not math.isfinite(value)
    ):
        raise CheckError(f"Invalid numeric metric: {name}")
    require(value >= 0, f"Negative metric: {name}")
    return float(value)


def validate_load(report: dict, baseline: dict, elapsed: float) -> dict:
    """Validate a full-duration run, sample continuity, memory trend and comparable baseline."""
    require(
        elapsed >= 7200, f"Load driver ran for {elapsed:.2f}s, not the mandatory 7200s"
    )
    require(
        report.get("machine") == baseline.get("machine")
        and bool(report.get("machine")),
        "Load baseline machine/config differs or is absent",
    )
    samples = report.get("samples")
    if not isinstance(samples, list) or len(samples) < 241:
        raise CheckError("Need >=241 load samples at <=30s intervals")
    times, memory = [], []
    for sample in samples:
        times.append(finite_number(sample.get("elapsed_s"), "elapsed_s"))
        memory.append(finite_number(sample.get("rss_bytes"), "rss_bytes"))
        require(memory[-1] > 0, "RSS must be positive")
        require(
            type(sample.get("connected_play_bots")) is int
            and sample["connected_play_bots"] >= 10,
            "Fewer than 10 connected Play-state bots",
        )
        finite_number(sample.get("cpu_percent"), "cpu_percent")
    require(
        times[0] <= 1 and times[-1] >= 7200 and times[-1] <= elapsed + 2,
        "Load samples do not cover the full actual run",
    )
    require(
        all(0 < b - a <= 30.5 for a, b in itertools.pairwise(times)),
        "Load sample gap or unordered timestamps",
    )
    # Ignore ten minutes of warmup. A linear slope and endpoint increase must both pass.
    tail = [(t, m) for t, m in zip(times, memory) if t >= 600]
    require(len(tail) >= 2, "No post-warmup memory samples")
    mt = sum(t for t, _ in tail) / len(tail)
    mm = sum(m for _, m in tail) / len(tail)
    slope = sum((t - mt) * (m - mm) for t, m in tail) / sum(
        (t - mt) ** 2 for t, _ in tail
    )
    mib_per_min = slope * 60 / 1024**2
    require(mib_per_min <= 0.5, f"Steady RSS growth: {mib_per_min:.3f} MiB/min > 0.5")
    require(
        tail[-1][1] - tail[0][1] <= max(32 * 1024**2, tail[0][1] * 0.10),
        "Post-warmup RSS increased by >10% and >32 MiB",
    )
    metrics = report.get("metrics", {})
    before = baseline.get("metrics", {})
    ratios = {}
    for key in ("startup_s", "peak_rss_bytes", "mean_cpu_percent", "chunk_load_p95_ms"):
        old = finite_number(before.get(key), f"baseline.{key}")
        new = finite_number(metrics.get(key), key)
        require(old > 0, f"Baseline {key} must be positive")
        ratios[key] = new / old
        require(
            ratios[key] <= 1.10,
            f"{key} regressed by >10% versus the same-machine baseline",
        )
    return {"rss_slope_mib_per_min": mib_per_min, "baseline_ratios": ratios}


def run_case(
    case: str,
    spec: dict,
    roots: dict[str, Path],
    hashes: dict[str, str],
    output: Path,
    baseline: dict | None = None,
    *,
    accept_eula: bool = False,
) -> dict:
    """The trusted workflow owns driver argv; an archive cannot supply executable test code."""
    _, subject, _ = CASES[case]
    require(subject in roots, f"{subject} archive unavailable")
    output.mkdir(parents=True, exist_ok=False)
    nonce = uuid.uuid4().hex
    report_file = output / "report.json"
    substitutions = {key: str(value.resolve()) for key, value in roots.items()}
    substitutions.update(
        output=str(output.resolve()),
        report=str(report_file.resolve()),
        nonce=nonce,
        case=case,
    )
    command = spec.get("argv")
    if (
        not isinstance(command, list)
        or not command
        or not all(isinstance(arg, str) for arg in command)
    ):
        raise CheckError(f"{case}: configure a real runtime driver argv")
    try:
        command = [arg.format_map(substitutions) for arg in command]
    except (KeyError, ValueError) as error:
        raise CheckError(f"Bad scenario placeholder: {error}") from error
    timeout = spec.get("timeout_s", 300)
    require(
        type(timeout) in (int, float)
        and math.isfinite(timeout)
        and 0 < timeout <= 10800,
        "Invalid driver timeout",
    )
    if case == "load.two_hours":
        require(
            timeout >= 7300,
            "Load scenario timeout must permit 7200 seconds plus shutdown",
        )
        require(baseline is not None, "Same-machine load baseline is missing")
    environment = os.environ.copy()
    for key in ("PYTHONPATH", "CARGO_TARGET_DIR", "RUSTC_WRAPPER", "LD_PRELOAD"):
        environment.pop(key, None)
    environment.update(
        SCP_ACCEPTANCE_CASE=case,
        SCP_ACCEPTANCE_NONCE=nonce,
        SCP_ACCEPTANCE_REPORT=str(report_file.resolve()),
        SCP_ACCEPTANCE_ARCHIVES=json.dumps(hashes, sort_keys=True),
        SCP_ACCEPTANCE_ROOTS=json.dumps(substitutions, sort_keys=True),
        SCP_ACCEPTANCE_EULA="true" if accept_eula else "false",
    )
    start = time.monotonic()
    with (output / "driver.log").open("wb") as log:
        process = start_process(
            command,
            cwd=roots[subject],
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            code = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            stop_tree(process)
            raise CheckError(
                f"{case}: driver timed out after {timeout}s; process tree terminated"
            ) from None
        finally:
            # Also reap children after success: no servers/bots may leak into the next case.
            stop_tree(process)
    elapsed = time.monotonic() - start
    require(code == 0, f"{case}: runtime driver exited {code}; see driver.log")
    require(
        report_file.is_file(), f"{case}: runtime driver did not produce report.json"
    )
    report = json.loads(report_file.read_text(encoding="utf-8"))
    validate_report(report, case, nonce, hashes)
    files = evidence_files(report, output)
    summary = {"elapsed_s": elapsed, "evidence_sha256": files}
    if case == "load.two_hours":
        if baseline is None:
            raise CheckError("Same-machine load baseline is missing")
        summary.update(validate_load(report, baseline, elapsed))
    return summary
