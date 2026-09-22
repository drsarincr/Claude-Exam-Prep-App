"""DEPRECATED - merge was declined by the user.

The legacy Claude_Question_Bank.db is NOT merged into Claude_Exam_Bank.db.
Only NEW exam questions are added to the new bank:

  - python import_paper.py exam_paper_2.json --paper 2   (60 authored questions)
  - python build_exam_bank.py                             (60 API-generated paper)

Delete this file. The old bank stays where it is (one folder up or in place).
"""

import sys

if __name__ == "__main__":
    sys.exit("merge_old_bank.py is deprecated - do not run. Delete this file.")