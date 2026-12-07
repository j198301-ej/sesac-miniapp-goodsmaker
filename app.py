# 미니 앱: Streamlit 화면 하나에 Solar 호출을 이은 앱입니다.
# 실행: uv run streamlit run app.py
# "바꿀 자리" 주석 세 곳을 내 주제에 맞게 바꿉니다.
import os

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
st.set_page_config(page_title="반려동물 굿즈 제작 의뢰서")
st.title("반려동물 굿즈 제작 의뢰서")
st.write("굿즈 아이디어와 반려동물의 특징, 제작 조건을 입력하면 첫 제작 의뢰서로 정리합니다.")
if not os.getenv("UPSTAGE_API_KEY"):
    st.warning("API 키가 없습니다. " + KEY_HELP)

product_type = st.selectbox(
    "굿즈 종류",
    ["아크릴 키링", "파우치", "스티커", "그립톡(스마트톡)", "기타 직접 입력"],
    index=None,
    placeholder="굿즈 종류를 선택해 주세요",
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
product_idea = ""
if product_type:
    selected_product_type = custom_product_type.strip() if product_type == "기타 직접 입력" else product_type
    product_idea = f"굿즈 종류: {selected_product_type}"
    if additional_idea.strip():
        product_idea += f"\n추가 아이디어: {additional_idea.strip()}"
photo_description = st.text_area(
    "참고 사진 설명",
    placeholder="예: 한쪽으로 살짝 기운 귀와 눈 주변의 짙은 털이 보입니다.",
)
uploaded_photo = st.file_uploader(
    "참고 사진 업로드",
    type=["jpg", "jpeg", "png"],
    accept_multiple_files=False,
    help="사진은 화면 미리보기용이며 Solar에 전송하지 않습니다. 사진 속 특징은 글로도 적어 주세요.",
)
if uploaded_photo is not None:
    st.image(uploaded_photo, caption="업로드한 참고 사진", width=300)
key_features = st.text_area(
    "꼭 살리고 싶은 반려동물의 특징",
    placeholder="예: 기운 귀와 눈 주변의 짙은 털",
)
desired_mood = st.text_input(
    "원하는 분위기",
    placeholder="예: 따뜻하고 귀여운 분위기",
)
quantity_range = st.selectbox(
    "수량",
    ["2개 이하", "3~49개", "50개 이상", "아직 미정"],
    index=None,
    placeholder="수량 범위를 선택해 주세요",
)
other_conditions = st.text_area(
    "알고 있는 제작 조건",
    placeholder="예: 소재 아크릴, 크기 5cm, 인쇄 방식 UV 인쇄, 납기 8월 말",
)
known_conditions = f"수량: {quantity_range}\n기타 제작 조건: {other_conditions.strip()}" if quantity_range else other_conditions.strip()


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
            st.write(answer)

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
            st.write(answer)
