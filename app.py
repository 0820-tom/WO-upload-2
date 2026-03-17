import streamlit as st
import tempfile
import os
import json
import time

from automation_core import (
    extract_pdf_text,
    parse_pdf_data,
    rename_files_based_on_data,
    load_config,
    load_json,
    save_json,
    save_config,
    run_automation,
    CRO_DB_PATH,
)

import asyncio
import sys

if sys.platform.startswith("win"):
    try:
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    except Exception:
        pass

# app.py와 main_watcher.py가 공유하는 파일
PARSED_DATA_PATH = "parsed_data.json"

st.set_page_config(page_title="업무의뢰서 자동입력", layout="wide", page_icon="🤖")
st.title("📄 업무의뢰서 자동입력 및 폼 채우기")

# ── State 초기화 ──────────────────────────────────────────
if "pdf_parsed" not in st.session_state:
    st.session_state.pdf_parsed = False
if "data" not in st.session_state:
    st.session_state.data = {}
if "last_timestamp" not in st.session_state:
    st.session_state.last_timestamp = 0.0

# ── 상수 ─────────────────────────────────────────────────
CHECKBOXES = {
    "EDC": "item_22323_52866_0_0",
    "IWRS(F)": "item_22323_52865_0_0",
    "IWRS(S)": "item_22323_52864_0_0",
    "ePRO": "item_22323_291222_0_0",
    "FTP": "item_22323_4383463_0_0",
    "PSDV": "item_22323_4383464_0_0",
    "IE(F)": "item_22323_2028988_0_0",
    "IE(S)": "item_22323_2028990_0_0",
    "Central LAB": "item_22323_1249040_0_0",
    "DM": "item_22323_63688_0_0",
    "STAT": "item_22323_3129351_0_0",
    "SDTM": "item_22323_212029_0_0",
    "SAFETY": "item_22323_63689_0_0",
    "TMF": "item_22323_689306_0_0",
    "CTMS": "item_22323_63690_0_0",
    "CONSENT": "item_22323_530313_0_0",
    "DDC": "item_22323_2881324_0_0",
    "RBQM": "item_22323_3396617_0_0",
    "LMS": "item_22323_2028991_0_0",
}

CHECKBOX_RATIOS = {
    "item_22323_52866_0_0": 1,
    "item_22323_52865_0_0": 0.5,
    "item_22323_52864_0_0": 0.25,
    "item_22323_291222_0_0": 0.5,
    "item_22323_4383463_0_0": 0.5,
    "item_22323_4383464_0_0": 0.25,
    "item_22323_2028988_0_0": 0.5,
    "item_22323_2028990_0_0": 0.25,
    "item_22323_63689_0_0": 0.5,
    "item_22323_689306_0_0": 0.5,
    "item_22323_63690_0_0": 0.5,
    "item_22323_530313_0_0": 0.5,
    "item_22323_2881324_0_0": 0.5,
    "item_22323_3396617_0_0": 0.5,
    "item_22323_2028991_0_0": 0.5,
}

# ── [자동 모드] parsed_data.json 감지 ────────────────────
def check_auto_data():
    """main_watcher가 저장한 parsed_data.json을 감지해서 session에 로드"""
    if not os.path.exists(PARSED_DATA_PATH):
        return False
    try:
        with open(PARSED_DATA_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        ts = data.get("_timestamp", 0.0)
        if ts > st.session_state.last_timestamp:
            st.session_state.data = data
            st.session_state.pdf_parsed = True
            st.session_state.last_timestamp = ts
            return True
    except Exception:
        pass
    return False

# ── [수동 모드] PDF 업로드 ────────────────────────────────
st.subheader("1. 업무의뢰서 (PDF) 업로드")
col_upload, col_status = st.columns([3, 2])

with col_upload:
    uploaded_file = st.file_uploader(
        "PDF 파일을 드래그하거나 선택하세요 (Word 자동감지 중에는 불필요)",
        type="pdf"
    )

with col_status:
    # 자동 모드 상태 표시
    if os.path.exists(PARSED_DATA_PATH):
        st.success("🟢 폴더 감시 연동 중 — Word 저장 시 자동으로 데이터가 채워집니다")
    else:
        st.info("🔵 수동 모드 — PDF를 직접 업로드하세요")

# 수동 업로드 처리
if uploaded_file is not None and not st.session_state.pdf_parsed:
    with st.spinner("PDF 분석 중..."):
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            tmp.write(uploaded_file.getvalue())
            tmp_path = tmp.name
        text = extract_pdf_text(tmp_path)
        data = parse_pdf_data(text)
        st.session_state.data = data
        st.session_state.pdf_parsed = True
        st.rerun()
elif uploaded_file is None and not check_auto_data():
    # 업로드도 없고 자동 데이터도 없으면 파싱 상태 초기화
    if not st.session_state.pdf_parsed:
        st.session_state.pdf_parsed = False
else:
    # 새 자동 데이터가 감지되면 rerun
    if check_auto_data():
        st.rerun()

# ── 폼 UI ────────────────────────────────────────────────
if st.session_state.pdf_parsed:
    data = st.session_state.data
    config = load_config()
    cro_db = load_json(CRO_DB_PATH, {})

    # 자동 모드로 채워진 경우 안내
    if data.get("_auto_pdf_path"):
        st.success(f"✅ 자동 감지됨: `{os.path.basename(data['_auto_pdf_path'])}`")

    with st.expander("🛠️ 로그인 및 설정 정보", expanded=False):
        col1, col2, col3 = st.columns(3)
        site_url = col1.selectbox(
            "사이트 URL",
            ["https://cubecdms.com/login", "https://drn.cubecdms.com/login"],
            index=1 if "drn" in config.get("site_url", "") else 0,
        )
        user_id = col2.text_input("아이디 (ID)", value=config.get("id", ""))
        user_pw = col3.text_input("비밀번호 (PW)", value=config.get("pw", ""), type="password")

    col_proj, col_cro = st.columns(2)
    with col_proj:
        st.subheader("📋 과제 정보")
        protocol_title = st.text_input("임상연구제목", value=data.get("protocol_title", ""))
        protocol_no = st.text_input("Protocol No.", value=data.get("protocol_no", ""))
        phase = st.text_input("Phase", value=data.get("phase", ""))
        duration_month = st.number_input(
            "운용 기간(개월)",
            value=int(data.get("duration_month", 0)) if data.get("duration_month") else 0,
            step=1,
        )
        subject_num = st.number_input(
            "시험대상자수",
            value=int(data.get("subject_num", 0)) if data.get("subject_num") else 0,
            step=1,
        )
        monthly_fee = st.number_input(
            "월 비용 (원)",
            value=int(data.get("monthly_fee", 0)) if data.get("monthly_fee") else 0,
            step=1000,
        )
        billing_cycle = st.number_input(
            "청구 주기 (개월)",
            value=int(data.get("billing_cycle", 0)) if data.get("billing_cycle") else 0,
            step=1,
        )

    with col_cro:
        st.subheader("🤝 CRO 및 담당자 정보")
        cro_name = st.text_input("CRO 명칭", value=data.get("cro_name", ""))
        cro_info = cro_db.get(cro_name, {})
        person = st.text_input("담당자 성함", value=cro_info.get("person", ""))
        phone = st.text_input("전화번호", value=cro_info.get("phone", ""))
        email = st.text_input("이메일", value=cro_info.get("email", ""))

    st.subheader("☑️ 체크박스 선택 (PDF 자동인식)")
    cols = st.columns(4)
    selected_checkbox_ids = []

    cb_list = list(CHECKBOXES.items())
    for i, (label, cb_id) in enumerate(cb_list):
        with cols[i % 4]:
            default_val = cb_id in data.get("selected_checkbox_ids", [])
            checked = st.checkbox(label, value=default_val, key=cb_id)
            if checked:
                selected_checkbox_ids.append(cb_id)

    st.markdown("---")

    col_btn1, col_btn2 = st.columns([1, 4])
    with col_btn1:
        if st.button("🔄 초기화"):
            st.session_state.pdf_parsed = False
            st.session_state.data = {}
            # parsed_data.json 삭제해서 자동감지 리셋
            if os.path.exists(PARSED_DATA_PATH):
                os.remove(PARSED_DATA_PATH)
            st.rerun()

    with col_btn2:
        if st.button("🚀 자동화 시작"):
            save_config({"site_url": site_url, "id": user_id, "pw": user_pw})
            cro_db[cro_name] = {"person": person, "phone": phone, "email": email}
            save_json(CRO_DB_PATH, cro_db)

            if not (site_url and user_id and user_pw):
                st.error("로그인 정보를 모두 입력해주세요.")
                st.stop()
            if not duration_month > 0 or not monthly_fee > 0 or not billing_cycle > 0:
                st.error("숫자 항목(운용기간, 월비용, 청구주기)은 0보다 커야 합니다.")
                st.stop()

            total_amount = monthly_fee * billing_cycle
            total_ratio = sum(CHECKBOX_RATIOS.get(cb, 0) for cb in selected_checkbox_ids)
            checkbox_amounts = {}
            allocated_sum = 0
            for i, cb_id in enumerate(selected_checkbox_ids):
                ratio = CHECKBOX_RATIOS.get(cb_id, 0)
                if i == len(selected_checkbox_ids) - 1:
                    amount = total_amount - allocated_sum
                else:
                    amount = int(total_amount * ratio / total_ratio) if total_ratio > 0 else 0
                allocated_sum += amount
                checkbox_amounts[cb_id] = amount

            result_payload = {
                "login_data": {"login_url": site_url, "user_id": user_id, "user_pw": user_pw},
                "form_data": {
                    "protocol_title": protocol_title,
                    "protocol_no": protocol_no,
                    "phase": phase,
                    "duration_month": duration_month,
                    "subject_num": str(subject_num),
                    "monthly_fee": monthly_fee,
                    "billing_cycle": billing_cycle,
                    "total_amount": total_amount,
                    "checkbox_amounts": checkbox_amounts,
                },
                "selected_checkbox_ids": selected_checkbox_ids,
                "cro_info": {"name": cro_name, "person": person, "phone": phone, "email": email},
            }

            status_container = st.empty()

            def status_update(msg):
                status_container.info(msg)

            with st.spinner("웹 자동화 진행 중... 브라우저 창을 닫지 마세요."):
                res = run_automation(result_payload, status_callback=status_update)
            if res["success"]:
                st.success("🎉 " + res["message"])
                st.balloons()
            else:
                st.error("⛔ 자동화 실패: " + res["message"])

# ── 자동 새로고침 (3초마다 새 데이터 체크) ───────────────
else:
    time.sleep(3)
    st.rerun()
