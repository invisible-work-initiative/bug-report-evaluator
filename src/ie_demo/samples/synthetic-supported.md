### Describe the bug

The `export.write_pdf` function returns an empty file when the document contains a table.

### Steps to reproduce

1. Open a document that contains a table.
2. Click Export as PDF.
3. Open the exported file.

### Expected behavior

The exported PDF contains the table with all 3 rows.

### Logs

```text
ExportError: table renderer missing
```

### Version

4.2.1

### Operating system

Ubuntu 24.04

### Additional context

_No response_
