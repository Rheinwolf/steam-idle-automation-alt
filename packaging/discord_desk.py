"""Looks after the project's Discord server: furnishes it once, then posts every change log.

    python3 packaging/discord_desk.py invite               links: bot as administrator for setup, then as a postman
    python3 packaging/discord_desk.py setup                channels, roles, rules, spam protection (repeatable)
    python3 packaging/discord_desk.py changelog [--last N] post finished versions that are not there yet
    python3 packaging/discord_desk.py changelog --redo     delete the bot's change logs and post all of them again

Needs DISCORD_BOT_TOKEN (a repository secret, never in a log); without the token it does
nothing. ``setup`` needs an administrator (Discord asks for that to switch on a community); after it the second link
takes everything away except reading and posting, which is all the change logs need. The bot is on exactly one server. ``setup`` only adds what is missing and never deletes a channel with
messages in it, so it may run again after somebody rearranged the server by hand.

A version counts as posted if one of the bot's messages in the channel carries its link. Whatever is missing is
posted in ascending order, so a failed run is made up for by the next one.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from release_notes import section  # noqa: E402

REPO = "Rheinwolf/steam-idle-automation"     # fixed: nothing from outside ends up in an address
API = "https://discord.com/api/v10"
ADMINISTRATOR = 1 << 3
VIEW, SEND, HISTORY = 1 << 10, 1 << 11, 1 << 16
PUBLIC_THREADS, PRIVATE_THREADS, SEND_IN_THREADS = 1 << 35, 1 << 36, 1 << 38
EMBED = 1 << 14
POSTMAN = VIEW | SEND | EMBED | HISTORY
WRITING = SEND | PUBLIC_THREADS | PRIVATE_THREADS | SEND_IN_THREADS
TEXT, VOICE, CATEGORY, NEWS, FORUM = 0, 2, 4, 5, 15
SILENT = 1 << 12            # no sound and no push for a message
NO_PREVIEW = 1 << 2
BLUE = 0x3B82F6
ROOM = 3900                 # an embed takes 4096 characters

# name, colour, shown separately
ROLES = (("Tester", 0x22C55E, True), ("Desktop", 0x3B82F6, False), ("Android", 0x84CC16, False), ("iPhone", 0x94A3B8, False))
# category, [(name, kind, who writes, topic)]; who: "all", "bot" or "team" (hidden)
ROOMS = (
    ("📌 Start", (
        ("rules", TEXT, "bot", "Short and binding. · Kurz und verbindlich."),
        ("announcements", NEWS, "bot", "Only the big news. · Nur die wirklich großen Neuigkeiten."),
        ("changelog", NEWS, "bot", "Every version, posted by itself and without a sound."),
        ("changelog-deutsch", NEWS, "bot", "Jede Version auf Deutsch, von selbst und ohne Ton."),
    )),
    ("💬 Talk", (
        ("chat", TEXT, "all", "Anything around Steam and the app, in English."),
        ("chat-deutsch", TEXT, "all", "Alles rund um Steam und die App, auf Deutsch."),
        ("screenshots", TEXT, "all", "Show your hours, ranks and designs. · Zeig deine Stunden, Ränge und Designs."),
    )),
    ("🛠️ Help", (
        ("help", FORUM, "all", "One post per question, German or English. Never post API keys, tokens or passwords. · "
                               "Ein Beitrag pro Frage, Deutsch oder Englisch. Nie API-Keys, Tokens oder Passwörter posten."),
        ("bugs", FORUM, "all", "One post per bug: version, system, what you did, what happened. · "
                               "Ein Beitrag pro Fehler: Version, System, was du getan hast, was passiert ist."),
        ("ideas", FORUM, "all", "One post per idea, vote with 👍. · Ein Beitrag pro Idee, abgestimmt wird mit 👍."),
    )),
    ("🧪 Testing", (
        ("testers", TEXT, "all", "Test versions of the phone app. · Testversionen der Handy-App."),
    )),
    ("🔒 Team", (
        ("team", TEXT, "team", "Notices from Discord and the spam protection."),
    )),
)
TAGS = {"help": ("Desktop", "Android", "iPhone", "Solved"),
        "bugs": ("Desktop", "Android", "iPhone", "Fixed"),
        "ideas": ("Desktop", "Android", "iPhone", "Done")}
LOGS = {"changelog": "", "changelog-deutsch": "docs/i18n/de/"}
# what a fresh server comes with, in English and German
STOCK_TEXT = {"general", "allgemein"}
STOCK_CATEGORIES = {"text channels", "voice channels", "textkanäle", "sprachkanäle"}

RULES = (
    ("📜 Rules", "\n".join((
        "**1. Be kind.** No insults, no hate, nothing sexual.",
        "**2. No spam, no advertising,** no unasked private messages.",
        "**3. Keep your secrets secret.** Never post your Steam API key, tokens, passwords or QR codes. Look through a "
        "log before you share it. Nobody from the team will ever ask for them.",
        "**4. No cheats, hacks, cracks or keys.** Discord does not allow sharing them, and neither do we.",
        "**5. The right place:** questions in *help*, faults in *bugs*, wishes in *ideas*, one post each.",
        "",
        "Steam Idle Automation is a hobby project and has no connection to Valve or Steam. You use it at your own risk.",
        "Every version: https://github.com/{repo}/releases"))),
    ("📜 Regeln", "\n".join((
        "**1. Sei nett.** Keine Beleidigungen, kein Hass, nichts Sexuelles.",
        "**2. Kein Spam, keine Werbung,** keine ungefragten Privatnachrichten.",
        "**3. Geheimes bleibt geheim.** Poste nie deinen Steam-API-Key, Tokens, Passwörter oder QR-Codes. Schau ein "
        "Protokoll durch, bevor du es teilst. Niemand aus dem Team wird dich je danach fragen.",
        "**4. Keine Cheats, Hacks, Cracks oder Keys.** Discord verbietet das Teilen, und wir auch.",
        "**5. Der richtige Ort:** Fragen in *help*, Fehler in *bugs*, Wünsche in *ideas*, je ein Beitrag.",
        "",
        "Steam Idle Automation ist ein Hobbyprojekt und hat keine Verbindung zu Valve oder Steam. Nutzung auf eigene "
        "Gefahr.",
        "Alle Versionen: https://github.com/{repo}/releases"))),
)


class DiscordError(Exception):
    def __init__(self, status: int, text: str):
        super().__init__(f"Discord answered {status}: {text}")
        self.status = status


def http(method: str, url: str, headers: dict, body=None):
    data = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(url, data=data, method=method, headers=headers)
    if data is not None:
        request.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(request, timeout=30) as answer:
        text = answer.read()
    return json.loads(text) if text else None


class Discord:
    """The few calls needed here; waits when Discord asks for it."""

    def __init__(self, token: str, repo: str, send=http, sleep=time.sleep):
        self.repo, self.send, self.sleep = repo, send, sleep
        self.headers = {"Authorization": f"Bot {token}", "User-Agent": f"DiscordBot (https://github.com/{repo}, 1)"}

    def __call__(self, method: str, path: str, body=None):
        for attempt in range(8):
            try:
                return self.send(method, API + path, self.headers, body)
            except urllib.error.HTTPError as error:
                text = error.read().decode("utf-8", "replace")
                if error.code != 429 and error.code < 500:
                    raise DiscordError(error.code, text[:600]) from None
                try:
                    wait = float(json.loads(text)["retry_after"])
                except (ValueError, KeyError, TypeError):
                    wait = 2.0 ** attempt
                self.sleep(min(wait, 60) + 0.3)
            except (urllib.error.URLError, TimeoutError):
                if method == "POST":    # it may have arrived: posting again would show it twice
                    raise
                self.sleep(2.0 ** attempt)
        raise DiscordError(429, f"no answer to {method} {path} after 8 attempts")

    def guild(self, wait: int = 0) -> dict:
        """``wait``: how many minutes somebody has to let the bot in."""
        guilds = self("GET", "/users/@me/guilds")
        for _ in range(wait * 6):
            if guilds:
                break
            self.sleep(10)
            guilds = self("GET", "/users/@me/guilds")
        if len(guilds) != 1:
            raise SystemExit(f"The bot must be on exactly one server, it is on {len(guilds)}. "
                             f"This link brings it there: {self.invite()}")
        return self("GET", f"/guilds/{guilds[0]['id']}")

    def invite(self, permissions: int = ADMINISTRATOR) -> str:
        app = self("GET", "/applications/@me")
        return f"https://discord.com/oauth2/authorize?client_id={app['id']}&scope=bot&permissions={permissions}"

    def messages(self, channel: str) -> list[dict]:
        found, before = [], ""
        while True:
            page = self("GET", f"/channels/{channel}/messages?limit=100{before}")
            found += page
            if len(page) < 100:
                return found
            before = f"&before={page[-1]['id']}"


# ---------------------------------------------------------------- setup

def rights(who: str, guild: str, me: str) -> list[dict]:
    """The bot keeps its place in the read-only channels, also when it is no administrator any more."""
    if who == "all":
        return []
    allow, deny = (0, VIEW) if who == "team" else (VIEW | HISTORY, WRITING)
    return [{"id": guild, "type": 0, "allow": str(allow), "deny": str(deny)},
            {"id": me, "type": 1, "allow": str(POSTMAN), "deny": "0"}]


def optional(what: str, step) -> None:
    """Nice to have: a refusal is reported, and the rest goes on."""
    try:
        step()
        print(f"done: {what}")
    except DiscordError as error:
        print(f"::warning::{what}: {error}")


def furnish(discord: Discord, wait: int = 0) -> None:
    guild = discord.guild(wait)
    gid = guild["id"]
    me = discord("GET", "/users/@me")["id"]
    there = {role["name"] for role in discord("GET", f"/guilds/{gid}/roles")}
    for name, color, apart in ROLES:
        if name not in there:
            discord("POST", f"/guilds/{gid}/roles", {"name": name, "color": color, "hoist": apart, "permissions": "0"})

    channels = discord("GET", f"/guilds/{gid}/channels")
    if not any(c["name"] == "chat" for c in channels):    # the channel every new server comes with
        for channel in channels:
            if channel["type"] == TEXT and channel["name"].lower() in STOCK_TEXT:
                channel.update(discord("PATCH", f"/channels/{channel['id']}", {"name": "chat"}))
                break
    by_name = {c["name"]: c for c in channels if c["type"] not in (CATEGORY, VOICE)}
    categories = {c["name"]: c["id"] for c in channels if c["type"] == CATEGORY}

    def place(category: str, name: str, kind: int, who: str, topic: str) -> None:
        if name in by_name:
            channel = by_name[name]
            if channel.get("parent_id") not in {categories[c] for c, _ in ROOMS if c in categories}:
                channel.update(discord("PATCH", f"/channels/{channel['id']}",
                                       {"parent_id": categories[category], "topic": topic}))
            return
        body = {"name": name, "type": kind, "topic": topic, "parent_id": categories[category],
                "permission_overwrites": rights(who, gid, me)}
        if name in TAGS:
            body["available_tags"] = [{"name": tag} for tag in TAGS[name]]
            body["default_reaction_emoji"] = {"emoji_name": "👍"}
        by_name[name] = discord("POST", f"/guilds/{gid}/channels", body)

    for category, rooms in ROOMS:
        if category not in categories:
            categories[category] = discord("POST", f"/guilds/{gid}/channels", {
                "name": category, "type": CATEGORY, "permission_overwrites": rights(rooms[0][2], gid, me)
                if rooms[0][2] == "team" else []})["id"]
        for name, kind, who, topic in rooms:
            if kind == TEXT:
                place(category, name, kind, who, topic)

    # forums and announcement channels only exist on community servers
    if "COMMUNITY" not in guild["features"]:
        discord("PATCH", f"/guilds/{gid}", {
            "features": [*guild["features"], "COMMUNITY"], "verification_level": max(1, guild["verification_level"]),
            "explicit_content_filter": 2, "default_message_notifications": 1,
            "rules_channel_id": by_name["rules"]["id"], "public_updates_channel_id": by_name["team"]["id"]})
    for category, rooms in ROOMS:
        for name, kind, who, topic in rooms:
            if kind != TEXT:
                place(category, name, kind, who, topic)

    channels = discord("GET", f"/guilds/{gid}/channels")
    order = [name for _, rooms in ROOMS for name, *_ in rooms]
    discord("PATCH", f"/guilds/{gid}/channels", [
        {"id": c["id"], "position": ([k for k, _ in ROOMS] if c["type"] == CATEGORY else order).index(c["name"])}
        for c in channels if c["name"] in (categories if c["type"] == CATEGORY else order) and c["type"] != VOICE
        and (c["type"] != CATEGORY or c["name"] in dict(ROOMS))])
    for channel in channels:
        if channel["type"] == VOICE and channel.get("parent_id") not in {categories[c] for c, _ in ROOMS}:
            discord("PATCH", f"/channels/{channel['id']}", {"parent_id": categories["💬 Talk"]})
            channel["parent_id"] = categories["💬 Talk"]
    for channel in channels:
        if (channel["type"] == CATEGORY and channel["name"].lower() in STOCK_CATEGORIES
                and not any(c.get("parent_id") == channel["id"] for c in discord("GET", f"/guilds/{gid}/channels"))):
            discord("DELETE", f"/channels/{channel['id']}")

    post_rules(discord, by_name["rules"]["id"], me)
    team = by_name["team"]["id"]
    optional("spam protection", lambda: protect(discord, gid, team))
    optional("welcome screen", lambda: discord("PATCH", f"/guilds/{gid}/welcome-screen", {
        "enabled": True, "description": "Steam Idle Automation: help, ideas and every new version. Deutsch & English.",
        "welcome_channels": [{"channel_id": by_name[name]["id"], "description": text, "emoji_name": emoji}
                             for name, text, emoji in (("rules", "Rules · Regeln", "📜"), ("chat", "Say hello", "👋"),
                                                       ("chat-deutsch", "Sag hallo", "🥨"), ("help", "Help · Hilfe", "🛟"),
                                                       ("changelog", "What is new · Neuigkeiten", "🚀"))]}))
    if not guild.get("icon"):
        icon = base64.b64encode((ROOT / "assets" / "icon.png").read_bytes()).decode("ascii")
        optional("server icon", lambda: discord("PATCH", f"/guilds/{gid}", {"icon": f"data:image/png;base64,{icon}"}))
    invites = [i for i in discord("GET", f"/channels/{by_name['rules']['id']}/invites") if i.get("max_age") == 0]
    code = (invites or [discord("POST", f"/channels/{by_name['rules']['id']}/invites", {"max_age": 0, "max_uses": 0})])[0]
    print(f"Now make the bot a postman: {discord.invite(POSTMAN)}")
    print(f"Server ready: https://discord.gg/{code['code']}")


def post_rules(discord: Discord, channel: str, me: str) -> None:
    body = {"embeds": [{"title": title, "description": text.format(repo=discord.repo), "color": BLUE}
                       for title, text in RULES], "allowed_mentions": {"parse": []}}
    mine = [m for m in discord.messages(channel) if m["author"]["id"] == me and m["embeds"]]
    if mine:
        discord("PATCH", f"/channels/{channel}/messages/{mine[-1]['id']}", body)
    else:
        discord("POST", f"/channels/{channel}/messages", body)


def protect(discord: Discord, gid: str, team: str) -> None:
    """AutoMod: Discord itself blocks these, day and night."""
    alert = [{"type": 1, "metadata": {}}, {"type": 2, "metadata": {"channel_id": team}}]
    rules = (
        {"name": "Spam", "trigger_type": 3},
        {"name": "Mention spam", "trigger_type": 5, "trigger_metadata": {"mention_total_limit": 5}},
        {"name": "Slurs and sexual content", "trigger_type": 4, "trigger_metadata": {"presets": [2, 3]}})
    there = {rule["trigger_type"] for rule in discord("GET", f"/guilds/{gid}/auto-moderation/rules")}
    for rule in rules:
        if rule["trigger_type"] not in there:
            discord("POST", f"/guilds/{gid}/auto-moderation/rules",
                    {**rule, "event_type": 1, "enabled": True, "actions": alert})


# ---------------------------------------------------------------- change logs

def number(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def finished_versions(repo: str, token: str = "", send=http) -> list[str]:
    """Versions whose release is finished (no pre-release), ascending."""
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "discord-desk"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    found, page = [], 1
    while True:
        releases = send("GET", f"https://api.github.com/repos/{repo}/releases?per_page=100&page={page}", headers)
        found += [r["tag_name"][1:] for r in releases
                  if not r["draft"] and not r["prerelease"] and re.fullmatch(r"v\d+\.\d+\.\d+", r["tag_name"])]
        if len(releases) < 100:
            return sorted(found, key=number)
        page += 1


def news(version: str, folder: str, repo: str, root: Path = ROOT) -> tuple[str, str]:
    """(headline, text) of a version. Tests are left out, and so is everything about cheats (Discord's rule 24)."""
    parts = []
    for name, label in (("CHANGELOG.md", ""), ("CHANGELOG-Python.md", "🖥️ Desktop"), ("CHANGELOG-Mobile.md", "📱 Android + iPhone")):
        path = root / folder / name
        lines = [line for line in section(path.read_text(encoding="utf-8"), version).splitlines()
                 if line.startswith(("### ", "- ", "  ")) and not line.startswith("- **Tests:**")
                 and "cheat" not in line.lower()] if path.exists() else []
        if any(not line.startswith("### ") for line in lines):
            parts.append((label, lines))
    headline = ""
    if parts and parts[0][1][0].startswith("### "):
        headline = re.sub(r"^### (?:[^–]{1,20} – )?", "", parts[0][1].pop(0))
    text = "\n\n".join("\n".join(([f"**{label}**"] if label else []) + lines) for label, lines in parts)
    # links inside the repository
    base = f"https://github.com/{repo}/blob/main/{folder}"
    return headline, re.sub(r"\]\((?!https?://)([^)]+)\)", lambda m: f"]({base}{m.group(1)})", text)


def pieces(text: str, room: int = ROOM) -> list[str]:
    """Cut between lines so that every piece fits; a single line that is too long is cut hard."""
    found = [""]
    for line in text.split("\n"):
        while len(line) > room:
            found.append(line[:room])
            line = line[room:]
        if len(found[-1]) + len(line) + 1 > room:
            found.append("")
        found[-1] += ("\n" if found[-1] else "") + line
    return [piece.strip("\n") for piece in found if piece.strip()]


def embeds(version: str, folder: str, repo: str, root: Path = ROOT) -> list[dict]:
    headline, text = news(version, folder, repo, root)
    url = f"https://github.com/{repo}/releases/tag/v{version}"
    title = f"v{version}" + (f" – {headline}" if headline else "")
    if len(title) > 256:
        title = title[:255] + "…"
    nothing = "Kleinigkeiten unter der Haube." if folder else "Small things under the hood."
    parts = pieces(text) or [nothing]
    return [{"title": title if i == 0 else f"v{version} ({i + 1}/{len(parts)})", "url": url, "description": part,
             "color": BLUE} for i, part in enumerate(parts)]


def post_logs(discord: Discord, versions: list[str], last: int = 0, redo: bool = False, root: Path = ROOT) -> int:
    """How many versions were posted. An empty channel gets the newest ``last`` (0 = all); after that whatever is
    newer than the oldest one there."""
    gid, me = discord.guild()["id"], discord("GET", "/users/@me")["id"]
    channels = {c["name"]: c["id"] for c in discord("GET", f"/guilds/{gid}/channels")}
    total = 0
    for name, folder in LOGS.items():
        if name not in channels:
            print(f"::notice::no channel {name}, run setup first")
            continue
        there, seen = {}, {}
        for message in discord.messages(channels[name]):
            match = message["author"]["id"] == me and message["embeds"] and re.search(
                r"/releases/tag/v(\d+\.\d+\.\d+)$", message["embeds"][0].get("url") or "")
            if match and redo:
                discord("DELETE", f"/channels/{channels[name]}/messages/{message['id']}")
            elif match:
                there[match.group(1)] = message["id"]
                title = message["embeds"][0]["title"]
                if title in seen:    # two releases finished in the same moment and both posted it: the later one goes
                    twice = seen[title]
                    optional(f"took away a second {title}",
                             lambda: discord("DELETE", f"/channels/{channels[name]}/messages/{twice}"))
                seen[title] = message["id"]
        if there:
            oldest = min(map(number, there))
            missing = [v for v in versions if v not in there and number(v) > oldest]
        else:
            missing = versions[-last:]
        # the log of a version that is not in this checkout yet waits for the next run
        known = (root / folder / "CHANGELOG-Python.md").read_text(encoding="utf-8") + (
            root / folder / "CHANGELOG.md").read_text(encoding="utf-8")
        for version in sorted(missing, key=number):
            if f"## [{version}]" not in known:
                print(f"::notice::{name}: no change log for v{version}")
                continue
            for embed in embeds(version, folder, discord.repo, root):
                discord("POST", f"/channels/{channels[name]}/messages",
                        {"embeds": [embed], "flags": SILENT, "allowed_mentions": {"parse": []}})
            total += 1
            print(f"{name}: v{version}")
    return total


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Looks after the project's Discord server.")
    parser.add_argument("job", choices=("invite", "setup", "changelog"))
    parser.add_argument("--last", type=int, default=0, help="only the newest N versions if the channel is empty")
    parser.add_argument("--wait", type=int, default=0, help="setup: minutes to wait until the bot is on the server")
    parser.add_argument("--redo", action="store_true", help="delete the bot's change logs and post them again")
    args = parser.parse_args(argv)
    token = os.environ.get("DISCORD_BOT_TOKEN", "").strip()
    if not token:
        print("::notice::no secret DISCORD_BOT_TOKEN, nothing to do")
        return 0
    discord = Discord(token, REPO)
    if args.job == "invite":
        print(f"Bring the bot onto the server, for setup: {discord.invite()}")
        print(f"After setup, make it a postman: {discord.invite(POSTMAN)}")
    elif args.job == "setup":
        furnish(discord, max(0, args.wait))
    else:
        post_logs(discord, finished_versions(REPO, os.environ.get("GH_TOKEN", "")), max(0, args.last), args.redo)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
