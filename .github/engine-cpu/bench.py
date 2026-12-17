"""Two releases of llama.cpp's official processor build compared with the translation model, invented lines alone.

    bench.py --old DIR --new DIR --model GGUF --out DIR [--rounds 3]

The arms: each release as it is (it takes the processor build its processor suits), and each with one processor build
alone, the others moved away: haswell (AVX2) and alderlake (AVX2 + AVX-VNNI, what Intel's client processors since the
12th generation take), where this processor runs it. The arms run in turn, the order reversed every other round; each is
a server of its own on a free local port. A line is asked as TASlation asks it (the PFML3 prompt, the earlier pairs
before it, the prompt cache on); then a prompt of 512 new tokens, four times. Figures and the answers' digests only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import shutil
import socket
import statistics as st
import subprocess
import time
import urllib.request
from pathlib import Path

TAG, MSG, KEY, VAL = "<|plamo:tag|>", "<|plamo:msg|>", "<|plamo:key|>", "<|plamo:val|>"
LINES = """おはよう、もう起きてたんだ。|昨日の試合、見に行けなくてごめん。|気にするなよ、雨で中止になったし。|じゃあ次の日曜はどう？
その日は妹の誕生日なんだ。|プレゼントはもう決めたの？|まだだよ、何がいいと思う？|手作りのケーキなんて喜ぶんじゃないかな。
俺が料理できると思うか？|無理だね。一緒に作ってあげるよ。|本当に？助かるよ、ありがとう！|その代わり、荷物は全部持ってね。
駅前の店はもう閉まっていた。|困ったな、卵が一つも残っていない。|隣のおばさんに聞いてみよう。|すみません、卵を少し分けてもらえませんか。
いいわよ、ちょうど買いすぎたところなの。|助かりました。お礼に後でケーキを持ってきます。|楽しみにしてるわ。|急がないと日が暮れちゃうよ！
待ってくれ、靴ひもがほどけた。|もう、先に行くからね。|あいつはいつもせっかちだな。|でも、来てくれて本当によかった。""".replace("\n", "|").split("|")


def prompt(line: str, pairs: list[tuple[str, str]]) -> str:
    def side(kind: str, lang: str, text: str) -> str:
        return f"{TAG}{kind}{KEY}lang{VAL}{lang}{MSG}{text}"
    out = f"{TAG}dataset{MSG}translation"
    for a, b in pairs:
        out += side("input", "ja", a) + side("output", "en", b)
    return out + side("input", "ja", line) + side("output", "en", "")


def run(folder: Path, model: Path, log: Path) -> dict:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    exe = folder / ("llama-server.exe" if platform.system() == "Windows" else "llama-server")
    args = [str(exe), "-m", str(model), "--host", "127.0.0.1", "--port", str(port), "-c", "8192", "-np", "1", "--swa-full",
            "--cache-ram", "256", "--no-ui", "--offline", "-ngl", "0", "-dev", "none", "-fa", "on", "-lv", "4"]

    def call(path: str, data: dict | None = None) -> dict:
        req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", None if data is None else json.dumps(data).encode(),
                                     {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.loads(r.read())

    with open(log, "w", encoding="utf-8") as f:
        p = subprocess.Popen(args, stdout=f, stderr=subprocess.STDOUT, cwd=folder)
        try:
            for _ in range(240):
                try:
                    call("/health")
                    break
                except OSError:
                    time.sleep(0.5)
                if p.poll() is not None:
                    return {"error": f"ended with {p.returncode}"}
            else:
                return {"error": "not ready in 120 s"}

            def ask(text, n, **more):
                return call("/completion", {"prompt": text, "n_predict": n, "temperature": 0, "cache_prompt": True,
                                            "id_slot": 0, **more})
            ask(prompt(LINES[-1], []), 4)
            pairs, walls, t_prompt, n_prompt, t_answer, n_answer = [], [], 0.0, 0, 0.0, 0
            for line in LINES:
                began = time.perf_counter()
                got = ask(prompt(line, pairs), 96, stop=[TAG, "<|plamo:bos|>"])
                walls.append((time.perf_counter() - began) * 1000)
                t = got["timings"]
                t_prompt, n_prompt = t_prompt + t["prompt_ms"], n_prompt + t["prompt_n"]
                t_answer, n_answer = t_answer + t["predicted_ms"], n_answer + t["predicted_n"]
                pairs.append((line, got["content"].strip()))
            words = call("/tokenize", {"content": " ".join(f"{a} {b} {i}" for i, (a, b) in enumerate(pairs * 12))})["tokens"]
            long = []
            for k in range(4):  # (each begins otherwise, so that nothing of it is cached)
                t = ask(words[k * 97:k * 97 + 512], 1)["timings"]
                long.append(t["prompt_ms"] / max(1, t["prompt_n"]))
            return {"line_ms": st.mean(walls), "prompt_ms_token": t_prompt / n_prompt, "prompt_tokens": n_prompt / len(LINES),
                    "answer_ms_token": t_answer / n_answer, "answer_tokens": n_answer / len(LINES),
                    "long_ms_token": st.median(long[1:]),
                    "answers": hashlib.sha256("\n".join(b for _, b in pairs).encode()).hexdigest()[:12]}
        finally:
            p.terminate()
            p.wait(30)


def main() -> int:
    ap = argparse.ArgumentParser()
    for name in ("old", "new", "model", "out"):
        ap.add_argument(f"--{name}", type=Path, required=True)
    ap.add_argument("--rounds", type=int, default=3)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    arms = {}
    for label, folder in (("old", a.old), ("new", a.new)):
        folder = folder.resolve()
        arms[f"{label} as it is"] = folder
        for kind in ("haswell", "alderlake"):
            alone = folder.with_name(f"{folder.name}-{kind}")
            shutil.copytree(folder, alone)
            for dll in [*alone.glob("ggml-cpu-*.dll"), *alone.glob("libggml-cpu-*.so")]:
                if kind not in dll.name:
                    dll.unlink()
            arms[f"{label} {kind}"] = alone
    got: dict[str, list[dict]] = {name: [] for name in arms}
    for r in range(a.rounds):
        for name in (list(arms) if r % 2 == 0 else list(arms)[::-1]):
            if any("error" in x for x in got[name]):
                continue
            got[name].append(run(arms[name], a.model.resolve(), a.out / f"{name.replace(' ', '-')}-{r}.log"))
            print(name, r, got[name][-1], flush=True)
    (a.out / "results.json").write_text(json.dumps(got, indent=1), "utf-8")
    print("| release, build | line ms | reading ms/token (short) | reading ms/token (512) | writing ms/token | answers |")
    print("|---|---:|---:|---:|---:|---|")
    for name, rows in got.items():
        if any("error" in x for x in rows):
            print(f"| {name} | does not run here: {rows[-1]['error']} | | | | |")
            continue
        m = {k: st.median(x[k] for x in rows) for k in rows[0] if k != "answers"}
        print(f"| {name} | {m['line_ms']:.0f} | {m['prompt_ms_token']:.2f} | {m['long_ms_token']:.2f} | {m['answer_ms_token']:.1f} | "
              f"{', '.join(sorted({x['answers'] for x in rows}))} |")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
