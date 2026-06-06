import streamlit as st
from typing import List
from logic import MESISimulator

TITLE = "MESI Multiprocessor Cache Simulator"
DESCRIPTION = "Visualize 4 processors with separate caches and GSM memory connected by a snopy bus."


def render_processor_control(processor_id: int, block_names: List[str]) -> None:
    with st.container():
        st.markdown(f"### Processor P{processor_id}")
        operation = st.selectbox(
            "Operation",
            ["Read", "Write"],
            key=f"op_{processor_id}",
            label_visibility="visible",
        )
        block_name = st.selectbox(
            "Select Block",
            block_names,
            key=f"block_{processor_id}",
            label_visibility="visible",
        )
        write_value = st.text_input(
            "Write Value",
            value="",
            key=f"val_{processor_id}",
            label_visibility="visible",
        )
        if st.button("Send Request", key=f"send_{processor_id}"):
            return operation, block_name, write_value
        return None, None, None


def render_caches(sim: MESISimulator) -> None:
    st.markdown("## Cache State")
    cache_columns = st.columns(4)
    for idx, cache_col in enumerate(cache_columns, start=1):
        with cache_col:
            st.markdown(f"#### Cache P{idx}")
            snapshot = sim.get_cache_snapshots()[idx - 1]
            if snapshot:
                st.table(snapshot)
            else:
                st.info("Empty cache")


def render_memory(sim: MESISimulator) -> None:
    st.markdown("## Global Shared Memory (GSM)")
    st.table(sim.get_memory_snapshot())


def render_bus_status(message: str) -> None:
    st.markdown("## Snopy Bus")
    if message:
        st.success(message)
    else:
        st.info("No requests yet. Select a processor, operation, and block to begin.")


def render_app(sim: MESISimulator) -> None:
    st.set_page_config(page_title=TITLE, layout="wide")
    st.title(TITLE)
    st.write(DESCRIPTION)

    if st.button("Reset Simulation"):
        st.session_state.clear()
        st.experimental_rerun()

    block_names = list(sim.memory.blocks.keys())
    processor_columns = st.columns(4)
    message = st.session_state.get("last_message", "")

    for idx, column in enumerate(processor_columns, start=1):
        with column:
            op, block_name, write_value = render_processor_control(idx, block_names)
            if op and block_name:
                result = sim.process_request(idx, op, block_name, write_value if op == "Write" else None)
                st.session_state["last_message"] = result["detail"]
                message = result["detail"]

    st.markdown("---")
    render_bus_status(message)
    st.markdown("---")
    render_caches(sim)
    st.markdown("---")
    render_memory(sim)
