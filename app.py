"""Streamlit interface for the hospital referral relationship query engine."""

import re
import sys
from pathlib import Path
from typing import List, Tuple

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))

from fol_core import Atom, apply_subst_term, atom, var
from hospital_kb import build_hospital_kb


st.set_page_config(
    page_title="Hospital Referral Directory",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .stApp { background: #f4f7fb; }
    .block-container { padding-top: 1.6rem; padding-bottom: 2rem; }
    .hero {
        padding: 1.7rem 2rem; border-radius: 18px; color: white;
        background: linear-gradient(115deg, #123b62, #146b82);
        margin-bottom: 1.25rem;
    }
    .hero h1 { margin: 0 0 .4rem; font-size: 2.1rem; }
    .hero p { margin: 0; color: #e4f2f7; font-size: 1.05rem; }
    .result-card, .proof-card, .info-card {
        background: white; border: 1px solid #e1e8f0; border-radius: 12px;
        padding: 1rem 1.2rem; margin: .55rem 0;
        box-shadow: 0 2px 8px rgba(27, 55, 82, .045);
    }
    .proof-card { border-left: 4px solid #16849b; }
    .muted { color: #53677c; }
    code { color: #164c70 !important; }
    </style>
    """,
    unsafe_allow_html=True,
)

kb = build_hospital_kb()
stats = kb.get_stats()

with st.sidebar:
    st.markdown("## Directory status")
    st.metric("Knowledge elements", stats["knowledge_elements"])
    st.metric("Facts", stats["facts"])
    st.metric("Inference rules", stats["rules"])
    st.info("This tool routes service requests only. It does not diagnose patients.")

st.markdown(
    """
    <div class="hero">
      <h1>Hospital Referral Directory</h1>
      <p>Find the right department, specialist, equipment pathway, and appointment slot.</p>
    </div>
    """,
    unsafe_allow_html=True,
)


PRESETS: List[Tuple[str, str, str, List[Atom], List[str], bool]] = [
    (
        "TC01",
        "Standard echocardiography referral",
        "Route an echocardiography request to an available qualified specialist.",
        [atom("RouteReferral", "Echocardiography", "?Dept", "?Specialist", "?Slot")],
        ["Dept", "Specialist", "Slot"],
        True,
    ),
    (
        "TC02",
        "Sub-specialty referral",
        "Use inherited qualification for StressEchocardiography.",
        [atom("RouteReferral", "StressEchocardiography", "?Dept", "?Specialist", "?Slot")],
        ["Dept", "Specialist", "Slot"],
        True,
    ),
    (
        "TC03",
        "Neuroimaging with equipment fallback",
        "Neurology's PortableMRI is offline; use Radiology's operational MRIScanner.",
        [atom("RouteReferral", "NeuroImaging", "?Dept", "?Specialist", "?Slot")],
        ["Dept", "Specialist", "Slot"],
        True,
    ),
    (
        "TC04",
        "Pulmonary test blocked by offline equipment",
        "Check that PulmonaryFunctionTest has no valid route while its Spirometer is offline.",
        [atom("RouteReferral", "PulmonaryFunctionTest", "?Dept", "?Specialist", "?Slot")],
        ["Dept", "Specialist", "Slot"],
        False,
    ),
    (
        "TC05",
        "Neuroimaging department readiness",
        "Find departments with the equipment needed to perform NeuroImaging.",
        [atom("DepartmentReady", "?Dept", "NeuroImaging")],
        ["Dept"],
        True,
    ),
    (
        "TC06",
        "Direct and inherited specialist coverage",
        "List services Dr_Aris_Thorne is qualified to cover.",
        [atom("SpecialistCovers", "Dr_Aris_Thorne", "?Service")],
        ["Service"],
        False,
    ),
    (
        "TC07",
        "Appointment slot constraint",
        "Find the echocardiography specialist available on Wed_1400.",
        [atom("RouteReferral", "Echocardiography", "?Dept", "?Specialist", "Wed_1400")],
        ["Dept", "Specialist"],
        False,
    ),
    (
        "TC08",
        "Unqualified specialist negative test",
        "Verify Dr_Elena_Rostova is not routed to an echocardiography request.",
        [atom("RouteReferral", "Echocardiography", "?Dept", "Dr_Elena_Rostova", "?Slot")],
        ["Dept", "Slot"],
        False,
    ),
    (
        "TC09",
        "Operational equipment inventory",
        "List operational equipment with its department.",
        [atom("Operational", "?Equipment"), atom("LocatedIn", "?Equipment", "?Dept")],
        ["Equipment", "Dept"],
        False,
    ),
    (
        "TC10",
        "Active specialist roster",
        "Show specialists, departments, and their available slots.",
        [atom("ActiveRoster", "?Specialist", "?Dept", "?Slot")],
        ["Specialist", "Dept", "Slot"],
        False,
    ),
    (
        "TC11",
        "Unknown service request",
        "Check an unregistered service and return a clean no-route result.",
        [atom("RouteReferral", "RoboticNeurosurgery", "?Dept", "?Specialist", "?Slot")],
        ["Dept", "Specialist", "Slot"],
        False,
    ),
]


def render_query(
    goals: List[Atom], target_variables: List[str], show_proofs: bool
) -> None:
    results = kb.query_existential(goals)
    if not results:
        st.warning("No valid routing found.")
        return

    st.success(f"{len(results)} solution(s) found.")
    for index, (substitution, proofs) in enumerate(results, start=1):
        bindings = [
            f"{name} = {apply_subst_term(var(name), substitution)}"
            for name in target_variables
        ]
        st.markdown(
            f'<div class="result-card"><strong>Solution {index}</strong><br>'
            f'<span class="muted">{" · ".join(bindings)}</span></div>',
            unsafe_allow_html=True,
        )
        if show_proofs:
            with st.expander(f"Full proof trace — solution {index}", expanded=index == 1):
                for proof in proofs:
                    st.code(proof.format_tree(), language="text")


def parse_custom_query(source: str) -> List[Atom]:
    """Parse one or more predicate(arg, ...) atoms separated by lines or '&'."""
    fragments = [part.strip() for part in re.split(r"[&\n]+", source) if part.strip()]
    if not fragments:
        raise ValueError("Enter at least one atom.")

    parsed: List[Atom] = []
    pattern = re.compile(r"^([A-Za-z_]\w*)\s*\((.*)\)$")
    for fragment in fragments:
        match = pattern.fullmatch(fragment)
        if not match:
            raise ValueError(f"Could not parse atom: {fragment}")
        predicate, raw_args = match.groups()
        args = [value.strip() for value in raw_args.split(",")]
        if not raw_args.strip() or any(
            not re.fullmatch(r"\??[A-Za-z_]\w*", value) for value in args
        ):
            raise ValueError(f"Invalid argument list in: {fragment}")
        parsed.append(atom(predicate, *args))
    return parsed


tab_presets, tab_custom, tab_kb, tab_about = st.tabs(
    ["Preset Queries", "Custom Query", "Knowledge Base", "About"]
)

with tab_presets:
    labels = [f"{case_id} — {title}" for case_id, title, *_ in PRESETS]
    selected_label = st.selectbox("Choose a test case", labels)
    selected = PRESETS[labels.index(selected_label)]
    case_id, title, description, goals, target_vars, default_trace = selected
    st.markdown(f"### {case_id}: {title}")
    st.write(description)
    st.markdown("**FOL query**")
    st.code(" ∧ ".join(map(str, goals)), language="text")
    show_trace = st.checkbox(
        "Show full proof traces", value=default_trace, key="preset_trace"
    )
    if st.button("Run Query", type="primary", key="run_preset"):
        render_query(goals, target_vars, show_trace)

    st.divider()
    st.markdown("### TC12 — Universal quantification audit")
    st.write("Check whether every offered service is ready in its department.")
    st.code("∀ D, Srv : OffersService(D, Srv) → DepartmentReady(D, Srv)")
    if st.button("Run Universal Check", key="run_universal"):
        holds, logs = kb.query_universal_check(
            atom("OffersService", "?D", "?Srv"),
            atom("DepartmentReady", "?D", "?Srv"),
        )
        if holds:
            st.success("Universal statement holds for every offered service.")
        else:
            st.warning("Universal statement is false; counterexamples were found.")
        for entry in logs:
            st.markdown(f"- {entry}")

with tab_custom:
    st.markdown("### Write a conjunction of atoms")
    st.caption("Use ? before variables. Separate atoms with a new line or &.")
    query_text = st.text_area(
        "FOL query",
        value="RouteReferral(Echocardiography, ?Dept, ?Specialist, ?Slot)",
        height=120,
    )
    show_custom_proofs = st.checkbox("Show proof traces", value=True, key="custom_trace")
    if st.button("Run Custom Query", type="primary", key="run_custom"):
        try:
            custom_goals = parse_custom_query(query_text)
        except ValueError as error:
            st.error(str(error))
        else:
            variables = list(
                dict.fromkeys(
                    term.name
                    for goal in custom_goals
                    for term in goal.args
                    if hasattr(term, "name")
                )
            )
            render_query(custom_goals, variables, show_custom_proofs)

with tab_kb:
    fact_column, rule_column = st.columns(2)
    with fact_column:
        st.markdown(f"### Facts ({stats['facts']})")
        for fact in kb.facts:
            st.code(str(fact), language="text")
    with rule_column:
        st.markdown(f"### Rules ({stats['rules']})")
        for rule in kb.rules:
            st.code(str(rule), language="text")

with tab_about:
    st.markdown("### Purpose")
    st.write(
        "A hospital directory that connects service requests to departments, "
        "specialists, equipment status, and appointment availability. It supports "
        "administrative referral routing only and does not diagnose patients."
    )
    st.markdown("### Knowledge-representation concepts")
    st.markdown(
        "- **First-order logic:** predicates, constants, variables, and relations.\n"
        "- **Unification:** matches query terms against facts and rule heads.\n"
        "- **Backward chaining:** proves a request by recursively proving its prerequisites.\n"
        "- **Quantifiers:** existential query results and a universal readiness audit.\n"
        "- **Proof traces:** each result explains its supporting facts and applied rules."
    )
    st.markdown("### How inference works")
    st.write(
        "The engine starts from the requested relation, standardizes each rule's "
        "variables apart, unifies its head with the current goal, and recursively "
        "proves the rule body. A route succeeds only when a department has an "
        "operational required device, an affiliated qualified specialist, and an "
        "available time slot."
    )
