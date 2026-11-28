from starlette.types import ASGIApp, Message, Receive, Scope, Send

from Src.Core.abstract_observer import abstract_observer
from Src.Core.observable import observable


class http_logging_middleware(observable):
    """Публикует метод, путь и статус каждого HTTP-запроса."""

    def __init__(self, app: ASGIApp, subscriber: abstract_observer) -> None:
        """Принимает приложение и подписывает объект-наблюдатель HTTP-событий."""
        super().__init__()
        self.__app = app
        self.attach(subscriber)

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
            self.notify("log", {"level": level, "subsystem": "web",
                                "message": f"{scope['method']} {scope['path']} {status}"})
