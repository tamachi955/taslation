from .packaged import leave_foreign_tcl

# (an installed package: another Tcl's TCL_LIBRARY and TK_LIBRARY out of the environment before tkinter is first
# imported - its Tcl and Tk read their own libraries; nothing changes anywhere else)
leave_foreign_tcl()

from .cli import main  # noqa: E402 - (after the line above)

raise SystemExit(main())
