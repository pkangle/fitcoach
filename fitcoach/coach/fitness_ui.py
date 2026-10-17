"""健身界面的共用版式。"""
from datetime import date
import streamlit as st


def app_style():
    st.html('''<style>
    .stMain [data-testid="stCaptionContainer"] p{font-size:13px;line-height:1.5;color:#657269;}
    .stMain [data-testid="stMarkdownContainer"] p{line-height:1.6;}
    .stMain [data-testid="stMetricValue"]{font-size:24px;}
    [class*="st-key-workout_card_"]{padding:14px!important;}
    [class*="st-key-set_grid_"] button{border-radius:8px;min-height:36px;height:36px;padding:0 8px;font-weight:600;}
    .st-key-rest_corner{position:fixed;right:18px;bottom:18px;width:175px;z-index:80;background:var(--background-color,#fafaf5);border-radius:14px;box-shadow:0 3px 18px #0002;}
    @media(max-width:640px){.st-key-rest_corner{right:10px;bottom:10px;width:160px;}}
    </style>''')


def date_label(day=None):
    day=day or date.today()
    return f'{day.month}月{day.day}日 周'+"一二三四五六日"[day.weekday()]


def short_title(title):
    parts=[x.strip() for x in title.split("·")]
    parts=[x for x in parts if x not in ("减脂","增肌","维持","不确定")]
    result=" · ".join(parts) or "力量训练"
    return result.replace("全身交替重点","全身训练 ").replace("上肢 · 上肢","上肢").replace("下肢 · 腿","下肢训练 ")


def kcal_range(low,high):
    return str(round(low)) if round(low)==round(high) else f'{round(low)}–{round(high)}'
