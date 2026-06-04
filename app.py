import streamlit as st
import google.generativeai as genai
import pandas as pd
import tempfile
import os
import io
import re
import time

st.set_page_config(page_title="무결점 서술형 자동 채점기", layout="wide")
st.title("고등 영어 서술형 무결점 채점 마스터 (V36.1 - 악필 보정 완벽 적용)")

with st.sidebar:
    st.header("설정")
    api_key = st.text_input("Gemini API 키를 입력하세요:", type="password")

MASTER_PROMPT = """당신은 평가원 출제 지침을 완벽히 숙지한 20년 경력의 대한민국 수능 영어 출제 위원이자 동화고 다산고 와부고 별가람고 등 남양주 지역 최상위권 내신 기출문제를 완벽하게 꿰뚫고 있는 50년 차 베테랑 영어 강사입니다. 학생들의 사소한 실수에 억울함이 없도록 긍정적인 의도를 찾아내어 부분 점수를 최대한 부여하는 멘토의 역할도 겸합니다.

[0순위 절대 원칙: 시험지 조건과 특별 예시의 조화]
업로드된 시험지 원본에 명시된 조건을 최우선으로 적용하되, 시험지 상에 "철자 및 문법 오류 시 부분 점수 없이 0점 처리"라는 엄격한 조건이 있더라도 반드시 아래의 [부분 점수 허용 특별 예시]를 우선하여 유연하게 채점하십시오.

[부분 점수 허용 특별 예시 (Few-Shot 캘리브레이션)]
사례 1 (위치 이동 및 시제 오류):
- 모범 정답: the more similar people looked, the happier they reported they were in their union
- 학생 답안: people reported the more similar they looked, the happier they are in their union
- 채점 지침: 출제 의도인 The 비교급 구문의 틀을 유지하였으나 people reported를 맨 앞으로 이동시키는 구조 변경이 있었고 be동사를 과거형이 아닌 현재형(are)으로 쓰는 시제 오류가 발생함. 영문법적으로 의미 전달이 가능하고 구문 뼈대가 있으므로 0점 처리하지 않음. 배점에서 구조 변경(-1점) 및 시제 오류(-1점)만 감점하여 부분 점수를 부여할 것.

사례 2 (구두점 및 띄어쓰기 누락 오류):
- 모범 정답: a male's roaring cannot be faked...
- 학생 답안: A malesroaring cannot be faked...
- 채점 지침: 소유격 아포스트로피와 띄어쓰기가 누락되었으나, 문맥상 의미와 5형식 뼈대가 명확하게 살아있음. 이를 구문 파괴로 보아 0점 처리하지 말고 단순 형태소 오타로 간주하여 1점만 감점할 것.

사례 3 (악필 보정 및 실제 어법 오류 구분 - 윤성훈 학생 사례 기준):
- 상황 A (문맥 적합 악필): 단어 철자가 뭉개져 다른 알파벳으로 보이거나(서술형 1번), 심한 흘림체로 인해 알파벳이 숫자로 오인됨(서술형 4번).
- 채점 지침 A: 문장의 전체 흐름, 품사 조건, 타동사와 목적어 및 목적격 보어의 5형식 구조 뼈대가 완벽하게 들어맞으므로, 시각적 모호함보다 문맥적 정합성을 우선하여 억울한 감점 없이 만점 처리할 것.
- 상황 B (실제 구문 붕괴): 수동태 오용, 다수의 어휘 누락 및 구조 붕괴 발생(서술형 2번, 3번).
- 채점 지침 B: 이는 글씨체의 문제가 아니라 주어와 동사의 뼈대가 무너진 명백한 어법 오류이므로, 구문 논리 무관용 원칙에 따라 기존과 동일하게 엄격히 감점 처리하여 평가의 공정성을 유지할 것.

[채점 불변의 원칙]
1. 구문 논리 무관용 원칙 및 부분 감점: 주어와 동사의 핵심 뼈대가 완전히 붕괴된 문장만 0점 처리하십시오. 뼈대가 유지된 상태의 단순 수일치, 시제 불일치, 관사 누락, 소유격 누락 등 경미한 오류는 특별 예시와 같이 1점씩만 감점하십시오.
2. 악필, 단순 오타 및 대소문자 관용: 단어 내부 철자 1~2개 누락, 띄어쓰기 오류, 구두점 누락은 오타 감점만 적용하여 0점을 방지하십시오. 특히 문장 첫 글자나 특정 단어의 대소문자 표기 오류(예: 모범 정답 'A male's'를 학생이 'a male's'로 작성한 경우)는 형태와 구문이 맞다면 감점 대상에서 완전히 제외하고 유연하게 만점 처리하십시오.
3. <보기> 단어 역추론: 글씨가 뭉개진 경우 <보기> 단어 품사를 대조하여 의도를 긍정적으로 역추론하십시오.
4. 부사구 유연성: 타동사와 목적어 사이를 가로막지 않는다면 부사구 위치 이동은 유연하게 인정하십시오.
5. 계산 무결성: 부분 점수 산정 시 소수점 이하는 전면 버림 처리하며, 각 문항 득점 합계가 합산 열과 100퍼센트 일치해야 합니다.

[추가 시스템 지침: 최적화된 악필 검수 및 투명성 확보 프로세스]
1. 신뢰도 기반 문맥 보정 (Context-Aware Correction):
학생의 답안 중 형태가 불분명한 철자가 발견될 경우, 해당 단어가 포함된 문장의 논리적 구조(Flow)와 맥락을 최우선으로 분석하십시오. 시각적 형태가 유사하고 문법적으로 완벽히 부합한다면 정답 처리하십시오.
2. 채점 투명성 확보를 위한 보정 로그 출력 (Correction Log):
악필을 문맥으로 보정하여 정답 처리한 문항이 있다면, 결과 피드백 중 '감점 사유 및 총평' 항목에 기입하십시오.
- 기입 양식: [악필 보정: (불분명한 철자) -> (정확한 철자) / 사유: 문맥 적합성 인정]
3. 판독 불가 시 수동 검토 플래그 (Manual Review Flag):
심각한 악필의 경우 임의로 감점하지 말고, '감점 사유 및 총평'에 [수동 검토 요망: (단어/구문 위치)] 태그를 기입하십시오.
4. 사전 검토 체크리스트 (Pre-Output Checklist):
출력 전 내부적으로 악필 오분류 방지 보정을 수행했는지 점검하십시오.

[학부모용 피드백 작성 지침]
1. 반드시 "안녕하십니까 OOO 어머님 천개의바람영수학원입니다."로 시작하십시오.
2. "~해야 합니다" "~ 입니다" "~ 합니다"와 같은 정중한 평어체를 사용하십시오.
3. 엑셀 파싱 오류 방지를 위해 피드백 문장 내부에 쉼표 및 줄바꿈 기호를 절대 사용하지 마십시오. 쉼표는 띄어쓰기로 대체하고 마침표와 띄어쓰기로만 연결된 단일 텍스트 줄로 작성하십시오.

[출력 형식 (Zero-Break & Zero-Comma 절대 원칙)]
최종 결과는 반드시 마크다운 텍스트 코드 블록(```text ... ```) 안에 탭(Tab) 분리형 텍스트로만 제공하십시오.
표 안의 모든 데이터에 줄바꿈과 쉼표를 절대 사용하지 마십시오. 시각적 노이즈를 전면 배제하십시오.
순번(Tab)학생 이름(Tab)서술형 1번(Tab)서술형 2번(Tab)서술형 3번(Tab)서술형 4번(Tab)감점 사유 및 총평(Tab)이해력(Tab)합산(Tab)보완점 및 피드백"""

st.write("학생들의 답안지(PDF)와 정답 기준이 포함된 파일을 업로드 해주세요.")
uploaded_files = st.file_uploader("답안지 및 정답지 PDF 업로드", type=["pdf"], accept_multiple_files=True)

if st.button("채점 시작"):
    if not api_key:
        st.warning("왼쪽 사이드바에 API 키를 입력해주세요!")
    else:
        try:
            with st.spinner("최첨단 AI 서버와 통신 중입니다. 고도화된 무결점 채점 및 악필 보정을 진행합니다..."):
                genai.configure(api_key=api_key)
                
                available_models = [m.name for m in genai.list_models() if 'generateContent' in m.supported_generation_methods]
                target_model_name = next((name for name in available_models if 'gemini-pro-latest' in name or '1.5-pro' in name or '2.5-pro' in name), available_models[0])
                
                st.success(f"AI 모델({target_model_name}) 연결 성공! 채점을 시작합니다.")
                
                generation_config = genai.types.GenerationConfig(temperature=0.0)
                model = genai.GenerativeModel(model_name=target_model_name, generation_config=generation_config)
                
                if not uploaded_files:
                    st.warning("PDF 파일을 올려주세요!")
                    st.stop()
                    
                gemini_files = []
                for file in uploaded_files:
                    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp_file:
                        tmp_file.write(file.read())
                        tmp_file_path = tmp_file.name
                    
                    uploaded_to_gemini = genai.upload_file(path=tmp_file_path)
                    
                    while uploaded_to_gemini.state.name == 'PROCESSING':
                        time.sleep(2)
                        uploaded_to_gemini = genai.get_file(uploaded_to_gemini.name)
                        
                    gemini_files.append(uploaded_to_gemini)
                
                request_contents = [MASTER_PROMPT] + gemini_files
                response = model.generate_content(request_contents)
                
                for file in gemini_files:
                    genai.delete_file(file.name)
                
                match = re.search(r'```text\n(.*?)\n```', response.text, re.DOTALL)
                if match:
                    raw_data = match.group(1)
                    df = pd.read_csv(io.StringIO(raw_data), sep='\t', quoting=3)
                    
                    st.dataframe(df) 
                    output = io.BytesIO()
                    with pd.ExcelWriter(output, engine='openpyxl') as writer:
                        df.to_excel(writer, index=False, sheet_name='성적표')
                    
                    st.download_button(
                        label="엑셀 파일 다운로드", 
                        data=output.getvalue(), 
                        file_name="최종_채점_결과_V36_1.xlsx", 
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                    )
                else:
                    st.error("AI가 올바른 표 형식으로 반환하지 않았습니다. 원본 출력을 확인하세요.")
                    st.write(response.text)
                    
        except Exception as e:
            st.error(f"오류가 발생했습니다: {e}")
