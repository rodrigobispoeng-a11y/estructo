"""SE.7: o modelo conjunto estrutura-fundação para a tela: processa o edifício com a fundação discretizada e guarda, de cada bloco, o que a
janela mostra (cargas, capacidade, recalque, molas, esforços e envoltórias dos fustes). Sem Qt.

Como no programa de referência, a interação é processada e conferida antes de agregada ao pórtico do edifício: o cálculo roda com o critério
`portico_molas_dos_blocos` na fundação discretizada, sem mexer no do projeto. Os esforços saem dos deslocamentos do nó de cada bloco, caso a
caso, nos modelos de molas mínimas e máximas.

O peso do bloco, que não é carga do pórtico, entra aqui como mais um caso, no centro das cabeças (no bloco flexível, na malha) e só na própria fundação, com o coeficiente do
peso próprio na combinação. O peso das estacas e a majoração da 2ª ordem global ficam de fora (D-2797).

SE.6b2: os tubulões ficam em `tubuloes` (`tubuloes_do_conjunto`), com as mesmas consultas de esforços pelo id. O peso deles entra ao longo do fuste.
AS.9i5 (D-4223): a carga concentrada do piso de steel deck entra em `com_a_forca`, as combinações a mais de cada fundação, e em `da_bacia`, as dos recalques.
SE.3f: as sapatas em malha ficam em `sapatas_no_solo` (`sapatas_do_conjunto`), com o peso delas e do reaterro. No edifício sem bloco nem tubulão elas só saem
da base dos critérios quando se pede (`sapatas=True`, a janela da interação) ou com a fundação agregada: a bacia do global usa o pórtico dele.
PRE.10b: as etapas de montagem do pré-moldado ficam em `etapas` (`etapas_do_conjunto`), cada uma com o modelo dela.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, replace

import numpy as np

from estructo.aco import tirantes_na_fundacao as tn
from estructo.analitico import carga_concentrada_piso
from estructo.analitico import molas_blocos as mbl
from estructo.analitico import molas_sapatas as msa
from estructo.analitico import molas_tubuloes as mtb
from estructo.aplicacoes import etapas_no_calculo as ec
from estructo.fundacoes.blocos import cargas as cb
from estructo.fundacoes.interacao import capacidade, discretizada, etapas_do_conjunto, fundacoes_rasas, sapatas_do_conjunto, tubuloes_do_conjunto
from estructo.fundacoes.recalques import LIMITE_DISTORCAO, _centro_pilar
from estructo.modelo.blocos import contorno_na_planta
from estructo.modelo.conjuntos_metalicos import pilares_da_fundacao

PESO_DO_BLOCO = "Peso do bloco"
PESO_PROPRIO = "PP"                       # o caso do pórtico cujo coeficiente o peso do bloco segue
ESFORCOS = ("n", "vx", "vy", "mx", "my", "ux", "uy", "recalque")
ATENDE = "Atende"
BASE_DO_PORTICO = "portico_molas_dos_blocos"
RECALQUE_LIMITE, DIFERENCIAL_LIMITE = 0.025, 0.020       # m, os padrões dos critérios (D-2861)
INFORMATIVOS = ("DESAPRUMO",)             # avisos do pórtico que só contam o que foi feito
ISOLADA = "Estaca isolada ou em um único alinhamento"     # começo do aviso da estaca calculada sozinha (`fundacalc.calculo`)


@dataclass(frozen=True)
class EstacaDoBloco:
    nome: str
    x: float                              # m, no edifício
    y: float
    nk_max: float                         # kN, compressão positiva: característica, nos dois modelos, com o peso do bloco
    nk_min: float
    combinacao: str                       # a da maior compressão
    recalque: float                       # m, da cabeça, o maior das combinações características


@dataclass(frozen=True)
class Elemento:
    """Um bloco com a fundação discretizada."""
    id: str
    nome: str
    pavimento: str
    pilares: tuple[str, ...]
    tipo: str
    diametro: float                       # m
    comprimento: float                    # m, o que o solo permite
    cota: float                           # m, das cabeças
    boca: float                           # m, cota do terreno no perfil
    camadas: tuple                        # do furo mais próximo, em profundidade a partir da `boca`
    nivel_agua: float | None              # m, abaixo da `boca`
    sondagem: str
    carga: float                          # kN por estaca com que as molas foram calculadas
    da_reacao: bool                       # a `carga` é a da reação do pórtico; False: a admissível do solo
    peso: float                           # kN, do bloco
    capacidade: capacidade.CapacidadeEstaca
    estacas: tuple[EstacaDoBloco, ...]
    avisos: tuple[str, ...] = ()

    @property
    def pior(self) -> EstacaDoBloco:
        return max(self.estacas, key=lambda e: e.nk_max)

    @property
    def recalque(self) -> float:
        return max(e.recalque for e in self.estacas)

    @property
    def aproveitamento(self) -> float:
        """Da carga: a maior compressão e a maior tração contra as admissíveis."""
        return max(capacidade.verificar_estaca(self.capacidade, q).carga for e in self.estacas for q in (e.nk_max, e.nk_min))

    @property
    def situacao(self) -> str:
        faltas = [n for n, v in (("carga", self.aproveitamento), ("recalque", self.recalque / capacidade.RECALQUE_LIMITE)) if v > 1.0 + 1e-9]
        return "Não atende: " + " e ".join(faltas) if faltas else ATENDE


@dataclass(frozen=True)
class Extremo:
    """O maior valor em módulo de um esforço no fuste."""
    esforco: str
    valor: float
    z: float                              # m abaixo da cabeça
    combinacao: str
    modelo: str


@dataclass(frozen=True)
class Lugar:
    """O bloco na planta e o solo dele, para as tensões e a bacia de recalques."""
    fonte: object                         # `interacao.fonte.Fonte`: a estaca no perfil médio das sondagens
    contorno: tuple[tuple[float, float], ...]                       # m, no edifício
    pilares: tuple[tuple[str, str, float, float], ...]              # (id, nome, x, y)
    secoes: tuple[tuple[tuple[float, float], ...], ...]             # a seção de cada pilar; vazia quando não se sabe


class ModeloConjunto:
    """O resultado de `calcular`. `modelos`: os de molas calculados; só o de mínimas quando os fatores dos dois são iguais."""

    def __init__(self, elementos, fora, combinacoes, fundacoes, sapatas: int, avisos=()):
        self.elementos: tuple[Elemento, ...] = tuple(elementos)
        self.fora: tuple[tuple[str, str], ...] = tuple(fora)        # (id do bloco, o aviso) dos que ficam com a base dos critérios
        self.combinacoes = tuple(combinacoes)
        self.com_a_forca: dict[str, tuple] = {}                     # {bloco, tubulão ou sapata: as combinações dele com a carga concentrada do piso}
        self.da_bacia: tuple = ()                                   # as características com ela que entram na bacia de recalques
        self.avisos: tuple[str, ...] = tuple(avisos)                # do pórtico: carga que não chegou, vento, combinações
        self.sapatas = sapatas                                      # as que ficam com a base dos critérios
        self._fundacoes = fundacoes                                 # {modelo: {bloco: (fundação, {caso: deslocamentos do nó})}}
        self._com_tirantes: dict = {}                               # {modelo: {combinação: parcelas}}, com os tirantes frouxos (MET.39d)
        self._guardados: dict = {}
        self._gaiolas: dict = {}                                    # {bloco: os dados do dimensionamento}, de `calcular`
        self.tubuloes: tuple[tubuloes_do_conjunto.ElementoTubulao, ...] = ()                                # de `calcular`
        self._dados_tubuloes: dict = {}                             # {tubulão: `molas_tubuloes.DadosTubulao`}, de `calcular`
        self.sapatas_no_solo: tuple[sapatas_do_conjunto.ElementoSapata, ...] = ()                           # de `calcular`
        self._sapatas: dict = {}                                    # {modelo: {sapata: (`SapataNoPortico`, {caso: n × 6 dos nós}, com o peso)}}
        self.completo = True                                        # False: há sapata que a interação tira da base dos critérios e ficou nela
        self.lugares: dict[str, Lugar] = {}                         # {bloco: `Lugar`}, de `calcular`
        self.sem_armadura: dict[str, str] = {}                      # {tubulão: por que o fuste não se dimensiona}
        self.distorcao_limite = LIMITE_DISTORCAO
        self.recalque_limite, self.diferencial_limite = RECALQUE_LIMITE, DIFERENCIAL_LIMITE      # m, dos critérios
        self.rasas = fundacoes_rasas.Rasas()                        # SE.10: sapatas, tubulões e radier, para a bacia de recalques
        self.fator_vertical: dict[str, float] = {}                  # {modelo: fator sobre o CRV}
        self.etapas: tuple[tuple[str, ModeloConjunto], ...] = ()    # PRE.10b: (nome da etapa de montagem, o modelo dela)
        self.sem_etapas = False                                    # True: o edifício tem etapas e quem pediu só queria a bacia
        self.acoes_elu: dict = {}                                   # {combinação de ELU: {pilar: `Esforcos`}}, com tubulões

    @property
    def modelos(self) -> tuple[str, ...]:
        return tuple(self._fundacoes)

    def _onde(self, combinacao: str) -> tuple[ModeloConjunto, str]:
        """(o modelo da etapa de montagem, a combinação nele) de um nome com o da etapa; senão, este."""
        return next(((m, combinacao.removesuffix(f" ({nome})")) for nome, m in self.etapas if combinacao.endswith(f" ({nome})")), (self, combinacao))

    def na_etapa(self, ident: str, combinacao: str) -> tuple[ModeloConjunto, str] | None:
        """PRE.10d: `_onde`; None quando a fundação não tem resultado na etapa da combinação (`por_que_sem_a_etapa`)."""
        m, nome = self._onde(combinacao)
        tem = m is self or ident in next(iter(m._fundacoes.values()), ()) or any(e.id == ident for e in m.sapatas_no_solo)
        return (m, nome) if tem else None

    def por_que_sem_a_etapa(self, ident: str, combinacao: str) -> str:
        return next((texto for i, texto in self._onde(combinacao)[0].fora if i == ident), "ainda não há pilar de pé nesta fundação")

    def combinacoes_das_etapas(self) -> list[list[tuple[str, str]]]:
        """PRE.10d: por etapa de montagem, na ordem delas, [(combinação com o nome da etapa, finalidade)]."""
        return [[(ec.marcada(c.nome, nome), c.finalidade) for c in m.combinacoes] for nome, m in self.etapas]

    def _nas_etapas(self, ident: str):
        """[(nome da etapa, modelo dela)] das que já têm a fundação."""
        return [(nome, m) for nome, m in self.etapas if ident in next(iter(m._fundacoes.values()))]

    def fuste(self, bloco: str, estaca: int, modelo: str = mbl.MINIMO):
        """O `profundas.Fuste` com as molas do `modelo`."""
        return self._fundacoes[modelo][bloco][0].subestrutura.estacas[estaca].fuste

    def esforcos(self, bloco: str, combinacao: str, modelo: str = mbl.MINIMO) -> list[discretizada.EsforcosFuste]:
        """De cada estaca do bloco na combinação (pelo nome)."""
        m, nome = self._onde(combinacao)
        if m is not self:
            return m.esforcos(bloco, nome, modelo)
        chave = (bloco, combinacao, modelo)
        if chave not in self._guardados:
            esforcos = self._fundacoes[modelo][bloco][0].subestrutura.esforcos(self.deslocamentos(bloco, combinacao, modelo))
            if bloco in self._dados_tubuloes:
                w, [e] = self._do_peso(bloco, combinacao, modelo), esforcos
                esforcos = [replace(e, recalque=e.recalque + w, n=e.n - self.fuste(bloco, 0, modelo).ea * np.diff(w) / np.diff(e.z))]
            self._guardados[chave] = esforcos
        return self._guardados[chave]

    def deslocamentos(self, bloco: str, combinacao: str, modelo: str = mbl.MINIMO) -> np.ndarray:
        """Os seis de cada nó do bloco na combinação (m e rad), com o peso dele; no bloco flexível, também o peso (`Subestrutura.estado`)."""
        m, nome = self._onde(combinacao)
        if m is not self:
            return m.deslocamentos(bloco, nome, modelo)
        casos = self._fundacoes[modelo][bloco][1]
        c = self._combinacao(combinacao)
        return sum(g * casos[k] for k, g in self._parcelas(c, modelo)) + dict(c.parcelas).get(PESO_PROPRIO, 1.0) * casos.get(PESO_DO_BLOCO, 0.0)

    def _parcelas(self, c, modelo: str) -> tuple:
        """Com os tirantes frouxos (MET.39d); com a carga concentrada do piso, os que afrouxam na mesma combinação sem ela."""
        dos_tirantes = self._com_tirantes.get(modelo, {})
        if c.nome in dos_tirantes or not dos_tirantes:
            return dos_tirantes.get(c.nome, c.parcelas)
        return tn.como_a_base(c, dos_tirantes.get(carga_concentrada_piso.sem_a_posicao(c.nome), ()))

    def _combinacao(self, nome: str):
        c = next((c for c in self.combinacoes if c.nome == nome), None)
        if c is None:
            if "com a força" not in self._guardados:
                self._guardados["com a força"] = {c.nome: c for lista in (*self.com_a_forca.values(), self.da_bacia) for c in lista}
            c = self._guardados["com a força"][nome]
        return c

    def combinacoes_de(self, ident: str) -> tuple:
        """As do edifício e, na fundação `ident`, as com a carga concentrada do piso nas posições que mais pedem dela."""
        return (*self.combinacoes, *self.com_a_forca.get(ident, ()))

    def _do_peso(self, tubulao: str, combinacao: str, modelo: str) -> np.ndarray:
        """Recalque (m) de cada nó do fuste com o peso do tubulão, no coeficiente do peso próprio."""
        chave = ("peso", tubulao, modelo)
        if chave not in self._guardados:
            self._guardados[chave] = mtb.recalque_do_peso(self._dados_tubuloes[tubulao].geometria, self.fuste(tubulao, 0, modelo))
        return dict(self._combinacao(combinacao).parcelas).get(PESO_PROPRIO, 1.0) * self._guardados[chave]

    def no_fundo(self, tubulao: str, combinacao: str, modelo: str = mbl.MINIMO) -> tuple[float, float, float]:
        """(N em kN, compressão positiva, com o peso; Mx e My em kN·m, nos planos xz e yz) que o tubulão passa ao solo no fundo da base."""
        m, nome = self._onde(combinacao)
        if m is not self:
            return m.no_fundo(tubulao, nome, modelo)
        [e], base = self.esforcos(tubulao, combinacao, modelo), self.fuste(tubulao, 0, modelo).nos[-1]
        return float(base.kz * e.recalque[-1]), float(e.mx[-1]), float(e.my[-1])

    def malha_da_sapata(self, sapata: str, modelo: str = mbl.MINIMO):
        """A `sapata_malha.Malha` com as molas do `modelo`."""
        return self._sapatas[modelo][sapata][0].malha

    def dados_da_sapata(self, sapata: str):
        """O `molas_sapatas.DadosSapata`: contorno, pilares e solo."""
        return next(iter(self._sapatas.values()))[sapata][0].dados

    def tensoes_na_sapata(self, sapata: str, combinacao: str, modelo: str = mbl.MINIMO) -> np.ndarray:
        """kPa em cada nó da malha, compressão positiva, com o peso da sapata e do reaterro."""
        m, nome = self._onde(combinacao)
        if m is not self:
            return m.tensoes_na_sapata(sapata, nome, modelo)
        chave = ("tensões", sapata, combinacao, modelo)
        if chave not in self._guardados:
            self._guardados[chave] = self.malha_da_sapata(sapata, modelo).tensoes(self.deslocamentos_da_sapata(sapata, combinacao, modelo))
        return self._guardados[chave]

    def deslocamentos_da_sapata(self, sapata: str, combinacao: str, modelo: str = mbl.MINIMO) -> np.ndarray:
        """n × 6 dos pilares e da malha, com o peso da sapata e do reaterro no coeficiente do peso próprio."""
        m, nome = self._onde(combinacao)
        if m is not self:
            return m.deslocamentos_da_sapata(sapata, nome, modelo)
        casos, c = self._sapatas[modelo][sapata][1], self._combinacao(combinacao)
        return sum(g * casos[k] for k, g in self._parcelas(c, modelo)) + dict(c.parcelas).get(PESO_PROPRIO, 1.0) * casos[PESO_DO_BLOCO]

    def elemento(self, ident: str):
        """O `Elemento` do bloco, o `ElementoTubulao` ou o `ElementoSapata`."""
        return next(e for e in (*self.elementos, *self.tubuloes, *self.sapatas_no_solo) if e.id == ident)

    def recalque_em(self, bloco: str, ponto, combinacao: str, modelo: str = mbl.MINIMO) -> float:
        """Recalque (m) no `ponto` (x, y), em m no edifício, do bloco rígido ou de um pilar do flexível, pelo nó mais próximo do ponto."""
        m, nome = self._onde(combinacao)
        if m is not self:
            return m.recalque_em(bloco, ponto, nome, modelo)
        nos, u = self._fundacoes[modelo][bloco][0].subestrutura.nos, self.deslocamentos(bloco, combinacao, modelo)
        i = min(range(len(nos)), key=lambda k: math.dist(nos[k][:2], ponto[:2]))
        no, u = nos[i], u[6 * i:6 * i + 6]
        w = float(-u[2] - (ponto[1] - no[1]) * u[3] + (ponto[0] - no[0]) * u[4])
        return w + float(self._do_peso(bloco, combinacao, modelo)[0]) if bloco in self._dados_tubuloes else w

    def _casos(self, bloco: str, estaca: int, finalidades, modelo: str | None):
        casos = [(c.nome, m, self.esforcos(bloco, c.nome, m)[estaca]) for m in (self.modelos if modelo is None else (modelo,))
                 for c in self.combinacoes_de(bloco) if c.finalidade in finalidades]
        return casos + [(ec.marcada(c, nome), m, e) for nome, x in self._nas_etapas(bloco) for c, m, e in x._casos(bloco, estaca, finalidades, modelo)]

    def na_cabeca(self, bloco: str, estaca: int) -> list[tuple[str, float, float]]:
        """[(combinação característica, kN na cabeça da estaca, m de recalque dela)], com a mola do 1º nó, nos dois modelos e nas etapas."""
        casos = []
        for m in self.modelos:
            kz = self.fuste(bloco, estaca, m).nos[0].kz
            for c in (c for c in self.combinacoes_de(bloco) if c.finalidade == cb.CARACTERISTICA):
                e = self.esforcos(bloco, c.nome, m)[estaca]
                casos.append((c.nome, float(e.n[0] + kz * e.recalque[0]), float(e.recalque[0])))
        return casos + [(ec.marcada(c, nome), n, w) for nome, x in self._nas_etapas(bloco) for c, n, w in x.na_cabeca(bloco, estaca)]

    def armadura(self, bloco: str, estaca: int):
        """SE.8a: a `ArmaduraDoFuste` da estaca (a mesma em todo o bloco com o critério «uma por bloco»), com todas as combinações de ELU nos dois modelos."""
        from estructo.fundacoes.interacao import armadura_fuste
        res, par, opcoes = self._gaiolas[bloco]
        juntas = opcoes["uma_por_bloco"]
        chave = ("armadura", bloco, None if juntas else estaca)
        if chave not in self._guardados:
            e = self.elemento(bloco)
            casos = [esf for m in self.modelos for c in self.combinacoes_de(bloco) if c.finalidade == cb.ELU
                     for i, esf in enumerate(self.esforcos(bloco, c.nome, m)) if juntas or i == estaca]
            n_estacas = len(self._fundacoes[self.modelos[0]][bloco][0].subestrutura.estacas)
            casos += [esf for _n, x in self._nas_etapas(bloco) for i in range(n_estacas) if juntas or i == estaca
                      for _c, _m, esf in x._casos(bloco, i, (cb.ELU,), None)]
            suas = (e,) if bloco in self._dados_tubuloes else e.estacas if juntas else (e.estacas[estaca],)
            self._guardados[chave] = armadura_fuste.dimensionar(res, par, casos, max(s.nk_max for s in suas), min(s.nk_min for s in suas), opcoes["comprimento"],
                                                                **opcoes.get("cobrimento", {}), bitolas=opcoes["bitolas"], barras_min=opcoes["barras_min"], **opcoes.get("topo", {}))
        return self._guardados[chave]

    def estaca_calculada(self, bloco: str):
        """(`Resultado`, parâmetros) do motor das estacas: a geometria e o concreto da estaca do bloco, para o detalhe da armadura."""
        return self._gaiolas[bloco][:2]

    def armadura_que_governa(self, bloco: str) -> int:
        """A estaca de mais armadura no bloco e, com a mesma, a de maior aproveitamento; a que não dimensiona vem antes."""
        from estructo.fundacoes.interacao import armadura_fuste

        def peso(i):
            a = self.armadura(bloco, i)
            return a.adotada is None, a.adotada.as_cm2 if a.adotada else 0.0, a.adotada.comprimento_m if a.adotada else 0.0, armadura_fuste.razao(a)
        return max(range(len(next(e for e in self.elementos if e.id == bloco).estacas)), key=peso)

    def _da_combinacao(self, bloco: str, estaca: int, combinacao: str, modelo: str | None):
        return [(combinacao, m, self.esforcos(bloco, combinacao, m)[estaca]) for m in (self.modelos if modelo is None else (modelo,))]

    def envoltoria(self, bloco: str, estaca: int, finalidades=(cb.ELU,), modelo: str | None = None) -> dict:
        """{esforço: (mínimo, máximo) ao longo do fuste}; `modelo` None: os dois."""
        return discretizada.envoltoria(e for _c, _m, e in self._casos(bloco, estaca, finalidades, modelo))

    def envoltoria_da_combinacao(self, bloco: str, estaca: int, combinacao: str, modelo: str | None = None) -> dict:
        """A mesma, de uma combinação (pelo nome)."""
        return discretizada.envoltoria(e for _c, _m, e in self._da_combinacao(bloco, estaca, combinacao, modelo))

    def extremos(self, bloco: str, estaca: int, finalidades=(cb.ELU,), modelo: str | None = None) -> list[Extremo]:
        """O maior de cada esforço, com a combinação, o modelo e a profundidade. A normal: a maior compressão e, havendo, a maior tração."""
        return _todos_os_extremos(self._casos(bloco, estaca, finalidades, modelo))

    def extremos_da_combinacao(self, bloco: str, estaca: int, combinacao: str, modelo: str | None = None) -> list[Extremo]:
        return _todos_os_extremos(self._da_combinacao(bloco, estaca, combinacao, modelo))


def _todos_os_extremos(casos) -> list[Extremo]:
    return [x for nome in ESFORCOS for x in _extremos(nome, casos)]


def _extremos(nome: str, casos) -> list[Extremo]:
    achados = []
    for sinal in (1.0, -1.0) if nome == "n" else (0.0,):
        melhor = None
        for combinacao, modelo, e in casos:
            v = getattr(e, nome)
            w = np.abs(v) if sinal == 0.0 else sinal * v
            i = int(np.argmax(w))
            if melhor is None or w[i] > melhor[0]:
                melhor = float(w[i]), Extremo(nome, float(v[i]), float(e.z[i]), combinacao, modelo)
        if melhor is not None and (sinal == 0.0 or melhor[0] > 1e-6):
            achados.append(melhor[1])
    return achados


def com_fundacao_discretizada(projeto, edificio, sapatas: bool = False):
    """O próprio projeto, se o critério dele já é esse ou se não há bloco nem tubulão que ele mude (`sapatas`: nem sapata); senão, uma cópia rasa com ele, sempre com o mesmo conteúdo,
    para o pórtico guardado servir na vez seguinte. O original não muda."""
    if not (muda_o_portico(edificio) if sapatas else tem_fundacao_profunda(edificio)):
        return projeto
    from estructo.criterios import valor_efetivo
    from estructo.modelo import Criterio
    chave = BASE_DO_PORTICO
    if round(float(valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id).valor)) == mbl.DISCRETIZADA:
        return projeto
    outros = [c for c in projeto.criterios if not (c.chave == chave and c.escopo == "edifício" and c.alvo == edificio.id)]
    return replace(projeto, criterios=[*outros, Criterio(chave, float(mbl.DISCRETIZADA), "edifício", edificio.id, id=f"{chave}:{edificio.id}")])


def chave(projeto, edificio) -> str | None:
    """O conteúdo do modelo de que o resultado depende (`execucao_global.chave_do_portico`), agregada a fundação ou não. None: não se sabe."""
    from estructo.execucao_global import chave_do_portico
    from estructo.modelo import Criterio
    outros = [replace(c, id="", autor="", data="") for c in projeto.criterios if c.chave != BASE_DO_PORTICO]
    fixo = Criterio(BASE_DO_PORTICO, float(mbl.DISCRETIZADA), "edifício", edificio.id, id="")
    return chave_do_portico(replace(projeto, criterios=[*outros, fixo]), edificio)


_ULTIMO: dict[str, ModeloConjunto] = {}


def serve(projeto, edificio, modelo) -> bool:
    """Se o `modelo` guardado vale como está: no edifício só com sapatas, com a fundação agregada, o de sapatas na base dos critérios não vale mais."""
    from estructo.criterios import valor_efetivo
    return modelo.completo or round(float(valor_efetivo(BASE_DO_PORTICO, projeto.criterios, edificio.norma, edificio=edificio.id).valor)) != mbl.DISCRETIZADA


def guardar(chave_: str | None, modelo: ModeloConjunto) -> None:
    """O último modelo calculado, do global, da janela da interação ou do visualizador de esforços, com a `chave` dele."""
    if chave_ is not None:
        _ULTIMO.clear()
        _ULTIMO[chave_] = modelo


def guardado(chave_: str | None) -> ModeloConjunto | None:
    return _ULTIMO.get(chave_) if chave_ is not None else None


def guardado_da_interacao(projeto, edificio) -> ModeloConjunto | None:
    """O guardado, se serve à janela da interação: o da bacia deixa de fora as etapas de montagem, e o do global, as sapatas do edifício só com elas."""
    modelo = guardado(chave(projeto, edificio))
    return modelo if modelo is not None and modelo.completo and not modelo.sem_etapas else None


def _deslocamentos_do_peso(fundacao, peso: float) -> np.ndarray:
    """Do nó, com o peso do bloco e a fundação solta do edifício."""
    return fundacao.subestrutura.deslocamentos_do_peso(peso)


def _secao(edificio, pilar, pavimento: str) -> tuple:
    from estructo.modelo.blocos import secao_do_pilar
    try:
        return tuple(tuple(map(float, q)) for q in secao_do_pilar(edificio, pilar, pavimento))
    except (ValueError, KeyError, TypeError, IndexError):
        return ()


def _elemento(edificio, pav, bloco, e, fundacao, carga, modelo: ModeloConjunto) -> Elemento:
    from estructo.fundacoes.estacas.detalhe import TIPO_DO_NOME
    dd, f = e.dados, e.fonte
    caps = [(capacidade.estaca(p, dd.tipo, dd.diametro, f.topo, f.comprimento, par=f.par), w) for p, w in f.perfis]
    media = {c: sum(getattr(cap, c) * w for cap, w in caps) for c in ("ponta", "atrito", "solo", "tracao")}
    cap = replace(caps[0][0], concreto=min(cap.concreto for cap, _w in caps), **media)
    estacas = []
    for i, (est, (x, y)) in enumerate(zip(bloco.estacas, e.pos)):
        casos = modelo.na_cabeca(bloco.id, i)
        maior = max(casos, key=lambda t: t[1])
        estacas.append(EstacaDoBloco(est.id or f"E{i + 1}", x, y, maior[1], min(t[1] for t in casos), maior[0], max(t[2] for t in casos)))
    nomes, tipos = {p.id: p.nome for p in pilares_da_fundacao(edificio)}, {chave: nome for nome, chave in TIPO_DO_NOME.items()}
    perto = f.perfis[0][0]
    alinhadas = np.linalg.matrix_rank(np.array(e.pos) - e.pos[0], tol=1e-3) < 2
    avisos = dict.fromkeys(fundacao.avisos + tuple(a for c, _w in caps for a in c.avisos if alinhadas or not a.startswith(ISOLADA)))
    return Elemento(bloco.id, bloco.nome, pav.nome, tuple(nomes[p] for p in bloco.pilares if p in nomes), tipos[dd.tipo], dd.diametro, f.comprimento,
                    f.cota_boca - f.topo, f.cota_boca, tuple(perto.camadas), perto.nivel_agua, fundacao.sondagem,
                    e.carga if carga is None else carga, carga is not None, mbl.peso_do_bloco(bloco), cap, tuple(estacas), tuple(avisos))


def tem_fundacao_profunda(edificio) -> bool:
    """Se há bloco com pilar e estacas ou tubulão com pilar: sem eles o pórtico da interação é o próprio pórtico do edifício."""
    return any(b.pilares and b.estacas for pav in edificio.pavimentos for b in getattr(pav, "blocos", ()) or ()) or any(
        t.pilares for pav in edificio.pavimentos for t in getattr(pav, "tubuloes", ()) or ())


def muda_o_portico(edificio) -> bool:
    """Se há bloco, tubulão ou sapata que a fundação discretizada tira da base dos critérios."""
    return tem_fundacao_profunda(edificio) or msa.tem_molas(edificio)


def _topo_do_tubulao(edificio, pav, tubulao, acoes: dict, fuste: float, fcd: float):
    """SE.6d: `topo_tubulao.Topo` com as cargas dos pilares na base deles, de `combinacoes.acoes_na_fundacao`."""
    from estructo.fundacoes import topo_tubulao as tt
    from estructo.modelo.blocos import secao_do_pilar
    por_id, (x0, y0), secoes = {p.id: p for p in pilares_da_fundacao(edificio)}, tubulao.origem, {}
    for i in tubulao.pilares:
        if i in por_id:
            secoes[i] = tuple((float(x) - x0, float(y) - y0) for x, y in secao_do_pilar(edificio, por_id[i], pav.id))
    combs = {nome: [tt.CargaDoPilar(por_id[i].nome, s, por_pilar[i].N, por_pilar[i].Mx, por_pilar[i].My) for i, s in secoes.items() if i in por_pilar]
             for nome, por_pilar in acoes.items()}
    return tt.verificar({k: v for k, v in combs.items() if v}, fuste, fcd)


def _tubuloes(projeto, edificio, portico, modelo: ModeloConjunto, bitolas, do_escritorio) -> None:
    from estructo.criterios import valor_efetivo
    from estructo.analitico.combinacoes import acoes_na_fundacao
    from estructo.fundacoes import tubuloes as tb
    snap, resultados = portico[:2]
    lista = [(pav, t) for _i, pav, t in mbl.tubuloes_discretizados(edificio, snap)]
    if not lista:
        return
    modelo._dados_tubuloes = {t.id: mtb.dados_do_tubulao(projeto, edificio, pav, t) for pav, t in lista}
    tipos = {c.id: c.tipo for c in snap.casos}
    modelo.tubuloes = tuple(tubuloes_do_conjunto.elementos(
        edificio, modelo, lista, modelo._dados_tubuloes, lambda c: cb.vento_principal(tipos, c.parcelas),
        {m: mbl.fatores(projeto, edificio, m)[0] for m in modelo.modelos}))
    if modelo.tubuloes:
        outras = bool(modelo.elementos or modelo.rasas)
        modelo.rasas.apoios += tubuloes_do_conjunto.na_bacia(edificio, modelo, lista)
        if outras:
            modelo.tubuloes = tubuloes_do_conjunto.com_as_vizinhas(modelo)
    else:
        modelo.rasas.fora += [(t.id, t.nome, "o edifício não tem combinações características") for _pav, t in lista]
    elu = {c.nome: c for _pav, t in lista for c in modelo.combinacoes_de(t.id) if c.finalidade == cb.ELU}
    modelo.tubuloes = etapas_do_conjunto.nos_tubuloes(modelo)
    do_edificio = [c for c in modelo.combinacoes if c.finalidade == cb.ELU]
    resultados, frouxas, _mapa = tn.no_portico(edificio, snap, resultados, do_edificio)
    dos_tirantes = {c.nome: c for c in frouxas}
    modelo.acoes_elu = acoes_na_fundacao(snap, resultados, [dos_tirantes.get(n) or replace(c, parcelas=tn.como_a_base(
        c, dos_tirantes[carga_concentrada_piso.sem_a_posicao(n)].parcelas)) for n, c in elu.items()])
    acoes = {**modelo.acoes_elu, **etapas_do_conjunto.acoes_no_topo(modelo)}
    do_modelo = {t.id: (pav, t) for pav, t in lista}
    for e in modelo.tubuloes:
        d = modelo._dados_tubuloes[e.id]
        barras = valor_efetivo("estacas_armadura_barras_min", projeto.criterios, edificio.norma, edificio=edificio.id, elemento=e.id).valor
        try:
            res = tb.fuste_para_armar(d.geometria, d.parametros, e.nk_max, cabeca=d.topo, fck=d.fck)
        except ValueError as erro:                                  # concreto abaixo de C25
            modelo.sem_armadura[e.id] = str(erro)
            modelo.tubuloes = tuple(replace(x, sem_armadura=str(erro)) if x.id == e.id else x for x in modelo.tubuloes)
            continue
        topo, aviso = None, ()
        suas = [c.nome for c in modelo.combinacoes_de(e.id)] + [ec.marcada(c.nome, nome) for nome, m in modelo.etapas for c in m.combinacoes_de(e.id)]
        try:
            topo = _topo_do_tubulao(edificio, *do_modelo[e.id], {c: acoes[c] for c in suas if c in acoes}, d.geometria.fuste, 1000.0 * res.estrutural.fck / res.estrutural.gama_c)
            aviso = tuple(f"contato do pilar {c.pilar} no topo: em alguma combinação, parte da seção traciona; a tensão é a da seção não fissurada e pode ficar abaixo "
                          "da real" for c in topo.contatos if c.tracionado)
        except (ValueError, ZeroDivisionError, np.linalg.LinAlgError) as erro:
            aviso = (f"contato do pilar e fretagem do topo não verificados: {erro}",)
        modelo.tubuloes = tuple(replace(x, topo=topo, avisos=(*x.avisos, *aviso)) if x.id == e.id else x for x in modelo.tubuloes)
        modelo._gaiolas[e.id] = res, d.parametros, {"comprimento": d.parametros.tipos[tb.TIPO]["comp_arm_min"], "bitolas": bitolas, "uma_por_bloco": True,
                                                 "topo": {"do_topo": topo, "bitolas_estribo": do_escritorio},
                                                 "barras_min": round(float(barras)), "cobrimento": {"cobrimento_cm": 100.0 * d.cobrimento} if d.cobrimento else {}}


def _sapatas(projeto, edificio, snap, modelo: ModeloConjunto, por_modelo: dict) -> None:
    for sapatas in por_modelo.values():
        for s, casos in sapatas.values():
            casos[PESO_DO_BLOCO] = s.deslocamentos_do_peso()
    modelo._sapatas = por_modelo
    lista, tipos = [(pav, s) for _i, pav, s in msa.discretizadas(edificio, snap)], {c.id: c.tipo for c in snap.casos}
    modelo.sapatas_no_solo = tuple(sapatas_do_conjunto.elementos(edificio, modelo, lista, lambda c: cb.vento_principal(tipos, c.parcelas)))
    modelo.sapatas_no_solo = etapas_do_conjunto.nas_sapatas(modelo)
    modelo.sapatas -= len(lista)
    modelo.completo = bool(lista) or any(i in {s.id for pav in edificio.pavimentos for s in getattr(pav, "sapatas", ()) or ()} for i, _t in modelo.fora) or not (
        msa.tem_molas(edificio))


def calcular(projeto, edificio, resolver=None, checar=None, sapatas: bool = False, etapas: bool = True) -> ModeloConjunto:
    """Processa a interação. `resolver(projeto, edificio)` dá o `PorticoResolvido` (padrão: o guardado do mesmo modelo ou um novo).
    ValueError sem bloco com pilar e estacas, tubulão com pilar, sapata nem radier. `checar`: chamada nos pontos de parada, levanta a exceção de quem
    cancela. `sapatas`: também no edifício sem bloco nem tubulão. `etapas` False: sem as de montagem do pré-moldado, para quem só quer a bacia."""
    if not tem_fundacao_profunda(edificio) and not fundacoes_rasas.tem(edificio):
        raise ValueError("O edifício não tem blocos sobre estacas, tubulões, sapatas nem radier ligados a pilares.")
    if resolver is None:
        from estructo.execucao_global import portico_para_consulta

        def resolver(p, e):
            return portico_para_consulta(p, e, "interação solo-estrutura", checar=checar)
    from estructo.criterios import valor_efetivo
    from estructo.desenho import ferros
    from estructo.fundacoes.estacas.fundacalc.armadura import BITOLAS_LONGITUDINAIS
    do_escritorio = ferros.bitolas_disponiveis(projeto, edificio.norma)
    bitolas = tuple(b for b in BITOLAS_LONGITUDINAIS if b in do_escritorio)     # nenhuma: não dimensiona
    projeto = com_fundacao_discretizada(projeto, edificio, sapatas)
    portico = resolver(projeto, edificio)
    if checar is not None:
        checar()
    portico, da_forca = carga_concentrada_piso.com_os_casos(edificio, portico)
    snap, _resultados, combinacoes = portico[:3]
    nos_modelos = mbl.deslocamentos_das_fundacoes(projeto, edificio, portico)
    fundacoes, das_sapatas = ({m: par[i] for m, par in nos_modelos.items()} for i in (0, 1))
    todas, cargas = mbl.todas_as_estacas(projeto, edificio), mbl.cargas_usadas(snap)
    blocos = [(pav, b) for _i, pav, b in mbl.apoios_discretizados(edificio, snap)]
    for por_bloco in fundacoes.values():
        for _pav, b in blocos:
            f, casos = por_bloco[b.id]
            casos.update({c: f.subestrutura.estado(u) for c, u in casos.items()})
            casos[PESO_DO_BLOCO] = _deslocamentos_do_peso(f, mbl.peso_do_bloco(b))
    dentro = {b.id for _pav, b in blocos} | {x.id for _i, _pav, x in (*mbl.tubuloes_discretizados(edificio, snap), *msa.discretizadas(edificio, snap))}
    fora = [(d.elemento_id, d.mensagem) for d in snap.diagnosticos if d.codigo == mbl.CODIGO and d.elemento_id not in dentro]
    completas = [c for c in combinacoes if all(k in next(iter(p.values()))[1] for p in (*fundacoes.values(), *das_sapatas.values()) if p for k, _g in c.parcelas)]
    n_sapatas = sum(len(getattr(pav, "sapatas", ()) or ()) for pav in edificio.pavimentos)
    avisos = [re.sub(r"^[A-Z0-9-]+: ", "", a) for a in portico[3] if not a.startswith(INFORMATIVOS)]
    modelo = ModeloConjunto((), fora, completas, fundacoes, n_sapatas, avisos)
    if da_forca is not None:
        movel = carga_concentrada_piso.movel(projeto, edificio, completas, snap, da_forca)
        modelo.com_a_forca, modelo.da_bacia = carga_concentrada_piso.na_interacao(edificio, movel, da_forca, completas)
    modelo._com_tirantes = {m: par[2] for m, par in nos_modelos.items()}
    if etapas:
        modelo.etapas, das_etapas = etapas_do_conjunto.calcular(projeto, edificio, checar, sapatas)
        modelo.avisos += tuple(das_etapas)
    modelo.sem_etapas = not etapas and ec.tem_etapas(edificio)
    primeiro = next(iter(fundacoes.values()))
    modelo.elementos = tuple(sorted((_elemento(edificio, pav, b, todas[b.id], primeiro[b.id][0], cargas.get(b.id), modelo)
                                     for pav, b in blocos), key=lambda e: e.nome))
    distorcao, recalque, diferencial = (float(valor_efetivo(k, projeto.criterios, edificio.norma, edificio=edificio.id).valor) for k in
                                        ("fundacoes_distorcao_limite", "fundacoes_recalque_limite", "fundacoes_recalque_diferencial_limite"))
    modelo.distorcao_limite, modelo.recalque_limite, modelo.diferencial_limite = 1.0 / distorcao, recalque / 1000.0, diferencial / 1000.0
    modelo.fator_vertical = {m: mbl.fatores(projeto, edificio, m)[0] for m in fundacoes}
    modelo.rasas = fundacoes_rasas.do_edificio(projeto, edificio, portico, [*completas, *modelo.da_bacia])
    por_id = {p.id: p for p in pilares_da_fundacao(edificio)}
    for pav, b in blocos:
        pilares = [por_id[i] for i in b.pilares if i in por_id]
        modelo.lugares[b.id] = Lugar(todas[b.id].fonte, tuple(contorno_na_planta(b)),
                                     tuple((p.id, p.nome, *_centro_pilar(edificio, p, pav.id)) for p in pilares),
                                     tuple(_secao(edificio, p, pav.id) for p in pilares))
        comprimento, por, barras = (valor_efetivo(k, projeto.criterios, edificio.norma, edificio=edificio.id, elemento=b.id).valor for k in
                                    ("estacas_armadura_comprimento_min", "estacas_armadura_por", "estacas_armadura_barras_min"))
        modelo._gaiolas[b.id] = todas[b.id].fonte.res, todas[b.id].fonte.par, {"comprimento": float(comprimento), "bitolas": bitolas,
                                                                          "uma_por_bloco": por == "uma por bloco", "barras_min": round(float(barras))}
    _tubuloes(projeto, edificio, portico, modelo, bitolas, do_escritorio)
    _sapatas(projeto, edificio, snap, modelo, das_sapatas)
    return modelo
