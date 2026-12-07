import logging
from collections.abc import Generator
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from datetime import date
from functools import partial
from pathlib import Path

from tqdm import tqdm

from app.transformers.awb.awb_transformer import AwbXmlTransformer
from app.transformers.base_xml_transformer import BaseXmlTransformer
from app.transformers.bdo.bdo_transformer import BdoXmlTransformer
from app.transformers.dwds.dwds_transformer import DwdsXmlTransformer

OUTPUT_DATA_DIR = Path("data/lexoterm")
OUTPUT_ERROR_DIR = Path("data/lexoterm")
TRANSFORMER_REGISTRY: dict[str, type[BaseXmlTransformer]] = {
    "bdo": BdoXmlTransformer,
    "dwds": DwdsXmlTransformer,
    "awb": AwbXmlTransformer,
}


def ensure_output_directories():
    OUTPUT_DATA_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_ERROR_DIR.mkdir(parents=True, exist_ok=True)


def create_id(namespace: str, source_dir: Path, filepath: Path | str):
    subpath = Path(filepath).relative_to(source_dir).with_suffix("")
    return f"{namespace}:{subpath}"


class _CollectingHandler(logging.Handler):
    def __init__(self) -> None:
        super().__init__(level=logging.WARNING)
        self.messages: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.messages.append(record.getMessage())


@contextmanager
def collect_warnings(logger_name: str) -> Generator[list[str]]:
    """Capture warnings of a logger instead of printing them."""
    logger = logging.getLogger(logger_name)
    handler = _CollectingHandler()
    logger.addHandler(handler)
    try:
        yield handler.messages
    finally:
        logger.removeHandler(handler)


def _process_single_file(
    filepath: Path,
    resource_name: str,
    xml_dir: Path,
    retrieved_at: date | None = None,
) -> tuple[dict, list[tuple[str, str]]]:
    """Process a single XML file, returning the entry and any (lexId, error)."""
    lex_id = create_id(namespace=resource_name, source_dir=xml_dir, filepath=filepath)
    Transformer = TRANSFORMER_REGISTRY[resource_name]()  # noqa: N806

    with collect_warnings("app.transformers") as messages:
        result = Transformer.transform(filepath)

    result["lexId"] = lex_id

    if retrieved_at is not None:
        result["meta"]["retrievedAt"] = retrieved_at.isoformat()

    return result, [(lex_id, message) for message in messages]


def transform(
    xml_dir: Path,
    resource_name: str,
    *,
    retrieved_at: date | None = None,
    num_workers: int | None = None,
) -> tuple[list[dict], list[tuple[str, str]]]:
    """Transform XML files to LexoTerm format with multiprocessing.

    Returns the entries and a list of (lexId, error) for skipped content.

    Args:
        xml_dir: Directory containing XML files
        resource_name: Name of the resource transformer to use
        retrieved_at: Optional retrieval date
        num_workers: Number of worker processes. Defaults to CPU count.
                    Set to 1 to disable multiprocessing.
    """
    files = list(xml_dir.rglob("*.xml"))
    worker_fn = partial(
        _process_single_file,
        resource_name=resource_name,
        xml_dir=xml_dir,
        retrieved_at=retrieved_at,
    )
    chunksize = 100

    entries, errors = [], []

    with ProcessPoolExecutor(max_workers=num_workers) as executor:
        results = executor.map(worker_fn, files, chunksize=chunksize)
        for entry, entry_errors in tqdm(
            results, total=len(files), desc="Converting XML to LexoTerm format"
        ):
            entries.append(entry)
            errors.extend(entry_errors)

    return entries, errors


if __name__ == "__main__":
    import argparse
    import csv
    import json

    parser = argparse.ArgumentParser(
        description="Convert lexical resources to LexoTerm JSON"
    )
    parser.add_argument(
        "resource", help="Resource name", choices=list(TRANSFORMER_REGISTRY)
    )
    parser.add_argument(
        "-p", "--path", help="Path to source folder", required=True, type=Path
    )
    parser.add_argument(
        "-o", "--out", help="Path to output file (jsonl-format)", type=Path
    )
    parser.add_argument(
        "--retrieved-at",
        help="Retrieval data (iso format, e.g. '2026-04-23')",
        type=date.fromisoformat,
    )
    parser.add_argument(
        "--errorfile",
        help="Path to error summary (tsv)",
        type=Path,
    )

    args = parser.parse_args()

    result, errors = transform(args.path, args.resource, retrieved_at=args.retrieved_at)

    ensure_output_directories()

    output_path = (
        OUTPUT_DATA_DIR / f"{args.resource}.jsonl" if args.out is None else args.out
    )

    with open(output_path, "w", encoding="utf-8") as json_file:
        for entry in result:
            print(json.dumps(entry, ensure_ascii=False), file=json_file)

    print(f"Stored data in {output_path}")

    if errors:
        error_path = (
            OUTPUT_ERROR_DIR / f"{args.resource}_errors.tsv"
            if args.errorfile is None
            else args.errorfile
        )

        with open(error_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f, delimiter="\t")
            writer.writerow(["lexId", "error"])
            writer.writerows(errors)

        print(f"Found {len(errors)} errors (see {error_path} for details)")
