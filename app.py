from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

UPDATED = "2026-12-09"  # 공고를 다시 찾은 날 (jobs.csv 고칠 때 같이 바꾸기)

st.set_page_config(page_title="뷰티 공고", page_icon="💄", layout="wide")

GRADE = {
    "A": "🔵 A · 영업 (OEM·ODM 국내영업·영업관리·영업지원)",
    "B": "🟢 B · 상품기획 (제조사·브랜드사 BM)",
    "C": "🟠 C · 조색 (화장품 조색)",
    "D": "🟣 D · 네일 (네일 회사 상품기획·조색)",
}
DOT = {"A": "🔵", "B": "🟢", "C": "🟠", "D": "🟣"}
KINDS = ["영업", "제조사 BM", "브랜드 BM", "조색"]
REGIONS = ["서울", "경기", "인천"]


@st.cache_data
def load(mtime: float) -> pd.DataFrame:
    df = pd.read_csv(Path(__file__).with_name("jobs.csv"), dtype=str).fillna("")
    df["마감일"] = pd.to_datetime(df["마감일"], errors="coerce")
    df["지역"] = df["조건"].apply(lambda s: [r for r in REGIONS if r in s] or ["기타"])
    return df


csv_path = Path(__file__).with_name("jobs.csv")
df = load(csv_path.stat().st_mtime)
today = pd.Timestamp(date.today())
df["남은날"] = (df["마감일"] - today).dt.days
df = df[~(df["남은날"] < 0)]  # 마감 지난 공고는 숨김


def deadline(row) -> str:
    if pd.isna(row["마감일"]):
        return row["마감"]  # 상시 / 채용시
    d = row["마감일"]
    return f"{d.month:02d}/{d.day:02d} ({'월화수목금토일'[d.weekday()]})"


df["마감일자"] = df.apply(deadline, axis=1)


def esc(s: str) -> str:
    """'3~10년'의 ~가 취소선으로 바뀌지 않게"""
    return str(s).replace("~", "\\~")

# ---------- 머리말 ----------
st.title("💄 뷰티 공고")
st.caption(f"수도권(서울·경기·인천) · 사람인·잡코리아·인크루트에서 찾음 · 마지막 업데이트 {UPDATED} · 마감 지난 공고는 자동으로 숨겨져요")

with st.expander("찾은 기준 (지원자 조건)"):
    st.markdown(
        """
| | |
|---|---|
| 희망 직무 | 화장품 OEM·ODM **국내영업** · 화장품 **상품기획(BM)** · 화장품 **조색** · **네일** 회사 상품기획·조색 (해외영업·수출은 뺌) |
| 경력 | 네일 업계 BM(상품기획) 3년 + 화장품 업계 6개월 이상 → 관련 경력 약 3년 6개월 |
| 경력 조건 | 공고마다 달라요. 카드에 적힌 경력을 보고 직접 확인하세요. |

색 = 분야: 🔵 **A 영업** · 🟢 **B 상품기획** (제조사 BM = OEM·ODM 회사, 브랜드 BM = 화장품 브랜드 회사) · 🟠 **C 조색** · 🟣 **D 네일**
"""
    )

# ---------- 필터 ----------
with st.expander("🔍 필터", expanded=True):
    q = st.text_input("검색 (회사·공고 제목·지역·메모)", placeholder="예: 색조, 강남, 콜마")
    st.caption("분야 · 눌러서 켜고 끌 수 있어요")
    gl = {"A": "🔵 **A 영업** OEM·ODM 국내영업·영업관리·영업지원", "B": "🟢 **B 상품기획** 제조사·브랜드사 BM",
          "C": "🟠 **C 조색** 화장품 조색", "D": "🟣 **D 네일** 네일 회사 상품기획·조색"}
    grades = [g for g, c in zip(gl, st.columns(4)) if c.toggle(gl[g], value=True, key="g" + g)]
    st.caption("세부 분야")
    kl = {"영업": "**영업** 국내영업·영업지원", "제조사 BM": "**제조사 BM** OEM·ODM 회사 상품기획·PM",
          "브랜드 BM": "**브랜드 BM** 화장품 브랜드사 상품기획", "조색": "**조색** 화장품·네일 조색"}
    kinds = [k for k, c in zip(kl, st.columns(4)) if c.toggle(kl[k], value=True, key="k" + k)]
    st.caption("지역")
    regions = [r for r, c in zip(REGIONS + ["기타"], st.columns(4)) if c.toggle(r, value=True, key="r" + r)]
    within = st.selectbox("마감", ["전체", "3일 안", "7일 안", "14일 안", "30일 안"])
    c5, c6 = st.columns(2)
    only_new = c5.checkbox(f"🆕 새 공고만 ({UPDATED} 추가)")
    keep_open = c6.checkbox("상시·채용시 공고도 보기", value=True)

f = df[df["적합도"].isin(grades) & df["분야"].isin(kinds)]
f = f[f["지역"].apply(lambda rs: any(r in regions for r in rs))]
if within != "전체":
    n = int(within.split("일")[0])
    f = f[(f["남은날"] <= n) | (f["마감일"].isna() & keep_open)]
if not keep_open:
    f = f[f["마감일"].notna()]
if only_new:
    f = f[f["새공고"] == "Y"]
if q.strip():
    hay = f["회사"] + " " + f["공고"] + " " + f["조건"] + " " + f["메모"] + " " + f["업무"]
    for w in q.split():
        f = f[hay.loc[f.index].str.contains(w, case=False, regex=False)]

# 정렬: 분야(A·B·C) → 마감 가까운 순 (상시·채용시는 뒤로)
f = f.assign(_k=f["남은날"].fillna(999)).sort_values(["적합도", "_k"]).drop(columns="_k")

# st.info는 첫 이모지를 아이콘으로 빼서 줄이 어긋남 → 직접 상자로 그림
st.markdown(
    '<div style="background:rgba(59,130,246,.08);border-radius:8px;padding:10px 16px;line-height:1.9;margin-bottom:12px">'
    "🔵 <b>A 영업</b>: 화장품 OEM·ODM 회사의 국내영업·영업관리·영업지원<br>"
    "🟢 <b>B 상품기획</b>: 제품을 기획·개발하는 BM (제조사 BM = OEM·ODM 회사, 브랜드 BM = 화장품 브랜드 회사)<br>"
    "🟠 <b>C 조색</b>: 화장품 제품의 색을 맞추고 컬러를 개발하는 일<br>"
    "🟣 <b>D 네일</b>: 네일 회사의 상품기획·조색 (젤네일·인조네일 등)</div>",
    unsafe_allow_html=True,
)

view = st.radio("보기", ["달력", "카드", "표"], horizontal=True, label_visibility="collapsed")


def card(r, box):
    with box.container(border=True):
        badge = " 🆕" if r["새공고"] == "Y" else ""
        hot = "⏰ " if pd.notna(r["남은날"]) and r["남은날"] <= 3 else ""
        st.markdown(f"{DOT[r['적합도']]} **{esc(r['회사'])}**{badge}  \n{esc(r['공고'])}")
        st.caption(f"{hot}**마감 {r['마감일자']}** · {r['분야']} · {esc(r['조건'])}")
        if r["메모"]:
            st.markdown(f"<small>💬 {esc(r['메모'])}</small>", unsafe_allow_html=True)
        if r["업무"]:
            with st.expander("업무 내용"):
                st.markdown(esc(r["업무"]))
        st.link_button(f"원문 보기 ({r['지원경로']})", r["링크"])


def cards(part):
    cols = st.columns(2)
    for i, (_, r) in enumerate(part.iterrows()):
        card(r, cols[i % 2])


CAL_CSS = """<style>
.cal{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:4px;margin:4px 0 18px}
.cal .h{text-align:center;font-size:12px;opacity:.7;padding:2px 0}
.cal .h.sun,.cal .sun .n{color:#e5484d}.cal .h.sat,.cal .sat .n{color:#3b82f6}
.cal .d{border:1px solid rgba(128,128,128,.25);border-radius:8px;min-height:64px;padding:3px;min-width:0}
.cal .d.past{opacity:.35}.cal .d.today{border:2px solid #3b82f6}
.cal .n{font-size:12px;font-weight:600;margin-bottom:2px}
.cal .today .n::after{content:" 오늘";font-size:10px;background:#3b82f6;color:#fff;border-radius:4px;padding:0 3px;margin-left:2px}
.cal details{position:relative;margin:2px 0}
.cal summary{list-style:none;cursor:pointer;display:block;font-size:11px;line-height:1.35;padding:1px 4px;border-radius:4px;
 white-space:nowrap;overflow:hidden;text-overflow:ellipsis;border-left:3px solid}
.cal summary::-webkit-details-marker{display:none}
.cal summary.A{background:rgba(59,130,246,.15);border-color:#3b82f6}
.cal summary.B{background:rgba(34,197,94,.15);border-color:#22c55e}
.cal summary.C{background:rgba(249,115,22,.15);border-color:#f97316}
.cal summary.D{background:rgba(155,77,202,.15);border-color:#9b4dca}
.cal details[open] summary{outline:2px solid #3b82f6}
.cal .pop{position:absolute;z-index:50;top:calc(100% + 3px);left:0;width:250px;background:#fff;color:#222;
 border:1px solid #d0d0d0;border-radius:8px;box-shadow:0 6px 18px rgba(0,0,0,.22);padding:8px 10px;font-size:12px;line-height:1.5}
.cal .r .pop{left:auto;right:0}
.cal .pop b{font-size:13px}.cal .pop .m{color:#666;margin:3px 0}
.cal .pop a{color:#2563eb!important;font-weight:600;text-decoration:none}
@media (max-width:640px){.cal{gap:2px}.cal .d{min-height:52px;padding:2px}.cal summary{font-size:10px;padding:1px 2px}.cal .pop{width:210px}}
</style>"""


def calendar(dated):
    import calendar as pycal
    import html
    if dated.empty:
        return
    st.markdown(CAL_CSS, unsafe_allow_html=True)
    by_day = {}
    for _, r in dated.sort_values("적합도").iterrows():
        by_day.setdefault(r["마감일"].date(), []).append(r)
    y, m = today.year, today.month
    last = max(by_day)
    while (y, m) <= (last.year, last.month):
        st.markdown(f"#### {y}년 {m}월")
        cells = [f'<div class="h {c}">{w}</div>' for w, c in zip("일월화수목금토", ["sun", "", "", "", "", "", "sat"])]
        first_wd = (date(y, m, 1).weekday() + 1) % 7  # 일요일 = 0
        cells += ['<div></div>'] * first_wd
        for d in range(1, pycal.monthrange(y, m)[1] + 1):
            day = date(y, m, d)
            wd = (day.weekday() + 1) % 7
            cls = ["d", "sun" if wd == 0 else "sat" if wd == 6 else "", "r" if wd >= 4 else ""]
            if day == today.date():
                cls.append("today")
            elif day < today.date():
                cls.append("past")
            def chip(r):
                e = html.escape
                memo = f'<div>💬 {e(r["메모"])}</div>' if r["메모"] else ""
                return (
                    f'<details name="cal"><summary class="{r["적합도"]}">{e(r["회사"].split(" (")[0])}</summary>'
                    f'<div class="pop">{DOT[r["적합도"]]} <b>{e(r["회사"])}</b><div>{e(r["공고"])}</div>'
                    f'<div class="m">마감 {r["마감일자"]} · {e(r["분야"])} · {e(r["조건"])}</div>{memo}'
                    f'<a href="{e(r["링크"])}" target="_blank">원문 보기 ({e(r["지원경로"])}) ↗</a></div></details>'
                )

            chips = "".join(chip(r) for r in by_day.get(day, []))
            cells.append(f'<div class="{" ".join(c for c in cls if c)}"><div class="n">{d}</div>{chips}</div>')
        st.markdown(f'<div class="cal">{"".join(cells)}</div>', unsafe_allow_html=True)
        m += 1
        if m > 12:
            y, m = y + 1, 1


if f.empty:
    st.info("조건에 맞는 공고가 없어요. 필터를 넓혀 보세요.")
elif view == "달력":
    st.caption("회사 이름을 누르면 간단한 설명이 나오고, 한 번 더 누르면 닫혀요. 아래에서 날짜를 고르면 그날 마감 공고를 카드로 볼 수 있어요.")
    dated = f[f["마감일"].notna()]
    calendar(dated)
    days = sorted(dated["마감일"].dt.date.unique())
    if days:
        pick = st.selectbox(
            "📅 날짜별로 자세히 보기",
            days,
            format_func=lambda d: f"{d.month:02d}/{d.day:02d} ({'월화수목금토일'[d.weekday()]}) · {int((dated['마감일'].dt.date == d).sum())}곳",
        )
        cards(dated[dated["마감일"].dt.date == pick].sort_values("적합도"))
    nod = f[f["마감일"].isna()]
    if len(nod):
        st.markdown("---")
        if st.toggle(f"상시·채용시 마감 공고 {len(nod)}곳 보기 (달력에 없음 · 빨리 닫힐 수 있어요)"):
            cards(nod.sort_values("적합도"))
elif view == "표":
    t = f.assign(적합=f["적합도"].map(DOT) + " " + f["적합도"])
    st.dataframe(
        t[["적합", "마감일자", "회사", "공고", "분야", "조건", "메모", "링크"]],
        hide_index=True,
        use_container_width=True,
        height=min(38 * len(t) + 40, 900),
        column_config={
            "링크": st.column_config.LinkColumn("원문", display_text="열기"),
            "공고": st.column_config.TextColumn(width="large"),
            "메모": st.column_config.TextColumn(width="large"),
        },
    )
else:
    for g in ["A", "B", "C", "D"]:
        part = f[f["적합도"] == g]
        if part.empty:
            continue
        st.subheader(f"{GRADE[g]} · {len(part)}곳")
        cards(part)

st.divider()
st.caption(
    "경력·근무지·고용형태는 공고 요약 칸 기준이에요. 업무 내용·우대 사항은 지원 전에 원문을 꼭 확인하세요. "
    "같은 공고가 여러 사이트에 있으면 한 번만 넣었어요."
)
