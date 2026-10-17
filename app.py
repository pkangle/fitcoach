import streamlit as st
import pandas as pd
import mediapipe as mp
import cv2
import numpy as np

st.set_page_config(page_title="FitGuard AI - 智能体育健康助手", layout="wide")

def calculate_angle(a, b, c):
    a = np.array(a)
    b = np.array(b)
    c = np.array(c)
    
    radians = np.arctan2(c[1]-b[1], c[0]-b[0]) - np.arctan2(a[1]-b[1], a[0]-b[0])
    angle = np.abs(radians*180.0/np.pi)
    
    if angle > 180.0:
        angle = 360 - angle
        
    return angle

def main():
    st.sidebar.title("🏃‍♂️ FitGuard AI")
    app_mode = st.sidebar.selectbox("功能导航", 
        ["首页", "个人健康评估", "智能指导建议", "运动姿态纠错", "体育百科"])

    if app_mode == "首页":
        st.write("### 欢迎使用 FitGuard AI！")
        st.info("这是一个为您量身定制的体育健康智能体。")
        st.write("""
        本系统包含以下功能：
        1. **个人健康评估**：根据您的身体数据，计算 BMI、BMR、体脂率等核心指标。
        2. **智能指导建议**：提供个性化的饮食与锻炼方案（减脂/增肌）。
        3. **运动姿态纠错**：通过摄像头实时检测您的运动姿势（目前支持深蹲）。
        4. **体育百科**：获取科学的营养与运动常识。
        """)

    elif app_mode == "个人健康评估":
        show_assessment()
    
    elif app_mode == "智能指导建议":
        show_guidance()
        
    elif app_mode == "运动姿态纠错":
        show_pose_correction()
        
    elif app_mode == "体育百科":
        show_wiki()

def show_assessment():
    st.header("📊 个人健康评估")
    
    if 'user_data' not in st.session_state:
        st.info("请输入您的基本信息进行评估。")

    col1, col2 = st.columns(2)
    with col1:
        weight = st.number_input("体重 (kg)", min_value=30.0, max_value=200.0, value=70.0)
        height = st.number_input("身高 (cm)", min_value=100.0, max_value=250.0, value=175.0)
        age = st.number_input("年龄", min_value=10, max_value=100, value=25)
    
    with col2:
        gender = st.selectbox("性别", ["男", "女"])
        activity_level = st.selectbox("活动水平", [
            "久坐 (几乎不运动)", 
            "轻度活动 (每周 1-3 次)", 
            "中度活动 (每周 3-5 次)", 
            "重度活动 (每周 6-7 次)", 
            "极重度活动 (专业运动员)"
        ])
        waist = st.number_input("腰围 (cm) - 可选，用于估算体脂", min_value=40.0, max_value=150.0, value=80.0)
        
    if st.button("开始全面评估"):
        bmi = weight / ((height/100) ** 2)
        if gender == "男":
            bmr = 10 * weight + 6.25 * height - 5 * age + 5
            body_fat = (1.20 * bmi) + (0.23 * age) - 16.2
        else:
            bmr = 10 * weight + 6.25 * height - 5 * age - 161
            body_fat = (1.20 * bmi) + (0.23 * age) - 5.4
            
        activity_factors = {
            "久坐 (几乎不运动)": 1.2,
            "轻度活动 (每周 1-3 次)": 1.375,
            "中度活动 (每周 3-5 次)": 1.55,
            "重度活动 (每周 6-7 次)": 1.725,
            "极重度活动 (专业运动员)": 1.9
        }
        tdee = bmr * activity_factors[activity_level]
        ideal_min = 18.5 * ((height/100)**2)
        ideal_max = 24 * ((height/100)**2)
        water_intake = weight * 0.033
        
        st.markdown("---")
        st.subheader("核心指标")
        res_col1, res_col2, res_col3, res_col4 = st.columns(4)
        res_col1.metric("BMI", f"{bmi:.1f}")
        res_col2.metric("体脂率 (估算)", f"{body_fat:.1f}%")
        res_col3.metric("基础代谢", f"{int(bmr)} kcal")
        res_col4.metric("每日总消耗", f"{int(tdee)} kcal")
        
        st.markdown("---")
        st.subheader("健康改进建议")
        c1, c2 = st.columns(2)
        with c1:
            st.write(f"📍 **理想体重范围**: {ideal_min:.1f}kg - {ideal_max:.1f}kg")
            st.write(f"💧 **每日建议饮水量**: {water_intake:.2f} 升")
        with c2:
            status = "正常"
            if bmi >= 28: status = "肥胖"
            elif bmi >= 24: status = "超重"
            elif bmi < 18.5: status = "偏瘦"
            st.write(f"📊 **当前状态**: {status}")
        
        st.session_state['user_data'] = {
            'bmi': bmi, 'bmr': bmr, 'tdee': tdee, 
            'weight': weight, 'height': height, 
            'gender': gender, 'body_fat': body_fat,
            'status': status
        }

def show_guidance():
    st.header("🥗 智能指导建议")
    if 'user_data' not in st.session_state:
        st.warning("请先在‘个人健康评估’页面输入数据。")
        return
    data = st.session_state['user_data']
    goal = st.radio("您的运动目标", ["减脂", "增肌", "保持健康"])
    st.markdown(f"### 🎯 {goal} 专属方案")
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("🍏 饮食方案")
        if goal == "减脂":
            target_kcal = data['tdee'] - 500
            st.info(f"建议每日摄入热量: **{int(target_kcal)}** kcal")
            st.write("- **早餐**: 燕麦片 + 鸡蛋 + 无糖豆浆\n- **午餐**: 鸡胸肉/鱼肉 + 糙米饭 + 大量蔬菜\n- **晚餐**: 凉拌豆腐 + 蒸南瓜 + 西蓝花")
        elif goal == "增肌":
            target_kcal = data['tdee'] + 300
            st.info(f"建议每日摄入热量: **{int(target_kcal)}** kcal")
            st.write("- **早餐**: 全麦面包 + 牛奶 + 2个全蛋\n- **午餐**: 牛肉/瘦猪肉 + 红薯 + 炒青菜\n- **晚餐**: 三文鱼/虾仁 + 意面 + 杂菜")
        else:
            st.info(f"建议每日摄入热量: **{int(data['tdee'])}** kcal")
            st.write("- 保持营养均衡，每餐包含蛋白质、碳水和优质脂肪。")
    with col2:
        st.subheader("🏋️ 锻炼方案")
        if goal == "减脂":
            st.write("- **有氧训练**: 每周 3-4 次，每次 40 分钟\n- **力量训练**: 每周 2 次全身大肌肉群\n- **心率建议**: 130-150 bpm")
        elif goal == "增肌":
            st.write("- **有氧训练**: 每周 1-2 次低强度\n- **力量训练**: 每周 4-5 次分部位训练\n- **训练建议**: 8-12 次/组，渐进负荷")
        else:
            st.write("- 每周 150 分钟中等强度运动。")
    st.info("💡 提示：以上建议基于科学公式估算，实际执行请根据身体反馈调整。")

def show_pose_correction():
    st.header("🧘 运动姿态纠错")
    option = st.selectbox("选择练习项目", ["深蹲 (Squat)", "俯卧撑 (Push-up) - 即将上线"])
    if option == "深蹲 (Squat)":
        st.write("### 深蹲姿态实时检测")
        st.info("请确保摄像头可以看到您的全身侧面。")
        run = st.checkbox('开启摄像头')
        FRAME_WINDOW = st.image([])
        mp_pose = mp.solutions.pose
        pose = mp_pose.Pose(min_detection_confidence=0.5, min_tracking_confidence=0.5)
        mp_drawing = mp.solutions.drawing_utils
        camera = cv2.VideoCapture(0)
        counter = 0
        stage = None
        while run:
            ret, frame = camera.read()
            if not ret: break
            image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            image.flags.writeable = False
            results = pose.process(image)
            image.flags.writeable = True
            image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
            try:
                landmarks = results.pose_landmarks.landmark
                hip = [landmarks[mp_pose.PoseLandmark.LEFT_HIP.value].x, landmarks[mp_pose.PoseLandmark.LEFT_HIP.value].y]
                knee = [landmarks[mp_pose.PoseLandmark.LEFT_KNEE.value].x, landmarks[mp_pose.PoseLandmark.LEFT_KNEE.value].y]
                ankle = [landmarks[mp_pose.PoseLandmark.LEFT_ANKLE.value].x, landmarks[mp_pose.PoseLandmark.LEFT_ANKLE.value].y]
                angle = calculate_angle(hip, knee, ankle)
                cv2.putText(image, str(int(angle)), tuple(np.multiply(knee, [640, 480]).astype(int)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2, cv2.LINE_AA)
                if angle > 160: stage = "up"
                if angle < 90 and stage == 'up':
                    stage = "down"
                    counter += 1
            except: pass
            cv2.rectangle(image, (0,0), (225,73), (245,117,16), -1)
            cv2.putText(image, f'REPS: {counter}', (10,30), cv2.FONT_HERSHEY_SIMPLEX, 1, (255,255,255), 2, cv2.LINE_AA)
            cv2.putText(image, f'STAGE: {stage}', (10,60), cv2.FONT_HERSHEY_SIMPLEX, 1, (255,255,255), 2, cv2.LINE_AA)
            mp_drawing.draw_landmarks(image, results.pose_landmarks, mp_pose.POSE_CONNECTIONS)
            FRAME_WINDOW.image(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
        camera.release()

def show_wiki():
    st.header("📚 体育与健康百科")
    tab1, tab2, tab3 = st.tabs(["营养常识", "运动补剂", "常见误区"])
    with tab1:
        st.subheader("三大营养素")
        st.write("- **蛋白质**: 肌肉修复基石。")
        st.write("- **碳水**: 动力来源。")
        st.write("- **脂肪**: 激素合成关键。")
    with tab2:
        st.subheader("辅助补剂")
        st.write("- **蛋白粉**: 方便补充蛋白质。")
        st.write("- **肌酸**: 提升爆发力。")
    with tab3:
        st.error("❌ 仰卧起坐不能减肚子。")
        st.info("💡 必须通过全身热量缺口来减脂。")

if __name__ == "__main__":
    main()
