"""The Discord server is furnished once and gets every change log exactly once (packaging/discord_desk.py)."""
import io
import re
import sys
import tempfile
import unittest
import urllib.error
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "packaging"))
import discord_desk as desk  # noqa: E402


class FakeServer:
    """A fresh server in memory; refuses what the real one refuses."""

    def __init__(self):
        self.count = 100
        self.guild = {"id": "1", "features": [], "verification_level": 0, "icon": None}
        self.roles = [{"id": "1", "name": "@everyone"}]
        self.channels = [{"id": "10", "name": "Textkanäle", "type": 4}, {"id": "11", "name": "Sprachkanäle", "type": 4},
                         {"id": "12", "name": "allgemein", "type": 0, "parent_id": "10"},
                         {"id": "13", "name": "Allgemein", "type": 2, "parent_id": "11"}]
        self.posts, self.automod, self.invites, self.calls = {}, [], [], []

    def new(self, body):
        self.count += 1
        return {"id": str(self.count), **body}

    def __call__(self, method, url, headers, body=None):
        path = url.removeprefix(desk.API)
        self.calls.append((method, path))
        plain = path.split("?")[0]
        if plain == "/users/@me/guilds":
            return [{"id": "1"}]
        if plain == "/users/@me":
            return {"id": "99"}
        if plain == "/applications/@me":
            return {"id": "77"}
        if plain == "/guilds/1":
            if method == "PATCH":
                if "features" in body:
                    ids = {c["id"] for c in self.channels}
                    assert body["rules_channel_id"] in ids and body["public_updates_channel_id"] in ids
                    assert body["verification_level"] >= 1 and body["explicit_content_filter"] == 2
                self.guild.update(body)
            return dict(self.guild)
        if plain == "/guilds/1/welcome-screen":
            assert len(body["welcome_channels"]) <= 5
            return body
        for part, store in (("roles", self.roles), ("auto-moderation/rules", self.automod), ("channels", self.channels)):
            if plain == f"/guilds/1/{part}":
                if method == "GET":
                    return [dict(x) for x in store]
                if method == "PATCH":
                    for change in body:
                        next(c for c in store if c["id"] == change["id"]).update(change)
                    return None
                if part == "channels" and body["type"] in (desk.NEWS, desk.FORUM):
                    assert "COMMUNITY" in self.guild["features"], "only on community servers"
                store.append(self.new(body))
                return dict(store[-1])
        channel, rest = re.fullmatch(r"/channels/(\d+)(.*)", plain).groups()
        if rest == "":
            item = next(c for c in self.channels if c["id"] == channel)
            if method == "DELETE":
                self.channels.remove(item)
                return None
            item.update(body)
            return dict(item)
        if rest == "/invites":
            if method == "GET":
                return self.invites
            self.invites.append({"code": "abc", **body})
            return self.invites[-1]
        posts = self.posts.setdefault(channel, [])
        if rest == "/messages" and method == "GET":
            before = re.search(r"before=(\d+)", path)
            older = [p for p in posts if not before or int(p["id"]) < int(before.group(1))]
            return older[::-1][:100]
        if rest == "/messages":
            for embed in body["embeds"]:
                assert len(embed["title"]) <= 256 and 0 < len(embed["description"]) <= 4096
            assert sum(len(e["title"]) + len(e["description"]) for e in body["embeds"]) <= 6000
            assert body["allowed_mentions"] == {"parse": []}
            posts.append(self.new({**body, "author": {"id": "99"}}))
            return posts[-1]
        post = next(p for p in posts if p["id"] == rest.rsplit("/", 1)[1])
        if method == "DELETE":
            posts.remove(post)
        else:
            post.update(body)
        return None

    def titles(self, name):
        channel = next(c["id"] for c in self.channels if c["name"] == name)
        return [p["embeds"][0]["title"] for p in self.posts.get(channel, [])]


class DiscordDeskTest(unittest.TestCase):
    def setUp(self):
        self.server = FakeServer()
        self.discord = desk.Discord("secret", "o/r", send=self.server, sleep=lambda s: None)

    def quiet(self, job, *args, **more):
        out = io.StringIO()
        with redirect_stdout(out):
            result = job(self.discord, *args, **more)
        self.assertNotIn("::warning::", out.getvalue())
        self.assertNotIn("secret", out.getvalue())
        return result

    def test_furnishing_a_fresh_server(self):
        self.quiet(desk.furnish)
        names = [c["name"] for c in self.server.channels]
        for _, rooms in desk.ROOMS:
            for name, *_ in rooms:
                self.assertEqual(names.count(name), 1, name)
        for gone in ("allgemein", "Textkanäle", "Sprachkanäle"):
            self.assertNotIn(gone, names)
        self.assertIn("Allgemein", names)    # the voice channel stays
        rooms = {c["name"]: c for c in self.server.channels}
        self.assertTrue(int(rooms["changelog"]["permission_overwrites"][0]["deny"]) & desk.SEND)
        mine = rooms["changelog"]["permission_overwrites"][1]
        self.assertEqual((mine["id"], mine["type"], int(mine["allow"])), ("99", 1, desk.POSTMAN))
        self.assertTrue(int(rooms["team"]["permission_overwrites"][0]["deny"]) & desk.VIEW)
        self.assertEqual({r["trigger_type"] for r in self.server.automod}, {3, 4, 5})

    def test_waits_until_the_bot_is_let_in(self):
        answers, waits = [[], [], [{"id": "1"}], {"id": "1"}], []
        discord = desk.Discord("t", "o/r", send=lambda *a: answers.pop(0), sleep=waits.append)
        self.assertEqual(discord.guild(wait=1), {"id": "1"})
        self.assertEqual(waits, [10, 10])

    def test_after_setup_only_reading_and_posting(self):
        self.assertTrue(self.discord.invite().endswith("client_id=77&scope=bot&permissions=8"))
        self.assertTrue(self.discord.invite(desk.POSTMAN).endswith("&permissions=84992"))

    def test_furnishing_twice_changes_nothing(self):
        self.quiet(desk.furnish)
        names = sorted(c["name"] for c in self.server.channels)
        self.server.calls.clear()
        self.quiet(desk.furnish)
        self.assertEqual(sorted(c["name"] for c in self.server.channels), names)
        self.assertFalse([c for c in self.server.calls if c[0] in ("POST", "DELETE")])
        self.assertEqual(len(self.server.titles("rules")), 1)

    def test_every_version_once_and_in_order(self):
        self.quiet(desk.furnish)
        versions = ["5.3.8", "5.3.9", "5.4.0", "5.4.1", "5.4.2"]
        self.quiet(desk.post_logs, versions[:3], last=2)
        self.assertEqual([t.split(" – ")[0] for t in self.server.titles("changelog")], ["v5.3.9", "v5.4.0"])
        self.assertEqual(self.quiet(desk.post_logs, versions[:3], last=2), 0)
        self.quiet(desk.post_logs, versions, last=2)
        for name in desk.LOGS:
            self.assertEqual([t.split(" – ")[0] for t in self.server.titles(name)],
                             ["v5.3.9", "v5.4.0", "v5.4.1", "v5.4.2"])
        self.assertIn("Sammelkarten", self.server.titles("changelog-deutsch")[-1])
        self.quiet(desk.post_logs, versions, redo=True)
        self.assertEqual(len(self.server.titles("changelog")), 5)

    def test_posted_twice_by_two_runs(self):
        self.quiet(desk.furnish)
        self.quiet(desk.post_logs, ["5.4.0", "5.4.1"])
        channel = next(c["id"] for c in self.server.channels if c["name"] == "changelog")
        first = [p["id"] for p in self.server.posts[channel]]
        self.server.posts[channel].append(self.server.new(
            {k: v for k, v in self.server.posts[channel][-1].items() if k != "id"}))
        self.assertEqual(self.quiet(desk.post_logs, ["5.4.0", "5.4.1"]), 0)
        self.assertEqual([p["id"] for p in self.server.posts[channel]], first)

    def test_every_change_log_of_the_project_fits(self):
        text = "".join((ROOT / n).read_text(encoding="utf-8") for n in ("CHANGELOG.md", "CHANGELOG-Python.md", "CHANGELOG-Mobile.md"))
        versions = set(re.findall(r"^## \[(\d+\.\d+\.\d+)\]", text, re.M))
        self.assertGreater(len(versions), 200)
        for version in versions:
            for folder in desk.LOGS.values():
                for embed in desk.embeds(version, folder, "o/r"):
                    self.assertLessEqual(len(embed["title"]), 256)
                    self.assertTrue(0 < len(embed["description"]) <= 4096, version)
                    self.assertNotIn("cheat", (embed["title"] + embed["description"]).lower())
                    self.assertNotIn("**Tests:**", embed["description"])

    def test_long_texts_are_cut_between_lines(self):
        parts = desk.pieces("\n".join(["a" * 60] * 10 + ["b" * 250]), 200)
        self.assertTrue(all(len(p) <= 200 for p in parts))
        self.assertEqual("".join(parts).replace("\n", ""), "a" * 600 + "b" * 250)

    def test_links_inside_the_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "CHANGELOG.md").write_text("## [1.2.3] – x\n\n### Added – Thing\n- **A:** [b](docs/b.md)\n", "utf-8")
            self.assertEqual(desk.news("1.2.3", "", "o/r", Path(tmp)),
                             ("Thing", "- **A:** [b](https://github.com/o/r/blob/main/docs/b.md)"))

    def test_waits_when_discord_says_so(self):
        waits, answers = [], [urllib.error.HTTPError("u", 429, "", {}, io.BytesIO(b'{"retry_after": 3}')), {"ok": 1}]

        def send(*_):
            answer = answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer

        self.assertEqual(desk.Discord("t", "o/r", send=send, sleep=waits.append)("GET", "/x"), {"ok": 1})
        self.assertEqual(waits, [3.3])

    def test_pre_releases_wait(self):
        releases = [{"tag_name": t, "draft": False, "prerelease": p} for t, p in
                    (("v10.0.0", False), ("v9.9.9", False), ("v10.0.1", True), ("last-flutter-pc-app", False))]
        self.assertEqual(desk.finished_versions("o/r", send=lambda *a: releases), ["9.9.9", "10.0.0"])

    def test_without_the_secret_nothing_happens(self):
        with mock.patch.dict("os.environ", {"GITHUB_REPOSITORY": "o/r", "DISCORD_BOT_TOKEN": ""}), \
                mock.patch.object(desk, "http", side_effect=AssertionError), redirect_stdout(io.StringIO()):
            self.assertEqual(desk.main(["changelog"]), 0)

    def test_release_posts_after_publishing(self):
        text = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
        job = text.split("\n  discord:\n")[1].split("\n  build-linux:\n")[0]
        self.assertIn("needs: [release, publish]", job)
        self.assertIn("continue-on-error: true", job)
        self.assertIn("discord_desk.py changelog", job)
        self.assertNotIn("discord", re.search(r"\n  deploy:\n    needs: (.*)", text).group(1))


if __name__ == "__main__":
    unittest.main()
