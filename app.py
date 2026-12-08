# 미니 앱: Streamlit 화면 하나에 Solar 호출을 이은 앱입니다.
# 실행: uv run streamlit run app.py
# "바꿀 자리" 주석 세 곳을 내 주제에 맞게 바꿉니다.
import os
from pathlib import Path

import requests
import streamlit as st
from dotenv import load_dotenv

from solar import chat

# SYSTEM_PROMPT: 첫 번째 기능인 제작 의뢰서 작성 규칙
SYSTEM_PROMPT = """너는 반려동물 굿즈 제작 의뢰서를 작성하는 도우미다.
사용자가 입력한 정보를 한국어로 제작처에 전달할 첫 의뢰서 형식으로 정리한다.
굿즈 종류와 아이디어, 참고 사진 설명, 꼭 살리고 싶은 특징, 원하는 분위기, 알고 있는 제작 조건을 빠짐없이 반영한다.
입력에 없는 제품 특징은 만들어내지 않고, 입력에 없는 제작 조건은 생략하지 말고 ‘미정’으로 표시한다. 소재, 크기, 수량, 인쇄 또는 가공 방식, 납기를 모두 확인하고, 알려진 조건은 입력한 내용 그대로 적는다. 수량 선택값은 ‘2개 이하’, ‘3~49개’, ‘50개 이상’, ‘아직 미정’ 중 선택된 문구 그대로 표시하고 정확한 수량으로 바꾸거나 추측하지 않는다.
사진을 직접 보거나 분석했다고 말하지 않는다. 사진에 대한 사용자의 설명만 사용한다.
굿즈 제작과 무관한 요청에는 의뢰서를 만들지 말고, 반려동물 굿즈 제작 정보를 입력해 달라고 짧게 안내한다.

다음 제목으로 읽기 쉬운 의뢰서를 작성한다.
## 첫 제작 의뢰서
### 굿즈 종류와 아이디어
### 참고 사진 설명
### 꼭 살리고 싶은 특징
### 원하는 분위기
### 알고 있는 제작 조건

입력한 특징과 분위기를 의뢰서에 구체적으로 반영하되, 새로운 사실은 덧붙이지 않는다."""
MODEL = "solar-mini-4-5"
TEMPERATURE = 0.3  # 같은 입력에 답이 얼마나 일관되게 나오는지 조절
MAX_TOKENS = 2000  # Solar 답변 길이의 상한

KEY_HELP = ".env 파일에 UPSTAGE_API_KEY=키 한 줄을 적고 저장합니다. 배포한 앱은 Streamlit Secrets 에 같은 이름으로 넣습니다."


def build_product_idea(product_type, custom_product_type, additional_idea):
    if not product_type:
        return ""
    selected_product_type = custom_product_type.strip() if product_type == "기타 직접 입력" else product_type
    product_idea = f"굿즈 종류: {selected_product_type}"
    if additional_idea.strip():
        product_idea += f"\n추가 아이디어: {additional_idea.strip()}"
    return product_idea


def build_known_conditions(quantity_range, other_conditions):
    if quantity_range:
        return f"수량: {quantity_range}\n기타 제작 조건: {other_conditions.strip()}"
    return other_conditions.strip()


# 바꿀 자리: 기능 함수 두 자리. 기능 1 은 굿즈 제작 의뢰서 작성입니다. 기능 2 는 같은 모양으로 이 아래에 만듭니다
def feature_1(product_idea, photo_description, key_features, desired_mood, known_conditions):
    user_content = "\n".join(
        [
            f"굿즈 종류와 아이디어: {product_idea.strip()}",
            f"참고 사진 설명: {photo_description.strip() or '입력하지 않음'}",
            f"꼭 살리고 싶은 특징: {key_features.strip() or '입력하지 않음'}",
            f"원하는 분위기: {desired_mood.strip() or '입력하지 않음'}",
            f"알고 있는 제작 조건: {known_conditions.strip() or '입력하지 않음'}",
        ]
    )
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_content},
    ]
    result = chat(messages, model=MODEL, temperature=TEMPERATURE, max_tokens=MAX_TOKENS)
    return result["choices"][0]["message"]["content"]


FEATURE_2_SYSTEM_PROMPT = """너는 반려동물 굿즈 제작 조건을 점검하는 도우미다.
사용자가 입력한 굿즈 아이디어와 제작 조건을 바탕으로 제작처에 확인할 내용을 한국어로 정리한다.
소재, 크기, 수량, 인쇄 또는 가공 방식, 납기를 각각 확인한다.
입력에 해당 조건이 구체적으로 있으면 그 내용을 그대로 표시한다. 수량 선택값은 ‘2개 이하’, ‘3~49개’, ‘50개 이상’, ‘아직 미정’ 중 선택된 문구 그대로 표시하고 정확한 개수로 바꾸거나 추측하지 않는다.
입력하지 않았거나 아직 정하지 않았다고 한 조건은 반드시 '미정'으로 표시한다.
조건을 추측하거나 수량, 규격, 날짜, 비용 등 입력에 없는 정보를 만들지 않는다.
미정인 각 조건마다 제작처에 물어볼 구체적인 질문을 하나씩 작성한다.
이미 정해진 조건에 대해서는 질문을 만들지 않는다.
굿즈 제작과 무관한 요청에는 답하지 말고, 반려동물 굿즈 제작 정보를 입력해 달라고 짧게 안내한다.

다음 형식으로 작성한다.
## 미정 제작 조건과 확인 질문
### 제작 조건
소재: (입력한 내용 또는 미정)
크기: (입력한 내용 또는 미정)
수량: (입력한 내용 또는 미정)
인쇄 또는 가공 방식: (입력한 내용 또는 미정)
납기: (입력한 내용 또는 미정)
### 제작처에 확인할 질문
- 미정인 조건마다 질문 한 개씩 작성한다."""


def feature_2(product_idea, photo_description, key_features, desired_mood, known_conditions):
    user_content = "\n".join(
        [
            f"굿즈 종류와 아이디어: {product_idea.strip()}",
            f"참고 사진 설명: {photo_description.strip() or '입력하지 않음'}",
            f"꼭 살리고 싶은 특징: {key_features.strip() or '입력하지 않음'}",
            f"원하는 분위기: {desired_mood.strip() or '입력하지 않음'}",
            f"알고 있는 제작 조건: {known_conditions.strip() or '입력하지 않음'}",
        ]
    )
    messages = [
        {"role": "system", "content": FEATURE_2_SYSTEM_PROMPT},
        {"role": "user", "content": user_content},
    ]
    result = chat(messages, model=MODEL, temperature=TEMPERATURE, max_tokens=MAX_TOKENS)
    return result["choices"][0]["message"]["content"]


def error_text(error):
    # 호출 실패를 상태 코드별 한글 안내로 바꿉니다
    if isinstance(error, requests.HTTPError):
        code = error.response.status_code
        if code == 401:
            return "키가 맞지 않습니다(401). .env 의 UPSTAGE_API_KEY 를 확인합니다. 배포한 앱은 Streamlit Secrets 를 확인합니다."
        if code == 403:
            return "이 키로는 호출할 수 없습니다(403). Upstage Console 에서 크레딧을 확인합니다."
        if code == 429:
            return "요청이 많아 잠시 막혔습니다(429). 잠시 뒤 다시 누릅니다."
        return f"Solar 가 답하지 못했습니다(상태 코드 {code}). 잠시 뒤 다시 누릅니다."
    return "Solar 에 연결하지 못했습니다. 인터넷 연결을 확인하고 다시 누릅니다."


def run_feature(feature, *inputs):
    # 키를 확인하고 기능 함수를 호출합니다. 실패하면 한글 안내를 보이고 None 을 돌려줍니다
    # inputs 에는 기능 함수에 넘길 입력이 차례로 들어갑니다(예: run_feature(feature_1, product_idea, ...))
    if not os.getenv("UPSTAGE_API_KEY"):
        st.warning("API 키가 없어 호출하지 않았습니다. " + KEY_HELP)
        return None
    try:
        with st.spinner("Solar 가 답을 쓰고 있습니다"):
            return feature(*inputs)
    except (KeyError, IndexError, ValueError):  # 답이 예상과 다른 모양일 때
        st.error("Solar 가 예상과 다른 응답을 돌려줬습니다. 잠시 뒤 다시 누릅니다.")
    except requests.RequestException as error:
        st.error(error_text(error))
    return None


load_dotenv(".env", override=True)  # 화면을 다시 그릴 때마다 .env 를 다시 읽습니다

# 바꿀 자리: 화면 글(탭 제목, 제목, 설명, 입력 칸 이름, 버튼 글자, 안내 문장)
st.set_page_config(page_title="굿즈 제작 도우미 · DoSUM", layout="wide")
st.markdown(
    """
    <style>
    :root { --ivory:#f1efe7; --paper:#faf9f4; --charcoal:#2d332e; --muted:#6d746d;
            --sage:#788d79; --forest:#294b3a; --pale:#dce4d8; --line:#d8d9cf; }
    .stApp { background:var(--ivory); color:var(--charcoal); }
    [data-testid="stMainBlockContainer"] { max-width:1120px; padding:5.5rem 2.2rem 3.5rem; }
    h1,h2,h3,p,label { color:var(--charcoal); }
    .brand-kicker { color:var(--forest); font-size:.75rem; letter-spacing:.12em; font-weight:700; }
    .hero-title { font-size:clamp(2.1rem,4vw,3.35rem); line-height:1.08; letter-spacing:-.045em; margin:.35rem 0 .45rem; }
    .hero-copy,.muted-copy { color:var(--muted); line-height:1.7; }
    .origin-row { display:flex; align-items:center; gap:1rem; margin:.45rem 0 1rem; }
    .origin-row [data-testid="stImage"] img { width:76px; height:76px; object-fit:cover; border-radius:14px; }
    .origin-label { color:var(--forest); font-size:.7rem; letter-spacing:.1em; font-weight:700; margin-bottom:.25rem; }
    .origin-copy { color:var(--muted); line-height:1.5; margin:0; }
    .eyebrow { color:var(--forest); font-size:.77rem; font-weight:700; letter-spacing:.12em; }
    div[data-testid="stVerticalBlockBorderWrapper"] { background:var(--paper); border-color:var(--line); border-radius:18px; }
    div[data-testid="stImage"] img { border-radius:18px; }
    .sample-title { font-size:1.35rem; font-weight:700; margin:.2rem 0 .45rem; }
    .sample-badge { display:inline-block; background:var(--pale); color:var(--forest); padding:.28rem .65rem; border-radius:99px; font-size:.76rem; font-weight:700; }
    div.stButton > button { border-radius:999px; min-height:2.8rem; font-weight:650; }
    div.stButton > button[kind="primary"] { background:var(--forest); border-color:var(--forest); }
    div.stButton > button[kind="primary"]:hover { background:#203e30; border-color:#203e30; }
    a[data-testid="stLinkButton"] { border-radius:999px; }
    @media (max-width:700px) {
      [data-testid="stMainBlockContainer"] { padding:4.5rem 1rem 2.5rem; }
      .origin-row { align-items:flex-start; }
      .origin-row [data-testid="stImage"] img { width:64px; height:64px; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)
st.markdown('<div class="brand-kicker">DoSUM · 도섬</div>', unsafe_allow_html=True)
st.markdown('<h1 class="hero-title">굿즈 제작 도우미</h1>', unsafe_allow_html=True)
st.markdown(
    '<p class="hero-copy">상품기획자의 첫 제작 의뢰서와 미정 조건 확인 질문을 돕습니다.</p>',
    unsafe_allow_html=True,
)
origin_image, origin_text = st.columns([.12, .88], vertical_alignment="center")
with origin_image:
    st.image(Path(__file__).resolve().parent / "assets" / "kakkung.jpg", caption=None, width=76)
with origin_text:
    st.markdown('<div class="origin-label">기획 배경</div><p class="origin-copy">까꿍이의 모습을 굿즈로 간직하고 싶은 마음에서 시작했습니다.</p>', unsafe_allow_html=True)
if not os.getenv("UPSTAGE_API_KEY"):
    st.warning("API 키가 없습니다. " + KEY_HELP)
st.divider()

st.header("제작 아이디어 입력")
st.markdown('<p class="muted-copy">아는 내용부터 적어 주세요. 선택한 수량 범위는 그대로 전달되며, 정하지 않은 제작 조건은 결과에서 ‘미정’으로 표시됩니다.</p>', unsafe_allow_html=True)
left, right = st.columns(2, gap="large")
with left:
    st.subheader("1. 굿즈와 수량")
    product_type = st.selectbox(
        "만들고 싶은 굿즈",
        ["아크릴 키링", "파우치", "스티커", "그립톡(스마트톡)", "기타 직접 입력"],
        index=None,
        placeholder="굿즈 종류를 선택해 주세요",
        help="기타를 고르면 원하는 종류를 직접 적을 수 있습니다.",
    )
    custom_product_type = ""
    if product_type == "기타 직접 입력":
        custom_product_type = st.text_input(
            "굿즈 종류 직접 입력",
            placeholder="예: 자수 배지",
        )
    additional_idea = st.text_input(
        "추가 아이디어",
        placeholder="예: 반려견 사진을 활용하고 이름을 함께 넣고 싶어요.",
    )
    product_idea = build_product_idea(product_type, custom_product_type, additional_idea)
    quantity_range = st.selectbox(
        "예상 수량 범위",
        ["2개 이하", "3~49개", "50개 이상", "아직 미정"],
        index=None,
        placeholder="수량 범위를 선택해 주세요",
        help="정확한 개수를 입력하거나 추측하지 않고 선택한 범위 그대로 사용합니다.",
    )

with right:
    st.subheader("2. 반려동물 설명")
    photo_description = st.text_area(
        "참고 사진에서 보이는 점 설명",
        placeholder="예: 한쪽으로 살짝 기운 귀와 눈 주변의 짙은 털이 보입니다.",
        help="사진을 AI가 보지는 않습니다. 직접 확인한 모습을 글로 적어 주세요.",
    )
    uploaded_photo = st.file_uploader(
        "참고 사진 미리보기 (선택)",
        type=["jpg", "jpeg", "png"],
        accept_multiple_files=False,
        help="JPG, JPEG, PNG 한 장을 화면에서 미리보기만 합니다. 사진은 저장하거나 Solar에 보내지 않습니다.",
    )
    if uploaded_photo is not None:
        st.image(uploaded_photo, caption="업로드한 참고 사진 · 이 화면에서만 미리보기", width=300)
    key_features = st.text_area(
        "굿즈에 담고 싶은 특징",
        placeholder="예: 기운 귀와 눈 주변의 짙은 털",
    )
    desired_mood = st.text_input(
        "원하는 디자인 분위기",
        placeholder="예: 따뜻하고 귀여운 분위기",
    )

st.subheader("3. 제작 조건")
other_conditions = st.text_area(
    "알고 있는 제작 조건",
    help="소재·크기·인쇄 방식·납기를 알고 있다면 적어 주세요. 비워 둔 항목은 미정으로 표시됩니다.",
    placeholder="예: 소재 아크릴, 크기 5cm, 인쇄 방식 UV 인쇄, 납기 8월 말",
)
known_conditions = build_known_conditions(quantity_range, other_conditions)


def missing_product_selection():
    return not product_type or (product_type == "기타 직접 입력" and not custom_product_type.strip())

if st.button("첫 제작 의뢰서 만들기", type="primary"):
    if missing_product_selection():
        st.info("굿즈 종류를 선택하고, 기타를 선택했다면 종류를 직접 입력해 주세요.")  # 필수 선택이 없으면 Solar 를 호출하지 않습니다
    elif not quantity_range:
        st.info("수량 범위를 선택해 주세요.")
    else:
        answer = run_feature(
            feature_1,
            product_idea,
            photo_description,
            key_features,
            desired_mood,
            known_conditions,
        )
        if answer:
            st.markdown("### 첫 제작 의뢰서 결과")
            st.markdown(answer)

if st.button("미정 조건과 제작처 질문 확인"):
    if missing_product_selection():
        st.info("굿즈 종류를 선택하고, 기타를 선택했다면 종류를 직접 입력해 주세요.")
    elif not quantity_range:
        st.info("수량 범위를 선택해 주세요.")
    elif any(not value.strip() for value in (photo_description, key_features, desired_mood, other_conditions)):
        st.info("모든 입력 칸에 내용을 입력해 주세요.")  # 하나라도 비어 있으면 Solar 를 호출하지 않습니다
    else:
        answer = run_feature(
            feature_2,
            product_idea,
            photo_description,
            key_features,
            desired_mood,
            known_conditions,
        )
        if answer:
            st.markdown("### 미정 조건과 제작처 질문 결과")
            st.markdown(answer)

st.divider()
st.markdown('<p class="eyebrow">실무 활용 참고 사례</p>', unsafe_allow_html=True)
with st.container(border=True):
    sample_image, sample_info = st.columns([.85, 1.15], vertical_alignment="center")
    with sample_image:
        st.image(
            "https://common.image.cf.marpple.co/files/u_1229156/2026/12/original/08b5cbfdceae4e63a0686b6c0e80a3bc74cecdeb1.png?q=92&w=1200&f=jpeg&bg=f6f6f6",
            caption="DoSUM Shop 등록 상품 · MARPPLE SHOP 제작·배송",
            use_container_width=True,
        )
    with sample_info:
        st.markdown('<p class="eyebrow">DoSUM Shop · 참고 상품</p>', unsafe_allow_html=True)
        st.markdown('<div class="sample-title">주문제작 캐릭터 키링</div>', unsafe_allow_html=True)
        st.markdown('<span class="sample-badge">MARPPLE SHOP 제작·배송</span>', unsafe_allow_html=True)
        st.write("실제 등록된 참고 사례입니다. 현재 AI 굿즈 제작 도우미와 DoSUM Shop의 주문·결제는 연동되어 있지 않습니다.")
        st.link_button("DoSUM Shop 상품 보기", "https://marpple.shop/kr/DoSUM/products/26138997")
