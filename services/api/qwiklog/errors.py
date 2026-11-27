class Problem(Exception):
    """An expected application failure safe to display to the shop owner."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message
