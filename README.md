# py2docx_gui, py2docx_cli

A small tool that converts `.py` source files into `.docx` documents with
syntax highlighting. Pure standard Python, no third-party libraries.
The document styling mimics a dark IDE theme: dark line background, Consolas
10 pt, colored tokens and a gray line number on each line.

Two versions are included:

- **py2docx_gui.py** - GUI application built on tkinter;
- **py2docx_cli.py** - command-line version for batch processing and
  automation.

Both versions share the same conversion core:

`read_source -> tokenize_source -> build_docx -> verify_docx`

## Features

- GUI on tkinter (pick files, clear the list, create documents, help dialog).
- Dark styling: background `2B2B23`, Consolas 10 pt, line numbers in
  `8A8A7A` with a tab stop, code `E8E6D3`, operators `B8B8AA`, strings
  `99C663`, numbers `E06C60`, keywords `E59A4E`, full comments in `A9C46C`
  italic; trailing comments after code are colored as ordinary code.
- Minimal OOXML assembly: the `.docx` is built as a plain ZIP with only
  three parts (`[Content_Types].xml`, `_rels/.rels`, `word/document.xml`),
  no third-party libraries such as python-docx.
- Self-check before delivery: the produced document is re-opened and its
  text is compared character-by-character with the source; on any mismatch
  the file is deleted and an error is reported.
- No restrictions on the source contents: any valid UTF-8 Python file is
  converted (classes, lambdas, etc. are fine).
- Input is read as UTF-8; a leading BOM is tolerated.

## Requirements

- Python 3 (the CLI version needs nothing beyond the standard library).
- For the GUI version: tkinter. On Debian/Ubuntu install it with:

```bash
sudo apt install python3-tk
```

## Usage

### GUI version

```bash
python py2docx_gui.py
```

Steps in the interface:

1. Click **Pick files...** and select one or more `.py` files.
2. Click **Create docx**.
3. For a single file the program asks where to save the document; for
   several files it saves `name_styled.docx` next to each source.
4. The **Help** button shows a short reference.

### CLI version

```bash
# one file -> saves file_styled.docx next to the source
python py2docx_cli.py file.py

# explicit output path
python py2docx_cli.py file.py -o out.docx

# several files -> one document next to each source
python py2docx_cli.py a.py b.py c.py

# several files -> save all documents into an existing folder
python py2docx_cli.py a.py b.py -o ./docx_out
```

Output is line-by-line:

```text
OK  file.py -> file_styled.docx
FAIL file.py: the file is not UTF-8 encoded
```

- Successful lines go to stdout, error lines go to stderr, so the streams
  do not mix when redirected to a log.
- Exit codes: `0` - all files converted, `1` - at least one error,
  `2` - usage error (missing arguments, or `-o` with several files that
  is not an existing folder).

Example of chaining in a shell script:

```bash
python py2docx_cli.py src/*.py -o ./docx_out || echo "conversion failed"
```

| Input | Command | Output |
|---|---|---|
| `main.py` | `python py2docx_cli.py main.py` | `main_styled.docx` next to the source |
| `a.py`, `b.py` | `python py2docx_cli.py a.py b.py` | `a_styled.docx`, `b_styled.docx` |
| `a.py`, `b.py` | `python py2docx_cli.py a.py b.py -o out/` | both documents inside `out/` |

## Notes

- The tokenizer is a hand-written per-line scanner, not a full parser;
  it correctly tracks triple-quoted strings across lines but does not
  attempt to be a complete Python grammar.
- XML special characters (`&`, `<`, `>`) are escaped inside text runs.

## License

This project is distributed under the MIT License - see the
[LICENSE](LICENSE) file for details.

```
MIT License

Copyright (c) 2026 <your name>

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
