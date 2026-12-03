# SPDX-License-Identifier: MIT

import logging
from datetime import date
from typing import Any, Callable, Dict, List, Optional, Type, Union

from bs4 import Tag

from amazonorders import util
from amazonorders.conf import AmazonOrdersConfig
from amazonorders.exception import AmazonOrdersEntityError, AmazonOrdersError

logger = logging.getLogger(__name__)


def _field_name(parse_function: Callable[..., Any],
                kwargs: Dict[str, Any]) -> str:
    """
    The name a field's parse failure is logged and recorded under: the field, or for ``simple_parse`` its selector.
    """
    if parse_function.__name__ != "simple_parse":
        return parse_function.__name__.split("_parse_")[1]
    selector = kwargs.get("selector", "")
    return selector if isinstance(selector, str) else ", ".join(selector)


class Parsable:
    """
    A base class that contains a parsed representation of the entity, which can be extended to build an entity that
    utilizes the common the helper methods.
    """

    def __init__(self,
                 parsed: Tag,
                 config: AmazonOrdersConfig) -> None:
        #: Parsed HTML data that can be used to populate the fields of the entity.
        self.parsed: Tag = parsed
        #: The config to use.
        self.config: AmazonOrdersConfig = config
        #: The fields :func:`safe_parse` could not parse and left ``None`` (the selector, for
        #: :func:`safe_simple_parse`), so a failed field can be told apart from one that is ``None`` by design.
        self.parse_failures: List[str] = []

    def __getstate__(self) -> Dict:
        state = self.__dict__.copy()
        state.pop("parsed")
        return state

    def to_dict(self,
                exclude_none: bool = False) -> Dict[str, Any]:
        """
        Serialize the entity to a ``dict`` of primitives, suitable for JSON, YAML, or CSV output.
        Nested entities and lists of them are converted recursively, dates become ISO 8601 strings,
        and the parsed ``Tag``, the config, and ``parse_failures`` are omitted.

        :param exclude_none: Leave out fields whose value is ``None``, in nested entities too. Only ``None`` is left
            out: ``False``, ``0``, and empty lists are values.
        :return: The entity's fields as a ``dict``.
        """
        serialized: Dict[str, Any] = {}
        for field, value in vars(self).items():
            if field in ["parsed", "config", "parse_failures"] or (exclude_none and value is None):
                continue

            if isinstance(value, Parsable):
                serialized[field] = value.to_dict(exclude_none=exclude_none)
            elif isinstance(value, (list, tuple)):
                serialized[field] = [item.to_dict(exclude_none=exclude_none) if isinstance(item, Parsable) else item
                                     for item in value]
            elif isinstance(value, date):
                serialized[field] = value.isoformat()
            else:
                serialized[field] = value

        return serialized

    def safe_parse(self,
                   parse_function: Callable[..., Any],
                   **kwargs: Any) -> Any:
        """
        Execute the given parse function on a field, handling any common parse exceptions and passing
        them as warnings to the logger (suppressing them as exceptions). A field that fails is listed in
        :attr:`parse_failures` until it parses.

        :param parse_function: The parse function to attempt safe execution, named for the field it parses,
            ``_parse_<field>``, which is the name the field is listed under in :attr:`parse_failures`, or
            :func:`simple_parse`.
        :param kwargs: The ``kwargs`` will be passed to ``parse_function``.
        :return: The return value from ``parse_function``.
        :raises AmazonOrdersError: If ``parse_function`` is neither named ``_parse_<field>`` nor
            :func:`simple_parse`.
        """
        if not parse_function.__name__.startswith("_parse_") and parse_function.__name__ != "simple_parse":
            raise AmazonOrdersError("The name of the \"parse_function\" passed to this method must start with "
                                    "\"_parse_\".")

        field = _field_name(parse_function, kwargs)
        try:
            value = parse_function(**kwargs)
        except (AttributeError, IndexError, ValueError, TypeError, RecursionError):
            logger.warning(
                "When building {name}, `{field}` "
                "could not be parsed.".format(name=self.__class__.__name__,
                                              field=field),
                exc_info=True)
            if field not in self.parse_failures:
                self.parse_failures.append(field)
            return None

        if field in self.parse_failures:
            self.parse_failures.remove(field)
        return value

    def simple_parse(self,
                     selector: Union[str, list],
                     attr_name: Optional[str] = None,
                     text_contains: Optional[str] = None,
                     required: bool = False,
                     prefix_split: Optional[str] = None,
                     wrap_tag: Optional[Type] = None,
                     parse_date: bool = False,
                     prefix_split_fuzzy: bool = False,
                     suffix_split: Optional[str] = None,
                     suffix_split_fuzzy: bool = False) -> Any:
        """
        Will attempt to extract the text value of the given CSS selector(s) for a field, and
        is suitable for most basic functionality on a well-formed page.

        The ``selector`` can be either a ``str`` or a ``list``. If a ``list`` is given, each
        selector in the list will be tried.

        In most cases the selected tag's text will be returned, but if ``wrap_tag`` is given, the
        tag itself (wrapped in the class) will be returned.

        :param selector: The CSS selector(s) for the field.
        :param attr_name: If provided, return the value of this attribute on the selected field.
        :param text_contains: Only select the field if this value is found in its text content.
        :param required: If required, an exception will be thrown instead of returning ``None``, or a warning logged if
            ``warn_on_missing_required_field`` is set.
        :param prefix_split: Only select the field with the given prefix, returning the right side of the split if so.
        :param wrap_tag: Wrap the selected tag in this class before returning.
        :param parse_date: ``True`` if the resulting value should be fuzzy parsed in to a date with
            :func:`~amazonorders.constants.Constants.parse_date` (returning ``None`` if parsing fails).
        :param prefix_split_fuzzy: ``True`` if the value should still be used even if ``prefix_split`` is not found.
        :param suffix_split: Only select the field with the given suffix, returning the left side of the split if so.
        :param suffix_split_fuzzy: ``True`` if the value should still be used even if ``suffix_split`` is not found.
        :return: The cleaned up return value from the parsed ``selector``.
        """
        if isinstance(selector, str):
            selector = [selector]

        value: Union[int, float, bool, date, str, None] = None

        for s in selector:
            for tag in self.parsed.select(s):
                if tag:
                    if attr_name:
                        value = util.attribute_text(tag.attrs[attr_name])

                        if attr_name == "href" or attr_name == "src":
                            value = self.with_base_url(value)

                        return value
                    else:
                        if text_contains and text_contains not in tag.text:
                            continue

                        if prefix_split:
                            if prefix_split not in tag.text:
                                if prefix_split_fuzzy:
                                    value = tag.text.strip()
                                else:
                                    continue
                            else:
                                value = tag.text.strip().split(prefix_split)[1]
                        else:
                            value = tag.text

                        if suffix_split:
                            if suffix_split not in value:
                                if suffix_split_fuzzy:
                                    value = value.strip()
                                else:
                                    continue
                            else:
                                value = value.strip().split(suffix_split)[0]

                        if wrap_tag:
                            value = wrap_tag(tag, self.config)
                        else:
                            value = util.to_type(value.strip())

                        if parse_date and isinstance(value, str):
                            value = self.config.constants.parse_date(value, fuzzy=True)
                    break
            if value:
                break

        if value is None and required:
            err_msg = (f"A {self.__class__.__name__} field could not be parsed, but it's required. "
                       f"Check if Amazon changed the HTML (selector \"{selector}\")")
            if not self.config.warn_on_missing_required_field:
                raise AmazonOrdersEntityError(f"{err_msg} or set warn_on_missing_required_field=True in config.")

            logger.warning(f"{err_msg}.")

        return value

    def safe_simple_parse(self,
                          selector: Union[str, list],
                          **kwargs: Any) -> Any:
        """
        A helper function that uses :func:`simple_parse` as the ``parse_function()`` passed to :func:`safe_parse`.

        :param selector: The CSS selector to pass to :func:`simple_parse`.
        :param kwargs: The ``kwargs`` will be passed to ``parse_function``.
        :return: The return value from :func:`simple_parse`.
        """
        return self.safe_parse(self.simple_parse, selector=selector, **kwargs)

    def with_base_url(self,
                      url: str) -> str:
        """
        If the given URL is relative, the ``BASE_URL`` will be prepended.

        :param url: The URL to check.
        :return: The fully qualified URL.
        """
        if not url.startswith("http"):
            url = f"{self.config.constants.BASE_URL}{url}"
        return url

    def to_currency(self,
                    value: Union[str, int, float]) -> Union[int, float, None]:
        """
        Clean up a currency, stripping non-numeric values and returning it as a primitive, as parsed by
        :func:`~amazonorders.constants.Constants.parse_currency`.

        :param value: The currency to parse.
        :return: The currency as a primitive.
        """
        return self.config.constants.parse_currency(value)
