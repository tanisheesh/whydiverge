"""Code that runs inside the traced process. Standard library only."""

# Stands in for ``typing.TYPE_CHECKING``, because importing ``typing`` slows down every run.
# Type checkers treat any variable with this name as true.
TYPE_CHECKING = False
