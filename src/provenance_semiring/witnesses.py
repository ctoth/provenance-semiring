"""Minimal-witness why-provenance as a closed semiring.

A value is a minimal witness basis in the sense of Buneman, Khanna, and Tan
(2001), Definition 7, p.325: a finite set of witnesses, each a finite set of
source variables, kept so that no witness strictly contains another. Green,
Karvounarakis, and Tannen (2007), p.3-4, place why-provenance ("sets of witness
sets") among the homomorphic images of the provenance polynomials N[X];
:class:`MinimalWitnessHomomorphism` is that image with minimisation applied, so
``evaluate(poly, MinimalWitnessHomomorphism())`` equals
:func:`~provenance_semiring.projections.why_provenance` of ``poly``.

Unlike :class:`~provenance_semiring.polynomial.ProvenancePolynomial`, values
combine directly under ``+`` and ``*``:

- zero is the empty basis (no witness), one is the basis holding the empty
  witness (unconditional support);
- ``+`` is union of the two bases, then minimisation;
- ``*`` is the pairwise union of witnesses, then minimisation.

The semiring is absorptive (0-stable): ``1 + a = 1`` for every ``a``,
equivalently ``b + a * b = b`` (Abo Khamis et al. 2021, p.25). By their
Theorem 1.2, third item (p.5), naive Datalog evaluation over a 0-stable
semiring converges in at most N steps, N the number of ground IDB tuples, where
the full polynomial of a recursive program is an infinite power series (Green
et al. 2007, p.6). ``+`` is idempotent, so the semiring is also a dioid (Abo
Khamis et al. 2021, Proposition 6.1, p.38).
"""

from __future__ import annotations

from collections.abc import Hashable, Iterable
from dataclasses import dataclass
from typing import TypeVar

from provenance_semiring.variables import SourceVariableId


T = TypeVar("T", bound=Hashable)


def minimal_witness_sets(witnesses: Iterable[frozenset[T]]) -> tuple[frozenset[T], ...]:
    """Return the distinct witnesses of which no other witness is a strict subset.

    This is the minimal witness basis of Buneman et al. (2001), Definition 7,
    p.325, taken over set inclusion. Candidates are visited smallest first, so
    every strict subset of a candidate has already been kept or discarded in
    favour of a kept subset of its own.
    """

    minimal: list[frozenset[T]] = []
    for candidate in sorted(set(witnesses), key=len):
        if any(existing <= candidate for existing in minimal):
            continue
        minimal.append(candidate)
    return tuple(minimal)


@dataclass(frozen=True)
class MinimalWitnessBasis:
    """An antichain of witnesses: Buneman et al. (2001), Definition 7, p.325.

    ``witnesses`` is normalized at construction: each witness is deduplicated
    and sorted, witnesses that strictly contain another are dropped, and the
    survivors are sorted by size and then content, so equal bases compare and
    hash equal.
    """

    witnesses: tuple[tuple[SourceVariableId, ...], ...] = ()

    def __post_init__(self) -> None:
        minimal = minimal_witness_sets(
            frozenset(SourceVariableId(str(variable)) for variable in witness)
            for witness in self.witnesses
        )
        object.__setattr__(
            self,
            "witnesses",
            tuple(
                sorted(
                    (tuple(sorted(witness)) for witness in minimal),
                    key=lambda witness: (len(witness), witness),
                )
            ),
        )

    @classmethod
    def zero(cls) -> MinimalWitnessBasis:
        """No witness: the additive identity and multiplicative annihilator."""

        return cls(())

    @classmethod
    def one(cls) -> MinimalWitnessBasis:
        """The empty witness alone: unconditional support."""

        return cls(((),))

    @classmethod
    def variable(cls, variable: SourceVariableId) -> MinimalWitnessBasis:
        return cls(((variable,),))

    @classmethod
    def from_witnesses(
        cls, witnesses: Iterable[Iterable[SourceVariableId]]
    ) -> MinimalWitnessBasis:
        return cls(tuple(tuple(witness) for witness in witnesses))

    def __add__(self, other: object) -> MinimalWitnessBasis:
        if not isinstance(other, MinimalWitnessBasis):
            return NotImplemented
        return MinimalWitnessBasis(self.witnesses + other.witnesses)

    def __mul__(self, other: object) -> MinimalWitnessBasis:
        if not isinstance(other, MinimalWitnessBasis):
            return NotImplemented
        return MinimalWitnessBasis(
            tuple(left + right for left in self.witnesses for right in other.witnesses)
        )

    def is_zero(self) -> bool:
        return not self.witnesses


class MinimalWitnessHomomorphism:
    """The why-provenance image of N[X] (Green et al. 2007, p.3-4), minimised.

    Each source variable maps to the basis holding its singleton witness.
    """

    @property
    def zero(self) -> MinimalWitnessBasis:
        return MinimalWitnessBasis.zero()

    @property
    def one(self) -> MinimalWitnessBasis:
        return MinimalWitnessBasis.one()

    def add(self, left: MinimalWitnessBasis, right: MinimalWitnessBasis) -> MinimalWitnessBasis:
        return left + right

    def mul(self, left: MinimalWitnessBasis, right: MinimalWitnessBasis) -> MinimalWitnessBasis:
        return left * right

    def variable(self, variable: SourceVariableId) -> MinimalWitnessBasis:
        return MinimalWitnessBasis.variable(variable)
