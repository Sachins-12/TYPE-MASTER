"""TypeLab - Typing Speed and Keystroke Analyzer (Streamlit starter).

Run:  streamlit run app.py
"""
import difflib
import random
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# ---------- setup ----------
st.set_page_config(page_title="TypeLab", page_icon="⌨️", layout="wide")

DATA = Path("data")
DATA.mkdir(exist_ok=True)
RESULTS = DATA / "results.csv"
KEYS = DATA / "keys.csv"

PROMPTS = {
    "Easy": [
        "The quick brown fox jumps over the lazy dog near the river bank.",
        "Practice makes perfect, so keep typing a little every single day.",
        "A small team can build a big idea with patience and good planning.",
    ],
    "Medium": [
        "Programming is the art of telling a computer exactly what you want, one careful step at a time.",
        "Every expert was once a beginner who refused to quit after making a thousand small mistakes.",
        "Good software is simple to use, easy to change, and honest about the errors it finds.",
    ],
    "Hard": [
        "Boolean algebra, K-maps & Quine-McCluskey reduce 12 messy expressions to just 4 clean gates!",
        "Version 3.14 of the quasi-random generator fixed 27 bugs, but zigzag patterns (rarely) persist.",
        "Physicists measure velocity, acceleration & momentum; engineers apply them to 5 real systems.",
    ],
}

KEY_ROWS = ["qwertyuiop", "asdfghjkl", "zxcvbnm"]

st.markdown(
    """
    <style>
    .hero {padding: 1.2rem 1.5rem; border-radius: 16px; color: white;
           background: linear-gradient(120deg, #7c3aed, #2563eb);}
    .hero h1 {margin: 0; font-size: 2rem;}
    .hero p {margin: .2rem 0 0 0; opacity: .9;}
    .prompt-box {padding: 1.2rem 1.5rem; border-radius: 14px; font-size: 1.35rem;
                 line-height: 1.8; font-family: monospace; letter-spacing: .5px;
                 background: rgba(124,58,237,.10); border: 1px solid rgba(124,58,237,.35);}
    </style>
    <div class="hero"><h1>⌨️ TypeLab</h1>
    <p>Test your speed, find your weak keys, and watch yourself improve.</p></div>
    """,
    unsafe_allow_html=True,
)

# ---------- logic ----------


def analyze(prompt: str, typed: str, seconds: float):
    """Return wpm, accuracy %, and per-letter attempts / misses."""
    matcher = difflib.SequenceMatcher(None, prompt, typed, autojunk=False)
    correct_idx = set()
    for a, _b, size in matcher.get_matching_blocks():
        correct_idx.update(range(a, a + size))

    accuracy = 100 * len(correct_idx) / len(prompt)
    wpm = (len(typed) / 5) / (seconds / 60) if seconds > 0 else 0.0

    attempts, misses = Counter(), Counter()
    for i, ch in enumerate(prompt.lower()):
        if ch.isalpha():
            attempts[ch] += 1
            if i not in correct_idx:
                misses[ch] += 1
    return wpm, accuracy, attempts, misses


def save_result(player, level, wpm, accuracy):
    row = pd.DataFrame(
        [{
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "player": player,
            "level": level,
            "wpm": round(wpm, 1),
            "accuracy": round(accuracy, 1),
        }]
    )
    row.to_csv(RESULTS, mode="a", header=not RESULTS.exists(), index=False)


def load_results():
    if RESULTS.exists():
        df = pd.read_csv(RESULTS)
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        return df
    return pd.DataFrame(columns=["timestamp", "player", "level", "wpm", "accuracy"])


def load_keys():
    if KEYS.exists():
        df = pd.read_csv(KEYS)
        return {r.key: [int(r.attempts), int(r.misses)] for r in df.itertuples()}
    return {}


def update_keys(attempts, misses):
    stats = load_keys()
    for k, n in attempts.items():
        a, m = stats.get(k, [0, 0])
        stats[k] = [a + n, m + misses.get(k, 0)]
    pd.DataFrame(
        [{"key": k, "attempts": v[0], "misses": v[1]} for k, v in stats.items()]
    ).to_csv(KEYS, index=False)


def keyboard_heatmap(stats):
    width = max(len(r) for r in KEY_ROWS)
    z, labels = [], []
    for row in KEY_ROWS:
        z_row, l_row = [], []
        for k in row:
            attempts, misses = stats.get(k, [0, 0])
            z_row.append(100 * misses / attempts if attempts else None)
            l_row.append(k.upper())
        z_row += [None] * (width - len(row))
        l_row += [""] * (width - len(row))
        z.append(z_row)
        labels.append(l_row)

    fig = go.Figure(
        go.Heatmap(
            z=z, text=labels, texttemplate="%{text}", zmin=0,
            colorscale="YlOrRd", xgap=5, ygap=5, hoverongaps=False,
            colorbar=dict(title="Miss %"),
        )
    )
    fig.update_yaxes(autorange="reversed", visible=False)
    fig.update_xaxes(visible=False)
    fig.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10))
    return fig


# ---------- session state ----------
st.session_state.setdefault("prompt", None)
st.session_state.setdefault("start", None)
st.session_state.setdefault("test_id", 0)
st.session_state.setdefault("last", None)

# ---------- sidebar ----------
with st.sidebar:
    st.header("Player")
    player = st.text_input("Name", value="Guest")
    level = st.selectbox("Difficulty", list(PROMPTS))

tab_test, tab_dash = st.tabs(["🏁 Typing Test", "📊 My Progress"])

# ---------- test tab ----------
with tab_test:
    if st.button("▶ Start new test", type="primary"):
        st.session_state.prompt = random.choice(PROMPTS[level])
        st.session_state.start = time.time()
        st.session_state.test_id += 1
        st.session_state.last = None

    if st.session_state.prompt:
        st.markdown(
            f'<div class="prompt-box">{st.session_state.prompt}</div>',
            unsafe_allow_html=True,
        )
        typed = st.text_area(
            "Type the text above, then click Finish",
            key=f"typed_{st.session_state.test_id}",
            height=130,
        )
        if st.button("✅ Finish"):
            if not typed.strip():
                st.warning("Type something first!")
            else:
                seconds = time.time() - st.session_state.start
                wpm, acc, attempts, misses = analyze(st.session_state.prompt, typed, seconds)

                old = load_results()
                mine = old[old["player"] == player]
                is_best = mine.empty or wpm > mine["wpm"].max()

                save_result(player, level, wpm, acc)
                update_keys(attempts, misses)
                st.session_state.last = (wpm, acc, seconds, is_best)
                st.session_state.prompt = None
                st.rerun()
    elif st.session_state.last is None:
        st.info("Pick a difficulty in the sidebar and press **Start new test**.")

    if st.session_state.last:
        wpm, acc, seconds, is_best = st.session_state.last
        c1, c2, c3 = st.columns(3)
        c1.metric("Speed", f"{wpm:.1f} WPM")
        c2.metric("Accuracy", f"{acc:.1f}%")
        c3.metric("Time", f"{seconds:.1f} s")
        if is_best:
            st.success("🎉 New personal best!")
            st.balloons()

# ---------- dashboard tab ----------
with tab_dash:
    df = load_results()
    df = df[df["player"] == player]
    if df.empty:
        st.info("No results yet. Finish a test to see your progress here.")
    else:
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Tests taken", len(df))
        m2.metric("Best speed", f"{df['wpm'].max():.1f} WPM")
        m3.metric("Average speed", f"{df['wpm'].mean():.1f} WPM")
        m4.metric("Average accuracy", f"{df['accuracy'].mean():.1f}%")

        left, right = st.columns(2)
        left.plotly_chart(
            px.line(df, x="timestamp", y="wpm", markers=True, title="Speed over time (WPM)"),
            use_container_width=True,
        )
        right.plotly_chart(
            px.line(df, x="timestamp", y="accuracy", markers=True, title="Accuracy over time (%)"),
            use_container_width=True,
        )

        st.subheader("Keyboard heatmap: your most-mistyped keys")
        st.plotly_chart(keyboard_heatmap(load_keys()), use_container_width=True)
        st.caption("Darker = you miss that letter more often. Grey = not enough data yet.")
