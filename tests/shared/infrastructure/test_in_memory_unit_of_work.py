import pytest

from app.shared.application.unit_of_work import UnitOfWork
from app.shared.infrastructure.in_memory_unit_of_work import InMemoryUnitOfWork


def test_is_a_unit_of_work():
    assert isinstance(InMemoryUnitOfWork(), UnitOfWork)


def test_starts_without_commit():
    assert InMemoryUnitOfWork().committed is False


def test_commit_marks_it_committed():
    unit_of_work = InMemoryUnitOfWork()

    with unit_of_work:
        unit_of_work.commit()

    assert unit_of_work.committed is True


def test_error_inside_block_rolls_back_and_propagates():
    unit_of_work = InMemoryUnitOfWork()

    with pytest.raises(RuntimeError):
        with unit_of_work:
            raise RuntimeError("boom")

    assert unit_of_work.committed is False
    assert unit_of_work.rolled_back is True
