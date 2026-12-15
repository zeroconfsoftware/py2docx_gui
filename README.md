# py2docx_gui

A tiny desktop tool that converts Python source files (`.py`) into Word
documents (`.docx`) with dark-theme syntax highlighting. Written in pure
Python with no third-party dependencies, only the standard library
(`os`, `re`, `zipfile`, `tkinter`).

## What it does

- Opens a simple GUI (tkinter) where you pick one or more `.py` files.
- Converts each file into a `.docx` styled like a code listing:
  dark background (`2B2B23`), Consolas 10 pt, grey line numbers with a tab,
  and per-token colors: code `E8E6D3`, operators `B8B8AA`, strings `99C663`,
  numbers `E06C60`, keywords `E59A4E`, full-line comments in green italic
  `A9C46C`.
- Builds the `.docx` from scratch as a minimal OOXML zip
  (`[Content_Types].xml`, `_rels/.rels`, `word/document.xml`) with no
  `python-docx` or other libraries needed.
- Runs a **self-check** before delivering the result: the text of the
  produced document is compared to the source line by line; if even one
  character differs, the file is deleted and an error is reported.
  
## Requirements

- Python 3.x with tkinter (on Windows and macOS it ships with Python;
  on Debian/Ubuntu: `sudo apt install python3-tk`).

## Usage

Run the script:

```bash
python py2docx_gui.py
```

Then in the window:

1. Click **Pick files...** and select one or more `.py` files.
2. Click **Create docx**.
3. For a single file the app asks where to save the document;
   for multiple files it writes `name_styled.docx` next to each source.

Example output for the script itself (dark code listing with line numbers):

| Input              | Output                        |
|--------------------|-------------------------------|
| `main.py`          | `main_styled.docx`            |
| `utils.py`, `cli.py` | `utils_styled.docx`, `cli_styled.docx` |

The **Help** button shows a built-in reference with all colors and rules.

## Notes

- Input files must be UTF-8 (UTF-8 with BOM is also accepted).
- The tokenizer is a small hand-written scanner (regex + a two-state
  automaton for triple-quoted strings), not a full Python parser -
  it is meant for plain scripts and course-work style sources.
- Escaping of `&`, `<`, `>` is handled before the text is embedded into
  the document XML.

## License

This project is released under the MIT License вЂ” see the
[LICENSE](LICENSE) file.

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
