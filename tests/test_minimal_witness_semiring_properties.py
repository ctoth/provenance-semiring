"""Property tests for the minimal-witness why-provenance semiring."""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from provenance_semiring import (
    MinimalWitnessBasis,
    MinimalWitnessHomomorphism,
    PolynomialTerm,
    ProvenancePolynomial,
    SourceVariableId,
    VariablePower,
    evaluate,
    why_provenance,
)


_PROP_SETTINGS = settings(deadline=None)
_VARIABLES = tuple(SourceVariableId(f"var:source:test:{name}") for name in ("a", "b", "c", "d"))
_ZERO = MinimalWitnessBasis.zero()
_ONE = MinimalWitnessBasis.one()


@st.composite
def bases(draw):
    witnesses = draw(
        st.lists(st.lists(st.sampled_from(_VARIABLES), max_size=3), max_size=4)
    )
    return MinimalWitnessBasis.from_witnesses(witnesses)


@st.composite
def polynomials(draw):
    terms = []
    for _ in range(draw(st.integers(min_value=0, max_value=4))):
        coefficient = draw(st.integers(min_value=1, max_value=3))
        powers = draw(
            st.lists(
                st.tuples(st.sampled_from(_VARIABLES), st.integers(min_value=1, max_value=3)),
                max_size=3,
            )
        )
        terms.append(
            PolynomialTerm(coefficient, tuple(VariablePower(v, e) for v, e in powers))
        )
    return ProvenancePolynomial(tuple(terms))


def _minimal_supports_by_definition(poly):
    # Buneman et al. 2001, Definition 7, p.325, written out directly: the
    # supports with no strictly smaller support among them.
    supports = {term.squarefree_support() for term in poly.terms}
    return {support for support in supports if not any(other < support for other in supports)}


class TestSemiringLaws:
    @pytest.mark.property
    @given(bases(), bases(), bases())
    @_PROP_SETTINGS
    def test_addition_is_associative(self, left, middle, right):
        assert (left + middle) + right == left + (middle + right)

    @pytest.mark.property
    @given(bases(), bases())
    @_PROP_SETTINGS
    def test_addition_is_commutative(self, left, right):
        assert left + right == right + left

    @pytest.mark.property
    @given(bases(), bases(), bases())
    @_PROP_SETTINGS
    def test_multiplication_is_associative(self, left, middle, right):
        assert (left * middle) * right == left * (middle * right)

    @pytest.mark.property
    @given(bases(), bases())
    @_PROP_SETTINGS
    def test_multiplication_is_commutative(self, left, right):
        assert left * right == right * left

    @pytest.mark.property
    @given(bases(), bases(), bases())
    @_PROP_SETTINGS
    def test_multiplication_distributes_over_addition(self, left, middle, right):
        assert left * (middle + right) == (left * middle) + (left * right)

    @pytest.mark.property
    @given(bases())
    @_PROP_SETTINGS
    def test_identities_and_annihilation(self, value):
        assert value + _ZERO == value
        assert _ZERO + value == value
        assert value * _ONE == value
        assert _ONE * value == value
        assert value * _ZERO == _ZERO
        assert _ZERO * value == _ZERO


class TestAbsorption:
    @pytest.mark.property
    @given(bases(), bases())
    @_PROP_SETTINGS
    def test_absorption(self, left, right):
        # Abo Khamis et al. 2021, p.25: b + ab = b in a 0-stable semiring.
        assert left + left * right == left

    @pytest.mark.property
    @given(bases())
    @_PROP_SETTINGS
    def test_one_absorbs_everything(self, value):
        # Abo Khamis et al. 2021, p.25: 0-stable means 1 + a = 1.
        assert _ONE + value == _ONE

    @pytest.mark.property
    @given(bases())
    @_PROP_SETTINGS
    def test_addition_is_idempotent(self, value):
        assert value + value == value


class TestCanonicalForm:
    @pytest.mark.property
    @given(bases())
    @_PROP_SETTINGS
    def test_witnesses_form_an_antichain(self, value):
        witnesses = [frozenset(witness) for witness in value.witnesses]
        assert len(set(witnesses)) == len(witnesses)
        assert not any(left < right for left in witnesses for right in witnesses)

    @pytest.mark.property
    @given(st.lists(st.lists(st.sampled_from(_VARIABLES), max_size=3), max_size=4), st.randoms())
    @_PROP_SETTINGS
    def test_equal_content_compares_and_hashes_equal(self, witnesses, random):
        shuffled = [list(witness) for witness in witnesses] + [list(witnesses[0])] if witnesses else []
        random.shuffle(shuffled)
        for witness in shuffled:
            random.shuffle(witness)
        left = MinimalWitnessBasis.from_witnesses(witnesses)
        right = MinimalWitnessBasis.from_witnesses(shuffled)
        assert left == right
        assert hash(left) == hash(right)

    @pytest.mark.property
    @given(bases())
    @_PROP_SETTINGS
    def test_canonicalization_is_idempotent(self, value):
        assert MinimalWitnessBasis(value.witnesses) == value


class TestHomomorphicImage:
    @pytest.mark.property
    @given(polynomials())
    @_PROP_SETTINGS
    def test_evaluation_gives_the_minimal_supports(self, poly):
        value = evaluate(poly, MinimalWitnessHomomorphism())
        assert {frozenset(witness) for witness in value.witnesses} == _minimal_supports_by_definition(poly)

    @pytest.mark.property
    @given(polynomials())
    @_PROP_SETTINGS
    def test_evaluation_agrees_with_why_provenance(self, poly):
        value = evaluate(poly, MinimalWitnessHomomorphism())
        projected = tuple(support.variables_for("other") for support in why_provenance(poly))
        assert projected == value.witnesses

    @pytest.mark.property
    @given(polynomials(), polynomials())
    @_PROP_SETTINGS
    def test_evaluation_preserves_addition(self, left, right):
        hom = MinimalWitnessHomomorphism()
        assert evaluate(left + right, hom) == evaluate(left, hom) + evaluate(right, hom)

    @pytest.mark.property
    @given(polynomials(), polynomials())
    @_PROP_SETTINGS
    def test_evaluation_preserves_multiplication(self, left, right):
        hom = MinimalWitnessHomomorphism()
        assert evaluate(left * right, hom) == evaluate(left, hom) * evaluate(right, hom)


class TestBillOfMaterialExample:
    def test_naive_evaluation_converges_on_the_cycle(self):
        # Abo Khamis et al. 2021, Example 4.2, p.22, graph of Fig. 2(b): edges
        # a<->b, a->c, b->c, c->d. The grounded program is
        #   T(a) :- C(a) + T(b) + T(c);  T(b) :- C(b) + T(a) + T(c);
        #   T(c) :- C(c) + T(d);         T(d) :- C(d).
        # Over N "the program diverges" on the a/b cycle (p.22). Here each
        # C(x) is annotated with its own source variable. The semiring is
        # 0-stable, so naive evaluation (Algorithm 1, p.19) converges within
        # N = 4 steps, the number of ground IDB tuples (Theorem 1.2, p.5).
        ca, cb, cc, cd = (MinimalWitnessBasis.variable(variable) for variable in _VARIABLES)

        def step(t):
            return {
                "a": ca + t["b"] + t["c"],
                "b": cb + t["a"] + t["c"],
                "c": cc + t["d"],
                "d": cd,
            }

        current = dict.fromkeys("abcd", _ZERO)
        steps = 0
        while True:
            following = step(current)
            if following == current:
                break
            current = following
            steps += 1
            assert steps <= 4

        everything = ca + cb + cc + cd
        assert current == {"a": everything, "b": everything, "c": cc + cd, "d": cd}
        assert steps == 3

    def test_joint_and_alternative_support(self):
        a, b, c = (MinimalWitnessBasis.variable(variable) for variable in _VARIABLES[:3])

        value = a * b + a * b * c + c * c

        assert value.witnesses == ((_VARIABLES[2],), (_VARIABLES[0], _VARIABLES[1]))
