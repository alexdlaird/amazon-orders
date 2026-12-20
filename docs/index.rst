.. rst-class:: hide-header

*************************************************************************************************
Amazon Orders - A Python library (and CLI) for Amazon order history, line items, and transactions
*************************************************************************************************

.. only:: html

   .. image:: _static/logo-light.png
      :alt: amazon-orders - A Python library (and CLI) for Amazon order history, line items, and transactions
      :align: center
      :width: 560px
      :class: hero-logo only-light

   .. image:: _static/logo-dark.png
      :alt: amazon-orders - A Python library (and CLI) for Amazon order history, line items, and transactions
      :align: center
      :width: 560px
      :class: hero-logo only-dark

.. only:: not html

   .. image:: _html/_images/logo.png
      :alt: amazon-orders - A Python library (and CLI) for Amazon order history, line items, and transactions
      :align: center

|

.. only:: builder_html

   .. image:: https://img.shields.io/pypi/v/amazon-orders
      :target: https://pypi.org/project/amazon-orders
   .. image:: https://img.shields.io/pypi/dm/amazon-orders
      :target: https://pypistats.org/packages/amazon-orders
   .. image:: https://img.shields.io/pypi/pyversions/amazon-orders.svg
      :target: https://pypi.org/project/amazon-orders
   .. image:: https://img.shields.io/codecov/c/github/alexdlaird/amazon-orders
      :target: https://codecov.io/gh/alexdlaird/amazon-orders
   .. image:: https://img.shields.io/github/actions/workflow/status/alexdlaird/amazon-orders/build.yml
      :target: https://github.com/alexdlaird/amazon-orders/actions/workflows/build.yml
   .. image:: https://img.shields.io/readthedocs/amazon-orders
      :target: https://amazon-orders.readthedocs.io
   .. image:: https://img.shields.io/github/license/alexdlaird/amazon-orders
      :target: https://github.com/alexdlaird/amazon-orders/blob/main/LICENSE

``amazon-orders`` is an unofficial library that provides a Python API (and CLI) for Amazon order history, line items, and transactions.
Signing in to Amazon is handled by |amazon-auth|_, the authentication package
``amazon-orders`` is built on.

.. note::

    This package works by parsing data from Amazon's consumer-facing website. A periodic build validates
    functionality to ensure its stability, but as Amazon provides no official API to use, older versions of
    this package may break at any time, so it's recommended that you use the latest version.

Installation
============

``amazon-orders`` is available on
`PyPI <https://pypi.org/project/amazon-orders/>`__ and can be installed and/or upgraded
using ``pip``:

.. code:: sh

    pip install amazon-orders --upgrade

That's it! ``amazon-orders`` is now available as a package to your Python projects and from the command line.

If pinning, be sure to use a wildcard for the `minor version <https://semver.org/>`_ (e.g. ``==6.0.*``, not ``==6.0.0``)
to ensure you always get the latest stable release.

Basic Usage
===========

You'll use :class:`~amazonorders.session.AmazonSession` to authenticate your Amazon account, then
:class:`~amazonorders.orders.AmazonOrders`, :class:`~amazonorders.transactions.AmazonTransactions`,
:class:`~amazonorders.gift_cards.AmazonGiftCards`, and :class:`~amazonorders.prime.AmazonPrime` to interact with
account data.
:func:`~amazonorders.orders.AmazonOrders.get_orders` and
:func:`~amazonorders.orders.AmazonOrders.get_order` are good places to start.

.. code:: python

    from amazonorders.constants import Constants
    from amazonorders.session import AmazonSession
    from amazonorders.orders import AmazonOrders

    amazon_session = AmazonSession("<AMAZON_EMAIL>",
                                   "<AMAZON_PASSWORD>")
    amazon_session.login()

    amazon_orders = AmazonOrders(amazon_session)

    # Get orders from a specific year
    orders = amazon_orders.get_orders(year=2023)

    # Or use time filters for recent orders
    orders = amazon_orders.get_orders(time_filter=Constants.LAST_30_DAYS_TIME_FILTER)
    orders = amazon_orders.get_orders(time_filter=Constants.LAST_3_MONTHS_TIME_FILTER)

    for order in orders:
        print(f"{order.order_number} - {order.grand_total}")

If the fields you're looking for aren't populated with the above, set ``full_details=True`` (or pass ``--full-details``
to the ``orders`` CLI command), since by default it is ``False`` (enabling it slows down querying, since an additional
request for each order is necessary). Have a look at the :class:`~amazonorders.entity.order.Order` entity's docs to see
what fields are only populated with full details.

Returns and refunds
~~~~~~~~~~~~~~~~~~~

A shipment can say ``Return complete`` or ``Refunded`` in its ``delivery_status``. A refund can
also be issued without requiring a return. To read completed refunds from the transaction
section of an order's details page, use the order's ``refunds`` list.

.. code:: python

    order = amazon_orders.get_order(order_number)
    for refund in order.refunds:
        print(refund.completed_date, refund.amount)

The default parser recognizes the US ``Refund: Completed`` layout. An empty list means no
completed rows were parsed. When a recognized completed row cannot be read, ``refunds`` appears
in ``order.parse_failures`` and the other parsed rows remain available. This includes rows using
the same English heading with an unsupported currency. Amazon sometimes shows only ``refund_total``, and the visible rows
may cover only part of it. Do not add the rows to the total or assign them to particular
items based on shipment status.

Return and refund status pages
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

On Amazon US, a full order may link to a separate status page for each return.
Only the following optional call visits those pages. It makes one request per distinct
combination of contract, return ID and optional item ID, in link order. Some links
identify only the contract and have a blank return ID. Regular order fetching is unchanged.

.. code:: python

    order = amazon_orders.get_order(order_number)
    for status in amazon_orders.get_refund_statuses(order):
        print(status.asin, status.amount, status.destination)

The product identifier comes from a product review link and must match an ordered product.
It does not identify a particular unit or prove Amazon received a physical return.
The English US breakdown may show a card (with ``payment_method_last_4``) or
``amazon_balance``. Missing, split or unrecognized details can leave fields set to
``None``. Identical lines on one page are treated as repeated display of the same
amount. A contract link and an item link can describe the same refund. Each has
its own result, so don't sum the results to calculate a refund total. Never add these
amounts to ``order.refunds`` or ``order.refund_total``. They may cover only part of an
order's refund and do not confirm a bank deposit.

An empty list means no recognized status links were found. Older links to a returns
cart, mismatched orders and redirects raise an error. Keep debug logging off for
private pages. To parse saved HTML locally use
``AmazonOrders.parse_refund_status(html, config, order)`` with its corresponding order.

Command Line Usage
------------------

You can also run most of the main Python interface from the command line:

.. code:: sh

    amazon-orders login
    amazon-orders orders --year 2023
    amazon-orders orders --last-30-days
    amazon-orders orders --last-3-months
    amazon-orders search-orders "coffee"

Output Formats
--------------

Commands that return Orders, Transactions, and other entities accept ``--output``, which renders them as ``text``
(the default), ``json``, ``yaml``, or ``csv``. Progress messages are written to ``stderr``, so redirecting ``stdout``
captures only the data.

.. code:: sh

    amazon-orders orders --year 2023 --output json > orders.json
    amazon-orders orders --last-30-days --output csv > orders.csv

To serialize from Python instead, every entity has :func:`~amazonorders.entity.parsable.Parsable.to_dict`,
which converts it and its nested entities to a ``dict`` of primitives.

.. code:: python

    import json

    from amazonorders.orders import AmazonOrders

    amazon_orders = AmazonOrders(amazon_session)
    orders = amazon_orders.get_orders(year=2023)

    # [{"order_number": "112-9685975-5907428", "grand_total": 35.98, ...}]
    print(json.dumps([order.to_dict() for order in orders], indent=2))

See :class:`~amazonorders.output.OutputFormatter` for each format's contract, and to override how
entities are rendered.

.. _secure-sign-in:

Secure Sign-In
--------------

The most secure way to use ``amazon-orders`` is to sign in on Amazon's own page, in a browser window, so ``amazon-orders``
never needs to store your credentials:

.. code:: sh

    amazon-orders login --browser

The session is persisted, so neither the CLI nor the Python API needs credentials:

.. code:: python

    from amazonorders.session import AmazonSession

    amazon_session = AmazonSession()
    amazon_session.login()

This requires a display and the ``browser`` extra (``pip install amazon-orders[browser]``, see :doc:`browser`).

.. _automating-authentication:

Automating Authentication
-------------------------

Authentication can be automated by (in order of precedence) storing credentials in environment variables, passing them
to :class:`~amazonorders.session.AmazonSession`, or storing them in :class:`~amazonorders.conf.AmazonOrdersConfig`. The
environment variables ``amazon-orders`` looks for are:

- ``AMAZON_USERNAME``
- ``AMAZON_PASSWORD``
- ``AMAZON_OTP_SECRET_KEY`` (see :attr:`~amazonorders.session.AmazonSession.otp_secret_key`)

Any other config value can be set the same way, as ``AMAZON_<KEY>`` (see :class:`~amazonorders.conf.AmazonOrdersConfig`).

A configured username also applies to ``amazon-orders login --browser``: it's filled in and submitted for you, so the
browser opens on Amazon's password or passkey step. That browser never fills in your password: you type it on
Amazon's own page.

Handling Challenges
-------------------

Amazon's sign-in challenges are handled by |amazon-auth|_, which
``amazon-orders`` builds on, through opt-in extras.

To enable **WAF auto-solve** via a third-party integration, install with the relevant extra:

.. code:: sh

    pip install amazon-orders[capsolver]
    pip install amazon-orders[anticaptcha]
    pip install amazon-orders[2captcha]

See :doc:`waf` for setup.

To enable **browser-based challenge handling** (ACIC and JavaScript bot-detection pages) via
a headless browser, install with the ``browser`` extra:

.. code:: sh

    pip install amazon-orders[browser]

See :doc:`browser` for setup.

Languages and Regions
---------------------

``amazon-orders`` reads Amazon's pages in English. The ``.com`` site is validated nightly.

- **Any other site that offers English** (e.g. ``amazon.co.uk``, or ``amazon.de``): set the
  ``domain`` in the :class:`config <amazonorders.conf.AmazonOrdersConfig>`. These are supported on a best-effort basis. See :ref:`Supported Sites <supported-sites>`.
- **Any site, in another language**: install a language package and set ``language_package``. A language package
  lets ``amazon-orders`` read the site's pages; its own CLI and messages stay in English. See
  :doc:`language-packages`.

Each site has its own sign-in, so each keeps its own session: ``amazon.com``'s in ``cookies.json`` in the config
directory, and every other site's beside it, named for the site (e.g. ``cookies.amazon.de.json``). Signing in with
``--domain amazon.de`` leaves the ``amazon.com`` session as it is. An explicit ``cookie_jar_path`` is used for every
site.

Multiple Accounts
-----------------

To use more than one Amazon account, like a partner's, sign in to each other account with a name for it:

.. code:: sh

    amazon-orders --account spouse login --browser

Then pass the same ``--account`` to read it, or ``account`` in the :class:`config <amazonorders.conf.AmazonOrdersConfig>`
from Python. Without one, the default account is read: the account signed in to without ``--account``, which is
named ``default``. To make another account the default:

.. code:: sh

    amazon-orders update-config account spouse

Each account keeps its own sessions, in a directory named for it in the config directory (e.g.
``accounts/spouse/cookies.json``), so signing in to one leaves the others as they are. An account's name is letters,
digits, ``-`` and ``_``, in any case, and an explicit ``cookie_jar_path`` can only be used with the ``default`` account.

AI Assistants
-------------

An AI assistant has two ways to use ``amazon-orders``. One that runs commands uses the CLI or the library directly, just
as shown above. Any MCP client gets the same as tools through
|amazon-orders-mcp|_, a server built on ``amazon-orders``.
See its documentation for setup.

The server signs you in with a browser. Without a display, sign in with the CLI first, or use the library with
:ref:`Automating Authentication <automating-authentication>`.

.. _known-limitations:

Known Limitations
-----------------

- Amazon Business accounts are not supported

Dive Deeper
===========

For more advanced usage, dive deeper into the rest of the documentation.

.. toctree::
   :maxdepth: 2

   api
   waf
   browser
   language-packages
   troubleshooting

.. include:: ../CONTRIBUTING.rst
