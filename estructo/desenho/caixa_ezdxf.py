"""GD.24 (22/12/2026): o `ezdxf.bbox` com as fontes do programa já registradas. Sem Qt.

O ezdxf guarda cada fonte como a leu na 1ª medida: medir um texto antes de `fonte_romans.registrar_no_ezdxf` deixava a
largura dele diferente até fechar o programa, e a mesma prancha saía diferente conforme a sessão (Eng. Rodrigo,
22/12/2026: carregar as fontes sempre). Toda medida de caixa do programa importa o `bbox` daqui.
"""
from ezdxf import bbox

from estructo.desenho.fonte_romans import registrar_no_ezdxf

registrar_no_ezdxf()

__all__ = ["bbox"]
