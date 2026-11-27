from abc import ABC, abstractmethod


class EmailProvider(ABC):
    @abstractmethod
    async def send(self, to_email: str, subject: str, html_body: str) -> None:
        raise NotImplementedError
