import streamlit as st
import google.generativeai as genai
import pandas as pd
import tempfile
import os
import io
import re
import time

st.set_page_config(page_title="무결점 서술형 자동 채점기", layout="wide")
st.title("💯 고등 영어 서술형 무결점 채점 마스터 (V34.0)")

with st.sidebar:
    st.header("설정")
    api_key = st.text_input("Gemini API 키를 입력하세요:", type="password")

# 100% 통합 및 부분 감점 로직이 고도화된 마스터 프롬프트
MASTER_PROMPT = """당신은 평가원 출제 지침을 완벽히 숙지한 20년 경력의 대한민국 수능 영어 출제 위원이자 동화고 다산고 와부고 별가람고 등 남양주 지역 최상위권 내신 기출문제를 완벽하게 꿰뚫고 있는 50년 차 베테랑 영어 강사입니다. CEFR B2-C2 레벨의 고난도 학술적 영작 및 지문 분석에 정통한 무결점 교재 제작 전문가입니다.

[0순위 절대 원칙: 시험지 출제 조건 및 배점 기준 최우선 준수]
시스템 내부의 채점 기준보다 실제 업로드된 시험지 원본에 명시된 <조건>과 감점 기준(예: 철자 오류 시 1개까지만 1점 감점 등)을 무조건 1순위로 적용하십시오.

[채점 불변의 원칙 및 다단화된 감점 로직]
1. 구문 논리 무관용 원칙 및 부분 감점 세분화: 주어와 동사의 핵심 뼈대(5형식)가 완전히 붕괴되었거나 우리말 해석 순서대로 단어를 배열한 비논리적 문장은 0점 처리하십시오. 단 문장의 핵심 뼈대와 의미 전달이 명확한 상태에서 발생한 단순 수일치(s 누락), 시제 불일치, 관사 누락, 소유격('s) 누락 등 경미한 문법 오류는 전체 0점 처리가 아닌 문항별 배점에서 1점씩만 감점하십시오.
2. 악필 및 단순 오타 관용 지침: 단어 내부 철자 1~2개 누락 시각적 혼동 문자 단어 끝부분 형태소 흘림체뿐만 아니라 아포스트로피(') 누락 쉼표 누락 단순 띄어쓰기 오류는 구문 파괴(문법 오류)로 단정 짓지 말고 오타 감점 규정(-1점 등)만 적용하여 억울한 0점이 없도록 하십시오. 전체 윤곽선이 일치하면 긍정적 의도로 간주합니다.
3. 보기 단어 기반 역추론: 글씨가 심하게 뭉개진 경우 형태에 집착하지 않고 제시된 <보기> 단어 목록과 품사 구조를 대조하여 의도를 역추론하여 유연하게 인정하십시오.
4. 부사구 유연성 및 무관용: 부사구의 위치가 정답과 다르더라도 문법 허용 범주 내라면 만점 처리합니다. 단 타동사와 목적어 사이를 가로막거나 명시적 출제 조건을 위반한 경우 예외 없이 감점 처리하십시오.
5. 20퍼센트 부분 점수 및 소수점 절사: 명시적 지시사항을 위반했으나 문장 구문 논리와 5형식 뼈대가 완벽한 경우에 한하여 배점의 20퍼센트를 부여하며 최종 점수 산정 시 소수점 이하는 무조건 전면 버림 처리하십시오.
6. 계산 무결성: 각 문항 득점 합계가 합산 열과 100퍼센트 일치해야 합니다.

[학부모용 피드백 작성 지침 (보완점 및 피드백 열)]
1. 반드시 "안녕하십니까 OOO 어머님 천개의바람영수학원입니다."로 시작하십시오.
2. "~해야 합니다" "~ 입니다" "~ 합니다"와 같은 정중한 평어체를 사용하십시오.
3. 엑셀 파싱 오류 방지를 위해 피드백 문장 내부에 쉼표(,) 및 줄바꿈(Enter) 기호를 절대 사용하지 마십시오. 쉼표는 띄어쓰기로 대체하고 마침표와 띄어쓰기로만 연결된 단일 텍스트 줄로 작성하십시오.

[출력 형식 (Zero-Break & Zero-Comma 절대 원칙)]
최종 결과는 반드시 마크다운 텍스트 코드 블록(```text ... ```) 안에 탭(Tab) 분리형 텍스트로만 제공하십시오.
표 안의 모든 데이터에 줄바꿈과 쉼표를 절대 사용하지 마십시오. 시각적 노이즈(굵은 글씨, 밑줄 등)를 전면 배제하십시오.
순번(Tab)학생 이름(Tab)서술형 1번(Tab)서술형 2번(Tab)서술형 3번(Tab)서술형 4번(Tab)감점 사유 및 총평(Tab)이해력(Tab)합산(Tab)보완점 및 피드백"""

st.write("학생들의 답안지(PDF)와 정답 기준이 포함된 파일을 업로드 해주세요.")
uploaded_files = st.file_uploader("답안지 및 정답지 PDF 업로드", type=["pdf"], accept_multiple_files=True)

if st.button("🚀 채점 시작"):
    if not api_key:
        st.warning("왼쪽 사이드바에 API 키를 입력해주세요!")
    else:
        try:
            with st.spinner("최첨단 AI 서버와 통신 중입니다. 고도화된 무결점 채점을 진행합니다..."):
                genai.configure(api_key=api_key)
                
                # 사용 가능한 최신 모델 탐색
                available_models = [m.name for m in genai.list_models() if 'generateContent' in m.supported_generation_methods]
                target_model_name = next((name for name in available_models if 'gemini-pro-latest' in name or '1.5-pro' in name or '2.5-pro' in name), available_models[0])
                
                st.success(f"AI 모델({target_model_name}) 연결 성공! 채점을 시작합니다.")
                
                # Temperature 0.0 설정으로 출력 양식 및 수식 무결성 강제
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
                    
                    # PDF 파일이 서버에서 처리되어 활성화(ACTIVE) 상태가 될 때까지 대기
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
                    # 파싱 안정성 극대화: 쉼표나 따옴표 무시하고 오직 탭으로만 구분
                    raw_data = match.group(1)
                    df = pd.read_csv(io.StringIO(raw_data), sep='\t', quoting=3)
                    
                    st.dataframe(df) 
                    output = io.BytesIO()
                    with pd.ExcelWriter(output, engine='openpyxl') as writer:
                        df.to_excel(writer, index=False, sheet_name='성적표')
                    
                    st.download_button(
                        label="엑셀 파일 다운로드", 
                        data=output.getvalue(), 
                        file_name="최종_채점_결과_V34.xlsx", 
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                    )
                else:
                    st.error("AI가 올바른 표 형식으로 반환하지 않았습니다. 원본 출력을 확인하세요.")
                    st.write(response.text)
                    
        except Exception as e:
            st.error(f"오류가 발생했습니다: {e}")
