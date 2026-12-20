import os

import requests
import streamlit as st

st.set_page_config(page_title="Amazon Reviews Sentiment")
st.title("Amazon Reviews — sentiment")

api_url = st.sidebar.text_input(
    "Model API URL",
    os.getenv(
        "MODEL_API_URL",
        "http://localhost:8082/serve/sentiment_analyze/1",
    ),
)

text = st.text_area("Review text", height=200)

if st.button("Classify"):
    if not text.strip():
        st.warning("Enter a review.")
    else:
        try:
            response = requests.post(
                api_url,
                json={"text": text},
                timeout=60,
            )
            response.raise_for_status()
            payload = response.json()

            values = payload.get("y", [])
            label_id = (
                values[0]
                if isinstance(values, list) and values
                else values
            )
            label = {1: "Negative", 2: "Positive"}.get(
                label_id,
                f"Class {label_id}",
            )

            st.success(label)
            st.json(payload)

        except Exception as exc:
            st.error(f"Request failed: {exc}")