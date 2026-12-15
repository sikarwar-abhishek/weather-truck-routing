"""Structured errors raised by the service layer; the API view maps them to HTTP."""


class AnalysisError(Exception):
    code = "UPSTREAM_SERVICE_ERROR"
    status = 502

    def __init__(self, message):
        super().__init__(message)
        self.message = message


class InvalidInput(AnalysisError):
    code, status = "INVALID_INPUT", 400


class GeocodingFailed(AnalysisError):
    code, status = "GEOCODING_FAILED", 422


class RoutesUnavailable(AnalysisError):
    code, status = "ROUTES_UNAVAILABLE", 404


class ForecastOutOfRange(AnalysisError):
    code, status = "FORECAST_OUT_OF_RANGE", 422


class ProviderRateLimited(AnalysisError):
    code, status = "PROVIDER_RATE_LIMITED", 429


class UpstreamError(AnalysisError):
    code, status = "UPSTREAM_SERVICE_ERROR", 502


class ProviderRejected(UpstreamError):
    """Provider answered 4xx for this request (e.g. unsupported option)."""
