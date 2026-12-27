import streamlit as st

from guards import guard
from rag import load_rag_store, answer_question


st.set_page_config(
    page_title="Airtel Care and Retention Desk",
    page_icon="📞",
    layout="centered"
)

st.title("Airtel Care and Retention Desk")


@st.cache_resource
def get_rag_store():
    return load_rag_store()


store = get_rag_store()


if "history" not in st.session_state:
    st.session_state.history = []


question = st.text_input("Ask the care desk", key="question")

if st.button("Ask", key="ask"):
    decision = guard(question)

    if decision != "allow":
        outcome = f"Blocked: {decision}"
        st.warning(outcome)

    else:
        answer = answer_question(question, store)

        fallback = "I don't have the information. Please contact support."
        refusal = "I can only help with telecom questions."

        if answer in (fallback, refusal):
            outcome = answer
            st.error(answer)
        else:
            outcome = answer
            st.success(answer)

    st.session_state.history.append({
        "question": question,
        "outcome": outcome
    })


st.sidebar.title("Question History")

for item in reversed(st.session_state.history):
    st.sidebar.markdown(
        f"**Question:** {item['question']}"
    )
    st.sidebar.markdown(
        f"**Outcome:** {item['outcome']}"
    )
    st.sidebar.divider()
