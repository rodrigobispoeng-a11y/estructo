"""Fatia de pilares (19/11/2026): processamento dos pilares do edifício, do pórtico ao detalhe. Sem Qt; kN, m.

Ordem do Eng. Rodrigo (17/11/2026, a mesma da fatia de vigas): pilar lançado no modelador → esforços do pórtico →
dimensionamento NBR 6118:2023 → armação → detalhe (editável) → verificado → prancha → emissão. Sem 2ª ordem global
nem estabilidade global nesta fase (o γz entra só como já entrava no `pilares_do_modelo.dimensionar`; ver D-418).

Cadeia (cada passo já existe, com os testes de oráculo dele; aqui só se ligam as pontas e se guarda o resultado):
1. `pilares_do_modelo.dimensionar`: pórtico com as cargas (e a transferência das grelhas), casos, combinações do
   projeto e `pilares.dimensionamento.processar_pilares` (lance a lance, U.10b2; uniformização entre lances, D-228);
2. `pilares_do_modelo.armar_dimensionado`: lances, arranjos e posições (U.13b), para a tabela e o detalhe;
3. `pilares_do_modelo.documentos(..., resultados, esforcos)`: o detalhe no modelo DET-PILARES.

O formato de dados segue `docs/fatias/FORMATO-DADOS-ELEMENTO.md` (seção «Pilares»).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.desenho.montagem import chave_natural


@dataclass
class LanceProcessado:
    """Um lance do pilar: a chave do `EsforcoPilar` (id da planta, ou «planta#n» no pavimento tipo), o nível do topo,
    os esforços de ELU que entraram e o resultado (`calculadora.ResultadoPilar`) ou a exceção do dimensionamento."""
    lance_id: str
    nivel: str
    cota_base: float
    cota_topo: float
    b: float
    h: float
    esforcos: list = field(default_factory=list)
    resultado: object = None

    @property
    def erro(self) -> str | None:
        if isinstance(self.resultado, BaseException):
            return str(self.resultado) or type(self.resultado).__name__
        if self.resultado is None:
            return "sem esforços de ELU"
        return None

    @property
    def ok(self) -> bool:
        return self.erro is None and bool(self.resultado.ok)


@dataclass
class PilarProcessado:
    pilar_id: str
    nome: str
    lances: list[LanceProcessado] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return bool(self.lances) and all(la.ok for la in self.lances)


@dataclass
class ProcessamentoPilares:
    """O pacote do processamento: `resultados` e `esforcos` no formato de `pilares.dimensionamento` (o que a Central,
    o detalhe e a armação leem) e o resumo por pilar."""
    resultados: dict
    esforcos: list
    avisos: list[str]
    pilares: dict[str, PilarProcessado]
    # T.12c (27/11/2026): (snapshot, resultados dos casos, combinações, avisos) do pórtico que deu os esforços, para a
    # comparação com o TQS por caso (só verticais, característicos); None quando o processamento veio de fora
    portico: tuple | None = None

    def ordenados(self) -> list[PilarProcessado]:
        return sorted(self.pilares.values(), key=lambda p: chave_natural(p.nome))


def _lances(edificio, pilar, resultados, esforcos) -> list[LanceProcessado]:
    pavs = {p.id: p for p in edificio.pavimentos}
    por_lance: dict[str, list] = {}
    for e in esforcos:
        if e.pilar == pilar.id:
            por_lance.setdefault(e.lance, []).append(e)
    chaves = {k for (pid, k) in resultados if pid == pilar.id} | set(por_lance)
    saida = []
    for k in chaves:
        pav_id, _, ocorrencia = k.partition("#")
        lc = pilar.lance(pav_id) if hasattr(pilar, "lance") else None
        es = por_lance.get(k, [])
        cotas = [e.cota for e in es]
        pav = pavs.get(pav_id)
        # o nível de um lance é o do topo dele: a planta em que ele está guardado (D-590, como no TQS)
        nivel = pav.nome if pav is not None else pav_id
        if ocorrencia:
            nivel = f"{nivel} #{ocorrencia}"
        if lc is not None and getattr(lc, "poligono", None):
            # D-2401: o lance poligonal reconhecido como retângulo (girado) mostra b × h da seção, não o retângulo
            # envolvente em planta (D-2061, `poligono_equivalente`)
            from estructo.pilares.poligono_equivalente import equivalente
            lc = equivalente(pilar, lc)[1]
        saida.append(LanceProcessado(k, nivel, min(cotas, default=0.0), max(cotas, default=0.0),
                                     getattr(lc, "b", 0.0), getattr(lc, "h", 0.0), es, resultados.get((pilar.id, k))))
    return sorted(saida, key=lambda la: la.cota_base)


def montar(edificio, resultados: dict, esforcos: list, avisos=(), portico=None) -> ProcessamentoPilares:
    """O `ProcessamentoPilares` a partir da saída do `pilares_do_modelo.dimensionar` (resultados, esforços, avisos)."""
    pilares = {}
    for p in edificio.pilares:
        lances = _lances(edificio, p, resultados, esforcos)
        if lances:
            pilares[p.id] = PilarProcessado(p.id, p.nome, lances)
    return ProcessamentoPilares(resultados, list(esforcos), list(avisos), pilares, portico)


def processar(projeto, edificio, processos: int = 1, portico=None, andamento=None) -> ProcessamentoPilares:
    """Dimensionamento › Pilares › Dimensionar: o pórtico do edifício e o dimensionamento de todos os lances.
    `portico` e `andamento`: os de `aplicacoes.pilares_do_modelo.dimensionar` (processamento global)."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    if portico is None:                     # resolvido aqui para ficar guardado (comparação com o TQS, T.12c)
        portico = pm.portico_resolvido(projeto, edificio, "pilares")
    resultados, esforcos, avisos = pm.dimensionar(projeto, edificio, processos=processos, portico=portico,
                                                  andamento=andamento)
    return montar(edificio, resultados, esforcos, avisos, portico)


# --- tabela de resultados (tela «Resultados de pilares») -------------------------------------------------------------
COLUNAS = ("Pilar", "Lance (topo)", "Seção (cm)", "Nd máx", "Mxd máx", "Myd máx", "Armadura", "As (cm²)", "ρ (%)",
           "Estribo", "Aproveitamento", "Situação")


def _cm(v: float) -> str:
    t = f"{v * 100:.1f}"
    return t[:-2] if t.endswith(".0") else t


def _bitola(phi: float) -> str:
    return f"{phi:g}".replace(".", ",")


def linha(pilar: PilarProcessado, la: LanceProcessado) -> tuple:
    """Uma linha da tabela: Nd, Mxd e Myd em kN e kN·m (números; a tela converte para o perfil do projeto), o resto em
    texto. Os momentos são os de cálculo das seções verificadas do lance (1ª ordem, mínimo da 11.3.3.4.3 e 2ª ordem
    local), no sistema da seção."""
    secao = f"{_cm(la.b)} × {_cm(la.h)}"
    if la.erro is not None:
        return (pilar.nome, la.nivel, secao, None, None, None, "", "", "", "", "", f"Erro: {la.erro}")
    from estructo import unidades as un
    r = la.resultado
    vs = r.escolha.resultado.verificadas
    nd = max(v.secao.n for v in vs)
    mx = max(abs(v.secao.mx) for v in vs)
    my = max(abs(v.secao.my) for v in vs)
    arr = r.escolha.arranjo
    canto = getattr(arr, "bitola_canto_mm", None)
    armadura = f"{arr.n_barras} ø{_bitola(arr.bitola_mm)}" + (f" (cantos ø{_bitola(canto)})" if canto else "")
    t = r.transversal
    estribo = f"ø{_bitola(t.phi_t)} c/{t.s / 10:g}" if t is not None and t.phi_t is not None else ""
    aprov = max(v.aproveitamento for v in vs)
    situacao = "OK" if r.ok else "Não atende: " + "; ".join(r.pendencias or ["verificação"])
    return (pilar.nome, la.nivel, secao, float(nd), float(mx), float(my), armadura,
            un.formatar_numero(arr.area * 1e4, 2), un.formatar_numero(r.taxa * 100, 2), estribo, un.formatar_numero(aprov, 2), situacao)


def linhas(proc: ProcessamentoPilares) -> list[tuple]:
    return [linha(p, la) for p in proc.ordenados() for la in p.lances]


__all__ = ["COLUNAS", "LanceProcessado", "PilarProcessado", "ProcessamentoPilares", "linha", "linhas", "montar",
           "processar"]
