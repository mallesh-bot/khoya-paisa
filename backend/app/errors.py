class AppError(Exception):
    """Every failure the user can see. The front end translates `code`."""

    def __init__(self, code, message, status=400, retryable=False):
        super().__init__(code)
        self.code, self.message, self.status, self.retryable = code, message, status, retryable
