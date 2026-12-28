"""Momento de torção da grelha somado ao fletor das lajes maciças (Wood–Armer), como o TQS (VI.11e3d4, 22/12/2026;
D-2466). Sem Qt; kN·m.

Wood, R. H., «The reinforcement of slabs in accordance with a pre-determined field of moments», Concrete, fev. 1968, e a
discussão de Armer, ago. 1968: a armadura ortogonal que cobre mx, my e mxy, na forma simplificada (k = 1), é a de
mx* = mx + |mxy| na face de baixo e mx* = mx − |mxy| na de cima (idem em y).

Numa grelha o mxy na ponta de uma barra é a torção das barras da outra direção que chegam no nó. A regra foi lida no
FOR####M.WOD do TQS V25 e fecha em todas as pontas das barras de laje do Tipo e da Cobertura da EST-OP-LAJES (roteiro
`tools/bench/wood_armer_tqs.py`):
1. |mxy| da ponta = |média algébrica dos Mx| das barras de laje perpendiculares do nó (kN·m, sem ponderar pela largura);
2. sem barra perpendicular no nó (junto da viga ou do pilar), vale o da outra ponta da barra;
3. a ponta plastificada (1 cm) não soma nem entra na média. O resto do trecho entre o eixo e a face da viga tem a inércia
   da laje e, no TQS, é a mesma barra que segue pelo vão: soma como ela (D-2468).
Entre as pontas, onde o TQS não tem estação, |mxy| varia em linha reta (hipótese D-2466)."""
from __future__ import annotations

import numpy as np

from estructo.analitico import combinacoes as cm

PLASTIFICADA = "_plastificada"


def media_no_no(perpendiculares: list[float], outra_ponta: list[float]) -> float:
    """O Mxy da ponta de uma barra (regras 1 e 2), com sinal, de um caso ou de uma combinação."""
    valores = perpendiculares or outra_ponta
    return sum(valores) / len(valores) if valores else 0.0


def _fator(b) -> float:
    """O fator de inércia à flexão da barra, menor que o da laje na ponta plastificada (0: não informado)."""
    m = getattr(b, "modificadores", None)
    return float(m[0][1][1]) if m else 0.0


class TorcaoDaGrelha:
    """Os |Mxy| das barras de laje da grelha resolvida `proc` (`vigas.processamento.ProcessamentoGrelha`)."""

    def __init__(self, proc):
        from estructo.lajes.esforcos import _direcao
        self.proc = proc
        inteiras: dict = {}                     # seção → maior fator de inércia fora da faixa da viga
        for b in proc.snapshot.barras:
            if b.tipo == "grelha_laje" and _direcao(b) and not b.origem[0].motivo.endswith(PLASTIFICADA):
                inteiras[b.secao_id] = max(inteiras.get(b.secao_id, 0.0), _fator(b))
        self._barras: dict = {}                 # id → (direção, nó i, nó j) das barras de laje que entram na média
        self._laje: dict = {}                   # id → laje da barra
        self._no: dict = {}                     # (nó, direção) → [ids]
        self._mx: dict = {}                     # (barra, caso) → torção nas pontas i e j
        self._perp: dict = {}                   # (barra, nó) → (ids das perpendiculares, nó delas)
        self._combinadas: tuple = ([], None)    # (combinações, {(barra, nó): torção em cada uma})
        self._com_carga = {c.barra_id for c in proc.snapshot.cargas_concentradas}      # só nelas a torção muda ao longo da barra
        for b in proc.snapshot.barras:
            d = _direcao(b) if b.tipo == "grelha_laje" else None
            if d is None or (b.origem[0].motivo.endswith(PLASTIFICADA)
                             and _fator(b) < 0.999 * (inteiras.get(b.secao_id) or float("inf"))):
                continue
            self._barras[b.id] = (d, b.no_i, b.no_j)
            self._laje[b.id] = b.origem[0].elemento_id
            for no in (b.no_i, b.no_j):
                self._no.setdefault((no, d), []).append(b.id)

    def _torcao(self, barra_id: str, caso: str, no: str) -> float:
        """A torção da barra junto do nó dela. O pilar que nasce na laje ao lado da linha da malha dá à barra um momento concentrado, e as
        duas pontas têm torções diferentes."""
        chave = (barra_id, caso)
        if chave not in self._mx:
            snap = self.proc.snapshot
            ests = [cm.Estacao(barra_id, 0.0, "esq")]
            if barra_id in self._com_carga:
                ests = [cm.Estacao(barra_id, 0.0, "dir"), cm.Estacao(barra_id, cm.comprimento(snap, barra_id), "esq")]
            mx = [float(e[3]) for e in cm.esforcos_nas_estacoes(snap, self.proc.resultados[caso], barra_id, ests)]
            self._mx[chave] = (mx[0], mx[-1])
        return self._mx[chave][0 if no == self._barras[barra_id][1] else 1]

    def nas_pontas(self, barra_id: str, combinacao) -> tuple[float, float]:
        """(|Mxy| na ponta i, na ponta j) da barra na `combinacao` (kN·m da barra)."""
        i, j = self.com_sinal(barra_id, combinacao)
        return abs(i), abs(j)

    def com_sinal(self, barra_id: str, combinacao) -> tuple[float, float]:
        """O Mxy das duas pontas, que soma entre casos."""
        dados = self._barras.get(barra_id)
        if dados is None:
            return 0.0, 0.0
        d, no_i, no_j = dados
        outra = "y" if d == "x" else "x"
        ti, tj = ([sum(f * self._torcao(p, caso, onde) for caso, f in combinacao.parcelas) for p in ps]
                  for ps, onde in (self._perpendiculares(barra_id, no, d, outra) for no in (no_i, no_j)))
        return media_no_no(ti, tj), media_no_no(tj, ti)

    def _perpendiculares(self, barra_id: str, no: str, d: str, outra: str) -> tuple[list[str], str]:
        """As barras da direção `outra` no nó `no` da barra, e o nó. Sem elas, seguindo pela mesma linha, as do primeiro nó que as
        tem: o nó da face da viga só existe na nossa grelha, no TQS a barra vai direto ao nó seguinte (D-2468). A busca não passa para
        a laje vizinha: na divisa sem perpendicular, no TQS, vale a outra ponta da barra (regra 2; D-3946)."""
        vistas = {barra_id}
        while not self._no.get((no, outra)):
            seguinte = next((p for p in self._no.get((no, d), ()) if p not in vistas and self._laje[p] == self._laje[barra_id]), None)
            if seguinte is None:
                return [], no
            vistas.add(seguinte)
            _d, i, j = self._barras[seguinte]
            no = j if i == no else i
        return self._no[(no, outra)], no

    def nas_estacoes(self, barra_id: str, combinacao, ests) -> list[float]:
        """|Mxy| em cada estação de `ests` (as da barra inteira, em ordem), em linha reta entre as pontas."""
        a, b = self.nas_pontas(barra_id, combinacao)
        comprimento = ests[-1].x if ests else 0.0
        return [a + (b - a) * (e.x / comprimento if comprimento > 0 else 0.0) for e in ests]

    def _todas(self, combinacoes) -> dict:
        """{(barra, nó): torção em cada uma das `combinacoes`}, de todas as barras de laje de uma vez, com as pontas de `_torcao`."""
        guardadas, valores = self._combinadas
        if valores is None or len(guardadas) != len(combinacoes) or any(a is not b for a, b in zip(guardadas, combinacoes)):
            grupos, chaves = [], []             # chaves: os nós que cada estação serve
            for i, (_d, no_i, no_j) in self._barras.items():
                if i in self._com_carga:
                    grupos.append((i, [cm.Estacao(i, 0.0, "dir"), cm.Estacao(i, cm.comprimento(self.proc.snapshot, i), "esq")]))
                    chaves += [((i, no_i),), ((i, no_j),)]
                else:
                    grupos.append((i, [cm.Estacao(i, 0.0, "esq")]))
                    chaves.append(((i, no_i), (i, no_j)))
            linhas = cm.esforco_nas_combinacoes(self.proc.snapshot, self.proc.resultados, combinacoes, grupos, 3) if grupos else []
            colunas = np.array(linhas, dtype=float).reshape(len(combinacoes), len(chaves)).T
            valores = {c: v for cs, v in zip(chaves, colunas) for c in cs}
            self._combinadas = (list(combinacoes), valores)
        return valores

    def nas_combinacoes(self, barra_id: str, combinacoes, ests) -> np.ndarray:
        """`nas_estacoes` de todas as `combinacoes` de uma vez (combinações × estações), com os mesmos números."""
        saida = np.zeros((len(combinacoes), len(ests)))
        dados = self._barras.get(barra_id)
        if dados is None or not len(ests):
            return saida
        d, no_i, no_j = dados
        todas = self._todas(combinacoes)
        lados = []
        for no in (no_i, no_j):
            if (barra_id, no) not in self._perp:
                self._perp[(barra_id, no)] = self._perpendiculares(barra_id, no, d, "y" if d == "x" else "x")
            ps, onde = self._perp[(barra_id, no)]
            lados.append([todas[p, onde] for p in ps])

        def media(valores):
            return np.abs(cm._soma_python(valores) / len(valores)) if valores else np.zeros(len(combinacoes))
        a, b = media(lados[0] or lados[1]), media(lados[1] or lados[0])
        comprimento = ests[-1].x
        for k, e in enumerate(ests):
            saida[:, k] = a + (b - a) * (e.x / comprimento if comprimento > 0 else 0.0)
        return saida


__all__ = ["TorcaoDaGrelha", "media_no_no"]
