"""26/12/2026: o segundo método com o mesmo nome na classe encobre o primeiro sem aviso (`_marca_do_modelo` da janela principal)."""
import ast
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
# já conferido, a renomear por quem mexe no arquivo: vem no #2638, #2665 e #2701. A primeira `_conta` só é usada no
# carregamento do módulo, antes de a segunda existir. Tirar daqui quando a segunda mudar de nome
CONFERIDOS = {"estructo/modelo/ligacoes_modelo.py: _conta"}


def _repetidos(corpo) -> list[str]:
    vistos, saida = set(), []
    for n in corpo:
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            if n.name in vistos and not getattr(n, "decorator_list", None):      # setter e sobrecarga têm decorador
                saida.append(n.name)
            vistos.add(n.name)
    return saida


def test_nenhuma_classe_nem_modulo_define_o_mesmo_nome_duas_vezes():
    achados = []
    for pacote in ("estructo", "estructo_ui"):
        for arquivo in (RAIZ / pacote).rglob("*.py"):
            for n in ast.walk(ast.parse(arquivo.read_text(encoding="utf-8"))):
                if isinstance(n, (ast.Module, ast.ClassDef)):
                    achados += [f"{arquivo.relative_to(RAIZ).as_posix()}: {nome}" for nome in _repetidos(n.body)]
    assert not set(achados) - CONFERIDOS
