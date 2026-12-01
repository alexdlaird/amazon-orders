# SPDX-License-Identifier: MIT

from amazonauth import session as amazonauth_session

from amazonorders.conf import AmazonOrdersConfig

__all__ = [
    "AmazonSession",
]


class AmazonSession(amazonauth_session.AmazonSession):
    #: The config class built when no ``config`` is given.
    CONFIG_CLASS = AmazonOrdersConfig

    config: AmazonOrdersConfig
