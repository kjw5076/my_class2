"""
할 일(To-Do) 단일 페이지 앱
- st.session_state 로 세션 내 상태 유지 (외부 DB 없음)
- 할 일 추가 / 완료 체크 / 삭제 기능
- 하위 목록 지원: 하위 항목이 모두 완료되면 상위 자동 완료
- 완료/미완료 개수 요약 표시
"""

import streamlit as st

# ── 상수 ──────────────────────────────────────────────────────────────────────
MAX_TODO_LENGTH: int = 100     # 상위 할 일 텍스트 최대 글자 수
MAX_SUBTODO_LENGTH: int = 100  # 하위 할 일 텍스트 최대 글자 수
APP_TITLE: str = "📝 할 일 목록"


# ── 세션 초기화 ───────────────────────────────────────────────────────────────
def init_session_state() -> None:
    """세션 상태를 초기화한다. 최초 1회만 실행된다."""
    if "todos" not in st.session_state:
        # 각 항목: {"id": int, "text": str, "done": bool, "subtodos": list[dict]}
        st.session_state.todos: list[dict] = []
    else:
        # 기존 데이터에 subtodos 필드가 없으면 마이그레이션
        for todo in st.session_state.todos:
            if "subtodos" not in todo:
                todo["subtodos"] = []

    if "next_id" not in st.session_state:
        st.session_state.next_id: int = 1

    if "all_done_notified" not in st.session_state:
        # 모두 완료 알림을 이미 보여줬는지 추적 (중복 방지)
        st.session_state.all_done_notified: bool = False

    if "expand_sub" not in st.session_state:
        # 하위 항목 입력 폼 펼침 상태: {parent_id: bool}
        st.session_state.expand_sub: dict = {}


# ── 핵심 로직 (UI와 분리) ─────────────────────────────────────────────────────
def _next_id() -> int:
    """고유 ID를 발급하고 카운터를 증가시킨다."""
    uid = st.session_state.next_id
    st.session_state.next_id += 1
    return uid


def sync_parent_done(todo: dict) -> None:
    """하위 항목 완료 상태를 기준으로 상위 항목의 done을 자동 동기화한다."""
    subtodos = todo.get("subtodos", [])
    if not subtodos:
        return  # 하위 없으면 동기화 불필요
    todo["done"] = all(s["done"] for s in subtodos)


def add_todo(text: str) -> None:
    """새 할 일 항목을 세션에 추가한다."""
    text = text.strip()
    if not text:
        return
    if len(text) > MAX_TODO_LENGTH:
        st.warning(f"할 일은 {MAX_TODO_LENGTH}자 이내로 입력해 주세요.")
        return
    st.session_state.todos.append(
        {"id": _next_id(), "text": text, "done": False, "subtodos": []}
    )


def toggle_todo(todo_id: int) -> None:
    """하위 항목이 없는 상위 항목의 완료 상태를 토글한다."""
    for todo in st.session_state.todos:
        if todo["id"] == todo_id:
            if not todo.get("subtodos"):  # 하위 없을 때만 직접 토글
                todo["done"] = not todo["done"]
            break


def delete_todo(todo_id: int) -> None:
    """해당 id 항목을 목록에서 제거한다."""
    st.session_state.todos = [
        t for t in st.session_state.todos if t["id"] != todo_id
    ]
    # 관련 폼 펼침 상태도 정리
    st.session_state.expand_sub.pop(todo_id, None)


def add_subtodo(parent_id: int, text: str) -> None:
    """지정 상위 항목에 하위 할 일을 추가하고 상위 상태를 동기화한다."""
    text = text.strip()
    if not text:
        return
    if len(text) > MAX_SUBTODO_LENGTH:
        st.warning(f"하위 할 일은 {MAX_SUBTODO_LENGTH}자 이내로 입력해 주세요.")
        return
    for todo in st.session_state.todos:
        if todo["id"] == parent_id:
            todo["subtodos"].append(
                {"id": _next_id(), "text": text, "done": False}
            )
            sync_parent_done(todo)
            break


def toggle_subtodo(parent_id: int, sub_id: int) -> None:
    """하위 항목의 완료 상태를 토글하고 상위 항목을 자동 동기화한다."""
    for todo in st.session_state.todos:
        if todo["id"] == parent_id:
            for sub in todo["subtodos"]:
                if sub["id"] == sub_id:
                    sub["done"] = not sub["done"]
                    break
            sync_parent_done(todo)
            break


def delete_subtodo(parent_id: int, sub_id: int) -> None:
    """하위 항목을 삭제하고 상위 항목을 자동 동기화한다."""
    for todo in st.session_state.todos:
        if todo["id"] == parent_id:
            todo["subtodos"] = [
                s for s in todo["subtodos"] if s["id"] != sub_id
            ]
            sync_parent_done(todo)
            break


def get_summary(todos: list[dict]) -> tuple[int, int]:
    """완료 수와 미완료 수를 반환한다 (상위 항목 기준)."""
    done_count = sum(1 for t in todos if t["done"])
    pending_count = len(todos) - done_count
    return done_count, pending_count


# ── UI 렌더링 ─────────────────────────────────────────────────────────────────
def render_header() -> None:
    """앱 제목과 완료/미완료 요약 지표를 표시한다."""
    st.title(APP_TITLE)
    st.divider()

    done_count, pending_count = get_summary(st.session_state.todos)
    col1, col2, col3 = st.columns(3)
    col1.metric(label="✅ 완료", value=done_count)
    col2.metric(label="⏳ 미완료", value=pending_count)
    col3.metric(label="📋 전체", value=len(st.session_state.todos))


def render_input_form() -> None:
    """새 할 일을 입력하는 폼을 렌더링한다."""
    with st.form(key="todo_form", clear_on_submit=True):
        new_text = st.text_input(
            label="새 할 일",
            placeholder=f"할 일을 입력하세요 (최대 {MAX_TODO_LENGTH}자)",
            max_chars=MAX_TODO_LENGTH,
            label_visibility="collapsed",
        )
        submitted = st.form_submit_button(label="➕ 추가", use_container_width=True)

    if submitted:
        if new_text.strip():
            add_todo(new_text)
            st.rerun()
        else:
            st.warning("할 일 내용을 입력해 주세요.")


def render_all_done_notification(todos: list[dict]) -> None:
    """모든 할 일이 완료됐을 때 축하 알림을 표시한다."""
    if not todos:
        st.session_state.all_done_notified = False
        return

    all_done = all(t["done"] for t in todos)

    if all_done and not st.session_state.all_done_notified:
        # 처음 모두 완료된 순간에만 풍선 효과
        st.session_state.all_done_notified = True
        st.balloons()

    if all_done:
        st.success("🎉 모든 할 일을 완료했습니다! 수고하셨어요!")
    else:
        # 미완료 항목이 생기면 플래그 리셋 (다음 완료 시 다시 알림)
        st.session_state.all_done_notified = False


def render_subtodo_row(todo: dict, sub: dict) -> None:
    """하위 할 일 한 행(체크박스 + 텍스트 + 삭제)을 렌더링한다."""
    col_indent, col_check, col_text, col_del = st.columns([0.05, 0.07, 0.78, 0.1])

    with col_indent:
        st.write("")  # 들여쓰기용 여백

    with col_check:
        checked = st.checkbox(
            label="하위 완료",
            value=sub["done"],
            key=f"sub_check_{sub['id']}",
            label_visibility="collapsed",
        )
        if checked != sub["done"]:
            toggle_subtodo(todo["id"], sub["id"])
            st.rerun()

    with col_text:
        if sub["done"]:
            st.markdown(f"<small>~~{sub['text']}~~</small>", unsafe_allow_html=True)
        else:
            st.markdown(f"<small>{sub['text']}</small>", unsafe_allow_html=True)

    with col_del:
        if st.button("🗑️", key=f"sub_del_{sub['id']}", help="하위 항목 삭제"):
            delete_subtodo(todo["id"], sub["id"])
            st.rerun()


def render_subtodo_add_form(todo: dict) -> None:
    """하위 할 일 추가 폼을 렌더링한다 (펼침/접힘 토글)."""
    parent_id = todo["id"]
    expand_key = parent_id
    is_expanded = st.session_state.expand_sub.get(expand_key, False)

    if not is_expanded:
        return

    # 들여쓰기 레이아웃
    _, form_col = st.columns([0.05, 0.95])
    with form_col:
        with st.form(key=f"sub_form_{parent_id}", clear_on_submit=True):
            sub_text = st.text_input(
                label="하위 할 일",
                placeholder=f"하위 항목 입력 (최대 {MAX_SUBTODO_LENGTH}자)",
                max_chars=MAX_SUBTODO_LENGTH,
                label_visibility="collapsed",
            )
            submitted = st.form_submit_button(label="✔ 추가", use_container_width=True)

        if submitted:
            if sub_text.strip():
                add_subtodo(parent_id, sub_text)
                st.session_state.expand_sub[expand_key] = False
                st.rerun()
            else:
                st.warning("하위 항목 내용을 입력해 주세요.")


def render_todo_list() -> None:
    """할 일 목록을 체크박스·하위 목록·삭제 버튼과 함께 렌더링한다."""
    todos = st.session_state.todos

    if not todos:
        st.info("할 일이 없습니다. 위에서 추가해 보세요! 🎉")
        return

    # 모두 완료 알림 (목록 위에 표시)
    render_all_done_notification(todos)

    st.subheader("할 일 목록")

    for todo in todos:
        subtodos = todo.get("subtodos", [])
        has_sub = len(subtodos) > 0

        # ── 상위 항목 행 ──────────────────────────────────────────────────────
        col_check, col_text, col_add, col_del = st.columns([0.08, 0.72, 0.1, 0.1])

        # 체크박스: 하위가 있으면 자동 관리(disabled), 없으면 직접 토글
        with col_check:
            if has_sub:
                # 하위 항목이 있으면 읽기 전용으로 표시
                st.checkbox(
                    label="완료",
                    value=todo["done"],
                    key=f"check_{todo['id']}",
                    label_visibility="collapsed",
                    disabled=True,
                )
            else:
                checked = st.checkbox(
                    label="완료",
                    value=todo["done"],
                    key=f"check_{todo['id']}",
                    label_visibility="collapsed",
                )
                if checked != todo["done"]:
                    toggle_todo(todo["id"])
                    st.rerun()

        # 텍스트 + 하위 진행률 뱃지
        with col_text:
            if has_sub:
                done_sub = sum(1 for s in subtodos if s["done"])
                badge = f" `{done_sub}/{len(subtodos)}`"
            else:
                badge = ""

            if todo["done"]:
                st.markdown(f"~~{todo['text']}~~{badge}")
            else:
                st.markdown(f"{todo['text']}{badge}")

        # 하위 추가 토글 버튼
        with col_add:
            expand_key = todo["id"]
            is_expanded = st.session_state.expand_sub.get(expand_key, False)
            btn_label = "🔼" if is_expanded else "➕"
            btn_help = "하위 입력 닫기" if is_expanded else "하위 할 일 추가"
            if st.button(btn_label, key=f"expand_{todo['id']}", help=btn_help):
                st.session_state.expand_sub[expand_key] = not is_expanded
                st.rerun()

        # 삭제 버튼
        with col_del:
            if st.button("🗑️", key=f"del_{todo['id']}", help="삭제"):
                delete_todo(todo["id"])
                st.rerun()

        # ── 하위 항목 목록 ────────────────────────────────────────────────────
        for sub in subtodos:
            render_subtodo_row(todo, sub)

        # ── 하위 항목 입력 폼 ─────────────────────────────────────────────────
        render_subtodo_add_form(todo)


# ── 진입점 ────────────────────────────────────────────────────────────────────
def main() -> None:
    """앱 진입점: 세션 초기화 후 각 UI 컴포넌트를 렌더링한다."""
    st.set_page_config(page_title=APP_TITLE, page_icon="📝", layout="centered")

    init_session_state()
    render_header()
    st.write("")  # 여백
    render_input_form()
    st.write("")  # 여백
    render_todo_list()


if __name__ == "__main__":
    main()
