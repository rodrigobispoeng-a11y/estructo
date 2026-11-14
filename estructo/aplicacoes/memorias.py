"""P.9b: a memória (`estructo.memoria`) da sapata, da viga alavanca e do muro, primeiro corte. Sem Qt.

Hoje esses motores entregam o detalhamento (posições, avisos e, no muro, pendências); o dimensionamento chega com os
esforços (G04T/G10A; no muro, o dimensionamento do processamento). Por isso a memória traz o objeto, os dados, a
armadura adotada com a massa nominal e os avisos, e o elemento fica «NÃO VERIFICADO», com a pendência escrita: nada
é dado como atendido sem cálculo. Quando o dimensionamento chegar, cada verificação entra como bloco `Verificacao` na
seção própria, sem mudar o resto.

Massa nominal da barra: NBR 7480, ρ·π·ø²/4 (`desenho.ferros.massa_linear`), sem perdas (o acréscimo de perdas é da
tabela de aço da prancha, D-344).
"""
from __future__ import annotations

from estructo import memoria as me
from estructo.desenho.ferros import massa_linear, texto_bitola

PENDENCIA_DIMENSIONAMENTO = ("Dimensionamento e verificações ainda não calculados pelo programa: a armadura foi "
                             "informada e só o detalhamento foi gerado.")
COLUNAS_ACO = ["Posição", "ø (mm)", "Quant.", "Compr. unit. (cm)", "Compr. total (m)", "Massa (kg)"]


def _br(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def _m(v) -> str:
    return me.NAO_INFORMADO if v is None else f"{_br(v)} m"


def _comprimento_cm(p) -> int | None:
    if hasattr(p, "comprimento_cm"):
        return p.comprimento_cm                      # muro: comprimento em m
    c = getattr(p, "comprimento", None)
    return c if isinstance(c, (int, float)) else None


def tabela_aco(posicoes) -> me.Tabela:
    """Quadro da armadura adotada: comprimento total e massa nominal por posição, com o total."""
    linhas, total = [], 0.0
    for p in posicoes:
        nome = getattr(p, "nome", "") or getattr(p, "N", "") or getattr(p, "papel", "")
        n = getattr(p, "quantidade", None)
        if n is None:                                # estribos da sapata: um por altura
            n = len(getattr(p, "alturas", []) or [])
        c = _comprimento_cm(p)
        if c is None:
            c = _comprimento_estribo(p)
        if c is None or not n:
            linhas.append([nome, texto_bitola(p.phi), str(n or "—"), "variável", "—", "—"])
            continue
        comp = n * c / 100.0
        massa = comp * massa_linear(p.phi)
        total += massa
        linhas.append([nome, texto_bitola(p.phi), str(n), str(int(round(c))), _br(comp), _br(massa)])
    return me.Tabela(list(COLUNAS_ACO), linhas, ["Total", "", "", "", "", _br(total)])


def _comprimento_estribo(p) -> int | None:
    """Estribo fechado da sapata: 2·(b + h) + 2 ganchos, com as alturas iguais; alturas diferentes → «variável»."""
    alturas = getattr(p, "alturas", None)
    if not alturas or len(set(alturas)) != 1:
        return None
    return 2 * (p.b + alturas[0]) + 2 * p.gancho


def _secoes(objeto: str, dados: list, posicoes, avisos) -> list:
    secoes = [me.Secao("Objeto e escopo", [me.Paragrafo(objeto)]),
              me.Secao("Dados de entrada", [me.ChaveValor(dados)]),
              me.Secao("Armadura e detalhamento", [tabela_aco(posicoes)])]
    if avisos:
        secoes.append(me.Secao("Avisos do detalhamento", [me.Aviso(me.limpar(a)) for a in avisos]))
    return secoes


def memoria_sapata(d, armacao, elemento_id: str = "") -> me.Memoria:
    """`d`: SapataDados; `armacao`: ArmacaoSapata (`sapata.detalhar`)."""
    forma = "trapezoidal" if d.h0 is not None else "retangular"
    dados = [("Elemento", d.nome), ("Forma", forma), ("B × L", f"{_br(d.B)} × {_br(d.L)} m"), ("h", _m(d.h)),
             ("h0 (borda)", _m(d.h0) if d.h0 is not None else "não se aplica"),
             ("Cobrimento", f"{_br(d.cobrimento * 100, 1)} cm"), ("Aço", d.aco),
             ("fck", me.NAO_INFORMADO if d.fck is None else f"{_br(d.fck, 0)} MPa")]
    posicoes = list(armacao.posicoes) + list(getattr(armacao, "estribos", None) or [])
    objeto = (f"Sapata {d.nome}, {forma}: armadura de flexão detalhada pelas regras da família (SapataCalc). "
              "Ações, solo, verificações geotécnicas e dimensionamento entram com os esforços.")
    return me.Memoria(elemento_id or d.nome, f"Sapata {d.nome}", "Fundações", "",
                      _secoes(objeto, dados, posicoes, armacao.avisos), [], [PENDENCIA_DIMENSIONAMENTO])


def memoria_alavanca(d, posicoes, avisos, elemento_id: str = "") -> me.Memoria:
    """`d`: AlavancaDados; `posicoes, avisos`: o retorno de `alavanca.detalhar`."""
    dados = [("Elemento", d.nome), ("Sapata de divisa B1 × A1", f"{_br(d.B1)} × {_br(d.A1)} m"),
             ("h1 / h0", f"{_br(d.h1)} / {_br(d.h0)} m"), ("Viga bw × hv", f"{_br(d.bw)} × {_br(d.hv)} m"),
             ("Distância entre pilares z", _m(d.z)), ("Cobrimento", f"{_br(d.cobrimento * 100, 1)} cm"),
             ("Aço", d.aco), ("fck", me.NAO_INFORMADO if d.fck is None else f"{_br(d.fck, 0)} MPa")]
    objeto = (f"Sapata de divisa com viga alavanca {d.nome}: viga e sapata detalhadas pelas regras da família "
              "(SapataCalc). Reações, diagramas e verificações entram com os esforços.")
    return me.Memoria(elemento_id or d.nome, f"Viga alavanca {d.nome}", "Fundações", "",
                      _secoes(objeto, dados, posicoes, avisos), [], [PENDENCIA_DIMENSIONAMENTO])


def memoria_trecho_muro(d, detalhe, elemento_id: str = "") -> me.Memoria:
    """`d`: MuroDados; `detalhe`: DetalheTrecho (`muro.detalhar_trecho`). As pendências do detalhamento entram na
    lista de pendências, depois da do dimensionamento."""
    dados = [("Trecho", detalhe.nome), ("Comprimento", _m(detalhe.comprimento)),
             ("Cobrimento (solo / livre)", f"{_br(d.cobrimento_solo * 100, 1)} / {_br(d.cobrimento_livre * 100, 1)} cm"),
             ("Aço", d.aco), ("fck", me.NAO_INFORMADO if d.fck is None else f"{_br(d.fck, 0)} MPa")]
    objeto = (f"Muro de arrimo em L, trecho {detalhe.nome}: armadura detalhada pelas regras da família (MuroCalc). "
              "Empuxo, estabilidade e dimensionamento entram pelo processamento do edifício.")
    pend = [PENDENCIA_DIMENSIONAMENTO] + [me.limpar(p) for p in (detalhe.pendencias or [])]
    return me.Memoria(elemento_id or detalhe.nome, f"Muro {detalhe.nome}", "Muros", "",
                      _secoes(objeto, dados, detalhe.posicoes, detalhe.avisos), [], pend)
