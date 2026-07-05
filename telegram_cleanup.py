import argparse
import asyncio
import getpass
import os
import re
from dataclasses import dataclass

from dotenv import load_dotenv
from telethon import TelegramClient
from telethon.errors import FloodWaitError


SESSION_NAME = "telegram_cleanup"
CONFIRM_TEXT = "DELETE ALL TELEGRAM CHATS"


@dataclass
class DialogItem:
    dialog: object
    entity_id: int | None
    title: str
    kind: str
    should_delete: bool
    reason: str = ""


@dataclass
class DeleteResult:
    item: DialogItem
    ok: bool
    error: str = ""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Safely list, dry-run, or delete Telegram dialogs from your own account."
    )
    parser.add_argument(
        "--scope",
        choices=["all", "private", "groups", "channels"],
        default="all",
        help="Which dialogs to target. Default: all.",
    )
    parser.add_argument(
        "--delete",
        action="store_true",
        help="Actually delete targeted dialogs. Without this, the script only dry-runs.",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Skip the final confirmation prompt. Only works together with --delete.",
    )
    parser.add_argument(
        "--revoke-private",
        action="store_true",
        help="For private chats, also delete history for the other person when Telegram allows it.",
    )
    parser.add_argument(
        "--include-saved",
        action="store_true",
        help="Include Saved Messages. Default: skipped.",
    )
    parser.add_argument(
        "--include-owned",
        action="store_true",
        help="Also target groups/channels you created. Default: owned groups/channels are skipped.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Only inspect the first N dialogs. Useful for testing.",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=1.0,
        help="Delay in seconds between delete requests. Default: 1.0.",
    )
    parser.add_argument(
        "--passes",
        type=int,
        default=3,
        help="How many delete/leave passes to run. Default: 3.",
    )
    return parser.parse_args()


def get_credentials() -> tuple[int, str]:
    load_dotenv()

    api_id_raw = os.getenv("TELEGRAM_API_ID") or input("App api_id: ").strip()
    api_hash = os.getenv("TELEGRAM_API_HASH") or getpass.getpass("App api_hash: ").strip()

    if not api_id_raw.isdigit():
        raise ValueError("App api_id harus angka.")
    if not api_hash:
        raise ValueError("App api_hash tidak boleh kosong.")

    return int(api_id_raw), api_hash


def get_phone() -> str:
    phone = os.getenv("TELEGRAM_PHONE", "").strip()
    if phone:
        return phone

    while True:
        phone = input("Nomor Telegram kamu, contoh +6281234567890: ").strip()
        if re.fullmatch(r"\+\d{8,15}", phone):
            return phone
        print("Format salah. Pakai format internasional, contoh: +6281234567890")


def get_login_code() -> str:
    return input("Kode login dari Telegram: ").strip().replace(" ", "")


def get_2fa_password() -> str:
    return getpass.getpass("Password 2FA Telegram jika diminta: ")


def dialog_kind(dialog: object) -> str:
    if getattr(dialog, "is_user", False):
        return "private"
    if getattr(dialog, "is_group", False):
        return "group"
    if getattr(dialog, "is_channel", False):
        return "channel"
    return "other"


def is_owned_group_or_channel(dialog: object) -> bool:
    entity = dialog.entity
    if not (getattr(dialog, "is_group", False) or getattr(dialog, "is_channel", False)):
        return False
    return bool(getattr(entity, "creator", False))


def action_for(item: DialogItem, revoke_private: bool) -> str:
    if item.kind == "private":
        return "delete private chat for both sides" if revoke_private else "delete private chat"
    if item.kind in {"group", "channel"}:
        return "leave and remove dialog"
    return "remove dialog"


def dialog_entity_id(dialog: object) -> int | None:
    entity = getattr(dialog, "entity", None)
    return getattr(entity, "id", None)


def should_target(
    dialog: object, scope: str, include_saved: bool, include_owned: bool
) -> tuple[bool, str]:
    entity = dialog.entity
    kind = dialog_kind(dialog)

    if getattr(entity, "is_self", False) and not include_saved:
        return False, "Saved Messages skipped"

    if is_owned_group_or_channel(dialog) and not include_owned:
        return False, "owned group/channel skipped"

    if scope == "all":
        return True, ""
    if scope == "private":
        return kind == "private", "not a private chat"
    if scope == "groups":
        return kind == "group", "not a group"
    if scope == "channels":
        return kind == "channel", "not a channel"

    return False, "unknown scope"


async def collect_dialogs(client: TelegramClient, args: argparse.Namespace) -> list[DialogItem]:
    items: list[DialogItem] = []

    async for dialog in client.iter_dialogs(limit=args.limit):
        title = dialog.name or "(no title)"
        kind = dialog_kind(dialog)
        selected, reason = should_target(
            dialog, args.scope, args.include_saved, args.include_owned
        )
        items.append(
            DialogItem(
                dialog=dialog,
                entity_id=dialog_entity_id(dialog),
                title=title,
                kind=kind,
                should_delete=selected,
                reason=reason,
            )
        )

    return items


def targeted_items(items: list[DialogItem]) -> list[DialogItem]:
    return [item for item in items if item.should_delete]


def print_plan(items: list[DialogItem], delete: bool, revoke_private: bool) -> None:
    targeted = targeted_items(items)
    skipped = [item for item in items if not item.should_delete]

    mode = "DELETE" if delete else "DRY-RUN"
    print(f"\nMode: {mode}")
    print(f"Targeted dialogs: {len(targeted)}")
    print(f"Skipped dialogs: {len(skipped)}")

    for index, item in enumerate(targeted, start=1):
        action = action_for(item, revoke_private)
        print(f"{index:>4}. [{item.kind}] {item.title} -> {action}")

    if skipped:
        print("\nSkipped:")
        for item in skipped:
            print(f"   - [{item.kind}] {item.title} ({item.reason})")


def confirm_delete() -> None:
    print("\nPERINGATAN: penghapusan ini permanen.")
    print("Private chat bisa dihapus dari sisi kamu, dan dengan --revoke-private")
    print("Telegram dapat menghapus dari kedua sisi jika diizinkan.")
    print("Untuk group/channel, Telegram bisa membuat kamu leave dari dialog tersebut.")
    typed = input(f'\nKetik "{CONFIRM_TEXT}" untuk lanjut: ').strip()
    if typed != CONFIRM_TEXT:
        raise SystemExit("Dibatalkan: teks konfirmasi tidak cocok.")


async def delete_dialogs(
    client: TelegramClient, items: list[DialogItem], revoke_private: bool, delay: float
) -> list[DeleteResult]:
    targeted = targeted_items(items)
    results: list[DeleteResult] = []

    for index, item in enumerate(targeted, start=1):
        revoke = revoke_private and item.kind == "private"
        action = action_for(item, revoke_private)
        print(f"[{index}/{len(targeted)}] {action}: [{item.kind}] {item.title}")

        while True:
            try:
                await client.delete_dialog(item.dialog.entity, revoke=revoke)
                results.append(DeleteResult(item=item, ok=True))
                break
            except FloodWaitError as error:
                wait_for = int(error.seconds) + 1
                print(f"Flood wait dari Telegram: tunggu {wait_for} detik...")
                await asyncio.sleep(wait_for)
            except Exception as error:
                message = f"{type(error).__name__}: {error}"
                print(f"FAILED: [{item.kind}] {item.title} -> {message}")
                results.append(DeleteResult(item=item, ok=False, error=message))
                break

        if delay > 0:
            await asyncio.sleep(delay)

    return results


def same_target(left: DialogItem, right: DialogItem) -> bool:
    return (
        left.entity_id is not None
        and right.entity_id is not None
        and left.entity_id == right.entity_id
        and left.kind == right.kind
    )


async def delete_in_passes(
    client: TelegramClient,
    args: argparse.Namespace,
) -> tuple[list[DeleteResult], list[DialogItem]]:
    all_results: list[DeleteResult] = []
    previous_targets: list[DialogItem] = []
    remaining_targets: list[DialogItem] = []

    for pass_number in range(1, max(args.passes, 1) + 1):
        print(f"\nPass {pass_number}/{max(args.passes, 1)}: cek dialog Telegram...")
        items = await collect_dialogs(client, args)
        current_targets = targeted_items(items)

        if pass_number == 1:
            print_plan(items, args.delete, args.revoke_private)
        else:
            print(f"Target tersisa: {len(current_targets)}")
            for index, item in enumerate(current_targets, start=1):
                print(f"{index:>4}. [{item.kind}] {item.title} -> {action_for(item, args.revoke_private)}")

        if not current_targets:
            remaining_targets = []
            break

        if pass_number > 1 and len(current_targets) == len(previous_targets):
            unchanged = all(
                any(same_target(current, previous) for previous in previous_targets)
                for current in current_targets
            )
            if unchanged:
                remaining_targets = current_targets
                print("Target tidak berubah dari pass sebelumnya; berhenti agar tidak loop terus.")
                break

        pass_results = await delete_dialogs(
            client, current_targets, args.revoke_private, args.delay
        )
        all_results.extend(pass_results)
        previous_targets = current_targets
        await asyncio.sleep(2)
        remaining_targets = current_targets

    final_items = await collect_dialogs(client, args)
    remaining_targets = targeted_items(final_items)
    return all_results, remaining_targets


async def verify_remaining(
    client: TelegramClient, deleted: list[DeleteResult]
) -> list[DialogItem]:
    expected_removed = {
        result.item.entity_id
        for result in deleted
        if result.ok and result.item.entity_id is not None
    }
    if not expected_removed:
        return []

    remaining: list[DialogItem] = []
    async for dialog in client.iter_dialogs():
        entity_id = dialog_entity_id(dialog)
        if entity_id in expected_removed:
            remaining.append(
                DialogItem(
                    dialog=dialog,
                    entity_id=entity_id,
                    title=dialog.name or "(no title)",
                    kind=dialog_kind(dialog),
                    should_delete=True,
                )
            )

    return remaining


def print_results(results: list[DeleteResult], remaining: list[DialogItem]) -> None:
    ok = [result for result in results if result.ok]
    failed = [result for result in results if not result.ok]

    print("\nRingkasan eksekusi:")
    print(f"  Berhasil dikirim ke Telegram: {len(ok)}")
    print(f"  Gagal: {len(failed)}")
    print(f"  Masih terlihat setelah cek ulang: {len(remaining)}")

    if failed:
        print("\nGagal:")
        for result in failed:
            print(f"   - [{result.item.kind}] {result.item.title}: {result.error}")

    if remaining:
        print("\nMasih terlihat:")
        for item in remaining:
            print(f"   - [{item.kind}] {item.title}")


async def main() -> None:
    args = parse_args()
    if args.yes and not args.delete:
        raise SystemExit("--yes hanya bisa dipakai bersama --delete.")

    api_id, api_hash = get_credentials()

    async with TelegramClient(SESSION_NAME, api_id, api_hash) as client:
        if not await client.is_user_authorized():
            print("Login Telegram diperlukan satu kali.")
            print("Kode biasanya masuk ke aplikasi Telegram, bukan SMS.")
            await client.start(
                phone=get_phone,
                code_callback=get_login_code,
                password=get_2fa_password,
            )

        me = await client.get_me()
        print(f"Login sebagai: {getattr(me, 'first_name', '')} (@{getattr(me, 'username', None)})")

        if not args.delete:
            items = await collect_dialogs(client, args)
            print_plan(items, args.delete, args.revoke_private)
            print("\nBelum ada yang dihapus. Jalankan lagi dengan --delete untuk menghapus.")
            return

        if not args.yes:
            items = await collect_dialogs(client, args)
            print_plan(items, args.delete, args.revoke_private)
            confirm_delete()
        results, remaining_targets = await delete_in_passes(client, args)
        remaining = await verify_remaining(client, results)
        if remaining_targets:
            print("\nTarget yang masih tersisa menurut daftar dialog terbaru:")
            for item in remaining_targets:
                print(f"   - [{item.kind}] {item.title}")
        print_results(results, remaining)
        print("\nSelesai.")


if __name__ == "__main__":
    asyncio.run(main())
