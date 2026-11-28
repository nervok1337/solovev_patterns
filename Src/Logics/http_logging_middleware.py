from starlette.types import ASGIApp, Message, Receive, Scope, Send

from Src.Logics.observer import observer


class http_logging_middleware:
    """Публикует метод, путь и статус каждого HTTP-запроса."""

    def __init__(self, app: ASGIApp, events: observer) -> None:
        """Принимает приложение и общий источник событий."""
        self.__app = app
        self.__events = events

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Перехватывает статус ответа, включая ошибки маршрутизации и валидации."""
        if scope["type"] != "http":
            await self.__app(scope, receive, send)
            return

        status = 500

        async def capture_status(message: Message) -> None:
            """Запоминает статус и передаёт сообщение ASGI без изменений."""
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.__app(scope, receive, capture_status)
        finally:
            level = "ERROR" if status >= 400 else "INFO"
            self.__events.publish(level, "web", f"{scope['method']} {scope['path']} {status}")
