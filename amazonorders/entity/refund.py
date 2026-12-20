# SPDX-License-Identifier: MIT

from datetime import date

from bs4 import Tag

from amazonorders.conf import AmazonOrdersConfig
from amazonorders.entity.parsable import Parsable


class Refund(Parsable):
    """
    A completed refund shown in an Order's transaction history. The row does not identify
    an individual item, shipment or payment method.
    """

    def __init__(self,
                 parsed: Tag,
                 config: AmazonOrdersConfig,
                 completed_date: date,
                 amount: float) -> None:
        super().__init__(parsed, config)

        #: The completion date Amazon displays, which may differ from the bank posting date.
        self.completed_date: date = completed_date
        #: The amount of this refund, independent of the Order's aggregate refund total.
        self.amount: float = amount

    def __repr__(self) -> str:
        return f"<Refund {self.completed_date}: {self.amount}>"

    def __str__(self) -> str:  # pragma: no cover
        return f"Refund {self.completed_date}: {self.amount}"
