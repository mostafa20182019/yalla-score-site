# -*- coding: utf-8 -*-
r"""«عبد الرحمن» is ONE name (user, 2026-12-06).

    python tests/test_name_words.py      (from the repo root)

The حوريا × بيراميدز result reel wrote «الرحمن مجدي» for عبد الرحمن مجدي:
reel_style.short() dropped the first WORD of the feed's spelling. Since then
the reel shows the first and second name («اكتب الاسم الاول والتانى»). The
compounds (عبد / أبو / بن + the next word) are one name everywhere a name is
shortened: the reels' surname and the pitch chips.
"""
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.getcwd())

import reel_style as R                      # noqa: E402
from site_lib.matchdata import _pshort      # noqa: E402
from site_lib.names import name_words       # noqa: E402

fails = 0


def ck(name, ok, got=""):
    global fails
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  [{got}]"))
    fails += 0 if ok else 1


ck("1 a compound first name is one word", name_words("عبد الرحمن مجدي") == ["عبد الرحمن", "مجدي"], name_words("عبد الرحمن مجدي"))
ck("2 the reel shows first + second name: «عبد الرحمن مجدي» whole, never «الرحمن مجدي»", R.short("عبد الرحمن مجدي") == "عبد الرحمن مجدي", R.short("عبد الرحمن مجدي"))
ck("3 a compound second name stays whole", R.short("محمد عبد الله") == "محمد عبد الله" and R.short("محمد أبو تريكة") == "محمد أبو تريكة"
   and R.short("أحمد عبد القادر") == "أحمد عبد القادر" and R.short("عبد الله السعيد") == "عبد الله السعيد")
ck("4 two names stay, a third goes, one stays", R.short("محمد صلاح") == "محمد صلاح" and R.short("سيدني لوبيز كابرال") == "سيدني لوبيز"
   and R.short("أوباما") == "أوباما" and R.short("عبد الرحمن") == "عبد الرحمن")
ck("5 the pitch chip never shows half a name", _pshort("محمد عبد الله") == "عبد الله" and _pshort("عبد الرحمن مجدي") == "مجدي"
   and "الله" != _pshort("محمد عبد الله"), _pshort("محمد عبد الله"))

print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
