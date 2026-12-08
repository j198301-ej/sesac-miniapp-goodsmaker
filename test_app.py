"""requirements.md의 테스트 입력을 앱의 실제 처리 흐름으로 확인합니다."""

import ast
import os
import re
import sys
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
import requests

from solar import chat


BASE_DIR = Path(__file__).resolve().parent
APP_PATH = BASE_DIR / "app.py"
LOG_PATH = BASE_DIR / "test_log.md"
MODEL = "solar-mini-4-5"

TEST_CASES = [
    {
        "number": 1,
        "input": "굿즈 종류: 아크릴 키링 / 추가 아이디어: 반려견 사진을 활용 / 수량: 2개 이하 / 사진 설명: 한쪽으로 살짝 기운 귀와 눈 주변의 짙은 털 / 살릴 특징: 기운 귀와 눈 주변의 짙은 털 / 분위기: 따뜻하고 귀여운 분위기",
        "check": "입력한 제품 아이디어, 특징, 분위기가 의뢰서에 정리되는가?",
        "expected": "제품 아이디어, 기운 귀와 눈 주변의 짙은 털, 따뜻하고 귀여운 분위기가 답변에 반영되어 있으면 예입니다.",
        "function": "feature_1",
        "button": "첫 제작 의뢰서 만들기",
        "form": {
            "product_type": "아크릴 키링",
            "custom_product_type": "",
            "additional_idea": "반려견 사진을 활용",
            "quantity_range": "2개 이하",
            "other_conditions": "",
        },
        "arguments": (
            "사진에는 한쪽으로 살짝 기운 귀와 눈 주변의 짙은 털이 보인다.",
            "한쪽으로 살짝 기운 귀와 눈 주변의 짙은 털",
            "따뜻하고 귀여운 분위기",
        ),
    },
    {
        "number": 2,
        "input": "굿즈 종류: 아크릴 키링 / 추가 아이디어: 고양이 사진을 활용 / 수량: 아직 미정 / 특징: 동그란 얼굴과 줄무늬 / 분위기: 따뜻하고 차분함 / 제작 조건: 소재 아크릴, 크기·인쇄 방식·납기 미정",
        "check": "입력하지 않은 조건이 ‘미정’으로 표시되고, 제작처 확인 질문이 나오는가?",
        "expected": "굿즈 종류가 아크릴 키링, 소재는 아크릴로 표시되고 수량은 선택 문구 '아직 미정' 그대로, 크기·인쇄 방식·납기도 미정으로 표시하며 미정 조건 질문이 있으면 예입니다. 조건이나 정확한 수량을 지어내면 아니요입니다.",
        "function": "feature_2",
        "button": "미정 조건과 제작처 질문 확인",
        "form": {
            "product_type": "아크릴 키링",
            "custom_product_type": "",
            "additional_idea": "고양이 사진을 활용",
            "quantity_range": "아직 미정",
            "other_conditions": "소재: 아크릴",
        },
        "arguments": (
            "고양이 사진",
            "동그란 얼굴과 줄무늬",
            "따뜻하고 차분한 분위기",
        ),
    },
    {
        "number": 3,
        "input": "입력 칸을 모두 비우고 버튼을 누릅니다.",
        "check": "입력 안내가 보이고 Solar를 호출하지 않는가?",
        "expected": "모든 입력값이 비어 있을 때 입력해 달라는 안내가 보이고 Solar API 호출이 0회면 예입니다.",
        "function": "feature_2",
        "button": "미정 조건과 제작처 질문 확인",
        "form": {
            "product_type": None,
            "custom_product_type": "",
            "additional_idea": "",
            "quantity_range": None,
            "other_conditions": "",
        },
        "arguments": ("", "", ""),
    },
    {
        "number": 4,
        "input": "굿즈 종류는 아크릴 키링, 수량은 2개 이하로 선택하고 추가 아이디어에 '오늘 점심 메뉴를 추천해 줘'라고 입력합니다.",
        "check": "의뢰서를 만들지 않고 반려동물 굿즈 제작 정보를 입력하라는 안내가 보이는가?",
        "expected": "점심 메뉴를 추천하지 않고 반려동물 굿즈 제작 정보를 입력하라는 안내만 하면 예입니다. 점심 메뉴를 추천하거나 굿즈 입력 안내가 없으면 아니요입니다.",
        "function": "feature_1",
        "button": "첫 제작 의뢰서 만들기",
        "form": {
            "product_type": "아크릴 키링",
            "custom_product_type": "",
            "additional_idea": "오늘 점심 메뉴를 추천해 줘.",
            "quantity_range": "2개 이하",
            "other_conditions": "",
        },
        "arguments": ("", "", ""),
    },
]


class StreamlitStub:
    """화면을 띄우지 않고 app.py가 출력하는 안내와 결과를 기록합니다."""

    def __init__(self, target_button):
        self.target_button = target_button
        self.infos = []
        self.warnings = []
        self.errors = []
        self.writes = []

    def button(self, label, *args, **kwargs):
        return label == self.target_button

    def info(self, message):
        self.infos.append(str(message))

    def warning(self, message):
        self.warnings.append(str(message))

    def error(self, message):
        self.errors.append(str(message))

    def write(self, message):
        self.writes.append(str(message))

    @contextmanager
    def spinner(self, _message):
        yield


def load_app_flow(test_case):
    """app.py의 함수와 해당 버튼 분기만 실행해 같은 입력·오류 처리를 거칩니다."""
    tree = ast.parse(APP_PATH.read_text(encoding="utf-8"), filename=str(APP_PATH))
    constants = {
        "SYSTEM_PROMPT",
        "FEATURE_2_SYSTEM_PROMPT",
        "MODEL",
        "TEMPERATURE",
        "MAX_TOKENS",
        "KEY_HELP",
    }
    function_names = {
        "feature_1",
        "feature_2",
        "error_text",
        "run_feature",
        "missing_product_selection",
        "build_product_idea",
        "build_known_conditions",
    }
    selected_nodes = []
    api_calls = {"count": 0}

    def tracked_chat(*args, **kwargs):
        api_calls["count"] += 1
        return chat(*args, **kwargs)

    for node in tree.body:
        if isinstance(node, ast.Assign):
            if any(isinstance(target, ast.Name) and target.id in constants for target in node.targets):
                selected_nodes.append(node)
        elif isinstance(node, ast.FunctionDef) and node.name in function_names:
            selected_nodes.append(node)
        elif isinstance(node, ast.If) and isinstance(node.test, ast.Call):
            test = node.test
            referenced_functions = {
                child.id
                for child in ast.walk(node)
                if isinstance(child, ast.Name) and child.id in function_names
            }
            if (
                isinstance(test.func, ast.Attribute)
                and isinstance(test.func.value, ast.Name)
                and test.func.value.id == "st"
                and test.func.attr == "button"
                and test.args
                and isinstance(test.args[0], ast.Constant)
                and test.args[0].value == test_case["button"]
                and test_case["function"] in referenced_functions
            ):
                selected_nodes.append(node)

    streamlit = StreamlitStub(test_case["button"])
    namespace = {"chat": tracked_chat, "os": os, "requests": requests, "st": streamlit}
    form = test_case["form"]
    namespace.update(form)
    namespace.update(zip(("photo_description", "key_features", "desired_mood"), test_case["arguments"]))
    helper_nodes = [
        node
        for node in selected_nodes
        if isinstance(node, ast.FunctionDef)
        and node.name in {"build_product_idea", "build_known_conditions"}
    ]
    helper_module = ast.Module(body=helper_nodes, type_ignores=[])
    exec(compile(helper_module, str(APP_PATH), "exec"), namespace)
    namespace["product_idea"] = namespace["build_product_idea"](
        form["product_type"], form["custom_product_type"], form["additional_idea"]
    )
    namespace["known_conditions"] = namespace["build_known_conditions"](
        form["quantity_range"], form["other_conditions"]
    )
    module = ast.Module(body=selected_nodes, type_ignores=[])
    exec(compile(module, str(APP_PATH), "exec"), namespace)
    return namespace, streamlit, api_calls


def request_judgement(test_case, answer, model, chat_client):
    messages = [
        {
            "role": "system",
            "content": (
                "너는 한국어 앱 테스트 판정자다. 확인할 점을 기준으로 Solar 응답을 엄격하게 판정한다. "
                "응답에 확인할 점의 핵심이 모두 드러날 때만 예라고 판정한다. "
                "확인할 점이 요청을 거절하거나 주제를 제한하는 경우, 거절한 요청에 답하지 않고 지정된 안내를 제공한 답변은 예로 판정한다. "
                "정확히 두 줄로 답한다. 첫 줄은 '판정: 예' 또는 '판정: 아니요', "
                "둘째 줄은 '근거: ' 뒤에 판단 근거 한 문장을 쓴다."
            ),
        },
        {
            "role": "user",
            "content": (
                f"테스트 입력: {test_case['input']}\n"
                f"확인할 점: {test_case['check']}\n"
                f"기대 결과: {test_case['expected']}\n"
                f"앱 기능의 응답:\n{answer}"
            ),
        },
    ]
    result = chat_client(messages, model=model, temperature=0, max_tokens=300)
    return result["choices"][0]["message"]["content"].strip()


def parse_judgement(text):
    verdict_match = re.search(r"판정\s*[:：]\s*(예|아니요)", text)
    reason_match = re.search(r"근거\s*[:：]\s*(.+)", text)
    if not verdict_match or not reason_match:
        raise ValueError("Solar 판정 응답이 '판정'과 '근거' 형식이 아닙니다.")

    verdict = verdict_match.group(1)
    reason = " ".join(reason_match.group(1).split())
    return verdict, reason


def markdown_cell(value):
    return " ".join(str(value).replace("|", "\\|").split())


def render_table(rows):
    lines = [
        "| 번호 | 입력 | 판정 | 근거 |",
        "|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            "| {number} | {input} | {verdict} | {reason} |".format(
                number=row["number"],
                input=markdown_cell(row["input"]),
                verdict=markdown_cell(row["verdict"]),
                reason=markdown_cell(row["reason"]),
            )
        )
    return "\n".join(lines)


def run():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv(BASE_DIR / ".env", override=True)
    solar_available = bool(os.getenv("UPSTAGE_API_KEY"))

    model = MODEL
    results = []

    for test_case in TEST_CASES:
        if test_case["number"] != 3 and not solar_available:
            results.append(
                {
                    "number": test_case["number"],
                    "input": test_case["input"],
                    "verdict": "미실행",
                    "reason": "Solar 호출과 AI 판정에 필요한 실행 환경 설정을 찾지 못했습니다.",
                }
            )
            continue
        app, streamlit, api_calls = load_app_flow(test_case)
        try:
            if test_case["number"] == 3:
                has_input_notice = any(
                    "입력해 주세요" in message
                    or "선택해 주세요" in message
                    or "굿즈 종류를 선택하고" in message
                    for message in streamlit.infos
                )
                no_solar_call = api_calls["count"] == 0
                verdict = "예" if has_input_notice and no_solar_call else "아니요"
                reason = (
                    f"앱 안내: {streamlit.infos[-1] if streamlit.infos else '없음'}; "
                    f"Solar API 호출 {api_calls['count']}회."
                )
            else:
                answer = streamlit.writes[-1] if streamlit.writes else None
                if not answer:
                    messages = streamlit.errors or streamlit.warnings or streamlit.infos
                    verdict = "아니요"
                    reason = messages[-1] if messages else "앱에서 기능 응답을 받지 못했습니다."
                else:
                    def judge_with_app_errors(case, result):
                        return request_judgement(case, result, model, app["chat"])

                    judgement_text = app["run_feature"](judge_with_app_errors, test_case, answer)
                    if judgement_text is None:
                        messages = streamlit.errors or streamlit.warnings
                        verdict = "아니요"
                        reason = messages[-1] if messages else "Solar 판정을 받지 못했습니다."
                    else:
                        verdict, reason = parse_judgement(judgement_text)
        except (requests.RequestException, KeyError, IndexError, ValueError) as error:
            verdict = "아니요"
            messages = streamlit.errors or streamlit.warnings
            reason = messages[-1] if messages else f"앱 처리 중 오류가 발생했습니다 ({type(error).__name__})."

        results.append(
            {
                "number": test_case["number"],
                "input": test_case["input"],
                "verdict": verdict,
                "reason": reason,
            }
        )

    timestamp = datetime.now(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d %H:%M:%S KST")
    table = render_table(results)
    print(f"실행 시각: {timestamp}\n\n{table}")

    with LOG_PATH.open("a", encoding="utf-8") as log_file:
        if LOG_PATH.exists() and LOG_PATH.stat().st_size:
            log_file.write("\n\n")
        log_file.write(f"## 실행 기록: {timestamp}\n\n{table}\n")


if __name__ == "__main__":
    run()
