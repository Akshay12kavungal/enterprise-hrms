from rest_framework.views import exception_handler


def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is not None:
        if isinstance(response.data, dict) and "detail" not in response.data:
            response.data = {
                "detail": "Validation failed. Please check the highlighted fields.",
                "errors": response.data,
            }
        elif isinstance(response.data, list):
            response.data = {
                "detail": str(response.data[0]) if response.data else "Request error.",
                "errors": response.data,
            }
    return response
