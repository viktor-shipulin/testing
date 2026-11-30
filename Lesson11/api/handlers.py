from django.http import JsonResponse
from django.views import defaults


def json_not_found(request, exception):
    if request.path.startswith("/api/"):
        return JsonResponse({"error": "Страница не найдена", "status": 404}, status=404)
    return defaults.page_not_found(request, exception)


def json_server_error(request):
    if request.path.startswith("/api/"):
        return JsonResponse({"error": "Внутренняя ошибка сервера", "status": 500}, status=500)
    return defaults.server_error(request)
