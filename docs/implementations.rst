=========================
Supported Implementations
=========================

Bowtie supports testing JSON Schema implementations using its command-line
interface. The list below is generated at documentation build time from the
implementations known to the installed Bowtie package.

An OCI container runtime may be needed to run the examples, depending on the
selected implementation. See :doc:`CLI usage and connectables <cli>` for
details on selecting an implementation and choosing its connection mechanism.

.. implementation-catalog::

Each command reports metadata about the selected implementation. To test
basic harness functionality, replace ``info`` with ``smoke``.
