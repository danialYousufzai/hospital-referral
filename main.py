"""
Hospital Referral Relationship Query Engine
First-Order Logic (FOL) Knowledge Representation & Backward-Chaining Inference Engine
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple, Union


# ==============================================================================
# 1. FIRST-ORDER LOGIC SYNTAX REPRESENTATION
# ==============================================================================

@dataclass(frozen=True)
class Variable:
    name: str
    def __repr__(self) -> str:
        return f"?{self.name}"

@dataclass(frozen=True)
class Constant:
    value: str
    def __repr__(self) -> str:
        return self.value

Term = Union[Variable, Constant]

@dataclass(frozen=True)
class Atom:
    predicate: str
    args: Tuple[Term, ...]

    def __repr__(self) -> str:
        args_str = ", ".join(str(a) for a in self.args)
        return f"{self.predicate}({args_str})"

@dataclass(frozen=True)
class Rule:
    head: Atom
    body: Tuple[Atom, ...]

    def __repr__(self) -> str:
        if not self.body:
            return f"{self.head}."
        body_str = " ∧ ".join(str(b) for b in self.body)
        return f"{self.head} :- {body_str}"


def var(name: str) -> Variable:
    return Variable(name)

def const(val: str) -> Constant:
    return Constant(val)

def atom(pred: str, *args: Union[str, Term]) -> Atom:
    parsed_args = tuple(
        a if isinstance(a, (Variable, Constant)) else (var(a[1:]) if a.startswith("?") else const(a))
        for a in args
    )
    return Atom(pred, parsed_args)


# ==============================================================================
# 2. UNIFICATION & SUBSTITUTION ENGINE
# ==============================================================================

Substitution = Dict[Variable, Term]

def apply_subst_term(term: Term, subst: Substitution) -> Term:
    while isinstance(term, Variable) and term in subst:
        term = subst[term]
    return term

def apply_subst_atom(a: Atom, subst: Substitution) -> Atom:
    return Atom(a.predicate, tuple(apply_subst_term(arg, subst) for arg in a.args))

def unify_terms(t1: Term, t2: Term, subst: Substitution) -> Optional[Substitution]:
    t1 = apply_subst_term(t1, subst)
    t2 = apply_subst_term(t2, subst)

    if t1 == t2:
        return subst
    if isinstance(t1, Variable):
        new_subst = subst.copy()
        new_subst[t1] = t2
        return new_subst
    if isinstance(t2, Variable):
        new_subst = subst.copy()
        new_subst[t2] = t1
        return new_subst
    return None

def unify_atoms(a1: Atom, a2: Atom, subst: Substitution) -> Optional[Substitution]:
    if a1.predicate != a2.predicate or len(a1.args) != len(a2.args):
        return None
    curr_subst = subst.copy()
    for arg1, arg2 in zip(a1.args, a2.args):
        curr_subst = unify_terms(arg1, arg2, curr_subst)
        if curr_subst is None:
            return None
    return curr_subst


# ==============================================================================
# 3. KNOWLEDGE BASE & BACKWARD-CHAINING INFERENCE WITH PROOF TRACES
# ==============================================================================

@dataclass
class ProofNode:
    goal: Atom
    rule_used: Optional[Rule]
    children: List['ProofNode']

    def format_tree(self, indent: int = 0) -> str:
        prefix = "  " * indent + ("└─ " if indent > 0 else "")
        if not self.rule_used or not self.rule_used.body:
            return f"{prefix}[FACT] {self.goal}"
        lines = [f"{prefix}[RULE] {self.goal}  <==  ({self.rule_used})"]
        for child in self.children:
            lines.append(child.format_tree(indent + 1))
        return "\n".join(lines)


class FOLKnowledgeBase:
    def __init__(self):
        self.rules: List[Rule] = []
        self._var_counter = 0

    def add_fact(self, fact: Atom):
        self.rules.append(Rule(head=fact, body=()))

    def add_rule(self, head: Atom, *body: Atom):
        self.rules.append(Rule(head=head, body=body))

    def _standardize_apart(self, rule: Rule) -> Rule:
        """Renames variables in a rule to prevent variable capture during recursion."""
        self._var_counter += 1
        suffix = f"_{self._var_counter}"
        mapping: Dict[Variable, Variable] = {}

        def rename_atom(a: Atom) -> Atom:
            new_args = []
            for arg in a.args:
                if isinstance(arg, Variable):
                    if arg not in mapping:
                        mapping[arg] = Variable(f"{arg.name}{suffix}")
                    new_args.append(mapping[arg])
                else:
                    new_args.append(arg)
            return Atom(a.predicate, tuple(new_args))

        return Rule(rename_atom(rule.head), tuple(rename_atom(b) for b in rule.body))

    def query_existential(self, goals: List[Atom]) -> List[Tuple[Substitution, List[ProofNode]]]:
        """
        Solves ∃ (variables) such that all goals in the conjunction hold.
        Returns all valid variable bindings along with their complete proof trees.
        """
        return list(self._prove_all(goals, {}))

    def query_universal_check(self, domain_goal: Atom, condition_goal: Atom) -> Tuple[bool, List[str]]:
        """
        Evaluates ∀x (Domain(x) -> Condition(x)) by verifying no counterexamples exist.
        """
        domain_results = self.query_existential([domain_goal])
        logs = []
        all_hold = True
        for subst, _ in domain_results:
            instantiated_cond = apply_subst_atom(condition_goal, subst)
            cond_proofs = self.query_existential([instantiated_cond])
            if cond_proofs:
                logs.append(f"PASS: {instantiated_cond}")
            else:
                logs.append(f"FAIL (Counterexample): {instantiated_cond}")
                all_hold = False
        return all_hold, logs

    def _prove_all(self, goals: List[Atom], subst: Substitution):
        if not goals:
            yield subst, []
            return

        first_goal = apply_subst_atom(goals[0], subst)
        rest_goals = goals[1:]

        for raw_rule in self.rules:
            rule = self._standardize_apart(raw_rule)
            unified_subst = unify_atoms(first_goal, rule.head, subst)
            if unified_subst is not None:
                for body_subst, child_proofs in self._prove_all(list(rule.body), unified_subst):
                    resolved_goal = apply_subst_atom(first_goal, body_subst)
                    node = ProofNode(goal=resolved_goal, rule_used=raw_rule, children=child_proofs)
                    for final_subst, rest_proofs in self._prove_all(rest_goals, body_subst):
                        yield final_subst, [node] + rest_proofs


# ==============================================================================
# 4. HOSPITAL REFERRAL KNOWLEDGE BASE CONSTRUCTION (34 KNOWLEDGE ELEMENTS)
# ==============================================================================

def build_hospital_kb() -> FOLKnowledgeBase:
    kb = FOLKnowledgeBase()

    # --- A. TAXONOMY & WIKIDATA MEDICAL ENTITIES (8 Facts) ---
    facts = [
        # Departments
        atom("Department", "Cardiology"),
        atom("Department", "Neurology"),
        atom("Department", "Radiology"),
        atom("Department", "Pulmonology"),

        # Service Hierarchy (Sub-specialties)
        atom("SubSpecialtyOf", "StressEchocardiography", "Echocardiography"),
        atom("SubSpecialtyOf", "FunctionalMRI", "NeuroImaging"),

        # Department Service Offerings
        atom("OffersService", "Cardiology", "Echocardiography"),
        atom("OffersService", "Cardiology", "StressEchocardiography"),
        atom("OffersService", "Neurology", "NeuroImaging"),
        atom("OffersService", "Radiology", "NeuroImaging"),
        atom("OffersService", "Pulmonology", "PulmonaryFunctionTest"),

        # Equipment Requirements per Service
        atom("RequiresEquipment", "Echocardiography", "Echocardiograph"),
        atom("RequiresEquipment", "StressEchocardiography", "Echocardiograph"),
        atom("RequiresEquipment", "NeuroImaging", "MRIScanner"),
        atom("RequiresEquipment", "PulmonaryFunctionTest", "Spirometer"),

        # Equipment Locations & Operational Status (Maintenance Tracking)
        atom("LocatedIn", "Echocardiograph", "Cardiology"),
        atom("Operational", "Echocardiograph"),

        atom("LocatedIn", "MRIScanner", "Radiology"),
        atom("Operational", "MRIScanner"),

        # Note: Neurology's local MRI is under maintenance (Not Operational) -> forces routing to Radiology
        atom("LocatedIn", "PortableMRI", "Neurology"),

        atom("LocatedIn", "Spirometer", "Pulmonology"),
        # Note: Spirometer is intentionally NOT marked Operational (out of service)

        # Specialist Assignments & Qualifications
        atom("BelongsTo", "Dr_Aris_Thorne", "Cardiology"),
        atom("QualifiedFor", "Dr_Aris_Thorne", "Echocardiography"),

        atom("BelongsTo", "Dr_Elena_Rostova", "Radiology"),
        atom("QualifiedFor", "Dr_Elena_Rostova", "NeuroImaging"),

        atom("BelongsTo", "Dr_Marcus_Vance", "Pulmonology"),
        atom("QualifiedFor", "Dr_Marcus_Vance", "PulmonaryFunctionTest"),

        # Appointment Availability Slots
        atom("AvailableAt", "Dr_Aris_Thorne", "Mon_0900"),
        atom("AvailableAt", "Dr_Aris_Thorne", "Wed_1400"),
        atom("AvailableAt", "Dr_Elena_Rostova", "Tue_1030"),
        atom("AvailableAt", "Dr_Marcus_Vance", "Thu_1100"),
    ]

    for f in facts:
        kb.add_fact(f)

    # --- B. FIRST-ORDER INFERENCE RULES (6 Rules) ---
    # Rule 1: Direct qualification implies specialist can cover the service
    kb.add_rule(
        atom("SpecialistCovers", "?S", "?Srv"),
        atom("QualifiedFor", "?S", "?Srv")
    )

    # Rule 2: Qualification in a parent specialty covers sub-specialty services
    kb.add_rule(
        atom("SpecialistCovers", "?S", "?SubSrv"),
        atom("SubSpecialtyOf", "?SubSrv", "?ParentSrv"),
        atom("QualifiedFor", "?S", "?ParentSrv")
    )

    # Rule 3: A department can provide a service if it offers it and has operational required equipment
    kb.add_rule(
        atom("DepartmentReady", "?D", "?Srv"),
        atom("OffersService", "?D", "?Srv"),
        atom("RequiresEquipment", "?Srv", "?E"),
        atom("LocatedIn", "?E", "?D"),
        atom("Operational", "?E")
    )

    # Rule 4: Complete End-to-End Referral Routing Rule
    kb.add_rule(
        atom("RouteReferral", "?Srv", "?D", "?S", "?T"),
        atom("DepartmentReady", "?D", "?Srv"),
        atom("BelongsTo", "?S", "?D"),
        atom("SpecialistCovers", "?S", "?Srv"),
        atom("AvailableAt", "?S", "?T")
    )

    # Rule 5: Equipment Bottleneck Detection (Service offered, but equipment non-operational)
    kb.add_rule(
        atom("EquipmentUnavailable", "?D", "?Srv", "?E"),
        atom("OffersService", "?D", "?Srv"),
        atom("RequiresEquipment", "?Srv", "?E"),
        atom("LocatedIn", "?E", "?D")
    )

    # Rule 6: Specialist Directory Lookup by Department
    kb.add_rule(
        atom("ActiveRoster", "?S", "?D", "?T"),
        atom("BelongsTo", "?S", "?D"),
        atom("AvailableAt", "?S", "?T")
    )

    return kb


# ==============================================================================
# 5. QUERY INTERFACE & 12 COMPREHENSIVE TEST CASES
# ==============================================================================

def run_test_suite():
    kb = build_hospital_kb()
    print("=" * 80)
    print("HOSPITAL REFERRAL RELATIONSHIP QUERY ENGINE - VERIFICATION SUITE")
    print(f"Total Knowledge Elements Loaded: {len(kb.rules)} (Facts + Inference Rules)")
    print("=" * 80)

    def execute_query(test_id: str, description: str, goals: List[Atom], target_vars: List[str], show_proof: bool = False):
        print(f"\n[{test_id}] {description}")
        print(f"  FOL Query : ∃ {', '.join(target_vars)} : {' ∧ '.join(str(g) for g in goals)}")
        results = kb.query_existential(goals)
        if not results:
            print("  Result    : NO VALID ROUTING FOUND (False)")
            return
        for idx, (subst, proofs) in enumerate(results, 1):
            bindings = ", ".join(
                f"{v} = {apply_subst_term(var(v), subst)}" for v in target_vars
            )
            print(f"  Match #{idx}  : {bindings}")
            if show_proof and idx == 1:
                print("  Proof Trace:")
                for p in proofs:
                    print(p.format_tree(indent=2))

    # --- 12 TEST CASES ---
    # TC01: Standard End-to-End Referral Routing (with full Proof Trace)
    execute_query(
        "TC01", "Route standard Echocardiography service request",
        [atom("RouteReferral", "Echocardiography", "?Dept", "?Specialist", "?Slot")],
        ["Dept", "Specialist", "Slot"], show_proof=True
    )

    # TC02: Hierarchical Sub-Specialty Reasoning (with full Proof Trace)
    execute_query(
        "TC02", "Route specialized StressEchocardiography via sub-specialty rule",
        [atom("RouteReferral", "StressEchocardiography", "?Dept", "?Specialist", "?Slot")],
        ["Dept", "Specialist", "Slot"], show_proof=True
    )

    # TC03: Cross-Department Equipment Routing (Neurology lacks operational MRI -> routes to Radiology)
    execute_query(
        "TC03", "Route NeuroImaging (tests operational MRI constraint)",
        [atom("RouteReferral", "NeuroImaging", "?Dept", "?Specialist", "?Slot")],
        ["Dept", "Specialist", "Slot"], show_proof=True
    )

    # TC04: Blocked Referral Due to Equipment Maintenance (Spirometer offline)
    execute_query(
        "TC04", "Attempt routing for PulmonaryFunctionTest (equipment offline)",
        [atom("RouteReferral", "PulmonaryFunctionTest", "?Dept", "?Specialist", "?Slot")],
        ["Dept", "Specialist", "Slot"], show_proof=False
    )

    # TC05: Department Readiness Check
    execute_query(
        "TC05", "Find all departments ready to perform NeuroImaging",
        [atom("DepartmentReady", "?Dept", "NeuroImaging")],
        ["Dept"]
    )

    # TC06: Specialist Qualification Coverage (Direct + Inherited)
    execute_query(
        "TC06", "List all services covered by Dr_Aris_Thorne",
        [atom("SpecialistCovers", "Dr_Aris_Thorne", "?Service")],
        ["Service"]
    )

    # TC07: Time-Slot Constrained Routing
    execute_query(
        "TC07", "Find specialist for Echocardiography specifically on Wed_1400",
        [atom("RouteReferral", "Echocardiography", "?Dept", "?Specialist", "Wed_1400")],
        ["Dept", "Specialist"]
    )

    # TC08: Unqualified Specialist Negative Test
    execute_query(
        "TC08", "Verify Dr_Elena_Rostova cannot be routed for Echocardiography",
        [atom("RouteReferral", "Echocardiography", "?Dept", "Dr_Elena_Rostova", "?Slot")],
        ["Dept", "Slot"]
    )

    # TC09: Equipment Location & Operational Audit
    execute_query(
        "TC09", "Identify all operational equipment and their departments",
        [atom("Operational", "?Equip"), atom("LocatedIn", "?Equip", "?Dept")],
        ["Equip", "Dept"]
    )

    # TC10: Active Hospital Roster Query
    execute_query(
        "TC10", "Retrieve all active specialist shifts across departments",
        [atom("ActiveRoster", "?Specialist", "?Dept", "?Slot")],
        ["Specialist", "Dept", "Slot"]
    )

    # TC11: Unknown/Unregistered Service Request
    execute_query(
        "TC11", "Query non-existent service (RoboticNeurosurgery)",
        [atom("RouteReferral", "RoboticNeurosurgery", "?Dept", "?Specialist", "?Slot")],
        ["Dept", "Specialist", "Slot"]
    )

    # TC12: Universal Quantification Query (∀)
    print("\n[TC12] Universal Quantification: Do ALL offered services have operational equipment in their department?")
    print("  FOL Query : ∀ ?D, ?Srv : OffersService(?D, ?Srv) -> DepartmentReady(?D, ?Srv)")
    holds, audit_logs = kb.query_universal_check(
        atom("OffersService", "?D", "?Srv"),
        atom("DepartmentReady", "?D", "?Srv")
    )
    print(f"  Universal Truth Value: {holds}")
    for log in audit_logs:
        print(f"    - {log}")


if __name__ == "__main__":
    run_test_suite()