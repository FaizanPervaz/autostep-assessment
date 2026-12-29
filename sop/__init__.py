"""Workflow recordings and action traces to a procedure with evidence.

Ingestion (``ingest_trace``), logic (``clean``, ``segment``, ``similar``, ``procedure``) and output (``report``,
``cli``) are separate; an adapter only has to return ``Event`` objects.
"""
