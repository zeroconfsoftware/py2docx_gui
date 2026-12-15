# -*- coding: utf-8 -*-
# py2docx_gui.py - a small GUI application that converts .py files into .docx
# documents with syntax highlighting. The styling follows the sample
# app_styled.docx (default font 10 pt). Workflow: pick files -> create docx
# -> done. The "Help" button shows a short reference.
#
# HOW IT WORKS (OVERVIEW)
# The whole pipeline is: read_source -> tokenize_source -> build_docx ->
# verify_docx. This version has NO restrictions on the source contents:
# any valid UTF-8 Python file is converted (classes, lambdas, etc. allowed).
#
# 1. read_source reads the file as UTF-8 (BOM tolerated).
# 2. tokenize_source/tokenize_line is a hand-written per-line scanner (not a
#    full parser). It splits each line into "runs" - (color, italic, text)
#    tuples. Docstrings are tracked with a two-state automaton: state 0 is
#    normal code, state 1 means the line continues inside triple quotes.
# 3. build_docx packs the runs into a minimal OOXML package: a plain ZIP
#    with just three parts ([Content_Types].xml, _rels/.rels,
#    word/document.xml). No third-party libraries are required.
# 4. verify_docx re-opens the produced docx, extracts the text of every
#    paragraph and compares it character-by-character with the source lines.
#    On any mismatch the document is deleted and an error is reported, so a
#    broken file is never handed to the user.

import os
import re
import zipfile

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox
    TK_OK = True
except Exception:
    tk = None
    TK_OK = False

# ---------------- sample palette ----------------

C_CODE = "E8E6D3"    # code, words, spaces
C_OP = "B8B8AA"      # operators and punctuation
C_STR = "99C663"     # string literals, docstring quotes
C_NUM = "E06C60"     # numbers
C_KW = "E59A4E"      # keywords
C_COM = "A9C46C"     # full comments (italic)
C_LINENO = "8A8A7A"  # line number
C_BG = "2B2B23"      # line background

FONT_NAME = "Consolas"
SZ = "20"            # size in half-points: 20 = 10 pt

KEYWORDS = frozenset((
    "False None True and as assert async await break continue def del "
    "elif else except finally for from global if import in is not or "
    "pass raise return try while with yield"
).split())

TQ2 = chr(34) * 3   # triple double quotes
TSQ2 = chr(39) * 3  # triple single quotes

WORD_RE = re.compile("[A-Za-z_][A-Za-z_0-9]*")
NUM_RE = re.compile("[0-9]+(?:\\.[0-9]+)*")

# ---------------- code parsing ----------------

def doc_inner(add, text, a, b):
    # docstring internals: digits in red, latin letters and spaces in the
    # code color, cyrillic and other characters in gray
    for ch in text[a:b]:
        if "0" <= ch <= "9":
            add(C_NUM, False, ch)
        elif ch == " ":
            add(C_CODE, False, ch)
        elif ch.isalpha() and ch.isascii():
            add(C_CODE, False, ch)
        else:
            add(C_OP, False, ch)


def scan_string(text, i):
    # scans a single-quoted string literal starting at i; an escape character
    # (backslash) consumes the next character, so escaped quotes are skipped;
    # returns the index right after the closing quote
    q = text[i]
    j = i + 1
    n = len(text)
    while j < n:
        c = text[j]
        if c == chr(92):
            j += 2
            continue
        if c == q:
            return j + 1
        j += 1
    return n


def tokenize_line(text, state):
    # state: 0 - normal mode, 1 - inside triple quotes (docstring continues)
    runs = []

    def add(color, italic, s):
        # merge with the previous run when color and italic match, so the
        # resulting XML stays compact
        if not s:
            return
        if runs and runs[-1][0] == color and runs[-1][1] == italic:
            runs[-1] = (color, italic, runs[-1][2] + s)
        else:
            runs.append((color, italic, s))

    n = len(text)
    i = 0
    if state == 1:
        # the docstring opened on an earlier line: color everything up to
        # the closing triple double quote, then return to normal mode
        j = text.find(TQ2)
        if j < 0:
            doc_inner(add, text, 0, n)
            return runs, 1
        doc_inner(add, text, 0, j)
        add(C_STR, False, TQ2)
        i = j + 3
    # a comment at the start of the line (including indentation) is colored
    # green italic as a whole
    k = 0
    while k < n and text[k] == " ":
        k += 1
    if k < n and text[k] == "#":
        add(C_COM, True, text)
        return runs, 0
    while i < n:
        if text.startswith(TQ2, i):
            add(C_STR, False, TQ2)
            j2 = text.find(TQ2, i + 3)
            if j2 < 0:
                # docstring continues on the next line
                doc_inner(add, text, i + 3, n)
                return runs, 1
            doc_inner(add, text, i + 3, j2)
            add(C_STR, False, TQ2)
            i = j2 + 3
            continue
        if text.startswith(TSQ2, i):
            add(C_STR, False, TSQ2)
            j2 = text.find(TSQ2, i + 3)
            if j2 < 0:
                doc_inner(add, text, i + 3, n)
                return runs, 1
            doc_inner(add, text, i + 3, j2)
            add(C_STR, False, TSQ2)
            i = j2 + 3
            continue
        ch = text[i]
        if ch == " ":
            # collapse a run of spaces into one code-colored run
            j3 = i
            while j3 < n and text[j3] == " ":
                j3 += 1
            add(C_CODE, False, text[i:j3])
            i = j3
            continue
        if ch == "#":
            # a trailing comment after code is colored like ordinary code
            add(C_OP, False, "#")
            i += 1
            continue
        if ch == '"' or ch == "'":
            end = scan_string(text, i)
            add(C_STR, False, text[i:end])
            i = end
            continue
        if "0" <= ch <= "9":
            m = NUM_RE.match(text, i)
            add(C_NUM, False, m.group(0))
            i = m.end()
            continue
        m = WORD_RE.match(text, i)
        if m:
            word = m.group(0)
            nxt = m.end()
            if (nxt < n and (text[nxt] == '"' or text[nxt] == "'")
                    and word.isalpha() and word.isascii()):
                # string prefix (r, b, f...) in code color, the literal
                # itself in green
                add(C_CODE, False, word)
                end = scan_string(text, nxt)
                add(C_STR, False, text[nxt:end])
                i = end
                continue
            if word in KEYWORDS:
                add(C_KW, False, word)
            else:
                add(C_CODE, False, word)
            i = nxt
            continue
        add(C_OP, False, ch)
        i += 1
    return runs, 0


def tokenize_source(text):
    # the file is split by newline; the trailing empty element is kept on
    # purpose - it yields the last empty line with its own number
    out = []
    state = 0
    for line in text.split(chr(10)):
        runs, state = tokenize_line(line, state)
        out.append(runs)
    return out

# ---------------- document assembly ----------------
# A minimal valid .docx is a plain ZIP with three parts. All XML is built as
# ordinary strings; double quotes are inserted via chr(34) so the source
# stays readable and free of escaping tricks.

HEAD = """<?xml version='1.0' encoding='UTF-8' standalone='yes'?>
<w:document xmlns:wpc="http://schemas.microsoft.com/office/word/2010/wordprocessingCanvas" xmlns:mo="http://schemas.microsoft.com/office/mac/office/2008/main" xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" xmlns:mv="urn:schemas-microsoft-com:mac:vml" xmlns:o="urn:schemas-microsoft-com:office:office" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" xmlns:v="urn:schemas-microsoft-com:vml" xmlns:wp14="http://schemas.microsoft.com/office/word/2010/wordprocessingDrawing" xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" xmlns:w10="urn:schemas-microsoft-com:office:word" xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" xmlns:wpg="http://schemas.microsoft.com/office/word/2010/wordprocessingGroup" xmlns:wpi="http://schemas.microsoft.com/office/word/2010/wordprocessingInk" xmlns:wne="http://schemas.microsoft.com/office/word/2006/wordml" xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape" mc:Ignorable="w14 wp14"><w:body>
"""
TAIL = ("<w:sectPr w:rsidR=" + chr(34) + "00FC693F" + chr(34)
        + " w:rsidRPr=" + chr(34) + "0006063C" + chr(34)
        + " w:rsidSect=" + chr(34) + "00034616" + chr(34) + ">"
        + "<w:pgSz w:w=" + chr(34) + "12240" + chr(34) + " w:h=" + chr(34) + "15840" + chr(34) + "/>"
        + "<w:pgMar w:top=" + chr(34) + "600" + chr(34) + " w:right=" + chr(34) + "560" + chr(34)
        + " w:bottom=" + chr(34) + "600" + chr(34) + " w:left=" + chr(34) + "560" + chr(34)
        + " w:header=" + chr(34) + "720" + chr(34) + " w:footer=" + chr(34) + "720" + chr(34)
        + " w:gutter=" + chr(34) + "0" + chr(34) + "/>"
        + "<w:cols w:space=" + chr(34) + "720" + chr(34) + "/>"
        + "<w:docGrid w:linePitch=" + chr(34) + "360" + chr(34) + "/></w:sectPr></w:body></w:document>")

CT = ("<?xml version=" + chr(34) + "1.0" + chr(34) + " encoding=" + chr(34) + "UTF-8" + chr(34)
      + " standalone=" + chr(34) + "yes" + chr(34) + "?>"
      + "<Types xmlns=" + chr(34) + "http://schemas.openxmlformats.org/package/2006/content-types" + chr(34) + ">"
      + "<Default Extension=" + chr(34) + "rels" + chr(34) + " ContentType=" + chr(34)
      + "application/vnd.openxmlformats-package.relationships+xml" + chr(34) + "/>"
      + "<Default Extension=" + chr(34) + "xml" + chr(34) + " ContentType=" + chr(34)
      + "application/xml" + chr(34) + "/>"
      + "<Override PartName=" + chr(34) + "/word/document.xml" + chr(34) + " ContentType=" + chr(34)
      + "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml" + chr(34) + "/>"
      + "</Types>")

RELS = ("<?xml version=" + chr(34) + "1.0" + chr(34) + " encoding=" + chr(34) + "UTF-8" + chr(34)
        + " standalone=" + chr(34) + "yes" + chr(34) + "?>"
        + "<Relationships xmlns=" + chr(34) + "http://schemas.openxmlformats.org/package/2006/relationships" + chr(34) + ">"
        + "<Relationship Id=" + chr(34) + "rId1" + chr(34) + " Type=" + chr(34)
        + "http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" + chr(34)
        + " Target=" + chr(34) + "word/document.xml" + chr(34) + "/></Relationships>")


def esc(s):
    # escape XML special characters inside text runs
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def run_xml(color, italic, text):
    # one colored text run: font, optional italics, color and size from the
    # palette, then the (escaped) text itself
    it = "<w:i/>" if italic else ""
    return ('<w:r><w:rPr><w:rFonts w:ascii="' + FONT_NAME + '" w:hAnsi="' + FONT_NAME
            + '" w:eastAsia="' + FONT_NAME + '"/>' + it
            + '<w:color w:val="' + color + '"/><w:sz w:val="' + SZ + '"/></w:rPr>'
            + '<w:t xml:space="preserve">' + esc(text) + "</w:t></w:r>")


# shared paragraph properties: a tab stop for the line number, tight spacing
# and the dark line background
PPR = ('<w:pPr><w:tabs><w:tab w:pos="520" w:val="left"/></w:tabs>'
       '<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/>'
       '<w:shd w:val="clear" w:fill="' + C_BG + '"/></w:pPr>')


def para_xml(num, runs):
    # one paragraph = gray line number + tab + the colored code runs
    numrun = ('<w:r><w:rPr><w:rFonts w:ascii="' + FONT_NAME + '" w:hAnsi="' + FONT_NAME
              + '" w:eastAsia="' + FONT_NAME + '"/><w:color w:val="' + C_LINENO
              + '"/><w:sz w:val="' + SZ + '"/></w:rPr><w:t>' + str(num)
              + "</w:t><w:tab/></w:r>")
    body = "".join(run_xml(c, it, t) for c, it, t in runs)
    return "<w:p>" + PPR + numrun + body + "</w:p>"


def build_docx(runs_list, out_path):
    # write the minimal OOXML package: each source line becomes one paragraph
    body = "".join(para_xml(i + 1, r) for i, r in enumerate(runs_list))
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", CT)
        zf.writestr("_rels/.rels", RELS)
        zf.writestr("word/document.xml", HEAD + body + TAIL)

# ---------------- checks ----------------

def unesc(s):
    # inverse of esc(): restore the original characters
    return s.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")


def verify_docx(path, lines):
    # self-check: extract the text of every paragraph and compare it with
    # the source lines; the first mismatch is reported as a string
    with zipfile.ZipFile(path) as zf:
        xml = zf.read("word/document.xml").decode("utf-8")
    paras = re.findall("<w:p>" + ".*?" + "</w:p>", xml, re.S)
    if len(paras) != len(lines):
        return "paragraphs " + str(len(paras)) + ", expected " + str(len(lines))
    for idx, p in enumerate(paras):
        texts = re.findall(r"<w:t(?: [^>]*)?>(.*?)</w:t>", p, re.S)
        if not texts or texts[0] != str(idx + 1):
            return "line number " + str(idx + 1) + " is wrong"
        code = unesc("".join(texts[1:]))
        if code != lines[idx]:
            return "line " + str(idx + 1) + ": text mismatch"
    return None


def read_source(path):
    # read as UTF-8; utf-8-sig also tolerates a leading BOM
    with open(path, "r", encoding="utf-8-sig") as f:
        return f.read()


def convert(src_path, out_path):
    # full pipeline for one file; returns None on success or an error string
    try:
        text = read_source(src_path)
    except OSError:
        return "could not open the file"
    except UnicodeDecodeError:
        return "the file is not UTF-8 encoded"
    runs_list = tokenize_source(text)
    build_docx(runs_list, out_path)
    err = verify_docx(out_path, text.split(chr(10)))
    if err:
        # a mismatching document is deleted, never delivered
        try:
            os.remove(out_path)
        except OSError:
            pass
        return "self-check: " + err
    return None

# ---------------- interface ----------------

LISTBOX = None
STATUS = None

HELP_LINES = [
    "How to use:",
    "1. Press 'Pick files...' and choose one or more .py files.",
    "2. Press 'Create docx'.",
    "3. For a single file the program asks where to save the document;",
    "   for several files it saves name_styled.docx next to each source.",
    "",
    "Styling: dark line background 2B2B23, Consolas 10 pt, line numbers in",
    "gray 8A8A7A followed by a tab, code E8E6D3, operators B8B8AA, strings",
    "99C663, numbers E06C60, keywords E59A4E, full comments A9C46C in",
    "italics; trailing comments after code are colored as ordinary code.",
    "",
    "Before delivering the document it is checked automatically: the text",
    "is compared with the source line by line; if even one character",
    "differs, the file is not delivered.",
]


def set_status(msg, error=False):
    # update the status bar; errors are shown in red
    if STATUS is not None:
        STATUS.configure(text=msg, foreground="#cc0000" if error else "black")


def pick_files():
    # add selected files to the list without duplicates
    names = filedialog.askopenfilenames(
        title="Pick .py files",
        filetypes=[("Python files", "*.py"), ("All files", "*.*")],
    )
    for nm in names:
        if nm not in LISTBOX.get(0, tk.END):
            LISTBOX.insert(tk.END, nm)
    set_status("files picked: " + str(LISTBOX.size()))


def clear_list():
    LISTBOX.delete(0, tk.END)
    set_status("list cleared")


def show_help():
    messagebox.showinfo("Help", chr(10).join(HELP_LINES))


def create_docx():
    # for one file ask where to save; for several files write
    # name_styled.docx next to each source automatically
    files = list(LISTBOX.get(0, tk.END))
    if not files:
        set_status("pick files first", error=True)
        return
    if len(files) == 1:
        src = files[0]
        base = os.path.splitext(os.path.basename(src))[0]
        suggest = os.path.join(os.path.dirname(src) or ".", base + "_styled.docx")
        out = filedialog.asksaveasfilename(
            title="Save document",
            defaultextension=".docx",
            initialfile=os.path.basename(suggest),
            initialdir=os.path.dirname(suggest) or None,
            filetypes=[("Word document", "*.docx")],
        )
        if not out:
            set_status("saving canceled")
            return
        targets = [(src, out)]
    else:
        targets = []
        for src in files:
            targets.append((src, os.path.splitext(src)[0] + "_styled.docx"))
    ok = 0
    fail = []
    for src, out in targets:
        msg = convert(src, out)
        if msg is None:
            ok += 1
        else:
            fail.append(os.path.basename(src) + ": " + msg)
    if fail:
        set_status("done: " + str(ok) + "; with errors: " + str(len(fail)), error=True)
        messagebox.showerror("Conversion errors", chr(10).join(fail))
    else:
        set_status("done: documents created " + str(ok))


def make_gui():
    # build the window: a row of buttons, the file list with a scrollbar
    # and a status bar at the bottom
    global LISTBOX, STATUS
    root = tk.Tk()
    root.title("py2docx - convert .py to docx")
    root.geometry("640x420")
    top = tk.Frame(root)
    top.pack(fill="x", padx=8, pady=(8, 4))
    tk.Button(top, text="Pick files...", command=pick_files).pack(side="left", padx=3)
    tk.Button(top, text="Clear list", command=clear_list).pack(side="left", padx=3)
    tk.Button(top, text="Create docx", command=create_docx).pack(side="left", padx=3)
    tk.Button(top, text="Help", command=show_help).pack(side="left", padx=3)
    frame = tk.Frame(root)
    frame.pack(fill="both", expand=True, padx=8, pady=4)
    scrollbar = tk.Scrollbar(frame)
    LISTBOX = tk.Listbox(frame, yscrollcommand=scrollbar.set, selectmode="extended")
    scrollbar.configure(command=LISTBOX.yview)
    LISTBOX.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")
    STATUS = tk.Label(root, text="pick .py files", bd=1, relief="sunken", anchor="w")
    STATUS.pack(side="bottom", fill="x", padx=8, pady=(0, 8))
    root.mainloop()


def main():
    if not TK_OK:
        print("tkinter is not available: install Python with tkinter support")
        return
    make_gui()


if __name__ == "__main__":
    main()
