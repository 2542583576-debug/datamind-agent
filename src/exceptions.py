class DataMindError(Exception):
    def __init__(self, detail: str):
        self.detail = detail
        super().__init__(detail)


class DataValidationError(DataMindError):
    pass


class ConfigError(DataMindError):
    pass


class QueryExecutionError(DataMindError):
    pass


class LLMError(DataMindError):
    pass
