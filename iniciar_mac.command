#!/bin/bash
cd "$(dirname "$0")" || exit 1
python3 -c "import streamlit, plotly, pandas" 2>/dev/null || python3 -m pip install -r requirements.txt
python3 -m streamlit run app.py
