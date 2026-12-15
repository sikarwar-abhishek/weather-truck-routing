from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import RouteAnalysisRequestSerializer


class HealthView(APIView):
    def get(self, request):
        return Response({"status": "ok"})


class RouteAnalysisView(APIView):
    def post(self, request):
        serializer = RouteAnalysisRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {
                    "error": {
                        "code": "INVALID_INPUT",
                        "message": "Request validation failed.",
                        "details": serializer.errors,
                    }
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        # Analysis pipeline is wired in later phases.
        return Response(
            {"error": {"code": "NOT_IMPLEMENTED", "message": "Analysis not built yet."}},
            status=status.HTTP_501_NOT_IMPLEMENTED,
        )
