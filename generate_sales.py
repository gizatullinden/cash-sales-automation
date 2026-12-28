import csv
import random
import sys
from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile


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
    # Временный файл рядом с CSV позволяет заменить выгрузку атомарно.
    temporary_file = NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="", dir=file_path.parent,
        suffix=".tmp", delete=False,
    )
    temporary_path = Path(temporary_file.name)
    try:
        with temporary_file:
            writer = csv.DictWriter(temporary_file, fieldnames=csv_fields)
            writer.writeheader()
            for receipt_num in range(1, 3):
                doc_id = f"R{export_date}-{shop_num}-{cash_num}-{receipt_num:03d}"
                for product in products:
                    writer.writerow({
                        **product,
                        "doc_id": doc_id,
                        "amount": random.randint(1, 3),
                    })

        # Заменяем CSV после закрытия файла, чтобы загрузчик не увидел частичную выгрузку.
        temporary_path.replace(file_path)
    finally:
        temporary_path.unlink(missing_ok=True)


def generate_sales(data_dir):
    data_dir.mkdir(exist_ok=True)
    export_date = date.today().strftime("%Y%m%d")
    file_count = 0

    for shop_num in range(first_shop_num, first_shop_num + shop_count):
        for cash_num in shops.get(shop_num, default_cash_nums):
            file_path = data_dir / f"{shop_num}_{cash_num}.csv"
            write_cash_csv(file_path, export_date, shop_num, cash_num)
            file_count += 1

    return file_count


def main():
    data_dir = Path(__file__).resolve().parent / "data"
    try:
        file_count = generate_sales(data_dir)
    except OSError as error:
        print(f"Не удалось записать выгрузки в {data_dir}. {error}", file=sys.stderr)
        return 1

    print(f"Файлов выгрузки записано: {file_count}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
