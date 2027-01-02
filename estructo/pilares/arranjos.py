"""Catálogo de arranjos de armadura longitudinal e busca do arranjo de menor peso no lance (U.10b; D-228).

Primeira parte: seção retangular com armadura simétrica, mesma bitola em todas as barras, barras distribuídas por
igual em cada face com uma em cada canto (18.4.2.2). Um arranjo passa quando:
- o detalhamento passa em todas as verificações do U.10a (`verificacao.verificar_arranjo`, com As,mín da 17.3.5.3.1
  pelo maior Nd do lance);
- todas as seções de verificação do lance do U.9c (topo, base, intermediária, máximo de 1ª ordem e envoltória
  mínima) têm aproveitamento ≤ 1 com N constante (D-224).

Menor peso = menor área de aço (o comprimento é o mesmo no lance); empate fica com menos barras e, depois, com a
bitola maior. A uniformização entre lances vizinhos e as bitolas do escritório são critérios da D-228 (aberta):
aqui só a lista de bitolas é parâmetro, com as barras CA-50 da NBR 7480 a partir de 10 mm como padrão (18.4.2.1 pede
φ ≥ 10 mm; o φ ≤ bmín/8 elimina as grossas na verificação). Empate de área: menos barras, depois bitola maior e,
por fim, mais barras na face mais longa. Bitolas mistas (cantos maiores, U.10b2b) com o critério
`pilares_bitolas_mistas_saltos`. A emenda por traspasse em cada lance é o padrão (17.3.5.3.2 com 2·As). L, U, vazadas e pilar-parede ficam para as próximas partes do U.10b.
Unidades: m, mm nas bitolas, kN e kN·m.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.desenho.ferros import BITOLAS as _BITOLAS_NBR7480
from estructo.unidades import mm_para_m

BITOLAS_PADRAO = tuple(b for b in _BITOLAS_NBR7480["50A"] if b >= 10.0)   # 18.4.2.1: φ ≥ 10 mm


@dataclass(frozen=True)
class ArranjoRetangular:
    """`nx` barras em cada face paralela a x (as de y = ±h/2) e `ny` em cada face paralela a y, cantos incluídos.

    `bitola_canto_mm` (U.10b2b): as 4 barras de canto com bitola maior que a das intermediárias (`bitola_mm`);
    None = todas iguais. Cada barra encosta no estribo: eixo a c + φt + φ/2 da face, com o φ dela."""
    nx: int
    ny: int
    bitola_mm: float
    bitola_canto_mm: float | None = None

    @property
    def n_barras(self) -> int:
        return 2 * self.nx + 2 * (self.ny - 2)

    @property
    def phi_canto(self) -> float:
        return self.bitola_mm if self.bitola_canto_mm is None else self.bitola_canto_mm

    @property
    def bitola_max_mm(self) -> float:
        return max(self.bitola_mm, self.phi_canto)

    @property
    def bitola_min_mm(self) -> float:
        return min(self.bitola_mm, self.phi_canto)

    @property
    def area(self) -> float:
        a = lambda phi: math.pi * mm_para_m(phi) ** 2 / 4.0          # noqa: E731
        return 4 * a(self.phi_canto) + (self.n_barras - 4) * a(self.bitola_mm)

    def descricao(self) -> str:
        def txt(phi):
            return f"{phi:g}".replace(".", ",")
        faces = f"{self.nx} por face em x, {self.ny} por face em y"
        if self.bitola_canto_mm is None:
            return f"{self.n_barras} φ {txt(self.bitola_mm)} ({faces})"
        return (f"4 φ {txt(self.bitola_canto_mm)} nos cantos + {self.n_barras - 4} φ {txt(self.bitola_mm)} "
                f"({faces})")

    def barras(self, b: float, h: float, *, cobrimento: float, estribo_mm: float, aco=None):
        """Barras na seção b (em x) × h (em y) centrada na origem: eixo a c + φt + φ/2 das faces, cada uma com o seu φ;
        as intermediárias de cada face ficam igualmente espaçadas entre os eixos dos cantos."""
        from estructo.concreto.secao import Aco, Barra

        def recuo(phi):
            return cobrimento + mm_para_m(estribo_mm) + mm_para_m(phi) / 2.0

        dc, di = recuo(self.phi_canto), recuo(self.bitola_mm)
        ax, ay = b / 2.0 - dc, h / 2.0 - dc
        if ax <= 0.0 or ay <= 0.0:
            raise ValueError("a seção não comporta o cobrimento, o estribo e a barra")
        xs, ys = np.linspace(-ax, ax, self.nx), np.linspace(-ay, ay, self.ny)
        cantos = [(float(x), float(y), self.phi_canto) for y in (-ay, ay) for x in (-ax, ax)]
        meio_x = [(float(x), y, self.bitola_mm) for y in (-(h / 2.0 - di), h / 2.0 - di) for x in xs[1:-1]]
        meio_y = [(x, float(y), self.bitola_mm) for x in (-(b / 2.0 - di), b / 2.0 - di) for y in ys[1:-1]]
        kw = {"aco": Aco() if aco is None else aco}      # um aço só para todas as barras (PG.70)
        return [Barra(x, y, phi, **kw) for x, y, phi in cantos + meio_x + meio_y]


def catalogo_retangular(b: float, h: float, *, bitolas=BITOLAS_PADRAO, cobrimento: float = 0.03,
                        estribo_mm: float = 5.0, dmax_agregado_mm: float = 19.0,
                        saltos_canto: int = 0) -> list[ArranjoRetangular]:
    """Arranjos que cabem com o espaçamento livre mínimo da 18.4.2.2 (máx(20 mm, φ, 1,2·dmáx)), em ordem de peso.

    `saltos_canto` (U.10b2b, critério `pilares_bitolas_mistas_saltos`): também arranjos com os cantos até essa
    quantidade de bitolas da lista acima das intermediárias (só com intermediárias, nx > 2 ou ny > 2). O número de
    barras por face desses arranjos sai com o passo da bitola maior (CONSERVADOR; o espaçamento real é conferido no
    U.10a). Empate de área fica com o arranjo de bitola única."""
    lista = sorted(bitolas)
    out = []
    for i, phi in enumerate(lista):
        for phi_c in [None] + lista[i + 1:i + 1 + max(saltos_canto, 0)]:
            phi_max = phi if phi_c is None else phi_c
            d = cobrimento + mm_para_m(estribo_mm) + mm_para_m(phi_max) / 2.0
            livre = mm_para_m(max(20.0, phi_max, 1.2 * dmax_agregado_mm))
            vx, vy = b - 2.0 * d, h - 2.0 * d
            if vx <= 0.0 or vy <= 0.0:
                continue
            nmx = math.floor(vx / (livre + mm_para_m(phi_max)) + 1e-9) + 1
            nmy = math.floor(vy / (livre + mm_para_m(phi_max)) + 1e-9) + 1
            out += [ArranjoRetangular(nx, ny, phi, phi_c) for nx in range(2, nmx + 1) for ny in range(2, nmy + 1)
                    if phi_c is None or nx > 2 or ny > 2]
    longa_x = b >= h
    return sorted(out, key=lambda a: (round(a.area, 12), a.n_barras, a.bitola_canto_mm is not None,
                                      -a.bitola_max_mm, -(a.nx if longa_x else a.ny)))


@dataclass(frozen=True)
class Escolha:
    arranjo: ArranjoRetangular
    secao: object                    # SecaoConcreto com as barras do arranjo
    resultado: object                # secoes_lance.ResultadoLance
    recusados: tuple[tuple[ArranjoRetangular, str], ...]   # mais leves que o escolhido, com a razão
    # R.2 (28/11/2026, passo a passo no relatório do lance): as `verificacao.Verificacao` do detalhamento do arranjo
    # escolhido (17.3.5.3, 18.4.2), as mesmas que o aceitaram
    detalhamento: tuple = ()


def secao_sem_torcao(secao, asl_ue: float, lados: tuple[float, float]):
    """Seção para as solicitações normais com a armadura longitudinal de torção descontada (17.7.1.2, U.10b2a).

    A Asl/ue (m²/m, já com a mínima da 17.5.1.2) é repartida pelas barras com área constante por trecho Δu do contorno
    de Ae (17.5.1.6), de lados `lados` = (lx, ly) em x e em y (ue = 2·(lx + ly)). As barras, em volta do centroide
    delas, são levadas a esse retângulo (escala ao longo de x e ao longo de y), e Δu de cada barra é a metade das
    distâncias às duas vizinhas nele. A área descontada é (Asl/ue)·Δu; a barra fica com a bitola equivalente à área
    que sobra (o concreto deslocado fica um pouco menor que o real: desprezível, D-239). O desconto vale em todas as
    barras, também nas comprimidas (sem a redução da 17.7.1.3: CONSERVADOR, D-239). Barra consumida: ValueError.
    Seção retangular com barras nas quatro faces (U.10b1)."""
    if asl_ue <= 0.0:
        return secao
    barras = list(secao.barras)
    xc = sum(b.x for b in barras) / len(barras)
    yc = sum(b.y for b in barras) / len(barras)
    ax = max(abs(b.x - xc) for b in barras)
    ay = max(abs(b.y - yc) for b in barras)
    if ax <= 0.0 or ay <= 0.0:
        raise ValueError("desconto da torção só com barras nas quatro faces")
    sx, sy = lados[0] / (2.0 * ax), lados[1] / (2.0 * ay)
    ordem = sorted(range(len(barras)), key=lambda i: math.atan2(barras[i].y - yc, barras[i].x - xc))
    pts = [((barras[i].x - xc) * sx, (barras[i].y - yc) * sy) for i in ordem]
    n = len(pts)
    seg = [math.dist(pts[k], pts[(k + 1) % n]) for k in range(n)]
    novas = [None] * n
    for k, i in enumerate(ordem):
        du = (seg[k - 1] + seg[k]) / 2.0
        resta = barras[i].area - asl_ue * du
        phi = math.sqrt(4.0 * max(resta, 0.0) / math.pi) * 1000.0
        if phi < 3.0:
            raise ValueError(f"a torção consome a barra em ({barras[i].x:.3f}; {barras[i].y:.3f}) (17.7.1.2)")
        novas[i] = replace(barras[i], bitola_mm=phi)
    return replace(secao, barras=novas)


class SemArranjo(ValueError):
    """Nenhum arranjo do catálogo passa (a razão do mais pesado vai na mensagem)."""


def _primeira_falha_de_secao(secao, secoes, memo: dict | None = None) -> str | None:
    """Razão da primeira seção do lance que não passa, ou None; uma varredura por N e parada na primeira falha.
    `memo` (desempenho): guarda o aproveitamento de cada seção calculada, por id, para o `_verificar_grupos` não
    refazer a conta do arranjo que passou."""
    from collections import defaultdict

    from estructo.concreto.secao.elu import aproveitamentos_em_ordem
    from estructo.pilares.tracao import secao_resistente

    grupos = defaultdict(list)
    for s in secoes:
        grupos[s.n, getattr(s, "fator_as", 1.0)].append(s)
    resistente = {f: secao_resistente(secao, f) for f in {f for _n, f in grupos}}          # D-3131
    for (n, f), ss in grupos.items():
        # PG.18: um a um, parando na primeira falha (os momentos seguintes do mesmo N não são calculados)
        for s, u in zip(ss, aproveitamentos_em_ordem(resistente[f], n, [(s.mx, s.my) for s in ss])):
            if memo is not None:            # chave id(s): vale porque cada SecaoLance cai num só grupo (um sf)
                memo[id(s)] = u
            if u > 1.0 + 1e-9:
                nome = {"intermediaria": "intermediária", "max_1a_ordem": "máximo de 1ª ordem",
                        "envoltoria_minima": "envoltória mínima"}.get(s.estacao, s.estacao)
                return f"{nome} ({s.combinacao}): aproveitamento {u:.3f} > 1".replace(f"{u:.3f}", f"{u:.3f}".replace(".", ","))
    return None


_AVALIADOS: dict = {}          # PG.22: {impressão dos argumentos de `menor_arranjo`: {arranjo recusado: motivo}}
#                                VI.10d7: e {arranjo que passou nas seções: aproveitamentos delas, na ordem}
_AVALIADOS_MAX = 2048          # VI.10d7: era 64; a uniformização refaz os lances do pilar depois de TODOS os lances do
#                                edifício (OBRA-4: ~1300 buscas antes dela), e a memória já os tinha esquecido. Cada
#                                chamada guarda só textos e números (~50 kB na busca de um pilar-parede).


def _avaliados(*args) -> dict | None:
    """O dicionário dos arranjos já recusados com estes argumentos (pela impressão exata do pickle), ou None quando
    algum não se deixa imprimir. Guarda as últimas `_AVALIADOS_MAX` chamadas diferentes."""
    import hashlib
    import pickle
    try:
        chave = hashlib.sha256(pickle.dumps(args, protocol=5)).digest()
    except Exception:          # noqa: BLE001 — argumento sem pickle: sem guardar, como antes
        return None
    d = _AVALIADOS.pop(chave, None)
    if d is None:
        d = {}
        while len(_AVALIADOS) >= _AVALIADOS_MAX:
            _AVALIADOS.pop(next(iter(_AVALIADOS)))
    _AVALIADOS[chave] = d
    return d


def _preparar(lance, esforcos, rotacao, metodo, bitolas, cobrimento, estribo_mm, dmax_agregado_mm, emenda_traspasse,
              fator_vertice, torcao, gama_n, saltos_canto, kw_lance, taxa_maxima=0.08, aco=None,
              espacamento_maximo_mm=400.0):
    """(catálogo, seções do lance ou None, avaliar) do `menor_arranjo` com estes argumentos (G2, 12/12/2026: separado
    para um processo ajudante refazer a MESMA avaliação de um arranjo só com os argumentos, `ajuda_arranjos`).
    `seções` None: a 2ª ordem depende da armadura e é refeita por arranjo (N-M-1/r ou lance esbelto, D-1842)."""
    from estructo.pilares.obliqua import METODO_NM1R
    from estructo.pilares.pilar_padrao import ForaDoDominio
    from estructo.pilares.secoes_lance import (
        _retangulo_simetrico,
    )
    from estructo.pilares.verificacao import verificar_arranjo

    if not _retangulo_simetrico(replace(lance.secao, barras=[]))[0]:
        raise ValueError("a busca do U.10b1 é só para seção retangular centrada (outras no U.10b2)")
    ext = lance.secao.extremos()
    b, h = float(ext[:, 0].max() - ext[:, 0].min()), float(ext[:, 1].max() - ext[:, 1].min())

    def com(arr):
        s = replace(lance.secao, barras=arr.barras(b, h, cobrimento=cobrimento, estribo_mm=estribo_mm, aco=aco))
        return s, replace(lance, secao=s)

    cat = catalogo_retangular(b, h, bitolas=bitolas, cobrimento=cobrimento, estribo_mm=estribo_mm,
                              dmax_agregado_mm=dmax_agregado_mm, saltos_canto=saltos_canto)
    if not cat:
        raise SemArranjo("nenhum arranjo cabe na seção")
    secoes = None
    _, la0 = com(cat[0])
    # Md,tot não depende da armadura, salvo pelo N-M-1/r ou pelo método geral do lance com λ > 90 (D-1842)
    from estructo.pilares.secoes_lance import esbelto
    if metodo != METODO_NM1R and not any(esbelto(la0.da_combinacao(m)) for m in {e.do_lance for e in esforcos}):
        secoes = _secoes_gama_n(la0, esforcos, rotacao, metodo, gama_n, kw_lance)
    nd = max((s.n for s in secoes), default=0.0) if secoes is not None else None
    def avaliar(arr, previa=None, aproveitamentos=None, secoes_guardadas=None):
        """("recusa", motivo) ou ("passa", seção armada, ResultadoLance, verificações do detalhamento, aproveitamentos)
        do arranjo, sem os filtros `aceita` e `aceita_secao`: depende só dos argumentos da chamada (PG.22). VI.10d7: com
        `previa` (a do filtro das faixas), ("faixa", motivo) quando ela recusa o arranjo antes da verificação das seções;
        esse resultado depende do filtro e não é guardado. `aproveitamentos`: os de uma avaliação anterior que passou,
        com os mesmos argumentos (na ordem das seções dos grupos): entram no lugar da verificação das seções.
        `secoes_guardadas` (PG.37): (seções, Nd) da avaliação anterior que passou, com os mesmos argumentos, no lugar
        de refazer a 2ª ordem que depende da armadura (o método geral do lance esbelto)."""
        sec, la = com(arr)
        if secoes_guardadas is not None:
            ss, nd_arr = secoes_guardadas
        elif secoes is None or metodo == METODO_NM1R:
            try:
                ss = _secoes_gama_n(la, esforcos, rotacao, metodo, gama_n, kw_lance)
            except ForaDoDominio as erro:        # o N-M-1/r recusa esta armadura
                return "recusa", f"2ª ordem: {erro}"
            nd_arr = max((s.n for s in ss), default=0.0)
        else:
            ss, nd_arr = secoes, nd
        det = verificar_arranjo(sec, [("Nd", nd_arr, 0.0, 0.0)], dmax_agregado_mm=dmax_agregado_mm,
                                emenda_traspasse=emenda_traspasse, cobrimento=cobrimento, estribo_mm=estribo_mm,
                                aproveitamento=False, fator_vertice=fator_vertice, taxa_maxima=taxa_maxima,
                                espacamento_maximo_mm=espacamento_maximo_mm)
        falha = next((v for v in det if not v.ok), None)
        if falha is not None:
            return "recusa", f"{falha.item}: {falha.porque}"
        try:
            grupos = _grupos_torcao(sec, ss, torcao)
        except ValueError as erro:
            return "recusa", str(erro)
        if torcao:
            # As,mín das solicitações normais também sem a Asl de torção (17.7.1.2; CONSERVADOR, D-239)
            as_min = next(v for v in det if v.item == "17.3.5.3.1")
            curta = next((sf for sf, _ in grupos if sf.area_aco < as_min.limite - 1e-12), None)
            if curta is not None:
                as_t, as_m = (f"{v * 1e4:.2f}".replace(".", ",") for v in (curta.area_aco, as_min.limite))
                return "recusa", f"17.3.5.3.1: As sem a Asl de torção = {as_t} cm² < As,mín = {as_m} cm² (17.7.1.2)"
        if previa is not None and (motivo := previa(sec)) is not None:
            return "faixa", motivo
        memo: dict = {}
        ordem = [x for _sf, g in grupos for x in g]
        if aproveitamentos is not None:
            memo.update(zip(map(id, ordem), aproveitamentos))
        else:
            razao = next((r for sf, g in grupos if (r := _primeira_falha_de_secao(sf, g, memo)) is not None), None)
            if razao is not None:
                return "recusa", razao + (" (sem a Asl de torção, 17.7.1.2)" if torcao else "")
        return ("passa", sec, _verificar_grupos(grupos, ss, memo), tuple(det), tuple(memo[id(x)] for x in ordem),
                (ss, nd_arr))

    return cat, secoes, avaliar


def menor_arranjo(lance, esforcos, rotacao: float, *, metodo: str, bitolas=BITOLAS_PADRAO, cobrimento: float = 0.03,
                  estribo_mm: float = 5.0, dmax_agregado_mm: float = 19.0, emenda_traspasse: bool = True,
                  fator_vertice: float = 1.25, torcao: dict | None = None, gama_n: float = 1.0,
                  saltos_canto: int = 0, aceita=None, aceita_secao=None, anterior: Escolha | None = None,
                  taxa_maxima: float = 0.08, aco=None, espacamento_maximo_mm: float = 400.0, **kw_lance) -> Escolha:
    """Arranjo de menor peso do catálogo que passa no detalhamento (U.10a) e em todas as seções do lance (U.9c).

    `lance.secao` dá o concreto e o contorno (retângulo b × h centrado, b em x, lidos da própria seção); as barras
    dela são ignoradas. Contorno que não seja esse retângulo é recusado.
    Com o N-M-1/r as seções dependem da armadura e são refeitas por arranjo; com os outros métodos do pilar-padrão
    são calculadas uma vez. `kw_lance` vai para `secoes_lance.analisar_lance_pilar_padrao`.
    `torcao` (U.10b2a): {combinação: (Asl/ue, (lx, ly))}; as seções de cada combinação são verificadas sem a armadura de
    torção (`secao_sem_torcao`, 17.7.1.2), e o resultado da Escolha traz esses aproveitamentos.
    `gama_n` (U.10d, 13.2.3; D-300): as seções do lance são a envoltória de duas leituras, verificadas juntas:
    (a) N e Md,tot finais (já com a 2ª ordem) × γn e (b) a 2ª ordem calculada com os esforços de entrada × γn. A
    leitura (b) governa no N-M-1/r e a (a) na curvatura aproximada; no κ as duas coincidem (CONSERVADOR).
    `aceita` (U.10b2n, uniformização entre lances): função (arranjo) → motivo da recusa ou None; o arranjo recusado
    por ela nem é verificado. `aceita_secao` (U.11b2b2, faixas do pilar-parede): função (seção armada) → motivo ou
    None, chamada por último, só no arranjo que passou em tudo (a verificação das faixas é cara)."""
    from estructo.pilares.obliqua import METODO_NM1R

    args = (lance, esforcos, rotacao, metodo, bitolas, cobrimento, estribo_mm, dmax_agregado_mm, emenda_traspasse,
            fator_vertice, torcao, gama_n, saltos_canto, kw_lance)
    apertado = espacamento_maximo_mm != 400.0                     # D-4539
    if taxa_maxima != 0.08 or aco is not None or apertado:   # D-2065 (fora do padrão: a chave guardada dos outros fica a mesma)
        args = args + (taxa_maxima,)
    if aco is not None or apertado:      # D-2431: o aço das barras do cálculo (kgf/cm² como o TQS)
        args = args + (aco,)
    if apertado:
        args = args + (espacamento_maximo_mm,)
    cat, secoes, avaliar = _preparar(*args)
    recusados = []
    pular = ()
    if anterior is not None and anterior.arranjo in cat:
        # PG.20 (decisão do Eng. Rodrigo, 29/11/2026): nas voltas da torção a Asl descontada só cresce, então os arranjos
        # mais leves que o da volta anterior continuam recusados; ficam com o motivo daquela volta
        k = cat.index(anterior.arranjo)
        pular = cat[:k]
        recusados = [(a, m) for a, m in anterior.recusados if a in pular]
    # PG.22 (29/11/2026): o motivo de cada arranjo já recusado com os mesmos argumentos fica guardado no processo; os
    # lances refeitos pela uniformização entre lances (mesma chamada, só com outro filtro `aceita`) não refazem a
    # conta. Mesmo texto: a mesma função com os mesmos argumentos.
    guardados = _avaliados(*args)
    previa = getattr(aceita_secao, "previa", None)       # VI.10d7 (FiltroFaixas dos pilares-parede)
    trabalho = None
    if guardados is not None and previa is None and secoes is None and metodo != METODO_NM1R:
        # G2 (12/12/2026): os arranjos ainda não avaliados deste lance vão também aos processos sem lance
        # (`ajuda_arranjos`); a escolha continua aqui, na ordem do catálogo
        from estructo.pilares import ajuda_arranjos as aj
        if aj.canal() is not None:
            trabalho = aj.publicar(args, [i for i, a in enumerate(cat) if a not in pular and a not in guardados
                                          and (aceita is None or aceita(a) is None)])
    try:
        return _percorrer(cat, pular, recusados, aceita, aceita_secao, guardados, avaliar, secoes, metodo, previa,
                          trabalho)
    finally:
        if trabalho is not None:
            trabalho.fechar()


def valor_guardado(res, secoes, metodo):
    """O que o PG.22 guarda de um arranjo avaliado (`avaliar`): o motivo da recusa, ou (aproveitamentos, seções do lance
    quando dependem da armadura); None para o que não se guarda (recusa pela prévia das faixas)."""
    from estructo.pilares.obliqua import METODO_NM1R
    if res[0] == "recusa":
        return res[1]
    if res[0] == "passa":
        return (res[4], res[5] if secoes is None and metodo != METODO_NM1R else None)
    return None


def _percorrer(cat, pular, recusados, aceita, aceita_secao, guardados, avaliar, secoes, metodo, previa, trabalho):
    """O laço do `menor_arranjo` pelo catálogo, na ordem; com `trabalho` (G2), o arranjo que um ajudante reservou vem
    dele (o valor do PG.22), e enquanto espera o dono avalia os seguintes ainda livres."""
    def avaliar_no_dono(j):
        try:
            v = valor_guardado(avaliar(cat[j]), secoes, metodo)
        except Exception:          # noqa: BLE001 — o erro aparece de novo se a busca chegar a este arranjo
            return
        if v is not None:
            guardados[cat[j]] = v

    for i, arr in enumerate(cat):
        if arr in pular:
            continue
        if aceita is not None and (motivo := aceita(arr)) is not None:
            recusados.append((arr, motivo))
            continue
        g = guardados.get(arr) if guardados is not None else None
        if g is None and trabalho is not None and not trabalho.reservar(i):
            from estructo.pilares import ajuda_arranjos as aj
            g = aj.esperar(trabalho, i, avaliar_no_dono)       # None: erro no ajudante, o dono avalia
            if g is not None:
                guardados[arr] = g
        if isinstance(g, str):
            res = ("recusa", g)
        else:
            # VI.10d7: o que passou guarda só os aproveitamentos das seções (números); a seção, o resultado e o
            # detalhamento são refeitos com objetos novos, sem a verificação das seções (a parte cara). PG.37: no
            # lance cujas seções dependem da armadura (método geral do lance esbelto), guarda também as seções
            res = avaliar(arr, previa, *g) if g is not None else avaliar(arr, previa)
            if guardados is not None and res[0] in ("recusa", "passa"):
                guardados[arr] = valor_guardado(res, secoes, metodo)
        if res[0] in ("recusa", "faixa"):
            recusados.append((arr, res[1]))
            continue
        _, sec, resultado, det, _u, _ss = res
        if aceita_secao is not None and (motivo := aceita_secao(sec)) is not None:
            recusados.append((arr, motivo))
            continue
        return Escolha(arr, sec, resultado, tuple(recusados), det)
    raise SemArranjo(f"nenhum dos {len(cat)} arranjos passa; o mais pesado: {recusados[-1][1]}")


def _grupos_torcao(sec, secoes, torcao):
    """[(seção para as solicitações normais, seções do lance)] por combinação com torção; as outras com `sec`."""
    if not torcao:
        return [(sec, list(secoes))]
    grupos = {}
    for s in secoes:
        grupos.setdefault(s.combinacao, []).append(s)
    return [(secao_sem_torcao(sec, *torcao[c]) if c in torcao else sec, g) for c, g in grupos.items()]


def _verificar_grupos(grupos, secoes, memo: dict | None = None):
    """`verificar_secoes_lance` por grupo, na ordem original das seções; o grupo que o `_primeira_falha_de_secao`
    já calculou inteiro (`memo`) não é refeito (mesmos valores: a mesma função, com os mesmos argumentos)."""
    from estructo.pilares.secoes_lance import (
        ResultadoLance,
        SecaoVerificada,
        verificar_secoes_lance,
    )

    por_id = {}
    for sf, g in grupos:
        if memo is not None and all(id(x) in memo for x in g):
            for x in g:
                por_id[id(x)] = SecaoVerificada(x, memo[id(x)])
            continue
        for v in verificar_secoes_lance(sf, g).verificadas:
            por_id[id(v.secao)] = v
    return ResultadoLance(tuple(por_id[id(s)] for s in secoes))


def _majorar(secoes, gama_n: float):
    """Seções do lance com N e Md,tot multiplicados por γn (13.2.3, NOTA: esforços solicitantes finais)."""
    if gama_n == 1.0:
        return secoes
    if gama_n < 1.0:
        raise ValueError("γn < 1")
    return tuple(replace(s, n=s.n * gama_n, mx=s.mx * gama_n, my=s.my * gama_n,
                         porque=f"{s.porque}; × γn = {gama_n:.3f} (13.2.3)".replace(f"{gama_n:.3f}",
                                                                                    f"{gama_n:.3f}".replace(".", ",")))
                 for s in secoes)


def _secoes_gama_n(lance, esforcos, rotacao, metodo, gama_n, kw_lance):
    """Seções do lance com o γn (D-300): sem γn, só as do lance; com γn, a envoltória das leituras (a) e (b)."""
    from estructo.pilares.secoes_lance import analisar_lance_pilar_padrao

    ss, _ = analisar_lance_pilar_padrao(lance, esforcos, rotacao, metodo=metodo, verificar=False, **kw_lance)
    if gama_n == 1.0:
        return ss
    g = gama_n
    entrada = [replace(e, N=e.N * g, Mx=e.Mx * g, My=e.My * g, Vx=e.Vx * g, Vy=e.Vy * g, T=e.T * g,
                       n_qp=None if e.n_qp is None else e.n_qp * g)
               for e in esforcos]
    sb, _ = analisar_lance_pilar_padrao(lance, entrada, rotacao, metodo=metodo, verificar=False, **kw_lance)
    gtxt = f"{g:.3f}".replace(".", ",")
    return _majorar(ss, g) + tuple(replace(s, porque=f"{s.porque}; entrada × γn = {gtxt} (13.2.3, D-300)")
                                   for s in sb)


def preferir_bitola_maior(buscar, folga: float, bitolas, aceita=None) -> Escolha:
    """D-2060 (11/12/2026, OBRA-7): entre os arranjos que passam, a MAIOR bitola cuja área fica até `folga` (fração)
    acima da do arranjo de menor peso; com a mesma bitola, o mais leve. É a escolha que o TQS Pilar faz em cada lance
    (LISPIL da OBRA-7, P12: ø16 30 barras = 60,3 cm² no lugar de ø12,5 46 = 56,5, +7 %; ø12,5 44 = 54,0 no lugar de
    ø10 68 = 53,4, recusando ø16 60,3, +13 %; folga de 10 %): menos barras, mais grossas, montagem mais simples, com
    no máximo `folga` de aço a mais. `folga` 0 = só o menor peso (U.10b1).

    `buscar(aceita)` é a busca do lance (`menor_arranjo` ou `menor_arranjo_poligonal` com os argumentos já fixados)
    com o filtro de arranjos dado; `aceita` é o filtro de fora (uniformização entre lances, alojamento), que continua
    valendo. As buscas repetidas reaproveitam as contas já feitas (PG.22): os arranjos filtrados nem são avaliados."""
    esc0 = buscar(aceita)
    if folga <= 0.0:
        return esc0
    a0 = esc0.arranjo
    limite = a0.area * (1.0 + folga) + 1e-12
    for phi in sorted((float(b) for b in bitolas if b > a0.bitola_max_mm + 1e-9), reverse=True):
        def filtro(arr, phi=phi):
            if abs(arr.bitola_max_mm - phi) > 1e-9 or arr.area > limite:
                return f"D-2060: só φ{phi:g} com área até +{folga * 100:g} %"
            return aceita(arr) if aceita is not None else None
        try:
            e = buscar(filtro)
        except SemArranjo:
            continue
        nota = (f"passa, mas fica a bitola maior φ{phi:g} com {e.arranjo.area / a0.area * 100 - 100:.1f} % de área a "
                f"mais (até {folga * 100:g} %, D-2060)").replace(".", ",")
        return replace(e, recusados=esc0.recusados + ((a0, nota),))
    return esc0
