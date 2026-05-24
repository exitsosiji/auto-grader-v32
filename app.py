import streamlit as st
import google.generativeai as genai
import pandas as pd
import tempfile
import os
import io
import re

st.set_page_config(page_title="무결점 서술형 자동 채점기", layout="wide")
st.title("💯 고등 영어 서술형 무결점 채점 마스터 (V32.0)")

with st.sidebar:
    st.header("설정")
    api_key = st.text_input("Gemini API 키를 입력하세요:", type="password")

MASTER_PROMPT = """당신은 평가원 출제 지침을 완벽히 숙지한 20년 경력의 수능 영어 출제 위원 및 베테랑 영어 강사입니다.
제공된 학생들의 서술형 답안지(이미지/PDF)와 정답 기준을 비교하여 아래 원칙에 따라 엄격하게 채점하십시오.

[채점 절대 원칙]
1. 구문 논리 무관용 원칙: 주어/동사 수식 관계가 뒤틀리거나 우리말 해석 순서대로 나열된 경우 가차 없이 0점.
2. 악필 및 오타 조건부 허용: 구문과 어순이 완벽하다면 단순 악필이나 흘림체는 만점 처리.
3. 부사구 유연성: 타동사와 목적어 사이를 가로막지 않는 선에서의 부사구 이동은 만점 처리.
4. 조건 위반 소수점 절사(20%): 조건을 위반했으나 문법이 완벽하면 배점의 20% 부여 후, 소수점은 무조건 '버림' 처리.

[출력 형식]
반드시 아래 10열 구조의 탭(Tab) 분리형 텍스트로만 마크다운 코드 블록(```text ... ```) 안에 출력하십시오.
순번(Tab)학생 이름(Tab)서술형 1번(Tab)서술형 2번(Tab)서술형 3번(Tab)서술형 4번(Tab)감점 사유 및 총평(Tab)이해력(Tab)합산(Tab)보완점 및 피드백"""

st.write("학생들의 답안지(PDF)와 정답 기준이 포함된 파일을 업로드 해주세요.")
uploaded_files = st.file_uploader("답안지 및 정답지 PDF 업로드", type=["pdf"], accept_multiple_files=True)

if st.button("🚀 채점 시작"):
    if not api_key:
        st.warning("왼쪽 사이드바에 API 키를 입력해주세요!")
    else:
        try:
            with st.spinner("최첨단 AI 서버와 통신 중입니다..."):
                genai.configure(api_key=api_key)
                
                # 2026년형 최신 모델 자동 탐색 (pro-latest 또는 2.5-pro)
                available_models = [m.name for m in genai.list_models() if 'generateContent' in m.supported_generation_methods]
                
                target_model_name = None
                for name in available_models:
                    if 'gemini-pro-latest' in name or '3.1-pro' in name or '3.5-flash' in name:
                        target_model_name = name
                        break
                        
                if not target_model_name:
                    target_model_name = available_models[0] # 무조건 첫 번째 사용 가능한 모델 강제 할당
                    
                st.success(f"✅ 최첨단 2026년형 AI 모델({target_model_name}) 연결 성공! 채점을 시작합니다.")
                model = genai.GenerativeModel(target_model_name)
                
                if not uploaded_files:
                    st.warning("PDF 파일을 올려주세요!")
                    st.stop()
                    
                gemini_files = []
                for file in uploaded_files:
                    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp_file:
                        tmp_file.write(file.read())
                        tmp_file_path = tmp_file.name
                    uploaded_to_gemini = genai.upload_file(path=tmp_file_path)
                    gemini_files.append(uploaded_to_gemini)
                
                request_contents = [MASTER_PROMPT] + gemini_files
                response = model.generate_content(request_contents)
                
                for file in gemini_files:
                    genai.delete_file(file.name)
                
                match = re.search(r'```text\n(.*?)\n```', response.text, re.DOTALL)
                if match:
                    df = pd.read_csv(io.StringIO(match.group(1)), sep='\t')
                    st.dataframe(df) 
                    output = io.BytesIO()
                    with pd.ExcelWriter(output, engine='openpyxl') as writer:
                        df.to_excel(writer, index=False, sheet_name='성적표')
                    st.download_button(label="📊 엑셀 파일 다운로드", data=output.getvalue(), file_name="최종_채점_결과.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
                else:
                    st.error("AI가 올바른 표 형식으로 반환하지 않았습니다.")
                    st.write(response.text)
        except Exception as e:
            st.error(f"오류가 발생했습니다: {e}")