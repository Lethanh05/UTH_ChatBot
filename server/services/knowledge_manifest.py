"""Offline validation for UTH knowledge-source manifests."""

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any, Sequence
from urllib.parse import urlsplit


_REQUIRED_TEXT_FIELDS = ("id", "title", "issuer", "url", "applicability")
_OPTIONAL_DATE_FIELDS = ("issued_on", "effective_on")
_DATE_PATTERN = re.compile(r"\d{4}-\d{2}-\d{2}\Z")
_ALLOWED_HOST = "ut.edu.vn"


def _is_real_iso_date(value: Any) -> bool:
    if not isinstance(value, str) or not _DATE_PATTERN.fullmatch(value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _url_error(value: str) -> str | None:
    if any(character.isspace() or character in "<>\\" for character in value.strip()):
        return "URL chứa ký tự không hợp lệ."
    try:
        parsed = urlsplit(value.strip())
        hostname = parsed.hostname
        port = parsed.port
    except ValueError:
        return "phải là URL HTTPS hợp lệ."

    if parsed.scheme.casefold() != "https" or not hostname:
        return "phải dùng HTTPS và có hostname."
    if parsed.username is not None or parsed.password is not None or port not in (None, 443):
        return "URL không được chứa thông tin đăng nhập hoặc cổng tùy chỉnh."
    normalized_host = hostname.casefold()
    if normalized_host != _ALLOWED_HOST and not normalized_host.endswith(f".{_ALLOWED_HOST}"):
        return "hostname phải là ut.edu.vn hoặc tên miền con của ut.edu.vn."
    return None


def validate_manifest(payload: Any) -> list[str]:
    """Return all schema and value errors found in a decoded manifest."""
    if not isinstance(payload, list):
        return ["Manifest phải là một danh sách JSON các nguồn."]

    errors = []
    seen_ids: dict[str, int] = {}

    for index, source in enumerate(payload, start=1):
        if not isinstance(source, dict):
            errors.append(f"Nguồn {index}: phải là một object JSON.")
            continue

        for field in _REQUIRED_TEXT_FIELDS:
            value = source.get(field)
            if not isinstance(value, str) or not value.strip():
                errors.append(f"Nguồn {index}, trường '{field}': bắt buộc là chuỗi có nội dung.")

        source_id = source.get("id")
        if isinstance(source_id, str) and source_id.strip():
            normalized_id = source_id.strip()
            if normalized_id in seen_ids:
                errors.append(
                    f"Nguồn {index}, trường 'id': trùng với nguồn {seen_ids[normalized_id]}."
                )
            else:
                seen_ids[normalized_id] = index

        url = source.get("url")
        if isinstance(url, str) and url.strip():
            reason = _url_error(url)
            if reason:
                errors.append(f"Nguồn {index}, trường 'url': {reason}")

        collected_on = source.get("collected_on")
        if not _is_real_iso_date(collected_on):
            errors.append(
                f"Nguồn {index}, trường 'collected_on': phải là ngày có thật dạng YYYY-MM-DD."
            )

        for field in _OPTIONAL_DATE_FIELDS:
            if field in source and source[field] is not None and not _is_real_iso_date(source[field]):
                errors.append(
                    f"Nguồn {index}, trường '{field}': phải là ngày có thật dạng YYYY-MM-DD."
                )

    return errors


def main(argv: Sequence[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(
        description="Kiểm tra offline file JSON nguồn tài liệu cho kho tri thức UTH."
    )
    parser.add_argument("manifest", type=Path, help="Đường dẫn đến file JSON cần kiểm tra")
    args = parser.parse_args(argv)

    try:
        with args.manifest.open("r", encoding="utf-8") as file:
            payload = json.load(file)
    except FileNotFoundError:
        print(f"Lỗi: không tìm thấy file '{args.manifest}'.", file=sys.stderr)
        return 1
    except json.JSONDecodeError as error:
        print(
            f"Lỗi: JSON không hợp lệ tại dòng {error.lineno}, cột {error.colno}: {error.msg}.",
            file=sys.stderr,
        )
        return 1
    except (OSError, UnicodeError) as error:
        print(f"Lỗi: không đọc được file '{args.manifest}': {error}.", file=sys.stderr)
        return 1

    errors = validate_manifest(payload)
    if errors:
        print(f"Manifest không hợp lệ ({len(errors)} lỗi):", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1

    print(f"Hợp lệ: {len(payload)} nguồn.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
