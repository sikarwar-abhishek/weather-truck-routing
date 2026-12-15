from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from ..services.analysis import analyze
from ..services.errors import AnalysisError
from .serializers import RouteAnalysisRequestSerializer


def error_response(code, message, http_status, details=None):
    body = {"code": code, "message": message}
    if details is not None:
        body["details"] = details
    return Response({"error": body}, status=http_status)


class HealthView(APIView):
    def get(self, request):
        return Response({"status": "ok"})


class RouteAnalysisView(APIView):
    def post(self, request):
        serializer = RouteAnalysisRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response("INVALID_INPUT", "Request validation failed.",
                                  status.HTTP_400_BAD_REQUEST, serializer.errors)
        try:
            return Response(analyze(serializer.validated_data))
        except AnalysisError as exc:
            return error_response(exc.code, exc.message, exc.status)
