"""Only on this branch: the questions on joining again, without the channels that not everybody may see."""
import os, sys
sys.path.insert(0, "packaging")
import discord_desk as desk

discord = desk.Discord(os.environ["DISCORD_BOT_TOKEN"].strip(), desk.REPO)
gid = discord.guild()["id"]
channels = discord("GET", f"/guilds/{gid}/channels")
base = next(int(r["permissions"]) for r in discord("GET", f"/guilds/{gid}/roles") if r["id"] == gid)
names = {c["id"]: c["name"] for c in channels}
print("everyone may see channels:", bool(base & desk.VIEW))


def seen(channel):
    own = next((o for o in channel.get("permission_overwrites", ()) if o["id"] == gid), {"allow": 0, "deny": 0})
    return bool((base & ~int(own["deny"]) | int(own["allow"])) & desk.VIEW)


places = {}
for category, rooms in desk.ROOMS:
    for room in rooms:
        channel = next(c for c in channels if names.get(c.get("parent_id")) == category and desk.same(c["name"]) == desk.same(room[0]))
        if not seen(channel):
            print("not for everybody:", category, room[0])
            if category == desk.MAIN:
                continue
        places[category, room[0]] = channel["id"]
if sum(category == desk.MAIN for category, _ in places) < 7:
    raise SystemExit("fewer than seven channels for everybody, nothing changed")
desk.welcome(discord, gid, places)
desk.check(discord)
