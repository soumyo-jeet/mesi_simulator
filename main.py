import streamlit as st
from logic import MESISimulator
from ui import render_app


def get_simulator() -> MESISimulator:
    if "sim" not in st.session_state:
        st.session_state.sim = MESISimulator()
    return st.session_state.sim


def main() -> None:
    sim = get_simulator()
    render_app(sim)


if __name__ == "__main__":
    main()
