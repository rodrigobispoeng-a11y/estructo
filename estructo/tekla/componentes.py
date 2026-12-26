"""Os componentes de ligação do Tekla Structures e o tipo de ligação do Estructo que faz o mesmo (TK.5). Sem Qt.

O número se repete entre as categorias do Tekla: a chave é o número com o nome. Cada bloco da MET.14 acrescenta aqui as linhas dele; o catálogo
inteiro está em `docs/inventario/ligacoes-tekla.md`.
"""
from __future__ import annotations

from estructo.modelo import ligacoes_modelo as lm

_POR_TIPO = {
    lm.TOPO: ((29, "End plate"), (32, "Simple end plate"), (101, "End plate"), (144, "End plate")),
    lm.SIMPLES: ((34, "Shear plate"), (35, "Shear plate simple"), (103, "Shear plate"), (146, "Shear plate simple")),
    lm.TALAS: ((14, "Joining plates"), (77, "Splice connection")),
    lm.BASE: ((55, "Simple base plate"), (1004, "Base plate"), (1031, "Simple base plate 2"), (1042, "Base plate")),
    lm.VIGA_SOLDADA: ((31, "Welded column"), (128, "Welded column with stiffeners")),
    lm.ENRIJECEDORES: ((1003, "Stiffeners"), (1017, "Horizontal stiffener"), (1030, "Column stiffeners"), (1041, "Stiffeners"),
                       (1064, "Multiple stiffeners")),
    lm.NO: ((11, "Bolted gusset"), (196, "Bolted gusset")),
}
COMPONENTES: dict[tuple[int, str], str] = {c: tipo for tipo, lista in _POR_TIPO.items() for c in lista}


def equivalente(numero: int, nome: str) -> str:
    """O tipo de `ligacoes_modelo.TIPOS`; vazio quando não há correspondência."""
    chave = _limpo(nome)
    return next((t for (n, k), t in COMPONENTES.items() if n == numero and _limpo(k) == chave), "")


def pelo_numero(numero: int) -> str:
    """O tipo só pelo número: o Tekla em português não dá o nome em inglês (TK.5b). O número se repete entre categorias do Tekla, e por isso quem
    usa confere a geometria; vazio também quando dois tipos daqui têm o mesmo número."""
    tipos = {t for (n, _k), t in COMPONENTES.items() if n == numero}
    return tipos.pop() if len(tipos) == 1 else ""


def _limpo(nome: str) -> str:
    return "".join(c for c in nome.lower().partition("(")[0] if c.isalnum())
