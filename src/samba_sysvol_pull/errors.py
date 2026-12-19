"""The failure that ends a pass."""


# A failure that ends the pass, carrying a reason an operator can act on.
class PullError(Exception):
    pass
