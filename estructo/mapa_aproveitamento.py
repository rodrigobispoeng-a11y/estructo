"""R.12 (Eng. Rodrigo, 24/12/2026: otimizar a apresentação dos resultados): a planta e o 3D coloridos pelo aproveitamento ou
pela situação do último processamento. Só lê o que as páginas dos Relatórios já mostram; nada é recalculado aqui.

Pilar: cada lance tem a cor dele; na planta, a do lance que chega ao pavimento (o pior, se o pavimento se repete) ou, onde o
pilar nasce, a do primeiro lance. Laje e os grupos sem uma razão solicitação/resistência no relatório ficam «Sem
aproveitamento»: As,nec/As,ef perto de 100 % é armadura bem escolhida, não elemento no limite.

MET.25e: o critério «Soldas», se há soldas verificadas, desenha no 3D os cordões na cor da verificação de cada um, com o resto em vulto;
na planta, cada peça fica com a cor da pior solda dela.

Perfil de aço (Eng. Rodrigo, 25/12/2026): só verde, passa, ou vermelho, não passa; as faixas de porcentagem ficam para o concreto."""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo import relatorios_resultados as rr
from estructo import resultados_grupos as rgp

APROVEITAMENTO, SITUACAO, SOLDAS = "aproveitamento", "situacao", "soldas"
LOTE, FASE = "lote", "fase"                         # AS.8b: as peças de aço, por `aplicacoes.cores_aco`, sem processamento
LOTES = (LOTE, FASE)
CRITERIOS = ((APROVEITAMENTO, "Aproveitamento"), (SITUACAO, "Situação"))
SEM_INDICE = "sem_indice"
ACIMA = "acima"
PASSA = "passa"
FAIXAS = ((0.50, "ate_50"), (0.70, "ate_70"), (0.90, "ate_90"), (1.0 + 1e-9, "ate_100"))   # 70 % e 100 %: `cor_da_fracao`


@dataclass(frozen=True)
class Classe:
    chave: str
    rotulo: str
    cor: str


_R = rr.ROTULO_SITUACAO                   # os mesmos nomes dos Relatórios
SEM_DIMENSIONAMENTO = Classe(rgp.SEM_DIMENSIONAMENTO, _R[rgp.SEM_DIMENSIONAMENTO], "#8E5CC9")
CLASSES = {
    APROVEITAMENTO: (Classe("ate_50", "Até 50 %", "#9AD6A6"), Classe("ate_70", "50 a 70 %", "#3E9F52"),
                     Classe("ate_90", "70 a 90 %", "#F4CE3E"), Classe("ate_100", "90 a 100 %", "#EE8A1D"),
                     Classe(ACIMA, f"Acima de 100 % ou {_R[rgp.NAO_ATENDE].lower()}", "#D32F2F"), SEM_DIMENSIONAMENTO,
                     Classe(SEM_INDICE, "Sem aproveitamento", "#A3ACB5")),
    SITUACAO: (Classe(rgp.ATENDE, _R[rgp.ATENDE], "#3E9F52"), Classe(rgp.COM_AVISOS, _R[rgp.COM_AVISOS], "#F4B62E"),
               Classe(rgp.NAO_ATENDE, _R[rgp.NAO_ATENDE], "#D32F2F"), SEM_DIMENSIONAMENTO),
}
ACO_PASSA = Classe(PASSA, "Perfil de aço que passa", "#3E9F52")
SEM_ESFORCO = "sem_esforco"
# da que pede atenção para a que não pede: numa peça, vale a primeira
CLASSES[SOLDAS] = (Classe(ACIMA, "Não passa", "#D32F2F"), Classe(rgp.SEM_DIMENSIONAMENTO, "Não verificada", SEM_DIMENSIONAMENTO.cor),
                   Classe(PASSA, "Passa", ACO_PASSA.cor), Classe(SEM_ESFORCO, "Sem esforço", "#7B8794"))
SO_DE_ACO = (Classe(PASSA, "Passa", ACO_PASSA.cor), Classe(ACIMA, "Não passa", "#D32F2F"), SEM_DIMENSIONAMENTO)
DESLIGADAS = {APROVEITAMENTO: frozenset({SEM_INDICE}), SITUACAO: frozenset(), SOLDAS: frozenset(), LOTE: frozenset(), FASE: frozenset()}       # ao abrir o mapa


@dataclass(frozen=True)
class Nota:
    situacao: str
    fracao: float | None = None
    aco: bool = False                         # perfil de aço


def classe(nota: Nota, criterio: str) -> str:
    """A chave da classe da nota no critério. Quem não atende por outra verificação é vermelho com qualquer fração."""
    if criterio == SITUACAO or nota.situacao in (rgp.SEM_DIMENSIONAMENTO, SEM_ESFORCO):
        return nota.situacao
    if nota.situacao == rgp.NAO_ATENDE:
        return ACIMA
    if nota.aco:
        return PASSA
    if nota.fracao is None:
        return SEM_INDICE
    return next((chave for limite, chave in FAIXAS if nota.fracao <= limite), ACIMA)


def pior(notas) -> Nota:
    """A pior situação e a maior fração entre as notas."""
    notas = list(notas)
    return Nota(rgp.pior(*(n.situacao for n in notas)), max((n.fracao for n in notas if n.fracao is not None), default=None),
                bool(notas) and all(n.aco for n in notas))


@dataclass(frozen=True)
class Solda:
    """MET.25e: a solda de uma peça secundária na principal."""
    pecas: tuple[str, str]
    linhas: tuple
    perna: float
    nota: Nota


@dataclass
class Mapa:
    elementos: dict[str, Nota] = field(default_factory=dict)                   # todos, menos os pilares com lances
    pilares: dict[str, list[tuple[str, str, Nota]]] = field(default_factory=dict)      # id → (planta, ocorrência ou «», nota)

    soldas: dict[str, Solda] = field(default_factory=dict)                     # chave dela no 3D → solda

    def criterios(self) -> tuple[tuple[str, str], ...]:
        return (*CRITERIOS, (SOLDAS, "Soldas")) if self.soldas else CRITERIOS

    def das_soldas(self) -> dict[str, Nota]:
        """Chave da solda no 3D → nota."""
        return {k: s.nota for k, s in self.soldas.items()}

    def pecas_soldadas(self) -> dict[str, Nota]:
        """Peça → a nota da pior solda dela."""
        ordem = [c.chave for c in CLASSES[SOLDAS]]
        saida: dict[str, Nota] = {}
        for s in self.soldas.values():
            for i in s.pecas:
                saida[i] = min((s.nota, saida.get(i, s.nota)), key=lambda n: ordem.index(classe(n, SOLDAS)))
        return saida

    def classes(self, criterio: str) -> tuple[Classe, ...]:
        """As linhas da legenda: no edifício só de aço, passa e não passa; com concreto e aço, as faixas e mais a do aço."""
        if criterio in (SITUACAO, SOLDAS):
            return CLASSES[criterio]
        aco = {n.aco for n in self.elementos.values()} | {n.aco for lances in self.pilares.values() for _p, _o, n in lances}
        if aco == {True}:
            return SO_DE_ACO
        return (ACO_PASSA, *CLASSES[criterio]) if True in aco else CLASSES[criterio]

    def da_planta(self, pavimento_id: str) -> dict[str, Nota]:
        """id do elemento → nota na planta do pavimento."""
        saida = dict(self.elementos)
        for ident, lances in self.pilares.items():
            aqui = [n for planta, _oc, n in lances if planta == pavimento_id]
            saida[ident] = pior(aqui) if aqui else lances[0][2]
        return saida

    def das_pecas(self, edificio) -> dict[str, Nota]:
        """Chave da vista 3D (`cena3d`: elemento ou «elemento@planta#ocorrência») → nota."""
        from estructo.cena3d import SEPARADOR_PECA
        saida = dict(self.elementos)
        indices: dict[str, list[int]] = {}
        for i in edificio.instancias():
            indices.setdefault(i.pavimento_id, []).append(i.indice)
        for ident, lances in self.pilares.items():
            for planta, oc, nota in lances:
                # o lance sem número é o único daquele pilar no pavimento, em qualquer ocorrência dele
                for k in [int(oc)] if oc else indices.get(planta, ()):
                    saida[f"{ident}{SEPARADOR_PECA}{planta}#{k}"] = nota
        return saida


def _lances(ctx, el) -> list[tuple[str, str, Nota]]:
    p = ctx.pilar(el.elemento_id)
    if p is None or not p.lances:
        return []
    lidos = ctx.lances(el.elemento_id)
    # o que falhou num lance é só dele; o aviso ou erro do pilar inteiro vale para os lances que passam
    falhas = sum(1 for la in lidos if la.situacao != rgp.ATENDE)
    if not falhas:
        geral = el.situacao
    else:
        geral = rgp.COM_AVISOS if len(el.motivos) > falhas else rgp.ATENDE
    saida = []
    for la, proc in zip(lidos, sorted(p.lances, key=lambda x: x.cota_base)):          # a ordem de `lances_do_pilar`
        planta, _, oc = proc.lance_id.partition("#")
        saida.append((planta, oc, Nota(rgp.pior(geral, la.situacao), la.aproveitamento)))
    return saida


def montar(ctx) -> Mapa:
    """O mapa do `Contexto` dos relatórios: a mesma situação e o mesmo aproveitamento das páginas."""
    mapa = Mapa()
    for g in ctx.grupos:
        for el in g.elementos:
            fracao = None
            if g.chave == rgp.PILARES:
                lances = _lances(ctx, el)
                if lances:
                    mapa.pilares[el.elemento_id] = lances
                    continue
            elif g.chave == rgp.VIGAS:
                r = ctx.resumo_viga(el.elemento_id)
                if r is not None and not r.erro:
                    fracao = max((v for v in (r.vsd_vrd2_max, r.torcao_max, r.flecha_rel_max) if v is not None), default=None)
            elif g.chave in (rgp.SAPATAS, rgp.BLOCOS):
                fracao = rr._fracao(el, 4 if g.chave == rgp.SAPATAS else 5)
            mapa.elementos[el.elemento_id] = Nota(el.situacao, fracao)
    metalicas = getattr(getattr(ctx, "resultado", None), "metalicas", None)
    _perfis_de_aco(mapa, metalicas)
    _soldas(mapa, metalicas)
    return mapa


def _soldas(mapa: Mapa, metalicas) -> None:
    from estructo.aplicacoes import soldas_do_modelo as sm
    situacao = {sm.ATENDE: rgp.ATENDE, sm.NAO_ATENDE: rgp.NAO_ATENDE, sm.SEM_CONTA: rgp.SEM_DIMENSIONAMENTO, sm.SEM_ESFORCO: SEM_ESFORCO}
    for s in getattr(metalicas, "soldas", ()):
        if s.linhas:
            mapa.soldas[f"{s.solda_id}:{s.pecas[1]}"] = Solda(s.pecas, s.linhas, s.perna, Nota(situacao[s.situacao], s.aproveitamento, aco=True))


def _perfis_de_aco(mapa: Mapa, metalicas) -> None:
    """MET.21b: a verificação que governa em cada peça; o pilar por lance, a viga e a barra pelo pior trecho."""
    por_elemento: dict[str, list] = {}
    por_lance: dict[tuple, list] = {}
    for p in getattr(metalicas, "perfis", ()):
        nota = Nota(p.situacao, p.aproveitamento, aco=True)
        if p.lances:
            for planta, oc in p.lances:
                por_lance.setdefault((p.elemento_id, planta, str(oc)), []).append(nota)
        else:
            for ident in p.banzos or (p.elemento_id,):
                por_elemento.setdefault(ident, []).append(nota)
    for ident, notas in por_elemento.items():
        mapa.elementos[ident] = pior(notas)
    for (ident, planta, oc), notas in por_lance.items():
        mapa.pilares.setdefault(ident, []).append((planta, oc, pior(notas)))


def contar(notas, criterio: str) -> dict[str, int]:
    """Classe → nº de elementos (a do perfil de aço que passa só aparece se houver)."""
    saida = {c.chave: 0 for c in CLASSES[criterio]}
    for n in notas:
        c = classe(n, criterio)
        saida[c] = saida.get(c, 0) + 1
    return saida


def cores(notas: dict[str, Nota], criterio: str, desligadas=frozenset()) -> dict[str, str]:
    """Chave → cor (#RRGGBB) dos que estão numa classe ligada."""
    por_classe = {c.chave: c.cor for c in (ACO_PASSA, *CLASSES[criterio]) if c.chave not in desligadas}
    return {k: por_classe[c] for k, n in notas.items() if (c := classe(n, criterio)) in por_classe}
