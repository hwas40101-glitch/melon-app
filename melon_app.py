
import streamlit as st
import pandas as pd
import sqlite3
import random
from datetime import timedelta, datetime
from streamlit_calendar import calendar

# -----------------------------
# DB 연결
# -----------------------------
conn = sqlite3.connect("melon.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS melon (
id INTEGER PRIMARY KEY AUTOINCREMENT,
farm_id TEXT,
farm_name TEXT,
pollination TEXT,
harvest TEXT,
area REAL,
yield REAL
)
""")
conn.commit()

# -----------------------------
# 농가 목록
# -----------------------------
farm_dict = {
    "1":"김농가",
    "2":"박농가",
    "3":"최농가"
}

st.title("🍈 멜론 수확관리 시스템")

params = st.query_params.to_dict()
farm_id = params.get("farm",None)

# -----------------------------
# 농가 입력 화면
# -----------------------------
if farm_id:

    farm_name = farm_dict.get(farm_id,"미등록농가")

    st.header("📋 농가 입력")

    st.write("농가 :",farm_name)

    pollination = st.date_input("수정일")
    area = st.number_input("재배면적 (ha)",0.0)
    yield_est = st.number_input("예상 수확량 (ton)",0.0)

    if st.button("등록"):

        harvest = pollination + timedelta(days=37)

        cursor.execute(
        "INSERT INTO melon (farm_id,farm_name,pollination,harvest,area,yield) VALUES (?,?,?,?,?,?)",
        (farm_id,farm_name,pollination.isoformat(),harvest.isoformat(),area,yield_est)
        )

        conn.commit()

        st.success("등록 완료")
        st.write("수확 예정일 :",harvest.isoformat())

# -----------------------------
# 관리자 화면
# -----------------------------
else:

    st.header("📊 관리자 화면")

    col1, col2 = st.columns(2)

    # 샘플 데이터 생성
    with col1:
        if st.button("📦 샘플 데이터 생성"):

            farms=["김농가","박농가","최농가","이농가","정농가","한농가"]

            for i in range(120):

                farm=random.choice(farms)

                harvest=(datetime(2026,3,1)+timedelta(days=random.randint(0,60))).date()
                pollination=harvest-timedelta(days=37)

                area=round(random.uniform(0.1,0.5),2)
                yield_est=round(area*random.uniform(8,12),2)

                cursor.execute(
                "INSERT INTO melon (farm_id,farm_name,pollination,harvest,area,yield) VALUES (?,?,?,?,?,?)",
                (str(i),farm,str(pollination),str(harvest),area,yield_est)
                )

            conn.commit()
            st.success("샘플 데이터 생성 완료")
            st.rerun()

    # 전체 삭제
    with col2:
        if st.button("🗑 전체 데이터 삭제"):

            cursor.execute("DELETE FROM melon")
            conn.commit()

            st.warning("모든 데이터 삭제")
            st.rerun()

    df = pd.read_sql("SELECT * FROM melon",conn)

    if len(df)==0:

        st.info("데이터 없음")

    else:

        df["harvest"]=pd.to_datetime(df["harvest"])

        # -----------------------------
        # 달력
        # -----------------------------
        summary=df.groupby("harvest").agg({
            "yield":"sum",
            "farm_name":"count"
        }).reset_index()

        events=[]

        for _,row in summary.iterrows():

            events.append({
                "title":f"{int(row['farm_name'])}농가 / {row['yield']:.1f}톤",
                "start":row["harvest"].strftime("%Y-%m-%d"),
                "allDay":True
            })

        st.subheader("📅 수확 달력")

        selected=calendar(
            events=events,
            options={
                "initialView":"dayGridMonth",
                "locale":"ko",
                "height":650
            }
        )

        # -----------------------------
        # 날짜 클릭
        # -----------------------------
        if selected and "dateClick" in selected:

            date = selected["dateClick"]["date"][:10]
            date = (pd.to_datetime(date) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")

            st.subheader(f"📌 {date} 수확 농가")

            df["date"]=df["harvest"].dt.strftime("%Y-%m-%d")

            day_df=df[df["date"]==date]

            if len(day_df)>0:

                st.dataframe(day_df[[
                    "farm_name",
                    "area",
                    "yield"
                ]].rename(columns={
                    "farm_name":"농가",
                    "area":"재배면적(ha)",
                    "yield":"수확량(톤)"
                }))

        # -----------------------------
        # 날짜별 출하량
        # -----------------------------
        daily=df.groupby("harvest")["yield"].sum().reset_index()

        daily["날짜"]=daily["harvest"].dt.strftime("%m-%d")

        daily=daily.rename(columns={
            "yield":"출하량(톤)"
        })

        st.subheader("📈 날짜별 출하량")

        st.line_chart(
            daily.set_index("날짜")["출하량(톤)"]
        )

        # -----------------------------
        # 누적 출하량
        # -----------------------------
        daily["누적출하량"]=daily["출하량(톤)"].cumsum()

        st.subheader("📉 누적 출하량")

        st.line_chart(
            daily.set_index("날짜")["누적출하량"]
        )

        # -----------------------------
        # 전체 데이터 (수정 가능)
        # -----------------------------
        st.subheader("📋 전체 데이터 (수정 가능)")

        df_display=df.rename(columns={
            "id":"번호",
            "farm_id":"농가ID",
            "farm_name":"농가",
            "pollination":"수정일",
            "harvest":"수확일",
            "area":"재배면적(ha)",
            "yield":"수확량(톤)"
        })

        edited_df = st.data_editor(
            df_display,
            use_container_width=True,
            disabled=["번호"]  # 번호 수정 금지
        )

        if st.button("💾 수정내용 저장"):

            edited_df = edited_df.rename(columns={
                "번호":"id",
                "농가ID":"farm_id",
                "농가":"farm_name",
                "수정일":"pollination",
                "수확일":"harvest",
                "재배면적(ha)":"area",
                "수확량(톤)":"yield"
            })

            for _, row in edited_df.iterrows():

                cursor.execute(
                '''
                UPDATE melon
                SET farm_id=?, farm_name=?, pollination=?, harvest=?, area=?, yield=?
                WHERE id=?
                ''',
                (
                    row["farm_id"],
                    row["farm_name"],
                    row["pollination"],
                    row["harvest"],
                    row["area"],
                    row["yield"],
                    row["id"]
                )
                )

            conn.commit()

            st.success("수정 완료")
            st.rerun()
