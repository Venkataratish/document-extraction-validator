# Document Extraction Validator

Every company still gets invoices as PDFs and scans. A model can read
them and pull out the fields. But models guess. A wrong total that
passes quietly is worse than no automation at all.

I built the safety net part. It takes invoice text, pulls the fields
into structured data, checks them, and sends anything weak to a human
review list instead of letting it through.

> **Current status:** Version 1 is plain Python, no third-party
> dependencies, no OCR and no model. It works on text that is already
> extracted. The sample invoices in `data/` are fictional, and five
> of the six have a problem on purpose.

## Live demo

Try it in the browser:
https://venkataratish.github.io/projects/document-extraction-validator/

Pick a sample invoice, edit the text, and run it. Try changing the
total so it stops adding up. The field still extracts fine, but the
validator flags it for review.

## How it works

```text
invoice text
  -> extract: invoice number, date, vendor, subtotal, tax, total,
     currency, contact email, each with a confidence score
  -> validate: required fields present, real date, not in the
     future, tax not bigger than total, subtotal + tax = total
  -> review list: missing, wrong, or low-confidence fields
```

The confidence idea is simple. A labelled line like "Total: $108.00"
is easy to trust. A total I only guessed as the biggest number on the
page is not. Same for currency: "USD" written out is clear, a lone
dollar sign is a guess. Guesses go to a human.

## Run it

Python 3.11 or newer. No third-party dependencies.

```bash
PYTHONPATH=src python -m document_extraction_validator
```

On the fictional samples it prints 1/6 passed clean. The other five
go to review, each for the reason it was built.

## Run tests

```bash
python -m unittest discover -s tests -v
```

15 tests cover labelled extraction, comma amounts, guessed totals,
currency guesses, totals that do not add up, missing fields, future
and impossible dates, and low-confidence review. CI runs the same
suite on every push.

## What does not work yet

- No OCR. It reads text, not scans or PDFs.
- Labels only. A layout with no labels, like a table, will mostly
  land in review. That is safe, but not useful yet.
- Confidence is hand-set rules, not learned from real documents.
- One currency list, one date style check. Real invoices are messier.

Next step for me: feed it text from a real PDF extractor and see
which fields break first.

## Project structure

```text
data/sample_invoices.json              Fictional invoices, most broken on purpose
demo/index.html                        Browser demo, same rules in JavaScript
src/document_extraction_validator/     Extractor, validator, CLI report
tests/test_extractor.py                15 unit tests
```
