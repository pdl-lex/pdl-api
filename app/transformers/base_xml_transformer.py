import re
from collections import Counter
from functools import wraps
from pathlib import Path
from typing import Any, Callable, Optional

import lxml.etree as ET  # noqa: N812
from unidecode import unidecode


class TransformationError(ValueError):
    pass


def extract_text(node) -> str | None:
    if node is None:
        return None

    raw_text = "".join(node.itertext())
    return " ".join(re.split(r"\s+", raw_text))


def grammatical_feature(
    value: str | None, mapping: dict[str, str] | None = None
) -> dict:
    return {
        "value": value,
        "normalized": None if mapping is None else mapping.get(value),
    }


def assign_missing_sense_ids(
    senses: list[dict], entry_id: str | None, path: tuple[int, ...] = ()
) -> None:
    """Give senses without a source id a stable one: `<entry_id>/sense/<1.2.…>`."""
    for position, sense in enumerate(senses, start=1):
        sense_path = (*path, position)
        if sense.get("sourceId") is None and entry_id is not None:
            sense["sourceId"] = f"{entry_id}/sense/{'.'.join(map(str, sense_path))}"
        assign_missing_sense_ids(sense.get("senses", []), entry_id, sense_path)


class BaseXmlTransformer:
    def load_tree(self, filepath: Path) -> ET._ElementTree:
        """Hook for subclasses whose source files need cleanup before they can be parsed.

        Override this method to fix up the raw file content, e.g. resolve
        undeclared entities, before handing it to the XML parser.
        """
        return ET.parse(filepath)

    def prepare_tree(self, root):
        """Hook for subclasses to modify the parsed tree before extraction.

        Override this method to strip namespaces, normalize elements,
        or perform any other tree-level preprocessing.

        Args:
            root: The root element of the parsed XML tree

        Returns:
            The (possibly modified) root element
        """
        return root

    def transform(self, filepath: Path, element: Optional[ET._Element] = None) -> dict:
        """Extract all fields marked with @xpath decorator."""
        result = {}
        self.tree = self.load_tree(filepath)
        self.root = self.prepare_tree(self.tree.getroot())

        for attr_name in dir(self):
            attr = getattr(self, attr_name)
            if callable(attr) and hasattr(attr, "_is_field"):
                key = (
                    attr._alias
                    if getattr(attr, "_alias", None) is not None
                    else attr_name
                )
                try:
                    result[key] = attr(self.root)
                except AttributeError as err:
                    raise TransformationError(
                        f"Error transforming {attr_name} in {filepath}"
                    ) from err

        result = self.postprocess(result, element)

        return result

    def postprocess(self, data: dict, element: ET._Element) -> dict:
        """Hook for modifying transformed data.

        Override this method in subclasses to add computed fields,
        restructure data, or perform validation.

        Args:
            data: Dictionary of extracted fields
            element: The XML element that was transformed

        Returns:
            Modified data dictionary
        """
        return data


def xpath(
    path: str,
    multiple: bool = False,
    alias: Optional[str] = None,
    default: Any = None,
):
    """Decorator to extract data via XPath and pass to method.

    Args:
        path: XPath expression to extract nodes
        multiple: If True, pass all results as a list
        alias: Alternative field name
        default: Default value if no results found
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(self, element) -> Any:
            results = element.xpath(path)

            if multiple:
                return func(self, results)
            else:
                value = results[0] if len(results) > 0 else default
                return func(self, value)

        wrapper._xpath = path  # pyright: ignore[reportAttributeAccessIssue]
        wrapper._alias = alias  # pyright: ignore[reportAttributeAccessIssue]
        wrapper._is_field = True  # pyright: ignore[reportAttributeAccessIssue]

        return wrapper

    return decorator
