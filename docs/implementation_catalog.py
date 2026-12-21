"""Render Bowtie's known implementations into Sphinx documentation."""

from shlex import quote

from docutils import nodes
from docutils.statemachine import StringList
from sphinx.util.docutils import SphinxDirective


def catalog_lines(names):
    """Produce a documentation catalogue from implementation IDs."""
    for name in sorted(set(names)):
        # Treat IDs as data: CLI shell quoting and RST literal markup must
        # not interpret their contents as executable documentation.
        if not name or any(char in name for char in "`\n\r"):
            raise ValueError(f"Invalid implementation ID: {name!r}")
        yield f"* ``{name}``"
        yield ""
        yield "  .. code-block:: console"
        yield ""
        yield f"     $ bowtie info -i {quote(name)}"
        yield ""


class ImplementationCatalog(SphinxDirective):
    """Generate a list of supported implementations at build time."""

    has_content = False

    def run(self):
        from bowtie._core import Implementation  # noqa: PLC0415

        content = StringList(
            list(catalog_lines(Implementation.known())),
            source=str(self.get_source_info()[0]),
        )
        result = nodes.container()
        self.state.nested_parse(content, self.content_offset, result)
        return [result]


def setup(app):
    """Register the implementation-catalog directive with Sphinx."""
    app.add_directive("implementation-catalog", ImplementationCatalog)
    return {"version": "1", "parallel_read_safe": True}
