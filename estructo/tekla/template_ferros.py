"""Tabela de ferros e resumo de aço no formato `.tpl` do Tekla (TK.7c). O desenho é o de `estructo/desenho/tabela_aco.py`, com as
medidas lidas de lá. Sem Qt.

As fórmulas rodam no Tekla, na folha de cada peça moldada:

- a posição é o número do nome da barra («N7» dá 7), que é o que o Estructo grava ao enviar; sem esse nome, a posição do Tekla (D-4480);
- o comprimento de cada barra arredonda ao cm antes de multiplicar, como a tabela do Estructo;
- o peso é o da barra lisa do diâmetro que o Tekla tem no catálogo (7.850 kg/m³, NBR 7480), com as perdas do resumo do Estructo.
"""
from __future__ import annotations

from itertools import pairwise

from estructo.desenho import ferros as fe
from estructo.desenho import tabela_aco as ta
from estructo.tekla.template_listas import _Modelo

FERROS = "ESTRUCTO_Ferros"
NOME_DA_PECA = 'GetValue("MAINPART.NAME")'


def _se(condicao: str, sim: str, nao: str) -> str:
    return f"if ({condicao}) then\\n  {sim}\\nelse\\n  {nao}\\nendif"


def _tem(texto: str) -> str:
    return f'find(GetValue("GRADE"),"{texto}")>=0'


# «CA-50», «CA50» ou «CA-50-A» no Tekla, «50A» na prancha; outro aço sai com o nome dele
ACO = _se(_tem("CA") + " && " + _tem("50"), '"50A"', _se(_tem("CA") + " && " + _tem("60"), '"60A"', 'GetValue("GRADE")'))
ORDEM_DO_ACO = _se(_tem("60"), "0", "1")                       # o CA-60, das bitolas finas, vem antes, como no resumo da prancha


def _pelo_nome(sim: str, nao: str) -> str:
    """`sim` quando o nome da barra é «N» e um número de até três algarismos."""
    nome = 'GetValue("NAME")'
    algarismo = [f'find("0123456789",mid({nome},{i},1))>=0' for i in ("1", f"length({nome})-1")]
    return _se(" && ".join([f'find({nome},"N")==0', f"length({nome})>1", f"length({nome})<5", *algarismo]), sim, nao)


POSICAO = _pelo_nome('mid(GetValue("NAME"),1,3)', 'GetValue("REBAR_POS")')
ALGARISMOS = _pelo_nome('length(GetValue("NAME"))-1', 'length(GetValue("REBAR_POS"))')   # a 2 antes da 10
QUANTIDADE = 'GetValue("NUMBER")*GetValue("PART.CAST_UNIT.MODEL_TOTAL")'
UNITARIO = 'round(GetValue("LENGTH"),10)'                                                # mm, arredondado ao cm
TOTAL = f"{QUANTIDADE}*{UNITARIO}"
DIAMETRO = 'GetValue("DIAMETER_ACTUAL")'
GRAMAS_POR_M_MM2 = round(1000.0 * fe.massa_linear(1.0) * (1.0 + fe.PERDAS_PADRAO), 6)     # g/m por mm² de ø²
PESO = f"{TOTAL}*pow({DIAMETRO},2)*{GRAMAS_POR_M_MM2}/1000000"                           # mm de barra -> kg

POR_POSICAO = ((ACO, "texto", "NONE"), (POSICAO, "texto", "NONE"), ('GetValue("SIZE")', "texto", "NONE"),
               (QUANTIDADE, "inteiro", "SUM"), (UNITARIO, "cm", "NONE"), (TOTAL, "cm", "SUM"))
POR_BITOLA = ((ACO, "texto", "NONE"), ('GetValue("SIZE")', "texto", "NONE"), (TOTAL, "m", "SUM"), (PESO, "kg inteiro", "SUM"))


def _textos(m: _Modelo, altura: float, textos) -> list[str]:
    return [m.texto((a + b) / 2, round(altura - base, 2), t, h, alinhar="CENTERED") for t, a, b, base, h in textos]


def _verticais(m: _Modelo, xs, de: float, ate: float = 0.0) -> list[str]:
    return [m.linha(x, de, x, ate) for x in xs]


def _valores(m: _Modelo, sigla: str, colunas, campos, bitola: int) -> list[str]:
    saida = []
    for i, ((a, b), (formula, tipo, soma)) in enumerate(zip(pairwise(colunas), campos)):
        base = ta.BASE_BITOLA_MM if i == bitola else ta.BASE_VALOR_MM
        saida.append(m.campo(f"{sigla}_{i}", (a + b) / 2, round(ta.LINHA_MM - base, 2), formula, tipo, b - a - 1.0, ta.TEXTO_MM, soma=soma))
    return saida


def _ordem(m: _Modelo, nome: str, formula: str, tipo: str) -> str:
    """Campo que não aparece: o Tekla ordena as linhas pelos campos, na ordem do arquivo."""
    return m.campo(nome, 1, 0.5, formula, tipo, 1.0, 1.0, visivel=False)


def _peso_total(m: _Modelo) -> list[str]:
    y, h, avanco = round(ta.TITULO_MM - ta.BASE_TITULO_MM, 2), ta.TEXTO_GRANDE_MM, ta.LARGURA_CARACTERE * ta.TEXTO_GRANDE_MM
    x, xv = ta.X_PESO_TOTAL, ta.X_PESO_TOTAL_VALOR
    return [_ordem(m, "PT_ORDEM", ORDEM_DO_ACO, "inteiro"), m.texto(x, y, "Peso Total", h), m.campo("PT_ACO", x + 21 * avanco, y, ACO, largura=15, altura=h, alinhar="RIGHT"),
            m.texto(round(x + 22 * avanco, 2), y, "=", h),
            m.campo("PT_PESO", xv + 8 * avanco, y, PESO, "kg inteiro", 20, h, soma="SUM", alinhar="RIGHT"),
            m.texto(round(xv + 9 * avanco, 2), y, "kgf", h)]


def tabela() -> str:
    """O arquivo `.tpl`: cabeçalho, nome da peça, uma linha por posição e, 10 mm abaixo, o resumo por aço e bitola."""
    m, L, xs, xr = _Modelo(), ta.LARGURA_MM, ta.COLUNAS_MM, ta.COLUNAS_RESUMO_MM
    H, sub = ta.CABECALHO_MM, round(ta.CABECALHO_MM - ta.SUBLINHA_COMPRIMENTO_MM, 2)
    T, V = ta.TITULO_MM, ta.LINHA_MM
    return m.arquivo(FERROS, [
        m.fila("CABECALHO", [m.linha(0, H, L, H), *_verticais(m, (0.0, *xs[2:6], L), H), m.linha(xs[5], sub, L, sub),
                             *_verticais(m, xs[6:7], sub), *_textos(m, H, ta.TEXTOS_CABECALHO)], H),
        m.fila("ELEMENTO", [m.linha(0, T, L, T), *_verticais(m, (0.0, L), T), m.linha(xs[1], 0, L, 0),
                            m.campo("E_NOME", ta.X_TITULO_ELEMENTO, round(T - ta.BASE_TITULO_MM, 2), NOME_DA_PECA, largura=100,
                                    altura=ta.TEXTO_GRANDE_MM, alinhar="LEFT")], T, "CAST_UNIT", junta=True),
        m.fila("FERROS", [_ordem(m, "F_ALGARISMOS", ALGARISMOS, "inteiro"),
                          _ordem(m, "F_ORDEM", POSICAO, "texto"), *_verticais(m, xs, V),
                          *_valores(m, "F", xs[1:], POR_POSICAO, 2)], V, "REBAR", junta=True),
        m.fila("SEPARACAO", [m.linha(0, ta.SEPARACAO_RESUMO_MM, L, ta.SEPARACAO_RESUMO_MM)], ta.SEPARACAO_RESUMO_MM),
        m.fila("RESUMO_TITULO", [m.linha(0, T, L, T), *_verticais(m, (0.0, L), T), m.linha(0, 0, L, 0),
                                 *_textos(m, T, (ta.TITULO_RESUMO,))], T),
        m.fila("RESUMO_CABECALHO", [*_verticais(m, xr, ta.CABECALHO_RESUMO_MM), m.linha(0, 0, L, 0),
                                    *_textos(m, ta.CABECALHO_RESUMO_MM, ta.TEXTOS_CABECALHO_RESUMO)], ta.CABECALHO_RESUMO_MM),
        m.fila("RESUMO", [_ordem(m, "R_ORDEM", DIAMETRO, "mm"), *_verticais(m, xr, V), *_valores(m, "R", xr, POR_BITOLA, 1)], V, "REBAR",
               junta=True),
        m.fila("PESO_TOTAL", [m.linha(0, T, L, T), *_verticais(m, (0.0, L), T), m.linha(0, 0, L, 0), *_peso_total(m)], T, "REBAR",
               junta=True),
    ], L)
