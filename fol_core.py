"""A small first-order logic engine with backward chaining and proof traces."""

from dataclasses import dataclass
from typing import Dict, Iterator, List, Optional, Tuple, Union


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
Substitution = Dict[Variable, Term]


@dataclass(frozen=True)
class Atom:
    predicate: str
    args: Tuple[Term, ...]

    def __repr__(self) -> str:
        return f"{self.predicate}({', '.join(map(str, self.args))})"


@dataclass(frozen=True)
class Rule:
    head: Atom
    body: Tuple[Atom, ...] = ()

    def __repr__(self) -> str:
        if not self.body:
            return f"{self.head}."
        return f"{self.head} :- {' ∧ '.join(map(str, self.body))}"


def var(name: str) -> Variable:
    """Create a logic variable; a leading question mark is optional."""
    return Variable(name[1:] if name.startswith("?") else name)


def const(value: str) -> Constant:
    return Constant(value)


def atom(predicate: str, *args: Union[str, Term]) -> Atom:
    """Create an atom, interpreting strings prefixed with '?' as variables."""
    parsed_args = tuple(
        arg
        if isinstance(arg, (Variable, Constant))
        else var(arg) if arg.startswith("?") else const(arg)
        for arg in args
    )
    return Atom(predicate, parsed_args)


def apply_subst_term(term: Term, subst: Substitution) -> Term:
    """Dereference a term through a substitution."""
    seen = set()
    while isinstance(term, Variable) and term in subst and term not in seen:
        seen.add(term)
        term = subst[term]
    return term


def apply_subst_atom(value: Atom, subst: Substitution) -> Atom:
    return Atom(
        value.predicate,
        tuple(apply_subst_term(arg, subst) for arg in value.args),
    )


def unify_terms(
    left: Term, right: Term, subst: Substitution
) -> Optional[Substitution]:
    """Unify two terms, returning a new substitution or None on failure."""
    left = apply_subst_term(left, subst)
    right = apply_subst_term(right, subst)
    if left == right:
        return subst.copy()
    if isinstance(left, Variable):
        result = subst.copy()
        result[left] = right
        return result
    if isinstance(right, Variable):
        result = subst.copy()
        result[right] = left
        return result
    return None


def unify_atoms(
    left: Atom, right: Atom, subst: Substitution
) -> Optional[Substitution]:
    if left.predicate != right.predicate or len(left.args) != len(right.args):
        return None
    result = subst.copy()
    for left_arg, right_arg in zip(left.args, right.args):
        next_subst = unify_terms(left_arg, right_arg, result)
        if next_subst is None:
            return None
        result = next_subst
    return result


@dataclass
class ProofNode:
    goal: Atom
    rule_used: Optional[Rule] = None
    children: List["ProofNode"] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.children is None:
            self.children = []

    def format_tree(self, indent: int = 0) -> str:
        """Return a readable proof tree containing explicit FACT/RULE labels."""
        prefix = "  " * indent
        if self.rule_used is None or not self.rule_used.body:
            lines = [f"{prefix}[FACT] {self.goal}"]
        else:
            lines = [f"{prefix}[RULE] {self.goal}  <==  {self.rule_used}"]
            lines.extend(child.format_tree(indent + 1) for child in self.children)
        return "\n".join(lines)


class FOLKnowledgeBase:
    """Finite fact/rule store using depth-first backward chaining."""

    def __init__(self) -> None:
        self.facts: List[Atom] = []
        self.rules: List[Rule] = []
        self._var_counter = 0

    def add_fact(self, fact: Atom) -> None:
        self.facts.append(fact)

    def add_rule(self, head: Atom, *body: Atom) -> None:
        self.rules.append(Rule(head, tuple(body)))

    def _standardize_apart(self, rule: Rule) -> Rule:
        """Give every rule application fresh variables to prevent capture."""
        self._var_counter += 1
        suffix = f"_{self._var_counter}"
        mapping: Dict[Variable, Variable] = {}

        def rename(value: Atom) -> Atom:
            renamed: List[Term] = []
            for term in value.args:
                if isinstance(term, Variable):
                    if term not in mapping:
                        mapping[term] = Variable(f"{term.name}{suffix}")
                    renamed.append(mapping[term])
                else:
                    renamed.append(term)
            return Atom(value.predicate, tuple(renamed))

        return Rule(rename(rule.head), tuple(rename(item) for item in rule.body))

    def query_existential(
        self, goals: List[Atom]
    ) -> List[Tuple[Substitution, List[ProofNode]]]:
        """Find substitutions satisfying a conjunction of goals and their proofs."""
        return [
            (subst, [_resolve_proof(node, subst) for node in proofs])
            for subst, proofs in self._prove_all(goals, {})
        ]

    def query_universal_check(
        self, domain_goal: Atom, condition_goal: Atom
    ) -> Tuple[bool, List[str]]:
        """Check ∀x (domain(x) → condition(x)) by finding counterexamples."""
        logs: List[str] = []
        all_hold = True
        for subst, _ in self.query_existential([domain_goal]):
            condition = apply_subst_atom(condition_goal, subst)
            if self.query_existential([condition]):
                logs.append(f"PASS: {condition}")
            else:
                logs.append(f"FAIL (Counterexample): {condition}")
                all_hold = False
        return all_hold, logs

    def get_stats(self) -> Dict[str, int]:
        return {
            "facts": len(self.facts),
            "rules": len(self.rules),
            "knowledge_elements": len(self.facts) + len(self.rules),
        }

    def _prove_all(
        self, goals: List[Atom], subst: Substitution
    ) -> Iterator[Tuple[Substitution, List[ProofNode]]]:
        if not goals:
            yield subst, []
            return
        goal = apply_subst_atom(goals[0], subst)
        for next_subst, proof in self._prove_goal(goal, subst):
            for final_subst, remaining_proofs in self._prove_all(
                goals[1:], next_subst
            ):
                yield final_subst, [proof] + remaining_proofs

    def _prove_goal(
        self, goal: Atom, subst: Substitution
    ) -> Iterator[Tuple[Substitution, ProofNode]]:
        for fact in self.facts:
            unified = unify_atoms(goal, fact, subst)
            if unified is not None:
                yield unified, ProofNode(apply_subst_atom(goal, unified))

        for stored_rule in self.rules:
            rule = self._standardize_apart(stored_rule)
            unified = unify_atoms(goal, rule.head, subst)
            if unified is None:
                continue
            for result_subst, children in self._prove_all(list(rule.body), unified):
                resolved_goal = apply_subst_atom(goal, result_subst)
                yield result_subst, ProofNode(resolved_goal, stored_rule, children)


def _resolve_proof(node: ProofNode, subst: Substitution) -> ProofNode:
    return ProofNode(
        apply_subst_atom(node.goal, subst),
        node.rule_used,
        [_resolve_proof(child, subst) for child in node.children],
    )
