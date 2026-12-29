"""As soldas da estrutura metálica no desenho: onde ficam os cordões e como se muda a perna (MET.36b, pedido do Eng. Rodrigo de 26/12/2026). Sem Qt.

Os cordões são os da verificação (`aco.cordoes`): o contato entre as duas peças. A perna da solda de uma macro é parâmetro dela, e a macro tem uma
ou duas pernas para todas as soldas (D-3843); que parâmetro manda em cada solda sai de gerar a ligação outra vez com ele maior. Uma solda pode sair
das outras e ter perna própria (MET.36d), guardada em `ligacoes_modelo.PROPRIAS`. A solda feita à mão, no «Soldar», guarda a própria perna.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.aco import conjuntos_soldados as cs
from estructo.aco import cordoes as cd
from estructo.aplicacoes import diagonal_do_painel as dp
from estructo.aplicacoes.puxar_ligacao import feito_com
from estructo.aplicacoes.soldas_do_modelo import Verificador, na_curva
from estructo.geometria import pecas_de_aco as pa
from estructo.geometria.ligacoes_metalicas import nome_na_ligacao
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps

PERNAS = ("perna_enrijecedor", "perna_mesa", "perna")
PERTO = 0.03                                          # m, da borda da chapa à outra peça
MENOR, MAIOR = lm.PERNA_MENOR, lm.PERNA_MAIOR         # mm, os limites do parâmetro nas macros


@dataclass(frozen=True)
class SoldaVista:
    id: str
    nome: str
    linhas: tuple                                     # m: ((a, b), ...)
    tipo: str
    perna: float                                      # mm, a que vale; 0 na de penetração
    minima: float                                     # mm, NBR 8800:2024, 6.2.6.2.1
    par: tuple[str, str]                              # a principal e a primeira das outras: a macro do pórtico renumera as soldas

    @property
    def filete(self) -> bool:
        return self.tipo == ps.FILETE

    @property
    def curta(self) -> bool:
        """A perna é menor que a mínima da norma."""
        return self.filete and self.perna < self.minima - 0.05


def da_ligacao(edificio, x: lm.LigacaoMetalica) -> list[SoldaVista]:
    ids = set(x.criadas.values())
    return _vistas(edificio, [s for s in edificio.soldas_metalicas if s.id in ids])


def da_peca(edificio, ident: str, onde=None) -> list[SoldaVista]:
    """Todas as que tocam a peça, das macros e feitas à mão. `onde`: (na_tela, q, raio), para só fazer a conta das que podem estar sob o clique."""
    soldas = ps.soldas_da(edificio, ident)
    if onde is not None:
        chapas = {c.id: c for c in edificio.chapas_metalicas}
        soldas = [s for s in soldas if any(i not in chapas or _cobre(chapas[i], *onde) for i in s.secundarias)]
    return _vistas(edificio, soldas)


def _cobre(chapa, na_tela, q, raio: float) -> bool:
    xs, ys = zip(*(na_tela(chapa.ponto(*p, z)) for p in chapa.contorno for z in chapa.faixa))
    return min(xs) - raio <= q[0] <= max(xs) + raio and min(ys) - raio <= q[1] <= max(ys) + raio


def _vistas(edificio, soldas) -> list[SoldaVista]:
    if not soldas:
        return []
    prismas: dict[str, list] = {}
    for q in cd.inteiros(pa.prismas(edificio, {i for s in soldas for i in s.ids})):
        prismas.setdefault(q.id, []).append(q)
    saida, ligados = [], lm.dos_perfis(edificio)
    for s in soldas:
        linhas = []
        for i in s.secundarias:
            linhas += ([r for a in prismas.get(s.principal, ()) for b in prismas.get(i, ()) for r in na_curva(ligados, _linhas(edificio, a, b, s), a, b)]
                       or _na_borda(edificio, prismas, s.principal, i))
        if linhas:
            minima = cs.perna_minima(edificio, s.principal, s.secundarias)
            saida.append(SoldaVista(s.id, s.nome, tuple(linhas), s.tipo, (s.perna or minima) if s.tipo == ps.FILETE else 0.0, minima, (s.principal, s.secundarias[0])))
    return saida


def _linhas(edificio, a, b, s: ps.SoldaMetalica) -> list[tuple]:
    achado = dp.contato(edificio, s, a, b)
    if achado is None:
        return []
    regioes, a, b = achado
    if any(r.quina is not None for r in regioes):     # a borda inclinada: a linha em que ela toca e, em bisel, a do outro lado da espessura
        return [(_t(p + d), _t(q + d)) for r in regioes if (k := r.quina) is not None
                for d in ((0.0 * k.outra, k.outra) if k.em_bisel and s.lados != ps.UM_LADO else (0.0 * k.outra,)) for p, q in k.trechos]
    try:
        return [(_t(c.a), _t(c.b)) for c in Verificador.do_contato(a, b, s, regioes)[0].cordoes]
    except cd.SemConta:                               # sem conta na verificação, mas a solda existe: o contorno do contato
        return [(_t(r.ponto(p)), _t(r.ponto(q))) for r in regioes for p, q in cd._retas(r.poligono)]  # noqa: SLF001


def _na_borda(edificio, prismas, principal: str, outra: str) -> list[tuple]:
    """Sem face contra face, como na mesa inclinada da mísula, que toca só pela quina: a borda da chapa que está mais perto da outra peça."""
    chapas, achados = {c.id: c for c in edificio.chapas_metalicas if c.id in (principal, outra)}, []
    for i, c in chapas.items():
        pontos = [c.ponto(*q) for q in c.contorno]
        for q in prismas.get(outra if i == principal else principal, ()):
            achados += [(max(_ate(q, a), _ate(q, b)), (_t(a), _t(b))) for a, b in zip(pontos, [*pontos[1:], pontos[0]])]
    d, borda = min(achados, default=(math.inf, None))
    return [borda] if d <= PERTO else []


def _ate(q, ponto) -> float:
    """m, do ponto à caixa do prisma nos eixos dele."""
    s, *uv = (np.asarray(ponto) - q.origem) @ q.R
    faixas = [(q.s0, q.s1), *((min(xs), max(xs)) for xs in zip(*q.secao))]
    return math.hypot(*(max(lo - c, c - hi, 0.0) for c, (lo, hi) in zip((s, *uv), faixas)))


def _t(p) -> tuple:
    return tuple(float(c) for c in p)


def perto(soldas, na_tela, q, raio: float) -> SoldaVista | None:
    """A solda a até `raio` do ponto `q` da tela. `na_tela`: ponto do edifício → (x, y)."""
    from estructo.aplicacoes.vista_de_trabalho import _distancia_ao_segmento
    achados = [(min(_distancia_ao_segmento(q, na_tela(a), na_tela(b))[0] for a, b in s.linhas), k) for k, s in enumerate(soldas)]
    d, k = min(achados, default=(math.inf, 0))
    return soldas[k] if d <= raio else None


# --- a perna ------------------------------------------------------------------------------------------------------------
def _da_solda(x: lm.LigacaoMetalica, feito, par) -> float | None:
    """A perna, no que se gerou, da solda entre as duas peças de `par` (ids do modelo)."""
    ids = {k: x.criadas.get(k, k) for k in feito.objetos()}
    return next((s.perna for s in feito.soldas.values() if ids.get(s.principal, s.principal) == par[0] and par[1] in (ids.get(i, i) for i in s.secundarias)), None)


def quem_manda(edificio, x: lm.LigacaoMetalica, solda: SoldaVista, parametros: dict | None = None) -> tuple[str, int]:
    """O parâmetro da macro que manda na perna desta solda, o mais próprio dela, e quantas outras soldas mudam junto. "" quando nenhum manda."""
    v = lm.conferir(x.tipo, parametros if parametros is not None else x.parametros)
    antes, vale = feito_com(edificio, x, v), lm.valendo(x.tipo, v)
    era = _da_solda(x, antes, solda.par)
    for chave in PERNAS:
        if chave not in vale:
            continue
        depois = feito_com(edificio, x, {**v, chave: MAIOR})
        if _da_solda(x, depois, solda.par) in (None, era):
            continue
        novas = {(s.principal, i): s.perna for s in depois.soldas.values() for i in s.secundarias}
        return chave, sum(novas.get((s.principal, s.secundarias[0])) != s.perna for s in antes.soldas.values()) - 1
    return "", 0


def _pares(edificio, x: lm.LigacaoMetalica, solda: SoldaVista) -> list[tuple[str, str]]:
    """As chaves das pernas próprias desta solda, uma por peça soldada."""
    chaves = {i: k for k, i in x.criadas.items()}
    s = next((s for s in edificio.soldas_metalicas if s.id == solda.id), None)
    a, *outras = [nome_na_ligacao(x, chaves.get(i, i)) for i in (s.ids if s is not None else solda.par)]
    return [(a, b) for b in outras]


def tem_propria(edificio, x: lm.LigacaoMetalica, parametros: dict, solda: SoldaVista) -> bool:
    """MET.36d: a solda não segue a perna das outras da ligação."""
    return lm.PROPRIAS in lm.valendo(x.tipo, parametros) and not lm.pernas_proprias(parametros).keys().isdisjoint(_pares(edificio, x, solda))


def sem_a_propria(edificio, x: lm.LigacaoMetalica, parametros: dict, solda: SoldaVista) -> dict:
    fora = _pares(edificio, x, solda)
    return {**parametros, lm.PROPRIAS: lm.texto_das_proprias({k: v for k, v in lm.pernas_proprias(parametros).items() if k not in fora})}


def com_perna(edificio, x: lm.LigacaoMetalica, parametros: dict, solda: SoldaVista, valor: float | None, so_esta: bool = False) -> dict:
    """Os parâmetros da macro com a perna nova; None volta à automática. `so_esta`, ou a que já tem perna própria: as outras ficam como estão, e None a
    faz seguir as outras outra vez."""
    if so_esta or tem_propria(edificio, x, parametros, solda):
        novos = sem_a_propria(edificio, x, parametros, solda)
        if valor is None:
            return novos
        conferir(valor)
        return {**novos, lm.PROPRIAS: lm.texto_das_proprias({**lm.pernas_proprias(novos), **dict.fromkeys(_pares(edificio, x, solda), float(valor))})}
    chave, _outras = quem_manda(edificio, x, solda, parametros)
    if not chave:
        raise lm.LigacaoInvalida("a macro escolhe a perna desta solda")
    if valor is not None:
        conferir(valor)
    return {**parametros, chave: valor}


def alterar_solta(edificio, solda: SoldaVista, valor: float | None):
    """A diferença que muda a perna da solda feita à mão; None volta à mínima da norma."""
    if valor is not None:
        conferir(valor)
    return cm.alterar(edificio, solda.id, perna=float(valor or 0.0))


def conferir(valor: float) -> None:
    if not MENOR <= valor <= MAIOR:
        raise lm.LigacaoInvalida(f"a perna do filete vai de {MENOR:.0f} a {MAIOR:.0f} mm")

