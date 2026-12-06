class SecurityHeadersMiddleware:
    """Дополнительные заголовки, снижающие риск XSS и кликджекинга."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        response["Content-Security-Policy"] = (
            "default-src 'self'; "
            "img-src 'self' data:; "
            "style-src 'self' 'unsafe-inline'; "
            "script-src 'self' 'unsafe-inline';"
        )
        response["Referrer-Policy"] = "same-origin"
        return response