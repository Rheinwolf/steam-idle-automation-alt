"""Only on this branch: why does somebody not see a channel? Changes nothing."""
import os
import discord_desk as d
c = d.Discord(os.environ["DISCORD_BOT_TOKEN"].strip(), d.REPO)
g = c.guild(); gid = g["id"]
ch = {x["id"]: x for x in c("GET", f"/guilds/{gid}/channels")}
roles = {r["id"]: r for r in c("GET", f"/guilds/{gid}/roles")}
o = c("GET", f"/guilds/{gid}/onboarding")
print("mode", o["mode"], "enabled", o["enabled"])
print("default:", [ch[i]["name"] for i in o["default_channel_ids"]])
for p in o["prompts"]:
    for x in p["options"]:
        print(x["title"], [ch[i]["name"] for i in x["channel_ids"]], [roles[i]["name"] for i in x["role_ids"]])
print("everyone:", roles[gid]["permissions"], "view", bool(int(roles[gid]["permissions"]) & d.VIEW))
for x in ch.values():
    if x["type"] == d.NEWS or x["name"] == "community-updates":
        print(x["name"], ch[x["parent_id"]]["name"], [(roles[w["id"]]["name"] if w["type"] == 0 else "bot", w["allow"], w["deny"]) for w in x["permission_overwrites"]])
m = c("GET", f"/guilds/{gid}/members/{g['owner_id']}")
print("owner roles", [roles[i]["name"] for i in m["roles"]], "flags", m["flags"])
print("notices go to", ch[g["public_updates_channel_id"]]["name"], "features", [f for f in g["features"] if "ONBOARD" in f or "GUIDE" in f])
