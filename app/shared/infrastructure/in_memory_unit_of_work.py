from app.shared.application.unit_of_work import UnitOfWork


class InMemoryUnitOfWork(UnitOfWork):
    """Adapter for tests/prototyping: records whether commit happened."""

    def __init__(self) -> None:
        self.committed = False
        self.rolled_back = False

    def commit(self) -> None:
        self.committed = True

    def rollback(self) -> None:
        if not self.committed:
            self.rolled_back = True
