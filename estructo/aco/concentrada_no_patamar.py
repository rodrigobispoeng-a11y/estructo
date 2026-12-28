"""AS.11l: a força concentrada de 2,5 kN nas travessas, nas vigas e nos pilaretes do patamar da escada em L ou em U (D-4448). Sem Qt; kN e m.

A força entra no pórtico em pontos de cada barra do quadro, no lugar da variável distribuída daquele patamar, e com o fator dela em cada combinação. A
carga dos lances e o resto do edifício ficam. As barras e as ligações se verificam com esses esforços pelas mesmas contas das outras combinações."""
from __future__ import annotations

import copy
from dataclasses import replace

import numpy as np

from estructo.aco import terca_do_edificio as te
from estructo.aco import torcao_das_outras_pecas as tp
from estructo.aco.escadas import CONCENTRADA
from estructo.aco.pisos import QUADRADO
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import macros_escada_giro as eg

SOMA = " com 2,5 kN no patamar"
FORA = ("Flecha", "Flecha do vento", "Esbeltez")              # só a resistência: a flecha e a esbeltez não mudam com ela (D-4446)


def quadro_de(c, prefixo: str) -> dict[str, list[str]]:
    """Os ids das travessas, das vigas e dos pilaretes de um patamar da escada `c`; `prefixo`: o das chaves dele."""
    travessas = sorted(k for k in c.barras if k.startswith(prefixo + "T"))
    return {nome: [c.barras[k] for k in chaves if k in c.barras] for nome, chaves in (
        ("travessas", travessas), ("vigas", [prefixo + k for k in eg.VIGAS]), ("pilaretes", [prefixo + k for k in sorted(eg.CANTOS.values())]))}


def no_quadro(edificio) -> set[str]:
    """Os ids das barras dos patamares das escadas em L e em U."""
    return {i for c in edificio.conjuntos_metalicos if c.tipo == cj.ESCADA_LU for prefixo in eg.PREFIXOS for ids in quadro_de(c, prefixo).values() for i in ids}


def dos_patamares(v) -> dict[tuple[str, str], NoQuadro]:
    """(id da macro, prefixo) → o `NoQuadro` de cada patamar das escadas em L e em U do edifício do `Verificador` `v`."""
    saida = {}
    for c in v.edificio.conjuntos_metalicos if v.pecas else ():
        for prefixo in eg.PREFIXOS if c.tipo == cj.ESCADA_LU else ():
            q = quadro_de(c, prefixo)
            if q["travessas"] or q["vigas"]:
                saida[c.id, prefixo] = NoQuadro(v, q["travessas"] + q["vigas"], q["pilaretes"])
    return saida


class NoQuadro:
    """Faz as vezes do `Verificador` `v` nas ligações do patamar: `na_ponta` traz também as combinações com a força em cada ponto. `quadro`: os ids das vigas e das travessas, em que a
    força anda; `pilaretes`: os que só a recebem. Falso quando nenhuma barra está no pórtico."""

    def __init__(self, v, quadro: list[str], pilaretes: list[str]):
        self._v, self._casos = v, []
        self._pecas = {i: v.da_peca(i) for i in (*quadro, *pilaretes)}
        # ponto → (a barra em que está, se é um dos três que também contam nas outras)
        self._onde: dict[tuple[str, float], tuple[str, bool]] = {}
        for i in quadro:
            for ponto, para_todas in self._pontos(self._pecas[i]):
                self._onde.setdefault(ponto, (i, para_todas))
        if self._onde and te.VARIAVEL in v.resultados:
            self._resolver(set(quadro), list(self._onde))

    def __bool__(self) -> bool:
        return bool(self._casos)

    def _pontos(self, ks: list[int]) -> list[tuple[tuple[str, float], bool]]:
        """((barra do pórtico, posição), se está no meio ou na ponta) da linha: com o quadrado da força encostado em cada ponta, no meio e nos outros oitavos. Com momento na ponta, como o do
        guarda-corpo, o pior lugar sai do meio. No vão, na estação mais perto, para o pico do momento entrar na conta."""
        lugares, barras, comeco = [], [], 0.0                    # (abscissa na linha, barra, posição nela); (barra, começo e fim dela na linha)
        for k in ks:
            p, (ests, x, _bloco) = self._v.pecas[k], self._v._estacoes[k]  # noqa: SLF001
            barras += [(b.id, comeco + a, comeco + c) for b, a, c in zip(p.barras, p.x, p.x[1:])]
            lugares += [(comeco + float(a), e.barra, e.x) for e, a in zip(ests, x)]
            comeco += p.L
        if not lugares:
            return []
        saida = {}
        for s in (QUADRADO / 2, comeco - QUADRADO / 2):
            barra, a, _c = next(q for q in barras if s <= q[2] + 1e-9)
            saida[barra, round(s - a, 6)] = True
        for n in (4, 1, 2, 3, 5, 6, 7):
            _x, barra, t = min(lugares, key=lambda q: abs(q[0] - n * comeco / 8))
            saida.setdefault((barra, round(t, 6)), n == 4)
        return list(saida.items())

    def _resolver(self, quadro: set[str], pontos) -> None:
        from estructo.analitico import combinacoes as cm
        from estructo.analitico import contrato as ct
        v, snap = self._v, self._v.snap
        origem = {b.id: b.origem for b in snap.barras}
        dele = {b for b, o in origem.items() if o and o[0].elemento_id in quadro}
        distribuida, base = "Variável do patamar", next(c for c in snap.casos if c.id == te.VARIAVEL)
        casos = [replace(base, id=distribuida, descricao="a variável distribuída do patamar")]
        cargas = [replace(c, id=f"{c.id}-pat", caso=distribuida) for c in snap.cargas if c.caso == te.VARIAVEL and c.barra_id in dele]
        forcas = []
        for n, (barra, t) in enumerate(pontos):
            nome = f"Concentrada no patamar {n}"
            casos.append(replace(base, id=nome, descricao="2,5 kN no patamar"))
            forcas.append(ct.CargaConcentrada(ct.id_curto("CPT", nome, barra, t), nome, barra, t, (0.0, 0.0, -CONCENTRADA), (0.0, 0.0, 0.0), (replace(origem[barra][0], papel="carga"),)))
        local = replace(snap, casos=tuple(casos), cargas=tuple(cargas), cargas_concentradas=tuple(forcas), cargas_nodais=(), cargas_de_superficie=(), engastamentos=(),
                        deformacoes_impostas=(), hash="")
        resultados = cm.resolver_casos(local)
        ks = [k for lista in self._pecas.values() for k in lista]
        grupos, fatias = [], {}
        for k in ks:                                             # as estações da peça, separadas por barra
            ests = v._estacoes[k][0]  # noqa: SLF001
            i = sum(len(e) for _b, e in grupos)
            grupos += [(b.id, [e for e in ests if e.barra == b.id]) for b in v.pecas[k].barras]
            fatias[k] = slice(i, i + len(ests))
        preparo: dict = {}
        blocos = [np.asarray(cm.esforcos_em_bloco(local, resultados[c.id], grupos, preparo)) for c in casos]
        qual = list(v.resultados).index(te.VARIAVEL)
        com_ela = v._fatores[:, qual] > 0.0  # noqa: SLF001
        self._casos = [self._com(qual, com_ela, {k: b[f] - blocos[0][f] for k, f in fatias.items()}) for b in blocos[1:]]

    def _com(self, qual: int, com_ela, troca: dict[int, np.ndarray]):
        """O `Verificador` com o caso da variável trocado nas peças do patamar. A torção se refaz com os esforços novos."""
        x = copy.copy(self._v)
        x._estacoes = list(x._estacoes)  # noqa: SLF001
        for k, d in troca.items():
            ests, onde, bloco = x._estacoes[k]  # noqa: SLF001
            bloco = bloco.copy()
            bloco[qual] += d
            x._estacoes[k] = ests, onde, bloco  # noqa: SLF001
        x._nomes = [n + SOMA if q else n for n, q in zip(x._nomes, com_ela)]  # noqa: SLF001
        x.__dict__.pop("_torcoes", None)
        x._das_outras = tp.DasOutras(x._juncoes, x.pecas, lambda k: x._estacoes[k][1], x._t_do_portico, self._v._das_outras._fracoes)  # noqa: SLF001
        return x

    def na_ponta(self, elemento_id: str, fim: bool):
        q = self._v.na_ponta(elemento_id, fim)
        if q is None or elemento_id not in self._pecas:
            return q
        todas = [q, *(x.na_ponta(elemento_id, fim) for x in self._casos)]
        return [n for nomes, _f in todas for n in nomes], np.concatenate([f for _n, f in todas])

    def da_peca(self, k: int, perfil: str = ""):
        """De cada lugar da força, (`PerfilVerificado`, as verificações com ela) da peça `k`, com o perfil dela ou com outro."""
        ident = next((i for i, ks in self._pecas.items() if k in ks), None)
        for x, (dona, para_todas) in zip(self._casos, self._onde.values()) if ident is not None else ():
            if para_todas or dona == ident:                      # longe dela, bastam os três lugares
                r = x.peca(k, perfil)
                yield r, [q for q in r.verificacoes if q.nome not in FORA and SOMA in q.combinacao]

    def das_barras(self, ids: list[str]):
        """(`PerfilVerificado` da mais solicitada, verificações de todas, com a força, e o motivo de alguma ficar sem conta)."""
        pior, casos, motivo = None, [], ""
        for ident in ids:
            for k in self._pecas.get(ident, ()):
                for r, dela in self.da_peca(k):
                    motivo = motivo or r.motivo
                    casos += dela
                    maior = max((q.aproveitamento for q in dela), default=0.0)
                    if dela and (pior is None or maior > pior[0]):
                        pior = maior, r
        return pior[1] if pior else None, casos, motivo
