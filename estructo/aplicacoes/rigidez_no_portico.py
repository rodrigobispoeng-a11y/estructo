"""MET.43 (D-4490) e MET.43c (D-4492): a rigidez calculada das ligações de aço contra o que o pórtico usa na ponta da viga, no pé do pilar e na emenda
(MET.43d, D-4493), e a ida dela ao pórtico. Sem Qt.

O modelo tem a ponta engastada, rotulada ou com uma mola. `comparar` classifica cada ponta pela rigidez que a calculadora mediu e pelo vão dela
(NBR 8800:2024, 6.1.2) e diz onde as duas não batem. `levar` só roda quando o usuário pede: a rígida engasta, a rotulada solta (no pilar do pavimento, mola quase nula) e a semirrígida põe a mola
Sj na ponta. Na viga do pavimento ela fica em `Viga.articulacoes`; na barra metálica, em `BarraMetalica.semirrigidas`; no pé do pilar do pavimento, em
`Pilar.semirrigidas`. A da base fica na ponta da barra, em série com as molas da fundação; a da emenda, na ponta
de uma das duas peças só.

A cumeeira fica de fora.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.aco import ligacao_guardada as gd
from estructo.aco import rigidez_ligacao as rl
from estructo.analitico import articulacao as art
from estructo.analitico.pilares_nascendo import sobre_outro_pilar
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import nos_metalicos as nm
from estructo.modelo import pavimento_tipo as pt
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.articulacao_trecho import abscissa, apoios_da_viga
from estructo.modelo.ligacao_calculada import FOLGA_DO_FATOR

ENGASTADA, ROTULADA, SEMIRRIGIDA = "engastada", "rotulada", "semirrígida"
DO_MODELO = {rl.RIGIDA: ENGASTADA, rl.ROTULADA: ROTULADA, rl.SEMIRRIGIDA: SEMIRRIGIDA}       # classe calculada → a ponta que a representa
SEM_MOLA = ("Terça", *bm.PASSAM, *bm.SECUNDARIAS, *bm.DA_ESCADA, bm.NERVURA, bm.REQUADRO)
DE_DUAS = (lgp.EMENDA,)                              # os encontros de duas peças, sem apoio no meio: uma mola só
COM_RIGIDEZ = (*lgp.COM_OPOSTA, lgp.BASE, *DE_DUAS)  # os nós cuja rigidez vai ao pórtico
DEPOIS = "Os esforços mudam: atualize-os e calcule as ligações de novo"
SEM_MOMENTO = "sem momento na ponta não há rigidez a medir"            # ou abaixo do piso com que a calculadora a mede (`ligacao_mef.MOMENTO_MINIMO`)
MOSTRA = 6
QUASE_SOLTA = 0.001                                  # × E·I/L, o piso da mola que faz as vezes de rótula
GIRO_NO_EIXO = 0.1                                   # a parte do giro num eixo global a partir da qual soltá-lo solta a barra


@dataclass(frozen=True)
class NoModelo:
    nome: str                                        # ENGASTADA, ROTULADA ou SEMIRRIGIDA
    k: float = 0.0                                   # kN·m/rad, da mola
    do_apoio: bool = False                           # digitada na base: pode ser a do solo, que a placa rígida não muda


@dataclass(frozen=True)
class Comparada:
    """Uma ponta de viga ou pé de pilar: o que a ligação dela é pelo cálculo e pelo modelo."""
    ligacao: str                                     # id e nome
    nome: str
    onde: str                                        # «V1 com P1»
    peca: str
    lado: str                                        # «inicio» ou «fim» do trecho da viga, ou da barra; «base» no pilar do pavimento
    s: float                                         # m, do apoio no eixo da peça
    vao: float
    modelo: NoModelo
    classe: str = ""                                 # vazia quando não há rigidez a comparar, e `motivo` diz por quê
    sj: float = 0.0                                  # kN·m/rad
    ei: float = 0.0
    motivo: str = ""
    recusa: str = ""                                 # por que ela não pode ir ao pórtico
    rigida: float = rl.LIMITE_RIGIDA                 # × E·I/L, de onde a ligação conta como rígida
    no: str = ""                                     # de `ligacoes_projeto.NOS`
    outra: tuple = ()                                # na emenda, (peça, lado, s) da outra ponta

    def fator(self, k: float) -> float:
        return art.fator_da_mola(k, 1.0, self.ei, self.vao)

    @property
    def diverge(self) -> bool:
        if not self.classe or self.modelo.do_apoio and self.classe == rl.RIGIDA:
            return False
        iguais = DO_MODELO[self.classe] == self.modelo.nome
        if self.classe != rl.SEMIRRIGIDA or not self.modelo.k:
            return not iguais
        # com mola nos dois lados valem os fatores: o cálculo chama de rotulada pela rigidez inicial, e a mola guarda a secante, que pode passar do limite
        return abs(self.fator(self.sj) - self.fator(self.modelo.k)) > FOLGA_DO_FATOR

    @property
    def texto(self) -> str:
        """«semirrígida no cálculo, engastada no modelo»"""
        outra = "com outra mola" if DO_MODELO.get(self.classe) == self.modelo.nome else self.modelo.nome
        return f"{self.classe.lower()} no cálculo, {outra} no modelo"


# --- o que o modelo tem na ponta ----------------------------------------------------------------------------------------
def _criterio(leitura, chave: str) -> float:
    from estructo import criterios as cr
    e = leitura.edificio
    return cr.valor_efetivo(chave, leitura.projeto.criterios, e.norma, edificio=e.id).valor


class _NaViga:
    """A ponta `p` num trecho da viga do pavimento."""
    sem_momento = ""

    def __init__(self, leitura, apoios: list[float], viga, apoio, x: lp.Lugar, p: lp.Ponta) -> None:
        self.apoios = apoios
        s = abscissa(viga.pontos, p.o[:2])
        na_frente = abscissa(viga.pontos, tuple(o + 0.05 * d for o, d in zip(p.o[:2], p.X[:2])))
        self.lado = "inicio" if na_frente > s else "fim"
        self.s = self.apoio(s)
        self.extremo = "inicio" if self.lado == "inicio" and self.s <= self.apoios[0] + 1e-6 else "fim" if self.lado == "fim" and self.s >= self.apoios[-1] - 1e-6 else ""
        self.em_viga = x.no == lgp.VIGA
        self.vale = _criterio(leitura, "articulacao_trecho_viga") >= 0.5
        self.parcial = _criterio(leitura, "portico_engaste_parcial") >= 0.5
        divisor = getattr(apoio, "divisor_torcao", None)
        self.continua = _criterio(leitura, "portico_viga_apoiada_continua") >= 0.5 or bool(divisor and divisor < _criterio(leitura, "portico_divisor_torcao_vigas"))
        presos = [c for q in (viga.excecoes or {}).values() for c in q if c in ("pontos", "articulacoes", "engaste_inicio", "engaste_fim", "fixidez_inicio", "fixidez_fim")]
        self.recusa = "ligue o critério «Articulação em trecho de viga»" if not self.vale else \
            "a viga tem exceção de eixo ou de engaste numa ocorrência do pavimento" if presos else \
            f"a viga está no {viga.grupo_perfil}: desagrupe antes" if viga.grupo_perfil and (self.em_viga or viga.fixidez_inicio or viga.fixidez_fim) else ""

    def apoio(self, s: float) -> float:
        return min(self.apoios, key=lambda a: abs(a - s))

    def da_ponta(self, viga) -> dict | None:
        return next((a for a in viga.articulacoes or () if isinstance(a, dict) and a.get("lado", "inicio") == self.lado and self.apoio(float(a.get("s", 0.0))) == self.s), None)

    def ler(self, viga, ei: float, vao: float) -> NoModelo:
        if self.em_viga and self.extremo and not self.continua and not getattr(viga, f"engaste_{self.extremo}"):
            return NoModelo(ROTULADA)
        a = self.da_ponta(viga) if self.vale else None
        f = art.fatores(a)[0] if a else 1.0
        if a and f < 1.0 and a.get(art.SJ):
            return NoModelo(SEMIRRIGIDA, a[art.SJ])
        if f >= 1.0 and self.extremo and self.parcial and 0.0 < getattr(viga, f"fixidez_{self.extremo}") < 1.0:
            f = getattr(viga, f"fixidez_{self.extremo}")
        if f <= 0.0:
            return NoModelo(ROTULADA)
        return NoModelo(ENGASTADA) if f >= 1.0 else NoModelo(SEMIRRIGIDA, f / (1 - f) * 3 * ei / vao)

    def por(self, viga, c: Comparada) -> None:
        a = self.da_ponta(viga)
        lista = [dict(q) for q in viga.articulacoes or () if q is not a]
        nova = {k: v for k, v in (a or {}).items() if k not in (art.SJ, "flexao")} | {"s": round(self.s, 6), "lado": self.lado}
        solta_no_apoio = self.em_viga and self.extremo and not self.continua and c.classe == rl.ROTULADA            # o normal da viga apoiada em viga
        if c.classe == rl.SEMIRRIGIDA:
            nova |= {"flexao": round(min(c.fator(c.sj), 0.9999), 4), art.SJ: c.sj}
        elif c.classe == rl.ROTULADA and not solta_no_apoio:
            nova["flexao"] = 0.0
        if art.articulada(nova):
            lista.append(nova)
        viga.articulacoes = sorted(lista, key=lambda q: (float(q.get("s", 0.0)), q.get("lado", "inicio") != "fim"))
        if self.extremo:
            setattr(viga, f"fixidez_{self.extremo}", 0.0)
            if self.em_viga:
                setattr(viga, f"engaste_{self.extremo}", c.classe != rl.ROTULADA)


class _NaBarra:
    """A ponta `p` de uma barra metálica."""

    def __init__(self, barra, p: lp.Ponta) -> None:
        X, a, b = (np.array(q, float) for q in (p.X, barra.inicio, barra.fim))
        self.lado = "inicio" if float(X @ (b - a)) > 0 else "fim"
        self.s, self.em_viga = 0.0 if self.lado == "inicio" else bm.desenvolvimento(barra), False
        self.sem_momento = f"a função {barra.funcao} não leva momento à ponta" if barra.funcao in SEM_MOLA else ""
        self.recusa = f"a barra está no {barra.grupo_perfil}: desagrupe antes" if barra.grupo_perfil else ""

    def ler(self, barra, _ei: float, _vao: float) -> NoModelo:
        if getattr(barra, f"articulada_{self.lado}"):
            return NoModelo(ROTULADA)
        m = bm.mola_na_ponta(barra, self.lado)
        return NoModelo(SEMIRRIGIDA, m["sj"]) if m else NoModelo(ENGASTADA)

    def por(self, barra, c: Comparada) -> None:
        livre = getattr(barra, f"articulada_{self.lado}") or bool(barra.semirrigidas.get(self.lado, {}).get("lateral_livre"))
        barra.semirrigidas = {k: m for k, m in barra.semirrigidas.items() if k != self.lado}
        setattr(barra, f"articulada_{self.lado}", c.classe == rl.ROTULADA)
        if c.classe == rl.SEMIRRIGIDA:
            barra.semirrigidas[self.lado] = {"sj": c.sj, "lateral_livre": livre}


def _da_mola(k: float, ei: float, vao: float) -> NoModelo:
    """No pé, a mola fora da faixa da semirrígida é o engaste ou a rótula: guarda-se assim quando o giro de lado tem de continuar como era."""
    r = k * vao / ei
    return NoModelo(ENGASTADA if r >= rl.LIMITE_RIGIDA_BASE else ROTULADA if r <= rl.LIMITE_ROTULADA else SEMIRRIGIDA, k)


class _NoPeDaBarra(_NaBarra):
    """O pé `p` de uma barra metálica, com o vínculo que o nó dele tiver."""

    def __init__(self, edificio, barra, p: lp.Ponta) -> None:
        super().__init__(barra, p)
        ponto = barra.inicio if self.lado == "inicio" else barra.fim
        no = next((n for n in edificio.nos_metalicos if n.presos is not None and math.dist(n.ponto, ponto) <= nm.MESMO_NO), None)
        # a flexão no plano da alma gira em torno da largura da seção; a de lado, em torno da altura
        _x, largura, altura = bm.eixos_locais(barra.inicio, barra.fim, barra.angulo)
        self.solto, self.lado_solto = (no is not None and any(abs(c) > GIRO_NO_EIXO and not preso for c, preso in zip(eixo, no.presos[3:])) for eixo in (largura, altura))
        if self.solto:
            self.recusa = f"o vínculo do nó {no.nome} solta o giro do pé: mude o vínculo antes"

    def ler(self, barra, ei: float, vao: float) -> NoModelo:
        lido = super().ler(barra, ei, vao)
        return NoModelo(ROTULADA) if self.solto else _da_mola(lido.k, ei, vao) if lido.nome == SEMIRRIGIDA else lido

    def por(self, barra, c: Comparada) -> None:
        livre = getattr(barra, f"articulada_{self.lado}") or bool(barra.semirrigidas.get(self.lado, {}).get("lateral_livre"))
        super().por(barra, c)
        if c.classe == rl.RIGIDA and livre:
            barra.semirrigidas[self.lado] = {"sj": c.sj, "lateral_livre": True}
        if self.lado_solto and self.lado in barra.semirrigidas:                  # o nó já solta esse giro: soltá-lo também na barra deixaria o nó sem rigidez
            barra.semirrigidas[self.lado]["lateral_livre"] = False


class _NoPeDoPilar:
    """O pé de um pilar metálico do pavimento, como ele é na ocorrência do primeiro lance."""
    em_viga, lado, s = False, el.BASE_DO_PILAR, 0.0

    def __init__(self, leitura, pilar) -> None:
        edificio = leitura.edificio
        topo = next((t.topo for t in el.trechos_do_pilar(edificio, pilar)), None)
        visto = pt.ler(pilar, topo.pavimento_id, topo.indice) if topo else pilar
        no_solo = not sobre_outro_pilar(edificio, pilar)                         # sobre outro pilar não há apoio, e «Articular a base» não vale no pórtico
        self.articulada = no_solo and bool(visto.base_articulada_portico)
        # com a mola da placa já na barra, a digitada depois é a do solo: as duas estão em série no pórtico, e a placa só se compara com a dela
        self.mola = 0.0 if not no_solo or self.articulada or pilar.semirrigidas else visto.mola_base_rotacao or 0.0
        tirante = visto.trabalho == el.TRABALHO_PILAR[3] and _criterio(leitura, "portico_tirante_articulado") >= 0.5
        self.sem_momento = "o pilar «Só tração (tirante)» é articulado nas duas pontas" if tirante else ""
        self.recusa = "o pilar tem mola de giro digitada na base: apague-a, leve a da placa e, se a digitada for a do solo, digite-a de novo" if self.mola else \
            "o pilar tem «Articular a base» como exceção na ocorrência do pé: tire a exceção antes" if visto is not pilar and visto.base_articulada_portico and self._na_excecao(pilar, topo) else \
            f"o pilar está no {pilar.grupo_perfil}: desagrupe antes" if pilar.grupo_perfil and pilar.base_articulada_portico else ""

    @staticmethod
    def _na_excecao(pilar, topo) -> bool:
        """Também a igual à do tipo: mudar o tipo não a tira."""
        return "base_articulada_portico" in pilar.excecoes.get(pt.chave(topo.pavimento_id, topo.indice), {})

    def ler(self, pilar, ei: float, vao: float) -> NoModelo:
        if self.articulada:
            return NoModelo(ROTULADA)
        if self.mola:
            return replace(_da_mola(self.mola, ei, vao), do_apoio=True)
        m = pilar.semirrigidas.get(el.BASE_DO_PILAR)
        return _da_mola(m["sj"], ei, vao) if m else NoModelo(ENGASTADA)

    def por(self, pilar, c: Comparada) -> None:
        """A rotulada também vai como mola: «Articular a base» soltaria o apoio e tiraria as molas da sondagem, até a vertical."""
        livre = self.articulada or bool(pilar.semirrigidas.get(el.BASE_DO_PILAR, {}).get("lateral_livre"))
        pilar.base_articulada_portico = False
        pilar.semirrigidas = {} if c.classe == rl.RIGIDA and not livre else \
            {el.BASE_DO_PILAR: {"sj": max(c.sj, QUASE_SOLTA * c.ei / c.vao), "lateral_livre": livre}}


class _NoEncontro:
    """A ponta de uma peça na emenda com outra. A mola da ligação é uma só, nesta ponta, e a da outra peça tem de estar engastada."""

    def __init__(self, na, outra, na_outra, nome: str) -> None:
        self.na, self.outra, self.na_outra, self.lado, self.s = na, outra, na_outra, na.lado, na.s
        self.outra_ponta = (outra.id, na_outra.lado, na_outra.s)
        self.sem_momento = na.sem_momento or na_outra.sem_momento
        self.recusa = na.recusa or (f"a ponta de {nome} neste encontro não está engastada: engaste-a antes, porque a mola é uma só" if na_outra.ler(outra, 1.0, 1.0).nome != ENGASTADA else "")

    def ler(self, peca, ei: float, vao: float) -> NoModelo:
        lidos = [x for x in (self.na.ler(peca, ei, vao), self.na_outra.ler(self.outra, ei, vao)) if x.nome != ENGASTADA]
        if not lidos:
            return NoModelo(ENGASTADA)
        if any(x.nome == ROTULADA for x in lidos):
            return NoModelo(ROTULADA)
        k = 1 / sum(1 / x.k for x in lidos)
        return NoModelo(ROTULADA if k * vao / ei <= rl.LIMITE_ROTULADA else SEMIRRIGIDA, k)

    def por(self, peca, c: Comparada) -> None:
        """A rotulada também vai com a mola dela: a rótula deixaria cair a viga emendada no balanço."""
        self.na.por(peca, replace(c, classe=rl.SEMIRRIGIDA, sj=max(c.sj, QUASE_SOLTA * c.ei / c.vao)) if c.classe == rl.ROTULADA else c)


class _Modelo:
    """As peças do edifício e os apoios de cada viga, achados uma vez."""

    def __init__(self, leitura) -> None:
        self.leitura, e = leitura, leitura.edificio
        self.pecas, self.onde = ps.pecas(e), {v.id: p.id for p in e.pavimentos for v in p.vigas}
        self.apoios: dict[str, list[float]] = {}

    def ponta(self, x: lp.Lugar, p: lp.Ponta):
        """(a peça, a ponta dela)"""
        if x.no in DE_DUAS:
            outra = next(i for i in x.pecas if i != p.peca)
            peca, na = self._na_viga(x, p, outra)
            dela, na_outra = self._na_viga(x, lp._ponta(outra, p.o, tuple(-c for c in p.X), p.Z), p.peca)  # noqa: SLF001
            return peca, _NoEncontro(na, dela, na_outra, dela.nome)
        peca = self.pecas[p.peca][1]
        if x.no == lgp.BASE:
            return peca, _NoPeDaBarra(self.leitura.edificio, peca, p) if isinstance(peca, bm.BarraMetalica) else _NoPeDoPilar(self.leitura, peca)
        return self._na_viga(x, p, x.pecas[1])

    def _na_viga(self, x: lp.Lugar, p: lp.Ponta, apoio: str):
        peca = self.pecas[p.peca][1]
        if isinstance(peca, bm.BarraMetalica):
            return peca, _NaBarra(peca, p)
        if p.peca not in self.apoios:
            self.apoios[p.peca] = apoios_da_viga(self.leitura.edificio, self.onde[p.peca], peca)
        return peca, _NaViga(self.leitura, self.apoios[p.peca], peca, self.pecas[apoio][1], x, p)


# --- a comparação -------------------------------------------------------------------------------------------------------
def _medida(x: lgp.LigacaoDeProjeto, lado: int, reprovadas: bool = False) -> tuple[dict, str]:
    """(a rigidez que vale para a viga do `lado`, por que não há). `reprovadas`: também a da ligação que não atende, no meio da repetição (D-4491)."""
    r = x.resultado
    if x.origem == lgp.DE_EXEMPLO:
        return {}, "os esforços são de exemplo"
    if not r or r.get("assinatura") != lgp.assinatura(x.entrada):
        return {}, "falta calcular com os dados de agora"
    if not r.get("ok") and not reprovadas:
        return {}, "a ligação não atende"
    if "rigidez" not in r:
        return {}, "calculada antes de a rigidez ser guardada: calcule de novo"
    lidas = r["rigidez"]
    if x.dois_detalhes:
        lidas = {k: v for k, v in lidas.items() if k == ("outra" if lado else "viga")}
    if not lidas:
        return {}, SEM_MOMENTO
    lidas = [v for v in lidas.values() if v["medida"]]
    # um detalhe só para as vigas dos dois lados: vale a menor
    return ({**min(lidas, key=lambda v: v["sj"]), "sj_ini": min(v["sj_ini"] for v in lidas)}, "") if lidas else ({}, "o giro da ligação não se mede neste detalhe")


def comparar(leitura: lj.Leitura, ids=None) -> list[Comparada]:
    """As pontas de viga e os pés de pilar de cada ligação do projeto (todas ou só as de `ids`)."""
    return [c for c, _peca, _na in comparadas(leitura, ids)]


def comparadas(leitura: lj.Leitura, ids=None, reprovadas: bool = False) -> list[tuple]:
    """(a comparada, a peça, a ponta dela no modelo)"""
    e, saida = leitura.edificio, {}
    if not any(x.no in COM_RIGIDEZ for x in e.ligacoes_projeto):
        return []
    todos, modelo = leitura.por_pecas(), _Modelo(leitura)
    for x in e.ligacoes_projeto:
        if x.no not in COM_RIGIDEZ or ids is not None and x.id not in ids:
            continue
        limite = rl.LIMITE_RIGIDA_BASE if x.no == lgp.BASE else rl.LIMITE_RIGIDA
        for q, nome in zip(x.lugares, lj.nomes_dos_lugares(e, [q.pecas for q in x.lugares])):
            lugar = todos.get(tuple(q.pecas))
            if lugar is None or x.no == lgp.BASE != lugar.no:                    # o pé que deixou de ser placa de base sobre concreto
                continue
            medida, motivo = _medida(x, q.lado, reprovadas)
            if medida and (mudou := il.mudou_no_lugar(x, lugar)):
                medida, motivo = {}, mudou
            lida = medida, motivo
            for p in lugar.pontas:
                if x.no in DE_DUAS and p.peca != lugar.pontas[0].peca:           # a mola é uma só: a outra peça não a repete
                    continue
                peca, na = modelo.ponta(lugar, p)
                medida, motivo = ({}, na.sem_momento) if na.sem_momento else lida
                vao = lj.vao_da_ponta(leitura, lugar, p) or x.entrada.get("vao", gd.VAO)
                ei = medida.get("ei") or 1.0
                classe = rl.Rigidez("", rl.XZ, vao, 0.0, 0.0, medida["sj"], medida["sj_ini"], limite * ei / vao, rl.LIMITE_ROTULADA * ei / vao).classe if medida else ""
                # a mesma ponta nas várias ocorrências do pavimento entra uma vez
                saida.setdefault((x.id, p.peca, na.lado, round(na.s, 3)), (Comparada(
                    x.id, x.nome, nome, p.peca, na.lado, na.s, vao, na.ler(peca, ei, vao), classe, min(medida["sj"], medida["sj_ini"]) if medida else 0.0, ei, motivo, na.recusa, limite, x.no, getattr(na, "outra_ponta", ())), peca, na))
    return list(saida.values())


# --- levar ao pórtico ---------------------------------------------------------------------------------------------------
@dataclass
class Levadas:
    diferenca: object = None                         # None: não há o que mudar
    pontas: int = 0
    nos: list[str] = field(default_factory=list)                 # o tipo de nó de cada uma das `pontas`
    ligacoes: list[str] = field(default_factory=list)            # as que entraram, pelo nome
    fora: list[tuple[str, str]] = field(default_factory=list)    # (ponta, por que não foi)


def levar(leitura: lj.Leitura, ids=None) -> Levadas:
    """A diferença, desfeita de uma vez, que dá a cada ponta que diverge a rigidez calculada."""
    e, r = leitura.edificio, Levadas()
    novas: dict[str, object] = {}
    for c, peca, na in comparadas(leitura, ids):
        if not c.classe:
            if ids is not None:                      # sem escolha vão as que têm o que levar: as outras não são notícia
                r.fora.append((c.onde, c.motivo))
        elif c.diverge and c.recusa:
            r.fora.append((c.onde, c.recusa))
        elif c.diverge:
            na.por(novas.setdefault(c.peca, copy.deepcopy(peca)), c)
            r.pontas += 1
            r.nos.append(c.no)
            r.ligacoes.append(c.nome)
    r.fora, r.ligacoes = list(dict.fromkeys(r.fora)), list(dict.fromkeys(r.ligacoes))
    if novas:
        r.diferenca = cm.Diferenca(f"Levar ao pórtico a rigidez de {', '.join(r.ligacoes) if len(r.ligacoes) <= 3 else f'{len(r.ligacoes)} ligações'}",
                                   e.id, alterados=alteradas(e, novas))
    return r


def pontas(r: Levadas) -> str:
    """«2 pontas de viga e 1 base»"""
    proprios = {lgp.BASE: ("base", "bases"), lgp.EMENDA: ("emenda", "emendas")}
    contados = [(sum(n not in proprios for n in r.nos), "ponta de viga", "pontas de viga"), *((r.nos.count(no), *nomes) for no, nomes in proprios.items())]
    textos = [f"{n} {um if n == 1 else varios}" for n, um, varios in contados if n]
    return " e ".join([", ".join(textos[:-1]), textos[-1]] if len(textos) > 1 else textos)


def alteradas(edificio, novas: dict[str, object]) -> tuple:
    """As alterações que dão às peças do edifício as pontas das `novas` (id → a peça já mudada)."""
    campos = {bm.BarraMetalica: ("articulada_inicio", "articulada_fim", "semirrigidas"), el.Pilar: ("base_articulada_portico", "semirrigidas")}
    da_viga = ("articulacoes", "engaste_inicio", "engaste_fim", "fixidez_inicio", "fixidez_fim")
    return tuple(q for i, n in novas.items() for q in cm.alterar(
        edificio, i, **{c: getattr(n, c) for c in campos.get(type(n), da_viga)}).alterados)


# --- os avisos ----------------------------------------------------------------------------------------------------------
def resumo(textos, mostra: int = MOSTRA) -> str:
    textos = list(dict.fromkeys(textos))
    return "; ".join(textos[:mostra]) + (f"; e mais {len(textos) - mostra}" if len(textos) > mostra else "")


def agrupadas(comparadas, nos: bool = True) -> str:
    """«semirrígida no cálculo, engastada no modelo (V1 com P1; V1 com P2)», cada diferença uma vez; sem `nos`, só quantos são."""
    por_texto: dict[str, list[str]] = {}
    for c in comparadas:
        por_texto.setdefault(c.texto, []).append(c.onde)
    unicos = {t: list(dict.fromkeys(q)) for t, q in por_texto.items()}
    return "; ".join(f"{t} ({resumo(q)})" if nos else f"{t}, em {len(q)} {'nó' if len(q) == 1 else 'nós'}" for t, q in unicos.items())


def _com_mola(edificio) -> list[tuple[str, str, str, float]]:
    """(nome, id, lado, s) de cada ponta do modelo com a mola de uma ligação."""
    return [(v.nome, v.id, a.get("lado", "inicio"), float(a.get("s", 0.0))) for p in edificio.pavimentos for v in p.vigas for a in v.articulacoes or () if a.get(art.SJ)] + \
        [(b.nome, b.id, lado, 0.0 if lado == "inicio" else bm.desenvolvimento(b)) for b in edificio.barras_metalicas for lado in b.semirrigidas if bm.mola_na_ponta(b, lado)] + \
        [(f"base de {p.nome}", p.id, el.BASE_DO_PILAR, 0.0) for p in edificio.pilares if p.semirrigidas and p.lances and p.lances[0].perfil]


def avisos_da_central(projeto, edificio) -> list:
    """As pontas em que a ligação calculada e o modelo não batem, e as molas que ficaram sem a ligação de que saíram."""
    from estructo.avisos import AVISO, ESTRUTURA_METALICA, Aviso
    molas = _com_mola(edificio)
    if not molas and not any(x.no in COM_RIGIDEZ and x.resultado.get("rigidez") for x in edificio.ligacoes_projeto):
        return []
    linhas, saida = comparar(lj.Leitura(projeto, edificio, lp.lugares(edificio))), []
    if divergem := [c for c in linhas if c.diverge]:
        saida.append(Aviso("ACO-08", AVISO, f"rigidez da ligação diferente da do pórtico: {agrupadas(divergem)}. Leve a rigidez ao pórtico em «Ligações do projeto» ou mude o "
                           "detalhe.", None, ESTRUTURA_METALICA))
    valem = [q for c in linhas if c.classe for q in ((c.peca, c.lado, c.s), c.outra) if q]
    if soltas := [nome for nome, i, lado, s in molas if not any((peca, no_lado) == (i, lado) and math.isclose(em, s, abs_tol=art.TOLERANCIA_PONTA) for peca, no_lado, em in valem)]:
        saida.append(Aviso("ACO-09", AVISO, f"mola de ligação no pórtico sem ligação calculada em dia que a justifique: {resumo(soltas)}. Calcule a ligação de novo ou volte "
                           "a ponta a engastada ou articulada.", None, ESTRUTURA_METALICA))
    return saida
