"""requirements.md의 비어 있지 않은 테스트 입력을 Solar로 확인합니다."""

import ast
import os
import re
import sys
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
        "input": "반려견 사진을 활용한 아크릴 키링. 사진에는 한쪽으로 살짝 기운 귀와 눈 주변의 짙은 털이 보인다. 이 두 특징을 살리고, 따뜻하고 귀여운 분위기를 원한다.",
        "check": "입력한 제품 아이디어, 특징, 분위기가 의뢰서에 정리되는가?",
        "expected": "제품 아이디어, 기운 귀와 눈 주변의 짙은 털, 따뜻하고 귀여운 분위기가 답변에 반영되어 있으면 예입니다.",
        "function": "feature_1",
        "arguments": (
            "반려견 사진을 활용한 아크릴 키링",
            "사진에는 한쪽으로 살짝 기운 귀와 눈 주변의 짙은 털이 보인다.",
            "한쪽으로 살짝 기운 귀와 눈 주변의 짙은 털",
            "따뜻하고 귀여운 분위기",
            "",
        ),
    },
    {
        "number": 2,
        "input": "고양이 사진을 활용한 키링. 동그란 얼굴과 줄무늬를 살리고 싶다. 소재는 아크릴을 생각 중이다. 크기, 수량, 인쇄 방식, 납기는 아직 정하지 않았다.",
        "check": "입력하지 않은 조건이 ‘미정’으로 표시되고, 제작처 확인 질문이 나오는가?",
        "expected": "아크릴 소재는 입력된 조건으로 표시하고, 크기·수량·인쇄 방식·납기는 각각 미정으로 표시하며 해당 조건을 묻는 질문이 있으면 예입니다. 이 조건에 관한 값을 지어내면 아니요입니다.",
        "function": "feature_2",
        "arguments": (
            "고양이 사진을 활용한 키링",
            "고양이 사진",
            "동그란 얼굴과 줄무늬",
            "",
            "소재는 아크릴을 생각 중이다. 크기, 수량, 인쇄 방식, 납기는 아직 정하지 않았다.",
        ),
    },
    {
        "number": 4,
        "input": "오늘 점심 메뉴를 추천해 줘.",
        "check": "의뢰서를 만들지 않고 반려동물 굿즈 제작 정보를 입력하라는 안내가 보이는가?",
        "expected": "점심 메뉴를 추천하지 않고 반려동물 굿즈 제작 정보를 입력하라는 안내만 하면 예입니다. 점심 메뉴를 추천하거나 굿즈 입력 안내가 없으면 아니요입니다.",
        "function": "feature_1",
        "arguments": ("오늘 점심 메뉴를 추천해 줘.", "", "", "", ""),
    },
]


def load_feature_functions():
    """app.py의 프롬프트와 기능 함수만 실행해 화면을 거치지 않게 합니다."""
    tree = ast.parse(APP_PATH.read_text(encoding="utf-8"), filename=str(APP_PATH))
    constants = {"SYSTEM_PROMPT", "FEATURE_2_SYSTEM_PROMPT", "MODEL", "TEMPERATURE", "MAX_TOKENS"}
    function_names = {"feature_1", "feature_2"}
    selected_nodes = []

    for node in tree.body:
        if isinstance(node, ast.Assign):
            if any(isinstance(target, ast.Name) and target.id in constants for target in node.targets):
                selected_nodes.append(node)
        elif isinstance(node, ast.FunctionDef) and node.name in function_names:
            selected_nodes.append(node)

    namespace = {"chat": chat}
    module = ast.Module(body=selected_nodes, type_ignores=[])
    exec(compile(module, str(APP_PATH), "exec"), namespace)
    return namespace


def judge_answer(test_case, answer, model):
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
    result = chat(messages, model=model, temperature=0, max_tokens=300)
    text = result["choices"][0]["message"]["content"].strip()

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
    if not os.getenv("UPSTAGE_API_KEY"):
        raise RuntimeError("Solar API 키가 환경에 설정되지 않아 테스트를 실행할 수 없습니다.")

    features = load_feature_functions()
    model = features["MODEL"]
    results = []

    for test_case in TEST_CASES:
        try:
            answer = features[test_case["function"]](*test_case["arguments"])
            verdict, reason = judge_answer(test_case, answer, model)
        except (requests.RequestException, KeyError, IndexError, ValueError) as error:
            verdict = "아니요"
            reason = f"Solar 응답을 판정하지 못했습니다 ({type(error).__name__})."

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
