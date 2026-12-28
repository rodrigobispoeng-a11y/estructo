"""AS.9u3: a torção que as peças do contorno do vão, ligadas de um lado só, causam na terça ou no barrote que as apoia (D-4041). Sem Qt; kN e m.

A força da peça chega na face da alma do apoio, fora do centro de torção do U. Quando a cantoneira aguenta levar também o momento até ele, a peça segura o giro do apoio
e não há torção: é o equilíbrio que a NBR 14762:2010, 9.8.6, usa nos dois U ligados pela alma. Senão o bimomento sai da barra com empenamento (`torcao_barras`), como o da
calha cheia, e soma-se à flexão; o barrote entrega a torção às pontas dele, onde ela entra na cantoneira e, na terça, como momento fletor."""
from __future__ import annotations

from collections import defaultdict

import numpy as np

from estructo.aco import ligacoes_do_requadro as lq
from estructo.aco import torcao_barras as tb
from estructo.aco.barras import NaoPrevisto
from estructo.aco.secoes import SecaoAco, secao
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj


def braco(s: SecaoAco, aberto: bool) -> float:
    """m, na largura, do centro de torção do apoio à face da alma dele em que a peça chega."""
    return abs((s.tw if aberto else 0.0) - s.b / 2 - tb.centro_de_torcao(s))


class DosVaos:
    """As torções das peças do contorno de todos os vãos da cobertura. `v`: o `Verificador` do edifício."""

    def __init__(self, v, de=None) -> None:
        """`de`: (outro `DosVaos`, os encontros dele com a seção de uma peça trocada)."""
        self._v, self._influencias, self._trocas = v, {}, {}
        self.leitor, self.encontros = (None, []) if de is None else (de[0].leitor, de[1])
        if de is None and any(p.tipo == bm.BARROTE for p in v.pecas):
            self.leitor = lq._Leitor(v)  # noqa: SLF001
            self.encontros = self.leitor.encontros()
        self.seguram: set[int] = set()                   # os encontros em que a ligação segura o giro do apoio
        self._no_apoio, self._da_peca, self._sem_conta = defaultdict(list), defaultdict(list), defaultdict(lambda: defaultdict(list))
        for peca, apoio, q in self.encontros:
            if isinstance(q, str):
                if apoio is not None:
                    self._sem_conta[apoio.id][q].append(peca.nome)
            else:
                self._no_apoio[q.apoio.id].append(q)
                self._da_peca[q.peca.id].append(q)
        self.ligacoes = self._ligar()

    def _ligar(self) -> list:
        grupos, saida = defaultdict(list), []
        for peca, apoio, q in self.encontros:
            grupos[self._grupo(peca, apoio)].append((peca, q))
        for nome, lista in grupos.items():
            self._v.checar()
            saida += lq.do_grupo(nome, lista, self)
        return saida

    def _grupo(self, peca, apoio) -> str:
        """A abertura dona do barrote do encontro."""
        macro = next((m for m in (cj.da_barra(self._v.edificio, x.id) for x in (peca, apoio) if x is not None) if m is not None and m.tipo == cj.ABRIR), None)
        return macro.nome if macro is not None else "barrotes avulsos"

    def _com_o_perfil(self, p) -> DosVaos:
        """O mesmo com o perfil que se experimenta em `p`: outra espessura de alma pode deixar de segurar, ou de ser segurada."""
        ident, chave = p.elemento.id, (p.elemento.id, p.perfil)
        if chave not in self._trocas:
            encontros, mudou = [], False
            dela = {self._grupo(p_, a) for p_, a, _q in self.encontros if ident in (p_.id, getattr(a, "id", ""))}
            for peca, apoio, q in self.encontros:
                if self._grupo(peca, apoio) not in dela:
                    continue
                if isinstance(q, lq.Encontro) and ident in (q.peca.id, q.apoio.id) and q.perfis[q.peca.id != ident] != p.perfil:
                    q, mudou = self.leitor.trocar(q, int(q.peca.id != ident), p.perfil), True
                encontros.append((peca, apoio, q))
            self._trocas[chave] = DosVaos(self._v, (self, encontros)) if mudou else self
        return self._trocas[chave]

    def _soltos(self, ident: str) -> list:
        return [q for q in self._no_apoio.get(ident, ()) if id(q) not in self.seguram]

    def torque(self, q) -> np.ndarray:
        """kN·m por combinação, em módulo, no apoio: a força na altura, da face da alma, e a ao longo da peça, do meio da cantoneira."""
        try:
            sobe = self.leitor.cantoneira(q, lq.ESPESSURAS[0]).fora_do_apoio
        except (NaoPrevisto, ValueError):
            sobe = abs(q.desnivel)
        return np.abs(q.forcas[:, 2]) * braco(q.secoes[1], q.aberto) + np.abs(q.forcas[:, 0]) * sobe

    def na_ponta(self, q) -> np.ndarray:
        """kN·m por combinação: a torção que a peça de `q` entrega nessa ponta. O barrote, preso nas duas, divide cada torque pela distância, como a viga biapoiada; outra
        peça pode ter a ponta de lá solta, e entrega tudo."""
        soma = np.zeros(len(q.forcas))
        pontas = self._da_peca[q.peca.id]
        outra = next((p for p in pontas if p is not q), None) if q.peca.funcao == bm.BARROTE else None
        for t in self._soltos(q.peca.id):
            parte = 1.0
            if outra is not None:
                reta = outra.ponto - q.ponto
                parte = 1.0 - min(max(float((t.ponto - q.ponto) @ reta / (reta @ reta)), 0.0), 1.0)
            soma += parte * self.torque(t)
        return soma

    def na_ligacao(self, q) -> np.ndarray:
        """`na_ponta` com a torção da força horizontal na borda do vão (D-4044), que ao apoio já chega pelo pórtico."""
        borda = self._v.na_borda
        return self.na_ponta(q) + (borda.na_ponta(q.peca.id, q.perfis[0], q.ponto) if borda else 0.0)

    def na_peca(self, k: int, p, x: np.ndarray, quais: np.ndarray) -> tuple[tuple[np.ndarray, np.ndarray] | None, list[str]]:
        """((bimomento, T de Saint-Venant, T do empenamento) × combinação × estação e o momento Mx por combinação, majorados e em módulo) da peça `k` com o perfil de `p`,
        ou None; e as notas do que não tem conta. `quais`: as combinações da peça nas dos encontros."""
        if (outro := self._com_o_perfil(p)) is not self:
            return outro.na_peca(k, p, x, quais)
        ident = p.elemento.id
        notas = [f"A torção que a ligação de {', '.join(nomes)} causa nesta peça não é verificada: {motivo}." for motivo, nomes in self._sem_conta.get(ident, {}).items()]
        # a ponta em que a ligação segura o giro do apoio põe esse momento na peça
        momento = sum((self.torque(q)[quais] for q in self._da_peca.get(ident, ()) if id(q) in self.seguram), np.zeros(len(quais)))
        # e o barrote, a torção dele
        momento = momento + sum((self.na_ponta(q)[quais] for q in self._no_apoio.get(ident, ())), np.zeros(len(quais)))
        if not (chegam := self._soltos(ident)):
            return ((np.zeros((3, len(quais), len(x))), momento) if momento.any() else None), notas
        try:
            influencias = self._por_torque(k, p, x)
        except NaoPrevisto as motivo:
            raise NaoPrevisto(f"torção das peças do contorno do vão: {motivo}") from None
        # cada torque com os vínculos que mais o pioram: a soma nunca é menor que a da conta com todos juntos
        direta = sum(np.einsum("c,qe->qce", self.torque(q)[quais], i) for q, i in zip(chegam, influencias, strict=True))
        return (direta, momento), notas

    def _por_torque(self, k: int, p, x: np.ndarray) -> list[np.ndarray]:
        """Os esforços de torção em cada estação para 1 kN·m em cada encontro."""
        if (k, p.perfil) not in self._influencias:
            ident, linha = p.elemento.id, self._v._calha  # noqa: SLF001
            comeco, rumo, comprimento, aqui = linha._linha(k, ident, x)  # noqa: SLF001
            onde = [min(max(float((q.ponto - comeco) @ rumo), 0.0), comprimento) for q in self._soltos(ident)]
            pontas = [(float((q.ponto - comeco) @ rumo), tb.PRESO) for q in self._da_peca[ident]] if p.tipo == bm.BARROTE else []
            nos = [*pontas, *((o, tb.TALVEZ) for o in onde)] if pontas else linha._vinculos(ident, comeco, rumo)  # noqa: SLF001
            self._influencias[k, p.perfil] = [np.array(tb.empenamento(secao(p.perfil), comprimento, [(o, 1.0)], nos, aqui)) for o in onde]
        return self._influencias[k, p.perfil]
