import csv
import random
import sys
from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile


# Количество магазинов, номер первого и кассы с индивидуальной настройкой.
shop_count = 3
first_shop_num = 11
shops = {
    11: [2, 3],
    12: [2, 3, 4],
}
default_cash_nums = (2, 3)

csv_fields = ("doc_id", "item", "category", "amount", "price", "discount")
products = [
    {
        "item": "PlayStation 5",
        "category": "Игровые приставки",
        "price": 55000,
        "discount": 3000,
    },
    {
        "item": "iPhone 18 Pro",
        "category": "Смартфоны",
        "price": 110000,
        "discount": 7000,
    },
]


def write_cash_csv(file_path, export_date, shop_num, cash_num):
    # Пишем в той же папке с суффиксом .tmp, который загрузчик игнорирует.
    # delete=False оставляет файл на диске после закрытия, чтобы его переименовать.
    temporary_file = NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="", dir=file_path.parent,
        suffix=".tmp", delete=False,
    )
    temporary_path = Path(temporary_file.name)
    try:
        # newline="" позволяет csv самому управлять переносами строк на Windows.
        with temporary_file:
            writer = csv.DictWriter(temporary_file, fieldnames=csv_fields)
            writer.writeheader()
            # Правая граница range() исключена. В каждой кассе будет два чека.
            for receipt_num in range(1, 3):
                # 03d дополняет номер чека нулями до трёх цифр.
                doc_id = f"R{export_date}-{shop_num}-{cash_num}-{receipt_num:03d}"
                for product in products:
                    # **product переносит поля товара в новый словарь, не меняя шаблон.
                    writer.writerow({
                        **product,
                        "doc_id": doc_id,
                        "amount": random.randint(1, 3),
                    })

        # После закрытия заменяем итоговый файл целиком. До замены видна старая версия.
        temporary_path.replace(file_path)
    finally:
        # Убираем временный файл и после ошибки, и после успешной записи.
        temporary_path.unlink(missing_ok=True)


def generate_sales(data_dir):
    data_dir.mkdir(exist_ok=True)
    export_date = date.today().strftime("%Y%m%d")
    file_count = 0

    for shop_num in range(first_shop_num, first_shop_num + shop_count):
        # get() берёт список касс магазина или общий набор касс по умолчанию.
        for cash_num in shops.get(shop_num, default_cash_nums):
            file_path = data_dir / f"{shop_num}_{cash_num}.csv"
            write_cash_csv(file_path, export_date, shop_num, cash_num)
            file_count += 1

    return file_count


def main():
    # __file__ привязывает data к папке скрипта, независимо от рабочей папки запуска.
    data_dir = Path(__file__).resolve().parent / "data"
    try:
        file_count = generate_sales(data_dir)
    except OSError as error:
        print(f"Не удалось записать выгрузки в {data_dir}. {error}", file=sys.stderr)
        return 1

    print(f"Файлов выгрузки записано: {file_count}")
    return 0


# При импорте для проверки файлы не создаются. При запуске код получает Планировщик.
if __name__ == "__main__":
    sys.exit(main())
