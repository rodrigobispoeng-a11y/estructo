"""AS.2l: a torção que o pórtico dá às vigas de aço, com o empenamento, para a verificação delas (D-4166). Sem Qt; kN e m.

O pórtico só tem a rigidez de Saint-Venant. O diagrama dele diz os torques que chegam à viga; `torcao_barras.do_diagrama` os reparte com a rigidez ao
empenamento, na viga inteira. Onde ela não é uma barra reta de um perfil só, vale o limite da D-3813."""
from __future__ import annotations

import numpy as np

from estructo.aco import torcao_barras as tb
from estructo.aco import torcao_ignorada
from estructo.aco.materiais import GAMA_A1
from estructo.aco.secoes import SecaoAco, secao
from estructo.modelo import perfis_metalicos as pf

TIPOS = ("Viga", "Viga de cobertura", "Barra")           # as que trabalham como viga: na treliça, na terça e no pilar a torção segue fora
RETA = 0.9999                                            # cosseno entre dois trechos da mesma viga
ABAIXO = 0.05                                            # m: o pilar segura a viga quando desce mais que isto do nó


class DoPortico:
    """A torção de cada peça de `v` (`verificacao_edificio.Verificador`)."""

    def __init__(self, v):
        self._v, self._juncoes = v, v._juncoes
        self._do_elemento: dict[tuple, list[int]] = {}
        for k, p in enumerate(v.pecas):
            if p.tipo in TIPOS and p.continua is None and not getattr(p.elemento, "flecha", 0.0):          # o perfil curvo tem conta própria (D-3505)
                self._do_elemento.setdefault(self._chave(p), []).append(k)
        self._feitas: dict[tuple, dict[int, tuple]] = {}

    @staticmethod
    def _chave(p) -> tuple:
        o = p.barras[0].origem[0]
        return o.elemento_id, o.ocorrencia

    def trabalha_como_viga(self, k: int) -> bool:
        return k in self._do_elemento.get(self._chave(self._v.pecas[k]), ())

    def confere(self, k: int, perfil: str) -> bool:
        """Se a torção da peça com esse perfil é a daqui; a das outras peças e perfis está em `torcao_das_outras_pecas` (D-4240)."""
        return self.trabalha_como_viga(k) and not pf.perfil(perfil).alturas and tb.tem_conta(secao(perfil))

    def _diagramas(self, ks) -> tuple[np.ndarray, np.ndarray, list[slice]]:
        """(estações da viga inteira, combinação × estação do torçor, o pedaço de cada peça)."""
        x, t, onde, comeco = [], [], [], 0.0
        for k in ks:
            i = onde[-1].stop if onde else 0
            x.append(comeco + self._v._estacoes[k][1])
            t.append(self._v._t_do_portico(k))
            onde.append(slice(i, i + len(x[-1])))
            comeco += self._v.pecas[k].L
        return np.concatenate(x), np.concatenate(t, axis=1), onde

    def _nos(self, ks) -> tuple[list[float], list[str]]:
        """(posições em que algo segura o giro, pontas livres "i" e "j"). Pilar que desce do nó e apoio seguram; outra viga, só na
        ponta desta ou quando não há mais nada até a ponta livre: no meio, o que ela leva já está no diagrama. O pilar que sobe da viga é carga."""
        j, ident, firmes, vigas, comeco = self._juncoes, self._v.pecas[ks[0]].elemento.id, [], [], 0.0
        for k in ks:
            p = self._v.pecas[k]
            for x, no in zip(p.x, (p.barras[0].no_i, *(b.no_j for b in p.barras))):
                s, outras = comeco + x, j.outras(no, ident)
                if any(abs(s - q) < 1e-6 for q in (*firmes, *vigas)):
                    continue
                de_pilar = [b for b in outras if b.origem[0].motivo == "lance_pilar" or b.origem[0].elemento_id in j.de_pilar]
                if j.raiz(no) in j.apoiados or any(min(j.xyz[b.no_i][2], j.xyz[b.no_j][2]) < j.xyz[no][2] - ABAIXO for b in de_pilar):
                    firmes.append(s)
                elif len(outras) > len(de_pilar):
                    vigas.append(s)
            comeco += p.L
        livres = [q for q, p, x in (("i", self._v.pecas[ks[0]], 0.0), ("j", self._v.pecas[ks[-1]], comeco))
                  if q in p.livre or not any(abs(x - s) < 1e-6 for s in (*firmes, *vigas))]
        todos = sorted(firmes + vigas)
        seguram = {*firmes, *(x for q, x in (("i", 0.0), ("j", comeco)) if q not in livres and x not in firmes)}
        if todos:
            seguram |= {todos[k] for q, k in (("i", 0), ("j", -1)) if q in livres}
        return sorted(seguram), livres

    def _reta(self, ks) -> bool:
        eixos = [self._juncoes.direcao(b) for k in ks for b in self._v.pecas[k].barras]
        p = self._v.pecas[ks[0]]
        return len({self._v.pecas[k].perfil for k in ks}) == 1 and p.elemento.id not in self._juncoes.ids_emendadas and all(float(np.dot(eixos[0], e)) > RETA for e in eixos)

    def da_peca(self, k: int, perfil: str = "") -> tuple[np.ndarray, ...] | None:
        """(bimomento kN·m², T de Saint-Venant, T do empenamento, T inteiro), combinação do pórtico × estação da peça, em módulo; no tubo, só o do meio, que é a torção inteira.
        `perfil`: o que se verifica, com os mesmos torques. None quando a seção não tem a conta, a peça não trabalha como viga ou a torção da
        viga aberta não chega a `torcao_barras.MINIMA`."""
        p = self._v.pecas[k]
        chave, nome = self._chave(p), perfil or p.perfil
        ks = self._do_elemento.get(chave, ())
        s = secao(nome)
        if not self.confere(k, nome):
            return None
        if (chave, nome) not in self._feitas:
            x, t, onde = self._diagramas(ks)
            fraca = lambda q: max(proporcoes(s, self._v._aco_do(nome).fy, *q[:3])) < tb.MINIMA  # noqa: E731
            if s.forma in tb.TUBOS:
                partes = np.zeros_like(t), np.abs(t), np.zeros_like(t), np.abs(t)
            else:
                maior = np.max([np.abs(t).max(axis=1), *(np.abs(t - t[:, [q]]).max(axis=1) for q in (0, -1))], axis=0)[:, None]       # uma ponta só segurando tudo
                a = tb.na_aberta(s).a
                partes = tuple(np.broadcast_to(q * maior, t.shape) for q in (a, 1.0, 2.0, 1.0))
                if not fraca(partes) and self._reta(ks) and (nos := self._nos(ks))[0]:
                    partes = tb.do_diagrama(s, x, t, *nos)
            por_peca = {q: tuple(parte[self._v.linhas_da(q), i] for parte in partes) for q, i in zip(ks, onde)}
            self._feitas[chave, nome] = {q: None if s.forma in tb.ABERTAS and fraca(partes) else partes for q, partes in por_peca.items()}
        return self._feitas[chave, nome][k]

    def sem_conta(self, k: int, perfil: str, aco) -> float:
        """kN·m: a maior torção da peça que trabalha como viga e não tem conta nenhuma, nem a da D-4240, quando passa de `torcao_barras.MINIMA`; zero nas outras."""
        p, s = self._v.pecas[k], secao(perfil or self._v.pecas[k].perfil)
        if not self.trabalha_como_viga(k) or pf.perfil(perfil or p.perfil).alturas or torcao_ignorada.tem_conta(s):
            return 0.0
        t = float(np.abs(self._v._do_portico(k)[..., 3]).max())
        return t if t * max(s.tw, s.tf) / s.j / 1e3 > tb.MINIMA * 0.60 * aco.fy / GAMA_A1 else 0.0

    def nos_apoios(self, k: int, perfil: str = "") -> float:
        """kN·m: a maior torção que a peça leva a um ponto que segura o giro da viga."""
        partes, ks = self.da_peca(k, perfil), self._do_elemento[self._chave(self._v.pecas[k])]
        x, _t, onde = self._diagramas(ks)
        neles = np.isclose(x[onde[ks.index(k)]][:, None], self._nos(ks)[0], rtol=0.0, atol=1e-6).any(axis=1)
        return float(partes[3][:, neles].max(initial=0.0))


def proporcoes(s: SecaoAco, fy: float, bimomento, livre, empenada) -> tuple[float, float]:
    """(normal, cisalhamento) da torção sobre fy/γa1 e 0,60·fy/γa1, na seção aberta."""
    q = tb.na_aberta(s)
    return float((q.por_bimomento * bimomento).max()) * GAMA_A1 / fy, float((q.livre * livre + q.empenada * empenada).max()) * GAMA_A1 / (0.60 * fy)
