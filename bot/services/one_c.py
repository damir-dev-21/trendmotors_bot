"""
Клиент для работы с 1С: один метод check_user — проверка и привязка пользователя.
Отправляет POST с контактом, паспортом и telegram_id.
"""
import json
import logging
from dataclasses import dataclass

import aiohttp

from config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class CheckUserResult:
    """Результат проверки пользователя в 1С."""
    counterparty_id: str
    name: str


@dataclass
class ReportResult:
    """Результат отчёта по остатку из 1С."""
    summa: str
    payed: str
    remind: str


class OneCClient:
    """Клиент API 1С: метод check_user."""

    def __init__(self) -> None:
        self._settings = get_settings()
        self._base_url = (self._settings.one_c_base_url or "").rstrip("/")
        self._headers = {
            "Content-Type": "application/json",
            **self._settings.one_c_auth_headers,
        }

    async def check_user(
        self,
        phone: str,
        passport_series: str,
        passport_number: str,
        passport_issue_date: str,
        telegram_id: int,
        telegram_username: str | None = None,
    ) -> tuple[CheckUserResult | None, str | None]:
        """
        Проверить пользователя в 1С и привязать telegram_id.
        Возвращает (result, error_message): при успехе (CheckUserResult, None),
        при ошибке (None, текст_ошибки_из_HTTP).
        """
        if not self._base_url:
            logger.warning("ONE_C_BASE_URL не задан — режим без проверки 1С (демо)")
            return (
                CheckUserResult(counterparty_id=f"demo_{telegram_id}", name="Клиент"),
                None,
            )

        payload = {
            "phone": phone,
            "passport_series": passport_series,
            "passport_number": passport_number,
            "date": passport_issue_date,
            "telegram_id": telegram_id,
            "telegram_username": telegram_username or "",
        }

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    self._base_url + "/check_client/",
                    json=payload,
                    headers=self._headers,
                ) as resp:
                    text = await resp.text()
                    try:
                        body = json.loads(text) if text.strip() else {}
                    except json.JSONDecodeError:
                        body = {}
                    if not isinstance(body, dict):
                        body = {}

                    # Сообщение об ошибке для бота (из JSON или сырой ответ)
                    msg = body.get("error") or body.get("message") or body.get("detail")
                    err = "; ".join(msg) if isinstance(msg, list) else (str(msg) if msg else (str(body) if body else (text[:500] if text else f"HTTP {resp.status}")))

                    if resp.status != 200:
                        logger.error("1C check_user: %s %s", resp.status, err)
                        return (None, err)

                    # success = False — клиента нет в базе 1С
                    if body.get("success") is False:
                        client_not_found_msg = "Клиент не найден в базе"
                        return (None, err if (err and err != "{}") else client_not_found_msg)

                    cid = body.get("counterparty_id") or body.get("id") or f"id_{telegram_id}"
                    name = body.get("name") or "Клиент"
                    return (CheckUserResult(counterparty_id=str(cid), name=str(name)), None)

        except aiohttp.ClientError as e:
            logger.exception("Ошибка запроса к 1С check_user: %s", e)
            return (None, str(e))

    async def doc_approve(self, document_id: str) -> tuple[bool, str, bytes | None]:
        """
        Подтвердить документ в 1С (POST /doc_approve/{document_id}).
        Возвращает (success, message, pdf_bytes | None).
        """
        # Убираем неразрывные пробелы и обычные пробелы из номера документа
        document_id = document_id.replace("\xa0", "").replace(" ", "")

        if not self._base_url:
            logger.warning("ONE_C_BASE_URL не задан — демо-режим doc_approve")
            return (True, "Демо: документ подтверждён", None)

        url = f"{self._base_url}/doc_approve/{document_id}"
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(url, headers=self._headers) as resp:
                    text = await resp.text()
                    try:
                        body = json.loads(text) if text.strip() else {}
                    except json.JSONDecodeError:
                        body = {}
                    if not isinstance(body, dict):
                        body = {}

                    msg = body.get("message") or body.get("error") or text[:500]
                    success = body.get("success", resp.status == 200)

                    if resp.status != 200:
                        logger.error("1C doc_approve: %s %s", resp.status, msg)
                        return (False, str(msg), None)

                    # Декодируем PDF из base64, если есть
                    pdf_bytes = None
                    pdf_b64 = body.get("pdf_base64")
                    if pdf_b64:
                        import base64
                        try:
                            pdf_bytes = base64.b64decode(pdf_b64)
                        except Exception:
                            logger.warning("Не удалось декодировать pdf_base64")

                    return (bool(success), str(msg), pdf_bytes)

        except aiohttp.ClientError as e:
            logger.exception("Ошибка запроса к 1С doc_approve: %s", e)
            return (False, str(e), None)

    async def get_act_sverki(
        self,
        counterparty_id: str,
        start_period: str = "",
        end_period: str = "",
    ) -> tuple[bytes | None, str | None]:
        """
        Запросить акт сверки из 1С.
        POST /api/mailing_act_sverki  {"clients_uuid": [counterparty_id], "start_period": "...", "end_period": "..."}
        Возвращает (pdf_bytes, error_message).
        """
        if not self._base_url:
            logger.warning("ONE_C_BASE_URL не задан — демо-режим act_sverki")
            return (None, "Демо-режим: акт сверки недоступен")

        url = self._base_url.rsplit("/", 1)[0] + "/api/mailing_act_sverki"

        # 1С ожидает формат "ГГГГММДД", конвертируем из "ДД.ММ.ГГГГ"
        def _to_1c_date(dd_mm_yyyy: str) -> str:
            if dd_mm_yyyy and "." in dd_mm_yyyy:
                parts = dd_mm_yyyy.split(".")
                return f"{parts[2]}{parts[1]}{parts[0]}"
            return dd_mm_yyyy

        payload: dict = {
            "clients_uuid": [counterparty_id],
            "start_period": _to_1c_date(start_period),
            "end_period": _to_1c_date(end_period),
        }

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    url, json=payload, headers=self._headers,
                ) as resp:
                    text = await resp.text()
                    try:
                        body = json.loads(text) if text.strip() else {}
                    except json.JSONDecodeError:
                        body = {}
                    if not isinstance(body, dict):
                        body = {}

                    if resp.status != 200:
                        msg = body.get("error") or body.get("message") or text[:500]
                        logger.error("1C act_sverki: %s %s", resp.status, msg)
                        return (None, str(msg))

                    results = body.get("results", [])
                    if not results:
                        return (None, "Акт сверки не найден")

                    file_b64 = results[0].get("file_base64")
                    if not file_b64:
                        return (None, "Файл акта сверки пуст")

                    import base64
                    try:
                        pdf_bytes = base64.b64decode(file_b64)
                    except Exception:
                        logger.warning("Не удалось декодировать file_base64 акта сверки")
                        return (None, "Ошибка декодирования файла")

                    return (pdf_bytes, None)

        except aiohttp.ClientError as e:
            logger.exception("Ошибка запроса к 1С act_sverki: %s", e)
            return (None, str(e))

    async def get_report(self, counterparty_id: str) -> tuple[ReportResult | None, str | None]:
        """
        Получить остаток по контрагенту.
        POST /report/  {"guid": counterparty_id}
        Возвращает (ReportResult, None) при успехе или (None, error_message).
        """
        if not self._base_url:
            logger.warning("ONE_C_BASE_URL не задан — демо-режим report")
            return (ReportResult(summa="0", payed="0", remind="0"), None)

        url = self._base_url + "/report/"
        payload = {"guid": counterparty_id}

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    url, json=payload, headers=self._headers,
                ) as resp:
                    text = await resp.text()
                    try:
                        body = json.loads(text) if text.strip() else {}
                    except json.JSONDecodeError:
                        body = {}
                    if not isinstance(body, dict):
                        body = {}

                    if resp.status != 200:
                        msg = body.get("error") or body.get("message") or text[:500]
                        logger.error("1C report: %s %s", resp.status, msg)
                        return (None, str(msg))

                    if body.get("success") is False:
                        msg = body.get("error") or body.get("message") or "Данные не найдены"
                        return (None, str(msg))

                    return (
                        ReportResult(
                            summa=str(body.get("summa", "0")),
                            payed=str(body.get("payed", "0")),
                            remind=str(body.get("remind", "0")),
                        ),
                        None,
                    )

        except aiohttp.ClientError as e:
            logger.exception("Ошибка запроса к 1С report: %s", e)
            return (None, str(e))
