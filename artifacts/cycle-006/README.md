# CLI Skeleton Generator – my personal little factory

Hey there! 👋  I built **CLI Skeleton Generator** because I kept rewriting the same
boiler‑plate every time I started a new command‑line project.  This tiny tool
creates a ready‑to‑run scaffold for you, so you can jump straight into the
interesting part of your program.

## What it does

Running `python main.py` (the *generator* itself) produces a new directory that
contains:

* **main.py** – a minimal `argparse` skeleton that already knows its own name
  and description.
* **README.md** – a short usage guide that you can expand.
* **tests/test_cli.py** – an optional pytest stub that checks the parser can be
  instantiated.

All files are pure Python and rely only on the standard library.

## Quick start (no arguments)

```bash
$ python main.py
Created CLI tool 'my_tool' in /full/path/to/my_tool
```

A folder called `my_tool` appears next to the generator, containing the three
files listed above.

## Customising the generated project

```bash
python main.py \
    --name unique-colors \
    --description "Generate a list of distinct colours" \
    --output-dir ./my_projects \
    --with-tests
```

* `--name` – base name of the new tool (defaults to `my_tool`).
* `--description` – a one‑liner that ends up in the generated `README.md` and
  in the tool's `--help` output.
* `--output-dir` – where the new project folder will be created.  If omitted
  the current working directory is used.
* `--with-tests` – adds a tiny pytest stub under `tests/`.

The command prints a short confirmation, e.g.:

```
Created CLI tool 'unique_colors' in /full/path/to/my_projects/unique_colors
```

## How the generator works (a peek under the hood)

1. **Argument parsing** – `argparse` defines the four options shown above.
2. **Name sanitisation** – the supplied name is turned into a safe
   `snake_case` identifier (`"Unique Colors" → "unique_colors"`).
3. **File creation** – helper functions write the three template files.  The
   generator never overwrites an existing *file* that is passed as
   `--output-dir`; it aborts with a clear error message and a non‑zero exit
   code.
4. **Feedback** – a one‑line summary is printed to stdout.

Everything is wrapped in a `main()` function that returns an exit code, making
the module easy to import from the test suite.

## Running the tests

```bash
pytest -q
```

The test suite lives in `test_main.py`.  It checks three things:

1. The default run creates a `my_tool` directory.
2. Supplying a custom name, description and `--with-tests` yields the expected
   files and content.
3. Supplying an existing file as `--output-dir` fails gracefully.

All tests are deterministic and use temporary directories, so they work no
matter where you invoke `pytest` from.

---

*I hope this little generator saves you the repetitive copy‑paste I used to do.*
