from pathlib import Path
from collections import Counter
import math
import zipfile
import gzip
import bz2
import lzma
import zlib
import base64


TEXT_FILES = {
    "text1.txt": "Остап Вишня - Моя автобіографія",
    "text2.txt": "Збірка українських народних казок",
    "text3.txt": "Правила дорожнього руху України. Розділ 1"
}

BASE64_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"

BASE_DIR = Path(__file__).parent
TEXTS_DIR = BASE_DIR / "texts"
OUTPUT_DIR = BASE_DIR / "output"
ARCHIVES_DIR = BASE_DIR / "archives"
BASE64_DIR = BASE_DIR / "base64_files"

OUTPUT_DIR.mkdir(exist_ok=True)
ARCHIVES_DIR.mkdir(exist_ok=True)
BASE64_DIR.mkdir(exist_ok=True)


def entropy(counter, total):
    result = 0

    for count in counter.values():
        p = count / total
        result -= p * math.log2(p)

    return result


def trigram_entropy(text):
    if len(text) < 3:
        return 0

    bigrams = Counter()
    trigrams = Counter()

    for i in range(len(text) - 2):
        bigram = text[i:i + 2]
        trigram = text[i:i + 3]

        bigrams[bigram] += 1
        trigrams[trigram] += 1

    total = len(text) - 2
    result = 0

    for trigram, count in trigrams.items():
        bigram = trigram[:2]
        p_trigram = count / total
        p_conditional = count / bigrams[bigram]

        result -= p_trigram * math.log2(p_conditional)

    return result


def manual_base64_encode(data):
    encoded = ""

    for i in range(0, len(data), 3):
        block = data[i:i + 3]
        padding = 3 - len(block)

        if padding > 0:
            block += b"\x00" * padding

        number = int.from_bytes(block, "big")

        index1 = (number >> 18) & 63
        index2 = (number >> 12) & 63
        index3 = (number >> 6) & 63
        index4 = number & 63

        encoded += BASE64_ALPHABET[index1]
        encoded += BASE64_ALPHABET[index2]

        if padding == 2:
            encoded += "=="
        elif padding == 1:
            encoded += BASE64_ALPHABET[index3] + "="
        else:
            encoded += BASE64_ALPHABET[index3]
            encoded += BASE64_ALPHABET[index4]

    return encoded


def analyze_text(file_name):
    file_path = TEXTS_DIR / file_name
    text = file_path.read_text(encoding="utf-8-sig")

    size = file_path.stat().st_size
    chars_count = len(text)

    counter = Counter(text)
    alphabet_size = len(counter)

    h = entropy(counter, chars_count)
    info_by_chars = h * chars_count / 8

    h_trigram = trigram_entropy(text)
    info_by_trigrams = h_trigram * (chars_count - 2) / 8

    return {
        "size": size,
        "chars": chars_count,
        "alphabet": alphabet_size,
        "entropy": h,
        "info_chars": info_by_chars,
        "trigram_entropy": h_trigram,
        "info_trigrams": info_by_trigrams,
        "top_symbols": counter.most_common(10)
    }


def compress_file(file_name):
    source_path = TEXTS_DIR / file_name
    data = source_path.read_bytes()

    zip_path = ARCHIVES_DIR / f"{file_name}.zip"
    gz_path = ARCHIVES_DIR / f"{file_name}.gz"
    bz2_path = ARCHIVES_DIR / f"{file_name}.bz2"
    xz_path = ARCHIVES_DIR / f"{file_name}.xz"
    zlib_path = ARCHIVES_DIR / f"{file_name}.zlib"

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.write(source_path, arcname=file_name)

    with gzip.open(gz_path, "wb") as archive:
        archive.write(data)

    with bz2.open(bz2_path, "wb") as archive:
        archive.write(data)

    with lzma.open(xz_path, "wb") as archive:
        archive.write(data)

    zlib_path.write_bytes(zlib.compress(data, level=9))

    sizes = {
        "ZIP": zip_path.stat().st_size,
        "GZIP": gz_path.stat().st_size,
        "BZIP2": bz2_path.stat().st_size,
        "XZ": xz_path.stat().st_size,
        "ZLIB": zlib_path.stat().st_size
    }

    paths = {
        "ZIP": zip_path,
        "GZIP": gz_path,
        "BZIP2": bz2_path,
        "XZ": xz_path,
        "ZLIB": zlib_path
    }

    best = min(sizes, key=sizes.get)

    return sizes, best, paths[best]


def analyze_base64(text):
    counter = Counter(text)
    h = entropy(counter, len(text))
    info = h * len(text) / 8

    return h, info


def base64_for_file(file_path, output_name):
    data = file_path.read_bytes()
    encoded = manual_base64_encode(data)

    output_path = BASE64_DIR / output_name
    output_path.write_text(encoded, encoding="ascii")

    h, info = analyze_base64(encoded)

    return output_path.stat().st_size, h, info


def check_base64(file_name):
    path = TEXTS_DIR / file_name
    data = path.read_bytes()

    my_result = manual_base64_encode(data)
    correct_result = base64.b64encode(data).decode("ascii")

    return my_result == correct_result


def show_symbol(symbol):
    if symbol == " ":
        return "[пробіл]"
    if symbol == "\n":
        return "\\n"
    if symbol == "\t":
        return "\\t"

    return symbol


def main():
    lines = []
    checks = {}

    for file_name, title in TEXT_FILES.items():
        text_path = TEXTS_DIR / file_name

        text_result = analyze_text(file_name)
        compression_sizes, best_algorithm, best_archive_path = compress_file(file_name)

        base64_size, base64_entropy, base64_info = base64_for_file(
            text_path,
            f"{file_name}.b64"
        )

        compressed_base64_size, compressed_base64_entropy, compressed_base64_info = base64_for_file(
            best_archive_path,
            f"{best_archive_path.name}.b64"
        )

        checks[file_name] = check_base64(file_name)

        lines.append(f"Файл: {file_name}")
        lines.append(f"Назва: {title}")
        lines.append(f"Розмір файлу: {text_result['size']} байт")
        lines.append(f"Кількість символів: {text_result['chars']}")
        lines.append(f"Потужність алфавіту: {text_result['alphabet']}")
        lines.append(f"Ентропія символів: {text_result['entropy']:.6f} біт/символ")
        lines.append(f"Кількість інформації за символами: {text_result['info_chars']:.2f} байт")
        lines.append(f"Умовна ентропія триграм: {text_result['trigram_entropy']:.6f} біт/символ")
        lines.append(f"Кількість інформації з урахуванням триграм: {text_result['info_trigrams']:.2f} байт")
        lines.append("")

        lines.append("Найчастіші символи:")
        for symbol, count in text_result["top_symbols"]:
            p = count / text_result["chars"]
            lines.append(f"{show_symbol(symbol)} - {count} разів, p = {p:.6f}")

        lines.append("")
        lines.append("Стиснення:")
        for algorithm, size in compression_sizes.items():
            lines.append(f"{algorithm}: {size} байт")

        lines.append(f"Найкращий алгоритм: {best_algorithm}")
        lines.append(f"Найменший розмір: {compression_sizes[best_algorithm]} байт")
        lines.append("")

        lines.append("Base64 для початкового файлу:")
        lines.append(f"Розмір після Base64: {base64_size} байт")
        lines.append(f"Ентропія Base64: {base64_entropy:.6f} біт/символ")
        lines.append(f"Кількість інформації Base64: {base64_info:.2f} байт")
        lines.append("")

        lines.append("Base64 для найкраще стисненого файлу:")
        lines.append(f"Стиснений файл: {best_algorithm}")
        lines.append(f"Розмір після Base64: {compressed_base64_size} байт")
        lines.append(f"Ентропія Base64 стисненого файлу: {compressed_base64_entropy:.6f} біт/символ")
        lines.append(f"Кількість інформації Base64 стисненого файлу: {compressed_base64_info:.2f} байт")
        lines.append("")
        lines.append("")

    lines.append("Перевірка коректності Base64-кодування:")

    for file_name, result in checks.items():
        if result:
            lines.append(f"{file_name}: успішно")
        else:
            lines.append(f"{file_name}: помилка")

    final_text = "\n".join(lines)

    print(final_text)

    output_path = OUTPUT_DIR / "results.txt"
    output_path.write_text(final_text, encoding="utf-8")

    print("")
    print(f"Результати збережено у файл: {output_path}")


if __name__ == "__main__":
    main()