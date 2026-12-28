"""Once: puts v0.0.1, v0.8.7 and v0.8.8 into the change logs, where they belong. A second run changes nothing.

v0.0.1 was only the README. v0.8.7 brought the wiki, v0.8.8 took it back because it came too early, and v0.9.0 brought it again
with the same text. python3 packaging/backfill_logs.py [folder of the project]"""
import re
import sys
from pathlib import Path

DAY = "2026-12-19"
TEXTS = {   # v0.0.1 | headline of v0.8.8 | lead | text
    "": ("Initial commit: the repository with its README.", "Wiki taken back for now", "Came too early:",
         "the wiki from v0.8.7 is out again for the moment, so that v0.8.9 can come first. It returns complete in v0.9.0."),
    "de": ("Erster Commit: das Repository mit seiner README.", "Wiki vorerst zurückgenommen", "Kam zu früh:",
           "Das Wiki aus v0.8.7 ist vorübergehend wieder draußen, damit v0.8.9 zuerst kommen kann. In v0.9.0 kehrt es vollständig zurück."),
    "fr": ("Premier commit : le dépôt avec son README.", "Wiki retiré pour l'instant", "Arrivé trop tôt :",
           "le wiki de la v0.8.7 est provisoirement retiré pour que la v0.8.9 puisse passer d'abord. Il revient au complet dans la v0.9.0."),
    "es": ("Primer commit: el repositorio con su README.", "Wiki retirado por ahora", "Llegó demasiado pronto:",
           "el wiki de la v0.8.7 se retira por el momento para que la v0.8.9 pueda salir antes. Vuelve completo en la v0.9.0."),
    "it": ("Primo commit: il repository con il suo README.", "Wiki ritirato per ora", "Arrivato troppo presto:",
           "il wiki della v0.8.7 è stato tolto per il momento, così la v0.8.9 può uscire prima. Torna completo nella v0.9.0."),
    "pt-BR": ("Primeiro commit: o repositório com o README.", "Wiki retirado por enquanto", "Chegou cedo demais:",
              "o wiki da v0.8.7 saiu por enquanto, para que a v0.8.9 possa vir primeiro. Ele volta completo na v0.9.0."),
    "nl": ("Eerste commit: de repository met de README.", "Wiki voorlopig teruggetrokken", "Kwam te vroeg:",
           "de wiki uit v0.8.7 is er voorlopig weer uit, zodat v0.8.9 eerst kan komen. In v0.9.0 komt hij compleet terug."),
    "pl": ("Pierwszy commit: repozytorium z plikiem README.", "Wiki na razie wycofane", "Pojawiło się za wcześnie:",
           "wiki z v0.8.7 zostało tymczasowo usunięte, aby najpierw mogła wyjść v0.8.9. Wraca w całości w v0.9.0."),
    "ru": ("Первый коммит: репозиторий с файлом README.", "Вики пока убрана", "Вышла слишком рано:",
           "вики из v0.8.7 временно убрана, чтобы сначала могла выйти v0.8.9. В полном виде она возвращается в v0.9.0."),
    "uk": ("Перший коміт: репозиторій із файлом README.", "Вікі поки що прибрано", "Вийшла зарано:",
           "вікі з v0.8.7 тимчасово прибрано, щоб спершу могла вийти v0.8.9. У повному вигляді вона повертається у v0.9.0."),
    "tr": ("İlk commit: README dosyasıyla birlikte depo.", "Wiki şimdilik geri çekildi", "Fazla erken geldi:",
           "v0.8.7 ile gelen wiki, önce v0.8.9 çıkabilsin diye şimdilik kaldırıldı. v0.9.0 ile eksiksiz olarak geri geliyor."),
    "ja": ("最初のコミット：README だけのリポジトリ。", "Wiki をいったん取り下げ", "公開が早すぎました：",
           "先に v0.8.9 を出せるように、v0.8.7 の Wiki をいったん取り下げました。v0.9.0 で完全な形で戻ります。"),
    "ko": ("첫 커밋: README가 담긴 저장소.", "위키를 잠시 되돌림", "너무 일찍 나왔습니다:",
           "v0.8.9가 먼저 나올 수 있도록 v0.8.7의 위키를 잠시 뺐습니다. v0.9.0에서 완전한 모습으로 돌아옵니다."),
    "zh-CN": ("首次提交：包含 README 的仓库。", "Wiki 暂时撤回", "发布得太早：",
              "为了让 v0.8.9 先发布，v0.8.7 的 Wiki 暂时撤回。它会在 v0.9.0 中完整回归。"),
    "zh-TW": ("首次提交：包含 README 的儲存庫。", "Wiki 暫時撤回", "發布得太早：",
              "為了讓 v0.8.9 先發布，v0.8.7 的 Wiki 暫時撤回。它會在 v0.9.0 中完整回歸。"),
    "ar": ("أول إيداع: المستودع مع ملف README.", "سحب الويكي مؤقتًا", "صدر مبكرًا جدًا:",
           "أُزيل ويكي الإصدار v0.8.7 مؤقتًا كي يصدر v0.8.9 أولًا. ويعود كاملًا في v0.9.0."),
    "hi": ("पहला कमिट: README के साथ रिपॉज़िटरी।", "विकी फ़िलहाल वापस लिया गया", "बहुत जल्दी आ गया:",
           "v0.8.7 का विकी फ़िलहाल हटा दिया गया है, ताकि v0.8.9 पहले आ सके। v0.9.0 में यह पूरा लौटता है।"),
}


def part(text: str, version: str) -> str:
    found = re.search(rf"^## \[{re.escape(version)}\].*?(?=^## \[|\Z)", text, re.M | re.S)
    if not found:
        raise SystemExit(f"no {version}")
    return found.group(0)


def filled(text: str, language: str, first: bool) -> str:
    """``first``: the log of the program that was there from the beginning."""
    start, headline, lead, words = TEXTS[language]
    if "## [0.8.8]" not in text:
        wiki = part(text, "0.9.0")
        kind = re.search(r"^### (.+?) – ", wiki, re.M).group(1)
        same = wiki.rstrip().split("\n")[-1]      # "Nothing changes in the program itself."
        back = f"## [0.8.8] – {DAY}\n\n### {kind} – {headline}\n- **{lead}** {words}\n{same}\n\n"
        old = part(text, "0.8.6")
        text = text.replace(old, back + wiki.replace("[0.9.0]", "[0.8.7]") + old)
    if first and "## [0.0.1]" not in text:
        kind = re.search(r"^### (.+)$", part(text, "0.0.2"), re.M).group(1)
        text = f"{text.rstrip()}\n\n## [0.0.1] – 2026-12-13\n\n### {kind}\n- {start}\n"
    return text


def roadmap(text: str, language: str) -> str:
    """The same three in the table of the README."""
    start, headline, *_ = TEXTS[language]
    wiki = re.search(r"^\| 0\.9\.0 \| (.+) \| ✅ \|$", text, re.M).group(1)
    for version, words, after in (("0.0.1", start.rstrip(".。।"), "0.0.2"), ("0.8.7", wiki, "0.8.9"), ("0.8.8", headline, "0.8.9")):
        if f"\n| {version} |" not in text:
            assert text.count(f"\n| {after} |") == 1, (language, after)
            text = text.replace(f"\n| {after} |", f"\n| {version} | {words} | ✅ |\n| {after} |")
    return text


if __name__ == "__main__":
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
    for language in TEXTS:
        for name in ("CHANGELOG-Python.md", "CHANGELOG-Flutter.md"):
            path = root / "docs/i18n" / language / name if language else root / name
            text = path.read_bytes().decode("utf-8")
            path.write_bytes(filled(text, language, "Python" in name).encode("utf-8"))
        path = root / "docs/i18n" / language / "README.md" if language else root / "README.md"
        text = path.read_bytes().decode("utf-8")
        path.write_bytes(roadmap(text, language).encode("utf-8"))
    print(f"{len(TEXTS)} languages")
