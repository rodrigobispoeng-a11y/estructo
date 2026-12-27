"""PRE.12 (D-3622): o detalhe da extremidade calculada na calculadora «Dente Gerber»: a fôrma (elevação e seção), a armadura com os laços e os
estribos, no mesmo desenho das pontas da viga pré-moldada, e a tabela de ferros. Sem Qt.

Unidades: m na entrada, cm de papel no desenho. As posições (`itens`) servem ao desenho e ao 3D."""
from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace

from estructo.aplicacoes import peca_pre_moldada_desenho as ppd
from estructo.aplicacoes import pilar_detalhe as pd
from estructo.aplicacoes import viga_desenho as vd
from estructo.aplicacoes import viga_pre_moldada_desenho as vpd
from estructo.aplicacoes.consolo_desenho import PASSO, _Folha, _tabela
from estructo.desenho import documento as dd
from estructo.desenho.ferros import texto_bitola

ESCALA = 25
ALEM = 0.30                              # m de viga na fôrma, depois do rebaixo ou da ponta


@dataclass(frozen=True)
class Item:
    """Uma posição do detalhe; `pecas`: as armaduras (`dente_gerber.PECAS`) que ela leva, com a quantidade de cada uma."""
    phi: float
    aco: str
    comprimento: int
    pecas: tuple[tuple[str, int], ...]

    @property
    def n(self) -> int:
        return sum(q for _p, q in self.pecas)


class _Ponta(vpd._Prancha):
    """A ponta sozinha: o desenho é o `_detalhe` da prancha da viga."""

    def __init__(self, f, r):
        d = r.dados
        self.d, self.k, self.pos = f, 100.0 / ESCALA, vpd.Posicoes()
        self.c = SimpleNamespace(cobrimento=d.cobrimento, acima=0.0)
        self.altura = self.estribo_ate = d.h
        self.vezes = 1                                      # a tabela de ferros é que soma as pontas iguais
        self.comprimento = 99.0                             # a viga segue além do que o detalhe mostra


def itens(r) -> dict[int, Item]:
    """{número da posição: item}, com a numeração do detalhe."""
    d, saida = r.dados, {}
    marcas = vpd.posicoes_da_ponta(r.ponta, vpd.Posicoes(), vpd.medidas_dos_estribos(r.ponta, d.cobrimento, d.h))
    for chave, pos in marcas.items():
        x = r.pecas[chave]
        n = getattr(x, "camadas", None) or x.quantidade
        antes = saida[pos.numero].pecas if pos.numero in saida else ()
        saida[pos.numero] = Item(pos.phi, pos.aco, pos.comprimento, (*antes, (chave, n)))
    return saida


def titulo(d) -> str:
    return f"{'DENTE' if d.dente else 'APOIO'} DA VIGA {d.nome}"


def documento(r, vezes: int = 1) -> dd.DocumentoDesenho:
    """O desenho da extremidade calculada (`concreto.dente_gerber.ResultadoDente`). `vezes`: pontas iguais, que a tabela de ferros soma."""
    f = _Folha(ESCALA, ESCALA, pd.ESTILOS[pd.MODELO_LANCE])
    d = r.dados
    direita = _forma(f, d)
    # a armadura à direita da fôrma, com o topo da viga na mesma altura
    linhas = _notas(r)
    x = max(direita + 2.6, max(pd.largura(t) for t in linhas) + 1.2)
    largura, _fundo = _Ponta(f, r)._detalhe(r.ponta, "ARMADURA", x, f.sec(d.h) + vpd.SUB + 2.0, False)
    x += largura + 1.2
    _tabela(f, d.nome if vezes == 1 else f"{d.nome} (x{vezes})", list(itens(r).items()), (x, f.sec(d.h) + 1.0), vezes)
    f.texto(vd.N_TEXTOS, "Notas", (0.0, -1.9), vd.T_CORTE)    # sob a fôrma
    for k, t in enumerate(linhas):
        f.texto(vd.N_TEXTOS, t, (0.0, -2.45 - PASSO * k), pd.T)
    f.texto(vd.N_TITULO, titulo(d), (0.0, f.sec(d.h) + 3.0), vd.T_TITULO)
    niveis = dict((*ppd.NIVEIS, *pd.NIVEIS, *vd.NIVEIS))
    doc = dd.DocumentoDesenho(tipo="armadura_viga", nome=d.nome, escala=ESCALA,
                              niveis=[dd.NivelDesenho(n, t) for n, t in niveis.items()], objetos=f.objetos)
    doc.aplicacao = {"tipo": "armadura_viga", "formato": vd.FORMATO_TQS, "escala": ESCALA}
    return doc


def _forma(f: _Folha, d) -> float:
    """A elevação da ponta e a seção da viga, cotadas; devolve a direita."""
    comp, alto = d.dente or (0.0, d.h)
    L, H, c, v = (f.sec(x) for x in (comp + d.h * 0.6 + ALEM, d.h, comp, d.h - alto))
    f.texto(vd.N_TEXTOS, "Fôrma", (0.0, H + 1.25), vd.T_CORTE)
    f.texto(vd.N_TEXTOS, f"Esc. 1:{ESCALA}", (0.0, H + 0.85), pd.T)
    contorno = [(L, 0.0), (c, 0.0), (c, v), (0.0, v), (0.0, H), (L, H)] if d.dente else [(L, 0.0), (0.0, 0.0), (0.0, H), (L, H)]
    f.poli(vd.N_TEXTOS, contorno)
    meio, q = H / 2, 0.12
    f.poli(vd.N_TEXTOS, [(L, -0.15), (L, meio - q), (L - q, meio - 0.05), (L + q, meio + 0.05), (L, meio + q), (L, H + 0.15)])

    def cm(v_m: float) -> str:
        return texto_bitola(round(100 * v_m, 1))
    if d.dente:
        f.cota_em((0.0, v), (0.0, H), (-1.0, 0.0), cm(alto), 0.6)
        f.cota_em((0.0, 0.0), (0.0, v), (-1.0, 0.0), cm(d.rebaixo), 0.6)
        f.cota_em((0.0, 0.0), (c, 0.0), (0.0, -1.0), cm(comp), 0.6)
    x, b = L + 1.8, f.sec(d.b)
    f.texto(vd.N_TEXTOS, "Seção", (x, H + 1.25), vd.T_CORTE)
    f.poli(vd.N_TEXTOS, [(x, 0.0), (x + b, 0.0), (x + b, H), (x, H)], fechada=True)
    f.cota_em((x, 0.0), (x + b, 0.0), (0.0, -1.0), cm(d.b), 0.6)
    f.cota_em((x + b, 0.0), (x + b, H), (1.0, 0.0), cm(d.h), 0.6)
    return x + b + 0.8


def _notas(r) -> list[str]:
    d = r.dados
    aco = "CA-50 E CA-60 (ø 5)" if any(i.aco == "60A" for i in itens(r).values()) else "CA-50"
    return [f"CONCRETO: fck {d.fck:.0f} MPa; AÇO {aco}", f"COBRIMENTO: {texto_bitola(round(100 * d.cobrimento, 1))} cm",
            "LAÇOS POR DENTRO DOS ESTRIBOS DA VIGA", "FLEXÃO E CORTANTE DA VIGA: VER O DETALHE DELA"]
