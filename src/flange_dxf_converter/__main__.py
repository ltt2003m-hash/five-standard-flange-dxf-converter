"""支持 `python -m flange_dxf_converter` 直接执行 CLI。"""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
