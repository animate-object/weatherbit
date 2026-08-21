class AppError(Exception):
    """Base application exception."""

    status_code = 500
    code = "internal_error"
    message = "Something went wrong."

    def __init__(self, message=None, code=None, status_code=None, payload=None):
        super().__init__(message or self.message)
        if message is not None:
            self.message = message
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code
        self.payload = payload  # optional extra data

    def to_dict(self):
        d = dict(self.payload or ())
        d["code"] = self.code
        d["message"] = self.message
        return d
