import streamlit as st

st.set_page_config(
    page_title="FinBot - Financial Advisor",
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for a premium feel
st.markdown("""
<style>
    .main {
        background: linear-gradient(135deg, #1e1e2f 0%, #121212 100%);
        color: #ffffff;
    }
    .stButton>button {
        width: 100%;
        border-radius: 5px;
        height: 3em;
        background-color: #4CAF50;
        color: white;
    }
    .title-text {
        font-family: 'Inter', sans-serif;
        font-weight: 700;
        background: -webkit-linear-gradient(#4CAF50, #2E7D32);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-size: 3rem;
        margin-bottom: 0.5rem;
    }
    .subtitle-text {
        font-size: 1.2rem;
        color: #b0b0b0;
        margin-bottom: 2rem;
    }
</style>
""", unsafe_allow_html=True)

st.markdown('<h1 class="title-text">FinBot</h1>', unsafe_allow_html=True)
st.markdown('<p class="subtitle-text">Your AI-Powered Financial Advisor & Market Analyst</p>', unsafe_allow_html=True)

col1, col2 = st.columns([2, 1])

with col1:
    st.markdown("""
    ### Welcome to your personal financial companion.
    
    FinBot helps you navigate the complexities of the stock market using state-of-the-art Machine Learning and Generative AI.
    
    **What you can do:**
    - **Personalized Risk Assessment**: Discover your investment profile.
    - **Market Insights**: Track your favorite tickers with real-time data.
    - **AI Predictions**: Use XGBoost models to forecast market trends.
    - **LLM-Driven Advice**: Get balanced, educational summaries of market data.
    - **Strategy Backtesting**: See how our AI strategies performed historically.
    """)

with col2:
    st.info("### Get Started")
    st.write("Please visit the **Auth** page in the sidebar to log in or create an account.")
    
    if st.button("Go to Auth Page"):
        st.switch_page("pages/1_Auth.py")

st.divider()
st.caption("© 2026 FinBot FYP Project. Educational purposes only. Not financial advice.")