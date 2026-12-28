import csv
import os
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

import psycopg


db_params = {
    "host": "localhost",
    "port": 5432,
    "dbname": "cash_sales",
    "user": "postgres",
    "connect_timeout": 5,
}

# Скобки выделяют номера магазина и кассы. fullmatch проверяет имя целиком.
csv_name = re.compile(r"([0-9]+)_([0-9]+)\.csv")
csv_fields = {"doc_id", "item", "category", "amount", "price", "discount"}

# Каждый %s соответствует значению из кортежа в том же порядке.
insert_sql = """
    INSERT INTO public.sales (
        shop_num, cash_num, doc_id, item, category, amount, price, discount, line_num
    )
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
    ON CONFLICT (doc_id, line_num) DO NOTHING;
"""


def read_money(value, field):
    # Decimal сохраняет денежные значения точно. NaN и Infinity не являются ценами.
    try:
        number = Decimal(value)
    except InvalidOperation as error:
        raise ValueError(f"{field} должен быть десятичным числом") from error
    if not number.is_finite():
        raise ValueError(f"{field} должен быть конечным числом")

    # NUMERIC(12, 2) оставляет 10 цифр до точки. PostgreSQL сначала округляет до сотых.
    # При модуле 9999999999.995 или больше округление даст 11 цифр до точки.
    # copy_abs() берёт модуль Decimal без округления в Python.
    if number.copy_abs() >= Decimal("9999999999.995"):
        raise ValueError(
            f"{field} выходит за диапазон NUMERIC(12, 2) после округления "
            "до двух знаков. Допустимо от -9999999999.99 до 9999999999.99."
        )
    return number


def read_sales_file(file_path, shop_num, cash_num):
    values = []
    line_counts = {}

    with file_path.open(encoding="utf-8", newline="") as file:
        # strict=True выявляет ошибки кавычек. Первая запись файла — заголовок.
        reader = csv.reader(file, strict=True)
        try:
            header = next(reader, None)
            if header is None:
                return values
            # Проверка длины также отсекает повторяющиеся имена столбцов.
            if len(header) != len(csv_fields) or set(header) != csv_fields:
                raise ValueError(f"ожидаются столбцы {', '.join(sorted(csv_fields))}")

            for fields in reader:
                if not fields:
                    continue
                if len(fields) != len(header):
                    raise ValueError("число значений не совпадает с числом столбцов")
                # zip() соединяет каждое имя столбца со значением на той же позиции.
                row = dict(zip(header, fields))
                for field, value in row.items():
                    if not value.strip() or "\0" in value:
                        raise ValueError(f"пустое или повреждённое поле {field}")

                try:
                    amount = int(row["amount"])
                except ValueError as error:
                    raise ValueError("amount должен быть целым числом") from error

                price = read_money(row["price"], "price")
                discount = read_money(row["discount"], "discount")

                doc_id = row["doc_id"]
                # get() возвращает 0 для первой позиции чека. Счётчик свой у каждого doc_id.
                line_num = line_counts.get(doc_id, 0) + 1
                line_counts[doc_id] = line_num
                values.append((
                    shop_num, cash_num, doc_id, row["item"], row["category"],
                    amount, price, discount, line_num,
                ))
        except UnicodeDecodeError as error:
            raise ValueError("выгрузка должна быть в кодировке UTF-8") from error
        except (csv.Error, ValueError) as error:
            # line_num у CSV-ридера — номер физической строки файла, включая заголовок.
            raise ValueError(f"строка {max(1, reader.line_num)}. {error}") from error

    return values


def prepare_sales(data_dir):
    all_values = []
    receipt_files = {}

    for file_path in sorted(data_dir.iterdir()):
        match = csv_name.fullmatch(file_path.name)
        if match is None or not file_path.is_file():
            continue

        try:
            shop_num, cash_num = map(int, match.groups())
            file_values = read_sales_file(file_path, shop_num, cash_num)
        except (OSError, ValueError) as error:
            raise ValueError(f"{file_path.name}. {error}") from error

        if not file_values:
            print(f"Пропущена пустая выгрузка {file_path.name}.", file=sys.stderr)
            continue

        for _, _, doc_id, *_ in file_values:
            # setdefault запоминает первый файл чека. Один doc_id в двух файлах
            # привёл бы к молчаливому пропуску части позиций из-за уникального ключа.
            first_file = receipt_files.setdefault(doc_id, file_path.name)
            if first_file != file_path.name:
                raise ValueError(f"{file_path.name}. Чек {doc_id!r} уже есть в {first_file}.")
        all_values.extend(file_values)

    return all_values


def connection_error_message(error):
    # При ошибке входа SQLSTATE часто недоступен. Используем только известные
    # сообщения libpq и сервера, а исходный текст исключения не выводим.
    message = str(error).lower()
    if (
        error.sqlstate == "28P01"
        or "password authentication failed" in message
        or "проверку подлинности (по паролю)" in message
    ):
        return "PostgreSQL отклонил пароль. Проверь пользователя и запись в файле паролей."

    if (
        getattr(error.pgconn, "needs_password", False)
        or "no password supplied" in message
        or "пароль не указан" in message
    ):
        # Проверяем только наличие файла. Пароль ищет и читает клиент PostgreSQL.
        passfile = os.environ.get("PGPASSFILE")
        if not passfile:
            appdata = os.environ.get("APPDATA")
            if os.name == "nt" and appdata:
                passfile = Path(appdata) / "postgresql" / "pgpass.conf"
            elif os.name != "nt":
                passfile = Path.home() / ".pgpass"
        if passfile and not os.environ.get("PGSERVICE"):
            try:
                Path(passfile).stat()
            except FileNotFoundError:
                return "Сервер запросил пароль. Файл паролей PostgreSQL не найден."
            except OSError:
                return "Сервер запросил пароль. Не удалось проверить доступ к файлу паролей."
        return (
            "Сервер запросил пароль, но клиент его не получил. Проверь доступ к файлу "
            "паролей и наличие записи для этого подключения."
        )

    # localhost может дать отказ по одному адресу и ответ PostgreSQL по другому.
    # Ответ сервера точнее описывает причину, чем отказ по соседнему адресу.
    if re.search(r"\b(?:fatal|важно|фатальная ошибка)\s*:", message):
        return "PostgreSQL отклонил подключение. Проверь параметры подключения и журнал сервера."

    if any(fragment in message for fragment in (
        "connection refused", "timeout expired", "timed out",
        "истекло время ожидания", "время ожидания истекло",
        "активно отверг", "отказано в соединении", "в соединении отказано",
    )):
        return "Сервер PostgreSQL недоступен. Проверь, что он запущен и слушает нужный порт."

    return "Проверь параметры подключения и журнал PostgreSQL."


def main():
    # __file__ привязывает data к папке скрипта, даже если его запустили из другой папки.
    data_dir = Path(__file__).resolve().parent / "data"
    try:
        all_values = prepare_sales(data_dir)
    except (OSError, ValueError) as error:
        print(f"Не удалось подготовить выгрузки. {error}", file=sys.stderr)
        return 1

    if not all_values:
        print("Нет позиций для загрузки.")
        return 0

    try:
        # **db_params передаёт настройки по именам. Клиент сам найдёт файл паролей.
        conn = psycopg.connect(**db_params)
    except psycopg.Error as error:
        target = f"{db_params['host']}:{db_params['port']}/{db_params['dbname']}"
        print(
            f"Не удалось подключиться к {target}. {connection_error_message(error)}",
            file=sys.stderr,
        )
        return 1

    try:
        # Один with для всей пачки. На выходе Psycopg фиксирует транзакцию
        # либо откатывает её при ошибке, затем закрывает соединение.
        with conn:
            with conn.cursor() as cur:
                cur.executemany(insert_sql, all_values)
                inserted = cur.rowcount
    except psycopg.Error as error:
        code = f" SQLSTATE {error.sqlstate}." if error.sqlstate else ""
        print(f"Не удалось завершить загрузку в public.sales.{code}", file=sys.stderr)
        return 1

    print(
        f"Позиций в выгрузках: {len(all_values)}. "
        f"Вставлено: {inserted}. Уже было: {len(all_values) - inserted}."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
