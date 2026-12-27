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
        self._no: dict = {}                     # (nó, direção) → [ids]
        self._mx: dict = {}                     # (barra, caso) → torção nas pontas i e j
        self._com_carga = {c.barra_id for c in proc.snapshot.cargas_concentradas}      # só nelas a torção muda ao longo da barra
        for b in proc.snapshot.barras:
            d = _direcao(b) if b.tipo == "grelha_laje" else None
            if d is None or (b.origem[0].motivo.endswith(PLASTIFICADA)
                             and _fator(b) < 0.999 * (inteiras.get(b.secao_id) or float("inf"))):
                continue
            self._barras[b.id] = (d, b.no_i, b.no_j)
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
        dados = self._barras.get(barra_id)
        if dados is None:
            return 0.0, 0.0
        d, no_i, no_j = dados
        outra = "y" if d == "x" else "x"
        ti, tj = ([sum(f * self._torcao(p, caso, onde) for caso, f in combinacao.parcelas) for p in ps]
                  for ps, onde in (self._perpendiculares(barra_id, no, d, outra) for no in (no_i, no_j)))
        return abs(media_no_no(ti, tj)), abs(media_no_no(tj, ti))

    def _perpendiculares(self, barra_id: str, no: str, d: str, outra: str) -> tuple[list[str], str]:
        """As barras da direção `outra` no nó `no` da barra, e o nó. Sem elas, seguindo pela mesma linha, as do primeiro nó que as
        tem: o nó da face da viga só existe na nossa grelha, no TQS a barra vai direto ao nó seguinte (D-2468)."""
        vistas = {barra_id}
        while not self._no.get((no, outra)):
            seguinte = next((p for p in self._no.get((no, d), ()) if p not in vistas), None)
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


__all__ = ["TorcaoDaGrelha", "media_no_no"]
