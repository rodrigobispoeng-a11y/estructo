"""Verificação dos perfis de aço do edifício com os esforços do pórtico (MET.21, D-3075). Sem Qt.

Pilares por lance, vigas por vão e barras inteiras, pela NBR 8800:2024 (`barras`) e, nos dobrados, pela NBR 14762:2010 (`dobrados`).
Os esforços são os do pórtico elástico, com as combinações da NBR 8800 (Tabela 1) e os horizontais amplificados pelo γz no lugar do B2.
A flecha é a do vão em relação à reta entre os apoios, na combinação rara. Momento Mx no plano da alma, My no das mesas.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from functools import cached_property, lru_cache

import numpy as np

from estructo import criterios as cr
from estructo import resultados_grupos as rgp
from estructo.aco import barras as ba
from estructo.aco import dobrados as do
from estructo.aco import parafusos_transpasse as ptr
from estructo.aco import pilar_trelicado as pt
from estructo.aco import telha_no_giro as tg
from estructo.aco import terca_do_edificio as te
from estructo.aco import travamento as tv
from estructo.aco import viga_mista as vmi
from estructo.aco import torcao_com_quebra as tq
from estructo.aco import torcao_da_calha as tdc
from estructo.aco.forca_na_borda import DA_BORDA, NA_COBERTURA, NO_ALTO, NO_PISO, SE_MOVE, SEM_MOMENTO, NaBorda
from estructo.aco.barra_carregada import K_FLAMBAGEM, BALANCO, Verificacao
from estructo.aco.materiais import E, Aco
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.secoes import SecaoAco, secao
from estructo.analitico import combinacoes as cm
from estructo.analitico.aco import MEIA_AREA
from estructo.analitico import desaprumo as dp
from estructo.analitico import vento, vento_cobertura, vento_paredes
from estructo.cargas.somatorios import peso_especifico
from estructo.criterios.catalogo.metalicas import NAS_PECAS, SEM_TELHA, SIM, TELHA_COM_ANEXO_F
from estructo.fundacoes.blocos import cargas as cb
from estructo.modelo import aberturas_cobertura, aberturas_piso
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import fechamentos as fc
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo import vigas_mistas as mistas
from estructo.modelo.aberturas_metalicas import atravessadas
from estructo.modelo.conjuntos_metalicos import banzos_de_pilar, fazem_de_pilar, pilares_trelicados
from estructo.modelo.elementos import trechos_do_pilar
from estructo.unidades import formatar_grandeza

MOTIVOS = {"lance_pilar": "Pilar", "trecho_viga": "Viga", "barra_metalica": "Barra"}
SEM_TRAVAR = bm.PASSAM
COBERTURA = ("Terça", "Viga de cobertura", "Banzo", "Banzo inferior", "Diagonal", "Montante", bm.BARROTE, *bm.FECHAMENTO)
NAS_TELHAS = ("Terça", bm.LONGARINA)         # levam a sucção local e contam com as linhas de corrente
BANZOS, ALMA = ("Banzo", "Banzo inferior"), ("Montante", "Diagonal")
PILAR_TRELICADO = "Pilar treliçado"
LIGACAO_DO_VAO = "Ligação do vão da cobertura"
DO_VAO = "das peças do vão"
RESOLVE_NO_VAO = "As peças do contorno do vão torcem esta peça mais do que ela aguenta. Use nela um perfil mais grosso ou de mesa mais larga."
CURTO = 0.01                                 # m: a resistência do banzo sem flambagem da barra
SEGURA = 0.3                                 # cosseno: a barra da alma a menos disto do eixo da seção não segura a flambagem nele
GAMA_CONCRETO_NO_LOCAL = 1.35                # Tabela 1: peso próprio moldado no local, quando há laje no caso PP
MEDIA, GRANDE = 1.10, 1.40                   # 4.9.4: limites de Δ2/Δ1 da média e da grande deslocabilidade
REDUCAO_RIGIDEZ = 0.8                        # 4.9.7.1.2, na média deslocabilidade
CB_MAXIMO = 3.0
NA_BORDA = 0.35                              # m: a peça a até isto da reta entre as pontas do X é a borda do painel
MOMENTO_NA_PONTA = 0.02                      # AS.9g: do maior momento do vão; acima disto a ponta não conta como articulada na viga mista
AXIAL_DE_VIGA = 0.05                         # abaixo disto a viga não é barra comprimida nem tracionada: sem limite de esbeltez
CRITERIO_DO_ACO = {pf.W_HP: "metalicas_perfil_w", pf.U_LAMINADO: "metalicas_perfil_u_l", pf.CANTONEIRA: "metalicas_perfil_u_l",
                   pf.TUBO_RETANGULAR: "metalicas_perfil_tubo", pf.TUBO_CIRCULAR: "metalicas_perfil_tubo",
                   pf.U_DOBRADO: "metalicas_perfil_dobrado", pf.UE_DOBRADO: "metalicas_perfil_dobrado",
                   **{f: "metalicas_perfil_soldado" for f in pf.SOLDADO.values()}}
MX, MY, VY, VX = "Flexão no plano da alma (Mx)", "Flexão no plano das mesas (My)", "Cortante na alma", "Cortante nas mesas"


@dataclass(frozen=True)
class PerfilVerificado:
    elemento_id: str
    nome: str                               # "V1 vão 2", "P3 0,00 a 4,00", "B7"
    tipo: str                               # Pilar, Viga ou a função da barra
    perfil: str
    aco: str
    comprimento: float                      # m
    flambagem: tuple[float, float]          # KL em x e em y (m)
    destravado: float                       # Lb (m)
    barras: tuple[str, ...]                 # ids no pórtico
    local: str = ""                         # pavimento da viga
    verificacoes: tuple[Verificacao, ...] = ()      # da mais à menos solicitada; a esbeltez que atende fica por último
    motivo: str = ""                        # por que não foi verificada
    avisos: tuple[str, ...] = ()
    lances: tuple[tuple[str, int], ...] = ()        # do pilar: (planta, ocorrência) de cada lance por onde a peça passa

    banzos: tuple[str, ...] = ()            # do pilar treliçado inteiro: os ids dos banzos, que respondem por ele na tela
    costura: float = 0.0                    # AS.9g, da viga mista: mm²/m de armadura atravessando a viga
    sem_laje: str = ""                      # por que a peça com pinos se verificou só com o perfil

    @property
    def verificado(self) -> bool:
        return not self.motivo

    def e_de(self, elemento_id: str) -> bool:
        return elemento_id == self.elemento_id or elemento_id in self.banzos

    @property
    def aproveitamento(self) -> float | None:
        return self.verificacoes[0].aproveitamento if self.verificacoes else None

    @property
    def ok(self) -> bool:
        return self.verificado and all(v.ok for v in self.verificacoes)

    @property
    def situacao(self) -> str:
        return rgp.ATENDE if self.ok else rgp.NAO_ATENDE if self.verificado else rgp.SEM_DIMENSIONAMENTO


@dataclass(frozen=True)
class LigacaoVerificada(PerfilVerificado):
    """AS.9u2: as ligações iguais do contorno de um vão da cobertura; `perfil` é a cantoneira e `banzos`, as outras peças ligadas."""
    quantos: int = 0
    lugares: tuple = ()                              # [(id da peça, id do apoio, `ligacao_requadro.Cantoneira`)], para o 3D (AS.9u4)
    parafuso: tuple = ()                             # (ø em m, classe, m do furo à ponta da peça)


@dataclass
class ResultadoMetalicas:
    perfis: list[PerfilVerificado] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    ligacoes: list[LigacaoVerificada] = field(default_factory=list)         # à parte: não entram no aproveitamento do perfil

    @property
    def reprovados(self) -> list[PerfilVerificado]:
        return [p for p in self.perfis if p.verificado and not p.ok]

    @property
    def sem_verificacao(self) -> list[PerfilVerificado]:
        return [p for p in self.perfis if not p.verificado]

    @property
    def ligacoes_a_ver(self) -> list[LigacaoVerificada]:
        """As que não atendem ou não foram verificadas."""
        return [x for x in self.ligacoes if not x.ok]

    def por_elemento(self) -> dict[str, float]:
        """O maior aproveitamento de cada elemento verificado."""
        saida: dict[str, float] = {}
        for p in self.perfis:
            if p.aproveitamento is not None:
                saida[p.elemento_id] = max(saida.get(p.elemento_id, 0.0), p.aproveitamento)
        return saida


# --- peças ----------------------------------------------------------------------------------------------------------
@dataclass
class _Peca:
    elemento: object
    tipo: str
    perfil: str
    barras: list                            # BarraAnalitica em ordem
    x: list[float]                          # abscissas dos nós (m), a partir de 0
    rotulo: str = ""
    lx: float = 0.0
    ly: float = 0.0
    trechos: list[tuple[float, float]] = field(default_factory=list)
    segue: dict[int, tuple] = field(default_factory=dict)       # AS.9n: ponta (0 ou -1) → (a peça que continua o trecho, a ponta dela, quanto)
    livre: str = ""                         # ponta sem apoio: "i", "j" ou ""
    lances: tuple[tuple[str, int], ...] = ()
    continua: te.Continua | None = None     # MET.9g: a terça com transpasse, a linha inteira numa peça só
    motivo: str = ""                        # por que não dá para verificar
    telha: str = SEM_TELHA                  # D-3321: o que a telha faz pela terça
    um_vao: bool = False                    # rotulada nos dois apoios, sem balanço nem emenda
    notas: tuple[str, ...] = ()             # do modelo, para o relatório da peça

    @property
    def L(self) -> float:
        return self.x[-1]

    @property
    def comprimento_de_perfil(self) -> float:
        return bm.comprimento_de_perfil(self.elemento) if self.continua else self.L


class _Pecas:
    """Junta as barras de aço do snapshot em pilares por lance, vigas por vão e barras."""

    def __init__(self, edificio, snap, eixos, nas_pecas: bool):
        self.ed, self.snap, self.eixos, self.nas_pecas = edificio, snap, eixos, nas_pecas
        self.xyz = {n.id: (n.x, n.y, n.z) for n in snap.nos}
        self.perfil = {s.id: perfil_da_secao(s) for s in snap.secoes}
        self.elementos = {e.id: e for e in (*edificio.pilares, *edificio.barras_metalicas,
                                            *(v for p in edificio.pavimentos for v in p.vigas))}
        self.grupo = {n: n for n in self.xyz}                    # nós ligados por elo rígido são um só
        for b in snap.barras:
            if b.tipo == "elo_rigido":
                self.grupo[self.raiz(b.no_i)] = self.raiz(b.no_j)
        self.chegam = defaultdict(list)
        for b in snap.barras:
            if b.tipo != "elo_rigido" and b.origem:
                for n in (b.no_i, b.no_j):
                    self.chegam[self.raiz(n)].append(b)
        self.apoiados = {self.raiz(v.no) for v in snap.vinculos}
        self.banzos_de_pilar, self.de_pilar = banzos_de_pilar(edificio), fazem_de_pilar(edificio)
        self.macro_do_banzo = {i: set(c.barras.values()) for c in edificio.conjuntos_metalicos for i in c.barras.values() if i in self.banzos_de_pilar}
        self.linhas = bm.linhas_de_pilar(edificio)                # D-3180
        self._a_mais_nas_tercas = defaultdict(tuple)              # AS.9d: junto de um vão da cobertura
        for a in aberturas_cobertura.cargas_nas_tercas(edificio):
            self._a_mais_nas_tercas[a.apoio.id] += ((a.x0, a.x1, a.variavel),) if a.variavel else ()
        self.emendadas: list[str] = []
        self._soltas: dict[tuple, list] = defaultdict(list)       # AS.9n: (nó, tipo) → as peças que se encontram sem apoio de lado
        self.contidas: list[tv.Contida] = []                      # os pontos travados que contam na flambagem (D-3360)

    def raiz(self, n: str) -> str:
        while self.grupo[n] != n:
            self.grupo[n] = self.grupo[self.grupo[n]]
            n = self.grupo[n]
        return n

    def outras(self, no: str, *ids: str) -> list:
        return [b for b in self.chegam[self.raiz(no)] if b.origem[0].elemento_id not in ids]

    def direcao(self, b):
        return self.eixos[b.id][0]

    def funcao(self, b) -> str:
        return getattr(self.elementos.get(b.origem[0].elemento_id), "funcao", "") if b.origem[0].motivo == "barra_metalica" else ""

    def trava(self, no: str, ids, eixo) -> bool:
        """Se chega ao nó uma peça que segura o deslocamento na direção `eixo`."""
        return any(abs(float(np.dot(self.direcao(b), eixo))) > 0.5 and (self.funcao(b) not in bm.SECUNDARIAS or self.nas_pecas)
                   for b in self.outras(no, *ids))

    def _na_outra_ponta(self, b, no: str) -> str:
        """A raiz do nó da outra ponta da barra `b`, que chega a `no`."""
        i, j = self.raiz(b.no_i), self.raiz(b.no_j)
        return j if i == self.raiz(no) else i

    def corrente_segura(self, no: str, eixo) -> bool:
        """D-3147: se a linha de corrente que passa pelo nó da terça ou da longarina (de direção `eixo`) chega a uma corrente inclinada, que a
        leva ao apoio, ou a uma peça que não é terça nem longarina. Linha que só liga umas às outras não segura nenhuma."""
        vistos, fila = set(), [self.raiz(no)]
        while fila:
            n = fila.pop()
            if n in vistos:
                continue
            vistos.add(n)
            correntes = [b for b in self.chegam[n] if self.funcao(b) == bm.CORRENTE]
            if any(abs(float(np.dot(self.direcao(b), eixo))) > SEGURA for b in correntes):
                return True
            if len(vistos) > 1 and any(self.funcao(b) not in (*NAS_TELHAS, bm.CORRENTE, bm.MAO, bm.BARROTE) for b in self.chegam[n]):
                return True
            fila += [self._na_outra_ponta(b, n) for b in correntes]
        return False

    def mao_segura(self, o, no: str) -> bool:
        """D-3149: se a mão-francesa `o`, que chega a `no`, vem de uma terça cuja linha chega a um nó do contraventamento da cobertura."""
        longe = self._na_outra_ponta(o, no)
        return any(self.funcao(b) == "Terça" and self._contraventada(longe, self.direcao(b)) for b in self.chegam[longe])

    def linha_de_travamento(self, no: str, eixo) -> tuple[list, list]:
        """D-3360: (barras da reta que passa pelo nó na direção `eixo`, [(diagonal que a segura, nó)])."""
        vistos, fila, retas, diagonais = set(), [self.raiz(no)], {}, {}
        while fila:
            n = fila.pop()
            if n in vistos:
                continue
            vistos.add(n)
            for b in self.chegam[n]:
                cosseno = abs(float(np.dot(self.direcao(b), eixo)))
                if self.funcao(b) in SEM_TRAVAR and cosseno > SEGURA:
                    diagonais[(b.id, n)] = (b, n)
                elif self.funcao(b) not in bm.NAO_CRUZAM and cosseno > 0.98:
                    retas[b.id] = b
                    fila.append(self._na_outra_ponta(b, n))
        return list(retas.values()), list(diagonais.values())

    def linha_de_correntes(self, no: str, eixo) -> tuple[list, list, list]:
        """D-3360: (correntes da linha que passa pelo nó da terça de direção `eixo`, [(corrente inclinada, nó)], nós presos a outra peça)."""
        vistos, fila, retas, inclinadas, presos = set(), [self.raiz(no)], {}, {}, []
        while fila:
            n = fila.pop()
            if n in vistos:
                continue
            vistos.add(n)
            if len(vistos) > 1 and any(self.funcao(b) not in (*NAS_TELHAS, bm.CORRENTE, bm.MAO, bm.BARROTE) for b in self.chegam[n]):
                presos.append(n)
            for b in self.chegam[n]:
                if self.funcao(b) != bm.CORRENTE:
                    continue
                if abs(float(np.dot(self.direcao(b), eixo))) > SEGURA:
                    inclinadas[(b.id, n)] = (b, n)
                else:
                    retas[b.id] = b
                    fila.append(self._na_outra_ponta(b, n))
        return list(retas.values()), list(inclinadas.values()), presos

    def _segue_igual(self, no: str, p: _Peca) -> bool:
        """Se no nó do fim da peça começa outra da mesma função e do mesmo lado do pórtico, como na cumeeira."""
        return any(self.funcao(o) == p.tipo and abs(float(np.dot(self.direcao(o), self.direcao(p.barras[0])))) > 0.7
                   for o in self.outras(no, p.elemento.id))

    def todas(self) -> list[_Peca]:
        por_elemento = defaultdict(list)
        for b in self.snap.barras:
            if b.tipo != "elo_rigido" and b.origem and b.origem[0].motivo in MOTIVOS and self.perfil.get(b.secao_id):
                por_elemento[(b.origem[0].elemento_id, b.origem[0].ocorrencia)].append(b)
        saida = []
        for (ident, _oc), bs in por_elemento.items():
            e, motivo = self.elementos.get(ident), bs[0].origem[0].motivo
            if e is None:
                continue
            eixo = self.direcao(bs[0])
            bs.sort(key=lambda b: float(np.dot(self.xyz[b.no_i], eixo)) + float(np.dot(self.xyz[b.no_j], eixo)))
            if motivo == "lance_pilar" or ident in self.linhas:
                continue
            corta = self._apoio_da_viga if motivo == "trecho_viga" else self._apoio_da_terca if e.funcao in NAS_TELHAS else lambda *_: False
            if getattr(e, "transpasses", ()):
                saida.append(self._continua(e, bs))
                continue
            partes = self._partir(bs, lambda no: corta(no, ident))
            for k, parte in enumerate(partes, 1):
                p = self._peca(e, "Viga" if motivo == "trecho_viga" else e.funcao, parte)
                p.rotulo = e.nome + (f" vão {k}" if len(partes) > 1 else "")
                self._comprimentos(p, ident)
                saida.append(p)
        self._de_uma_agua_a_outra()
        pilares = defaultdict(list)                              # o pilar inteiro, com todos os pavimentos
        for (ident, _oc), bs in por_elemento.items():
            if bs[0].origem[0].motivo == "lance_pilar" and ident in self.elementos:
                pilares[ident] += bs
            elif ident in self.linhas:
                pilares[self.linhas[ident]] += bs
        for bs in pilares.values():
            saida += self._do_pilar(bs)
        return saida

    def _apoio_da_viga(self, no: str, ident: str) -> bool:
        return self.raiz(no) in self.apoiados or any(
            b.origem[0].motivo == "lance_pilar" or b.origem[0].elemento_id in self.de_pilar for b in self.outras(no, ident))

    def _apoio_da_terca(self, no: str, ident: str, atravessada=None, entre=None) -> bool:
        """`atravessada`: a direção da terça, para só contar a peça que passa atravessada a ela. `entre`: só estas das que chegam ao nó."""
        return any((b.origem[0].motivo != "barra_metalica" or self.funcao(b) in ("Viga de cobertura", "Banzo", "Montante", "Barra", bm.MONTANTE, bm.PILAR) or self._passa_o_barrote(b, no))
                   and (atravessada is None or abs(float(np.dot(self.direcao(b), atravessada))) < 0.87) for b in (self.outras(no, ident) if entre is None else entre))

    def _passa_o_barrote(self, b, no: str) -> bool:
        """AS.9d: o barrote segura a terça cortada e a travessa que chegam no meio dele; nas pontas é ele que se apoia na terça."""
        return self.funcao(b) == bm.BARROTE and sum(o.origem[0].elemento_id == b.origem[0].elemento_id for o in self.chegam[self.raiz(no)]) > 1

    def _trava_a_terca(self, b, ident: str) -> bool:
        """Se no início da barra `b` da terça chega o que a segura de lado."""
        return self._chega_peca(b, ident) if self.nas_pecas else self.corrente_segura(b.no_i, self.direcao(b))

    def _chega_peca(self, b, ident: str) -> bool:
        """Se no início da barra `b` chega, de través, uma peça que trava. O barrote que acaba ali apoia-se nela, não a trava (AS.9d)."""
        return any(self.funcao(o) not in SEM_TRAVAR and (self.funcao(o) != bm.BARROTE or self._passa_o_barrote(o, b.no_i))
                   and abs(float(np.dot(self.direcao(o), self.direcao(b)))) < 0.87 for o in self.outras(b.no_i, ident))

    def _continua(self, e, bs) -> _Peca:
        """D-3320: a terça com transpasse, do primeiro ao último pórtico."""
        p = self._peca(e, e.funcao, bs)
        p.rotulo = e.nome
        nos = [bs[0].no_i, *(b.no_i for b in bs[1:]), bs[-1].no_j]
        # a viga que corre junto da terça, como a do beiral, não conta como apoio dela
        apoios = tuple(x for x, no in zip(p.x, nos) if self.raiz(no) in self.apoiados or self._apoio_da_terca(no, e.id, atravessada=self.direcao(bs[0])))
        travados = tuple(p.x[k] for k, b in enumerate(bs[1:], 1) if p.x[k] not in apoios and self._trava_a_terca(b, e.id))
        _x, largura, altura = self.eixos[bs[0].id]
        p.continua = te.Continua(p.L, apoios, travados, e.transpasses, tuple(map(float, altura)), tuple(map(float, largura)), e.carga_variavel, self._a_mais_nas_tercas.get(e.id, ()))
        cortes = sorted({*p.continua.cortes, *travados})
        p.trechos = list(zip(cortes, cortes[1:]))
        self._contida(p, largura, sorted({0.0, p.L, *apoios, *travados}), [(x, no, self._como(p, no)) for x, no in zip(p.x, nos) if x in travados])
        kl = p.continua.flambagem()
        p.lx, p.ly = (max(v[i] for v in kl) for i in (0, 1))
        solta = {x.id for x in bs}
        if any(x not in apoios and [b for b in self.chegam[self.raiz(no)] if b.id not in solta] for x, no in ((0.0, nos[0]), (p.x[-1], nos[-1]))):
            p.motivo = "a terça com transpasse está emendada noutra barra fora do apoio: lance uma barra só"
        return p

    def _partir(self, bs, corta) -> list[list]:
        partes = [[bs[0]]]
        for a, b in zip(bs, bs[1:]):
            if corta(b.no_i) or corta(a.no_j) or a.secao_id != b.secao_id:
                partes.append([])
            partes[-1].append(b)
        return partes

    def _peca(self, e, tipo, bs) -> _Peca:
        x = [0.0]
        for b in bs:
            x.append(x[-1] + cm._comprimento(self.snap, b))  # noqa: SLF001
        return _Peca(e, tipo, self.perfil[bs[0].secao_id], list(bs), x)

    def _contraventada(self, no: str, eixo) -> bool:
        """Se a linha reta de peças que passa pelo nó na direção `eixo` chega a uma diagonal que a segura ao longo dela."""
        vistos, fila = set(), [self.raiz(no)]
        while fila:
            n = fila.pop()
            if n in vistos:
                continue
            vistos.add(n)
            for b in self.chegam[n]:
                cosseno = abs(float(np.dot(self.direcao(b), eixo)))
                if self.funcao(b) in SEM_TRAVAR and cosseno > SEGURA:
                    return True
                if self.funcao(b) not in bm.NAO_CRUZAM and cosseno > 0.98:
                    fila += [self.raiz(b.no_i), self.raiz(b.no_j)]
        return False

    def segura_pilar(self, no: str, dele: set[str], eixo) -> bool:
        """Se ao nó de um pilar treliçado chega, de fora das barras `dele`, uma viga, um contraventamento ou uma barra contraventada na direção
        `eixo`: é o que segura o pilar de um perfil só, com as barras soltas dependendo de contraventamento."""
        for b in self.chegam[self.raiz(no)]:
            if b.origem[0].elemento_id in dele:
                continue
            cosseno, solta = abs(float(np.dot(self.direcao(b), eixo))), b.origem[0].motivo == "barra_metalica"
            if self.funcao(b) in SEM_TRAVAR and cosseno > SEGURA or cosseno > 0.5 and (
                    not solta or self.nas_pecas or self.funcao(b) in (*BANZOS, "Viga de cobertura") or self._contraventada(no, self.direcao(b))):
                return True
        return False

    def _do_banzo(self, p: _Peca, ident: str) -> None:
        """D-3141: o banzo contínuo flamba entre os nós da alma no plano da treliça e, fora dele, entre as linhas de terças ou escoras que chegam
        a um nó de contraventamento; com o critério de travamento nas peças, entre todas as que chegam a ele."""
        _x, largura, altura = self.eixos[p.barras[0].id]
        nos = [p.barras[0].no_i, *(b.no_i for b in p.barras[1:]), p.barras[-1].no_j]
        comprimentos, livres, da_alma = {}, [], set()
        for k in (0, len(nos) - 1):
            segue = [b for b in self.chegam[self.raiz(nos[k])] if b.id not in {x.id for x in p.barras}]
            livres.append(not segue and self.raiz(nos[k]) not in self.apoiados)
        for nome, eixo in (("x", altura), ("y", largura)):
            def seguro(k: int, eixo=eixo) -> bool:
                # a mão-francesa só segura de lado (D-3149): no plano da treliça ela leva à terça, que é flexível
                return any(self.funcao(o) not in SEM_TRAVAR and (self.funcao(o) != bm.MAO or abs(eixo[2]) < 0.5) and abs(float(np.dot(self.direcao(o), eixo))) > SEGURA
                           and (self.funcao(o) in ALMA or self.nas_pecas or self._contraventada(nos[k], self.direcao(o))
                                or self.funcao(o) == bm.MAO and self.mao_segura(o, nos[k]))
                           for o in self.outras(nos[k], ident)) or ident in self.banzos_de_pilar and self.segura_pilar(nos[k], {ident}, eixo)
            presos = [0.0, p.L]
            for k in range(1, len(nos) - 1):
                if seguro(k):
                    presos.append(p.x[k])
                    if any(self.funcao(o) in ALMA and abs(float(np.dot(self.direcao(o), eixo))) > SEGURA for o in self.outras(nos[k], ident)):
                        da_alma.add((nome, k))
            presos.sort()
            if ident in self.banzos_de_pilar:                    # com o alto, como o pilar de um perfil só
                contam = [k for k, no in enumerate(nos) if self.raiz(no) not in self.apoiados and self.segura_pilar(no, self.macro_do_banzo[ident], eixo)]
            else:
                contam = [k for k, no in enumerate(nos) if (nome, k) not in da_alma and (
                    p.x[k] in presos[1:-1] or nome == "y" and k in (0, len(nos) - 1) and self._segue_igual(no, p))]
            contida = self._contida(p, eixo, presos, [(p.x[k], nos[k], tv.LINHA) for k in contam], False, "Pilar" if ident in self.banzos_de_pilar else "")
            trechos = list(zip(presos, presos[1:]))
            for k in (0, len(nos) - 1):
                if nome == "y" and k in contam and not seguro(k):
                    self._ponta_solta(p, contida, nos, k, presos)
            balanco = {q for q, livre in ((0, livres[0]), (len(trechos) - 1, livres[1])) if livre}
            comprimentos[nome] = max((b - a) * (K_FLAMBAGEM[BALANCO] if q in balanco else 1.0) for q, (a, b) in enumerate(trechos))
        p.lx, p.ly, p.trechos = comprimentos["x"], comprimentos["y"], trechos

    def _comprimentos(self, p: _Peca, ident: str) -> None:
        if p.tipo in BANZOS:
            self._do_banzo(p, ident)
            return
        cortes = [0.0, p.L]
        if self.nas_pecas:
            for k, b in enumerate(p.barras[1:], 1):
                if self._chega_peca(b, ident):
                    cortes.append(p.x[k])
        elif p.tipo in (*NAS_TELHAS, "Viga de cobertura"):
            for k, b in enumerate(p.barras[1:], 1):
                if (self._trava_a_terca(b, ident) if p.tipo in NAS_TELHAS else
                        any(self.funcao(o) == bm.MAO and self.mao_segura(o, b.no_i) for o in self.outras(b.no_i, ident))):
                    cortes.append(p.x[k])
        cortes = sorted(set(cortes))
        p.trechos = list(zip(cortes, cortes[1:]))
        nos = [p.barras[0].no_i, *(b.no_i for b in p.barras[1:]), p.barras[-1].no_j]
        presos, nas_pontas = set(cortes), {}
        for k in (0, len(nos) - 1) if p.tipo == "Viga de cobertura" else ():
            if self._segue_igual(nos[k], p):
                junto = self._terca_junto(p, nos, k)
                nas_pontas[k if junto is None else junto] = tv.LINHA
                if junto is not None:
                    presos = presos - {p.x[k]} | {p.x[junto]}
        contida = self._contida(p, self.eixos[p.barras[0].id][1], sorted(presos), [(x, no, self._como(p, no)) for k, (x, no) in enumerate(zip(p.x, nos))
                                                                                   if x in cortes[1:-1] and k not in nas_pontas]
                                + [(p.x[k], nos[k], como) for k, como in nas_pontas.items()])
        for k in (0, len(nos) - 1):
            if nas_pontas and k not in nas_pontas and self._segue_igual(nos[k], p):
                self._ponta_solta(p, contida, nos, k, cortes, True)
        for ponta, no in (("i", p.barras[0].no_i), ("j", p.barras[-1].no_j)):
            segue = [b for b in self.chegam[self.raiz(no)] if b.id not in {x.id for x in p.barras}]
            if not segue and self.raiz(no) not in self.apoiados:
                p.livre = ponta
        k = K_FLAMBAGEM[BALANCO] if p.livre else 1.0
        p.lx, p.ly = k * p.L, k * max(b - a for a, b in p.trechos)
        self._emendada(p)

    def _terca_junto(self, p: _Peca, nos, k: int) -> int | None:
        """AS.9n (D-3588): o nó da terça desta água junto da cumeeira, quando a peça acaba entre duas terças e nada a segura na ponta."""
        def presa(no: str) -> bool:
            return any(self.funcao(o) not in bm.NAO_CRUZAM and abs(float(np.dot(self.direcao(o), self.eixos[p.barras[0].id][1]))) > 0.87
                       and self._contraventada(no, self.direcao(o)) for o in self.outras(no, p.elemento.id))
        perto = [q for q in range(1, len(nos) - 1) if abs(p.x[q] - p.x[k]) < cj.VAO_DA_CUMEEIRA / 2 and presa(nos[q])]
        return min(perto, key=lambda q: abs(p.x[q] - p.x[k])) if perto and not presa(nos[k]) else None

    def _como(self, p: _Peca, no: str) -> str:
        """Por onde vai a força do ponto travado no meio da peça."""
        if p.tipo in NAS_TELHAS:
            return tv.CORRENTES if self.corrente_segura(no, self.direcao(p.barras[0])) else tv.LINHA
        return tv.LINHA if self.nas_pecas else tv.MAOS

    def _contida(self, p: _Peca, eixo, presos, pontos, fletida: bool = True, tipo: str = "") -> tv.Contida | None:
        if not pontos:
            return None
        self.contidas.append(tv.Contida(p.rotulo or p.elemento.nome, tipo or p.tipo, p.barras, p.x, np.asarray(eixo, dtype=float), list(presos),
                                        pontos, fletida, self.direcao(p.barras[0])))
        return self.contidas[-1]

    def _ponta_solta(self, p: _Peca, contida, nos, k: int, presos, resolvida: bool = False) -> None:
        """AS.9n: guarda, para `_de_uma_agua_a_outra`, a ponta que continua noutra peça e em que nada segura. `resolvida`: a contida já não conta com ela."""
        q = min((q for q in range(len(nos)) if p.x[q] in presos and q != k), key=lambda q: abs(p.x[q] - p.x[k]))
        self._soltas[self.raiz(nos[k]), p.tipo].append((p, contida, k, abs(p.x[q] - p.x[k]), nos[q] if 0 < q < len(nos) - 1 else None, resolvida))

    def _de_uma_agua_a_outra(self) -> None:
        """AS.9n (D-3588): com uma terça de cada lado da cumeeira, as peças que se encontram nela estão seguras nas terças ou na mão-francesa de
        uma delas, e não na ponta: o comprimento destravado vai do último ponto seguro de uma ao da outra."""
        for soltas in self._soltas.values():
            junto = cj.VAO_DA_CUMEEIRA / 2
            if len(soltas) != 2 or not any(s[5] or s[3] < junto for s in soltas):
                continue
            for (p, contida, k, d, _no, resolvida), (_p, _c, _k, da_outra, no_dela, _r) in zip(soltas, soltas[::-1]):
                ponta = 0 if k == 0 else -1
                a, b = p.trechos[ponta]
                p.trechos[ponta] = (a - da_outra, b) if k == 0 else (a, b + da_outra)
                p.segue[ponta] = (_p, 0 if _k == 0 else -1, da_outra)
                p.ly = max(p.ly, d + da_outra)
                if contida is None or resolvida:
                    continue
                x = p.x[k]
                contida.pontos[:] = [q for q in contida.pontos if q[0] != x]
                if d < junto:
                    contida.presos.remove(x)
                elif no_dela is not None:                    # quem segura esta água é o ponto da outra
                    contida.pontos.append((x, no_dela, tv.LINHA))

    def _emendada(self, p: _Peca) -> None:
        """D-3181: a barra que segue na mesma reta por um nó em que nada mais chega não é segura ali: flamba com as que a continuam. A linha de
        corrente e a mão-francesa que chegam à emenda só seguram de lado, e só quando levam a um ponto fixo (D-3147, D-3149)."""
        linha = {"x": p.L, "y": p.L}
        livre, outras = bool(p.livre), {x.id for x in p.barras}
        for no, b in ((p.barras[0].no_i, p.barras[0]), (p.barras[-1].no_j, p.barras[-1])):
            solta_de_lado = True
            while self.raiz(no) not in self.apoiados:
                chegam = [o for o in self.chegam[self.raiz(no)] if o.id not in outras]
                de_lado = [o for o in chegam if self.funcao(o) in (bm.CORRENTE, bm.MAO)]
                seguem = [o for o in chegam if o not in de_lado]
                if not seguem:
                    livre = True
                    break
                if len(seguem) > 1 or abs(float(np.dot(self.direcao(seguem[0]), self.direcao(b)))) < 0.9995:
                    break
                if self.corrente_segura(no, self.direcao(b)) if p.tipo in NAS_TELHAS else any(
                        self.funcao(o) == bm.MAO and self.mao_segura(o, no) for o in de_lado):
                    solta_de_lado = False
                b = seguem[0]
                outras.add(b.id)
                trecho = cm._comprimento(self.snap, b)  # noqa: SLF001
                linha["x"] += trecho
                linha["y"] += trecho if solta_de_lado else 0.0
                no = b.no_j if self.raiz(b.no_i) == self.raiz(no) else b.no_i
        if len(outras) > len(p.barras):
            k = K_FLAMBAGEM[BALANCO] if livre else 1.0
            p.lx = max(p.lx, k * linha["x"])
            if linha["y"] > p.L:
                p.ly = max(p.ly, k * linha["y"])
            self.emendadas.append(p.elemento.nome)

    def _do_pilar(self, bs) -> list[_Peca]:
        """O pilar do pavimento ou as barras com a função Pilar que seguem na mesma reta (D-3180)."""
        def dono(b):
            return b.origem[0].elemento_id
        ids, sobe = {dono(b) for b in bs}, self.direcao(bs[0])
        sobe = np.array((0.0, 0.0, 1.0)) if bs[0].origem[0].motivo == "lance_pilar" else sobe if sobe[2] >= 0 else -np.asarray(sobe)

        def altura_do(n):
            return float(np.dot(self.xyz[n], sobe))
        bs = sorted(bs, key=lambda b: altura_do(b.no_i) + altura_do(b.no_j))
        nos = [min((b.no_i, b.no_j), key=altura_do) for b in bs]
        nos.append(max((bs[-1].no_i, bs[-1].no_j), key=altura_do))
        comp = [cm._comprimento(self.snap, b) for b in bs]  # noqa: SLF001
        x = [0.0, *np.cumsum(comp).tolist()]
        _e, largura, altura = self.eixos[bs[0].id]
        # flambagem em x (no plano da alma): segura quem chega na direção da altura; em y, na da largura
        lances = {}
        for nome, eixo in (("x", altura), ("y", largura)):
            presos = [0, *(k for k in range(1, len(nos)) if self.trava(nos[k], ids, eixo))]
            lances[nome] = []
            if len(presos) > 1:                                  # o alto também: é por ele que o comprimento vai só até ali
                self.contidas.append(tv.Contida(self.elementos[dono(bs[0])].nome, "Pilar", bs, x, np.asarray(eixo, dtype=float), [x[k] for k in presos] + (
                    [x[-1]] if presos[-1] != len(nos) - 1 else []), [(x[k], nos[k], tv.LINHA) for k in presos[1:]], nome == "y", sobe))
            for k in range(len(bs)):
                a = max(p for p in presos if p <= k)
                b = min((p for p in presos if p > k), default=None)
                lances[nome].append(x[b] - x[a] if b is not None else K_FLAMBAGEM[BALANCO] * (x[-1] - x[a]))
        partes, atual = [], [0]
        for k in range(1, len(bs)):
            if bs[k].secao_id != bs[k - 1].secao_id or dono(bs[k]) != dono(bs[k - 1]) or any(
                    self.funcao(o) not in bm.NAO_CRUZAM for o in self.outras(nos[k], *ids)):
                partes.append(atual)
                atual = []
            atual.append(k)
        partes.append(atual)
        saida, trechos = [], {}
        for ks in partes:
            e = self.elementos[dono(bs[ks[0]])]
            desce = bs[ks[0]].no_i != nos[ks[0]] and bs[ks[0]].origem[0].motivo != "lance_pilar"       # lançada de cima para baixo
            p = self._peca(e, "Pilar", [bs[k] for k in (reversed(ks) if desce else ks)])
            z0, z1 = self.xyz[nos[ks[0]]][2], self.xyz[nos[ks[-1] + 1]][2]
            p.rotulo = e.nome + (f" de {z0:.2f} a {z1:.2f}".replace(".", ",") if sum(dono(bs[q[0]]) == e.id for q in partes) > 1 else "")
            p.lx, p.ly = (max(lances[n][k] for k in ks) for n in ("x", "y"))
            p.trechos = [(0.0, p.L)]
            if hasattr(e, "lances"):
                trechos = trechos or trechos_do_pilar(self.ed, e)
                p.lances = tuple((t.topo.pavimento_id, t.topo.indice) for t in trechos if t.topo.cota > z0 + 1e-6 and t.base.cota < z1 - 1e-6)
            saida.append(p)
        return saida


def perfil_da_secao(s) -> str:
    """O perfil do catálogo de uma `SecaoAnalitica` de aço; vazio nas de concreto."""
    return s.fonte.removeprefix("catalogo_") if s.fonte.startswith("catalogo_") else ""


# --- combinações ----------------------------------------------------------------------------------------------------
def combinacoes(projeto, edificio, snap, resultados) -> tuple[list, list, list[str]]:
    """(últimas já com a 2ª ordem global, raras de serviço, avisos)."""
    def v(chave):
        return cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id).valor
    base, psi = cm.coeficientes_do_projeto(projeto, edificio)
    gg, gq, gv = v("metalicas_gama_permanente"), v("metalicas_gama_variavel"), v("metalicas_gama_vento")
    gpp = v("metalicas_gama_peso_proprio")
    if any(p.lajes for p in edificio.pavimentos):
        gpp = max(gpp, GAMA_CONCRETO_NO_LOCAL)
    coef = replace(base, gama_g=gg, gama_g_favoravel=1.0, gama_q=gq)
    combs, avisos = cm.combinacoes(snap.casos, coef, psi, pares_que_somam=cm.pares_do_projeto(projeto, edificio))
    ultimas, raras = [], []
    vistas = set()
    for c in combs:
        if c.finalidade == cb.CARACTERISTICA:
            raras.append(c)
        if c.finalidade != cb.ELU:
            continue
        parcelas = tuple((n, gpp if n == "PP" and abs(f - gg) < 1e-9 else f * gv / gq if n.startswith("Vento") else f) for n, f in c.parcelas)
        if parcelas not in vistas:
            vistas.add(parcelas)
            ultimas.append(replace(c, parcelas=parcelas, regra="NBR 8800:2024, 4.8.7.2"))
    ultimas, mais = _segunda_ordem(snap, resultados, ultimas)
    return ultimas, raras, [*avisos, *mais]


def fator_b2(gama: float) -> float | None:
    """Amplificação dos horizontais pelo γz. Na média deslocabilidade a rigidez cai a 80 % (4.9.7.1.2) e Δ2/Δ1 = 1/(1 − ρ) vira
    1/(1 − ρ/0,8), com ρ = 1 − 1/γz. None na grande deslocabilidade."""
    if gama <= MEDIA:
        return max(gama, 1.0)
    if gama > GRANDE:
        return None
    return 1.0 / (1.0 - (1.0 - 1.0 / gama) / REDUCAO_RIGIDEZ)


def _segunda_ordem(snap, resultados, combs) -> tuple[list, list[str]]:
    hor = dp.horizontais(snap, [c.id for c in snap.casos])
    if not hor:
        return combs, ["Sem vento nem desaprumo no pórtico: a verificação não tem as forças horizontais mínimas (NBR 8800:2024, 4.9.7)."]
    saida, maior, fora = [], 1.0, 0
    with cm.deslocamentos_guardados():
        for c in combs:
            if not any(n in hor for n, _f in c.parcelas):
                saida.append(c)
                continue
            g = dp.gama_z(snap, resultados, c)
            sem_tombamento = g.valor is None and any(a.startswith(("S6-GAMA-Z-SEM-HORIZONTAL", "S6-GAMA-Z-M1")) for a in g.avisos)
            gama = 1.0 if sem_tombamento else g.valor if g.valor is not None else math.inf
            k = fator_b2(gama)
            if k is None:
                fora += 1
                k = max(1.0, gama) if math.isfinite(gama) else 1.0
            maior = max(maior, gama)
            saida.append(replace(c, parcelas=tuple((n, f * k if n in hor else f) for n, f in c.parcelas)))
    avisos = []
    if fora:
        avisos.append(f"Grande deslocabilidade em {fora} combinações (γz {maior:.2f}): a amplificação dos horizontais não vale "
                      "(NBR 8800:2024, 4.9.7). Enrijeça a estrutura antes de usar estes resultados.".replace(f"{maior:.2f}", _n(maior)))
    elif maior > MEDIA:
        avisos.append(f"Média deslocabilidade: γz até {_n(maior)}; horizontais amplificados com a rigidez a 80 %.")
    return saida, avisos


def _n(v: float) -> str:
    return "acima do limite" if math.isinf(v) else f"{v:.2f}".replace(".", ",")


# --- verificação ----------------------------------------------------------------------------------------------------
class _Pior(dict):
    def por(self, nome, sd, rd, unidade, combo, modo="", x=None, item="", passos=(), razao=None) -> None:
        razao = (sd / rd if rd else math.inf) if razao is None else razao
        if nome not in self or razao > self[nome].aproveitamento:
            self[nome] = Verificacao(nome, float(sd), float(rd), unidade, float(razao), combo, modo, x, item, tuple(passos))


@lru_cache(maxsize=20000)
def _rd_mx(s: SecaoAco, aco: Aco, dobrado: bool, lb: float, cb_: float) -> ba.Resistencia:
    return do.flexao_x(s, aco, lb, cb_) if dobrado else ba.flexao_x(s, aco, lb, cb_)


@lru_cache(maxsize=4096)
def _rd_fixas(s: SecaoAco, aco: Aco, dobrado: bool, lx: float, ly: float, lb: float) -> dict:
    """As resistências que não dependem da combinação, cada uma ou o motivo de não haver."""
    m = do if dobrado else ba

    def tentar(f):
        try:
            return f()
        except ba.NaoPrevisto as erro:
            return str(erro)
    def comprimida():
        if s.forma == "L" and abs(s.h - s.b) < 1e-6:
            return ba.compressao_por_uma_aba(s, aco, max(lx, ly))
        return m.compressao(s, aco, lx, ly)
    return {"C": tentar(comprimida), "T": tentar(lambda: m.tracao(s, aco)),
            "MY": tentar(lambda: do.flexao_y(s, aco, lb) if dobrado else ba.flexao_y(s, aco)),
            "VY": tentar(lambda: m.cortante_y(s, aco)), "VX": tentar(lambda: m.cortante_x(s, aco))}


@lru_cache(maxsize=4096)
def _anexo_f(s: SecaoAco, aco: Aco, dobrado: bool, vao: float, um_vao: bool) -> ba.Resistencia | str:
    """Resistência à sucção com a telha na mesa tracionada, ou por que o Anexo F não vale."""
    if not dobrado:
        return "o anexo é só para perfil dobrado"
    if not um_vao:
        return "o anexo pede terça biapoiada ou com transpasse"
    try:
        return do.flexao_sob_telha(s, aco, vao)
    except ba.NaoPrevisto as motivo:
        return str(motivo)


def _exigir(r):
    if isinstance(r, str):
        raise ba.NaoPrevisto(r)
    return r


def _cb(x, m, a, b) -> float:
    dentro = (x >= a - 1e-9) & (x <= b + 1e-9)
    ma, mb, mc = (float(np.interp(a + k * (b - a) / 4, x, m)) for k in (1, 2, 3))
    # arredonda para baixo, a favor da segurança, para reaproveitar a conta
    return math.floor(min(ba.fator_cb(float(np.abs(m[dentro]).max()), ma, mb, mc), CB_MAXIMO) * 20 + 1e-9) / 20


def _verificar_peca(p: _Peca, aco: Aco, nomes: list[str], x: np.ndarray, esf: np.ndarray, alem=None, calha=None) -> tuple[_Pior, list[str]]:
    """`esf`: combinação × estação × (N, Vy, Vz, T, My, Mz) locais; o y local é o x da seção e a tração é positiva. `alem` (AS.9n): as abscissas e os
    momentos Mx com os do trecho que continua na outra peça, para o Cb. `calha` (AS.9p): a torção da calha."""
    s, dobrado = secao(p.perfil), pf.perfil(p.perfil).familia in (pf.U_DOBRADO, pf.UE_DOBRADO)
    n, vx, vy, mx, my = -esf[..., 0], esf[..., 1], esf[..., 2], esf[..., 4], esf[..., 5]
    pior, avisos = _Pior(), []
    lb = max(b - a for a, b in p.trechos)
    r = _rd_fixas(s, aco, dobrado, round(p.lx, 4), round(p.ly, 4), round(lb, 4))
    tol = 1e-3                                                                    # kN e kN·m
    if s.forma == "L":
        b = p.elemento
        if not (getattr(b, "articulada_inicio", False) and getattr(b, "articulada_fim", False)) or \
                getattr(b, "carga_permanente", 0.0) or getattr(b, "carga_variavel", 0.0):
            raise ba.NaoPrevisto("flexão de cantoneira: só verifica rotulada nas duas pontas e sem carga no vão")
        mx, my, vx, vy = (np.zeros_like(n) for _ in range(4))
        avisos.append("A flexão do peso próprio da cantoneira não está na conta.")
        esb = max(p.lx, p.ly) / s.rmin
        if n.max() > tol and esb > 200.0:                                         # não chega à resistência (5.3.7)
            pior.por("Esbeltez", esb, 200.0, "", "—", "Esbelta demais para trabalhar à compressão", None, "5.3.7")
            return pior, avisos
    tem_mx, tem_my = np.abs(mx).max() > tol, np.abs(my).max() > tol
    r_my = _exigir(r["MY"]) if tem_my else None
    r_c = _exigir(r["C"]) if n.max() > tol else None
    r_t = _exigir(r["T"]) if n.min() < -tol else None
    nex, ney = (math.pi ** 2 * E * i / comp ** 2 * 1e3 for i, comp in ((s.ix, p.lx), (s.iy, p.ly)))
    for nome, v, chave, item in ((VY, vy, "VY", "5.4.3"), (VX, vx, "VX", "5.4.3")):
        if np.abs(v).max() > tol:
            rd = _exigir(r[chave])
            c, k = np.unravel_index(np.abs(v).argmax(), v.shape)
            pior.por(nome, abs(v[c, k]), rd.rd, "kN", nomes[c], rd.modo, float(x[k]), "9.8.3" if dobrado else item, rd.passos)
    axial = np.zeros_like(n)
    for parte, rd, nome, item in ((n, r_c, "Compressão", "9.7" if dobrado else "5.3"), (-n, r_t, "Tração", "9.6" if dobrado else "5.2")):
        if rd is not None:
            axial = np.maximum(axial, np.maximum(parte, 0.0) / rd.rd)
            c, k = np.unravel_index(parte.argmax(), parte.shape)
            pior.por(nome, parte[c, k], rd.rd, "kN", nomes[c], rd.modo, float(x[k]), item, rd.passos)
    if p.tipo == "Viga" and axial.max() < AXIAL_DE_VIGA:
        pass
    elif r_c is not None:
        esb = max(p.lx, p.ly) / s.rmin if s.forma == "L" else max(p.lx / s.rx, p.ly / s.ry)
        pior.por("Esbeltez", esb, 200.0, "", "—", "", None, "9.7.4" if dobrado else "5.3.7")
    elif r_t is not None:
        pior.por("Esbeltez", max(p.L / s.rmin, 0.0), 300.0, "", "—", "", None, "9.6" if dobrado else "5.2.8")
    if not (tem_mx or tem_my):
        return pior, avisos
    nc = np.maximum(n, 0.0).max(axis=1)                                           # C.2.2, com a carga no vão (Cm = 1)
    if (nc >= min(nex, ney)).any():
        c = int(nc.argmax())
        pior.por("Axial com flexão", nc[c], min(nex, ney), "kN", nomes[c], "Flambagem elástica da barra", None, "C.2.2", razao=math.inf)
        return pior, avisos
    b1x, b1y = (1.0 / (1.0 - nc / ne) for ne in (nex, ney))
    mxa, mya = np.abs(mx) * b1x[:, None], np.abs(my) * b1y[:, None]
    razao_y = mya / r_my.rd if tem_my else np.zeros_like(n)
    if tem_my:
        c, k = np.unravel_index(mya.argmax(), mya.shape)
        pior.por(MY, mya[c, k], r_my.rd, "kN·m", nomes[c], r_my.modo, float(x[k]), "9.8" if dobrado else "5.4.2 e Anexo D", r_my.passos)
    razao_x = np.zeros_like(n)
    telha = p.telha != SEM_TELHA
    sob_telha = _anexo_f(s, aco, dobrado, round(p.L, 4), p.um_vao) if tem_mx and p.telha == TELHA_COM_ANEXO_F else ""
    if telha and tem_mx:
        avisos += te.notas_da_telha(p.telha == TELHA_COM_ANEXO_F, sob_telha if isinstance(sob_telha, str) else "")
    if tem_mx:
        for a, b in p.trechos:
            dentro = (x >= a - 1e-9) & (x <= b + 1e-9)
            for c in range(len(nomes)):
                pico = float(mxa[c, dentro].max())
                if pico <= tol:
                    continue
                solta = _rd_mx(s, aco, dobrado, round(b - a, 4), _cb(x, mx[c], a, b) if alem is None else 1.0 if alem[1] is None else _cb(alem[0], alem[1][c], a, b))
                lados = ((mxa[c], solta),)
                if telha:                                                         # My negativo comprime a mesa de cima, a da telha
                    # F.4: com o momento mudando de sinal no vão, alguma peça apoia a terça no meio, e em volta dela não é a sucção
                    anexo = not isinstance(sob_telha, str) and not te.tc.trocas_de_sinal(mx[c])
                    presa = _rd_mx(s, aco, dobrado, 0.0, 1.0)
                    lados = ((np.where(mx[c] < 0, mxa[c], 0.0), presa),
                             (np.where(mx[c] > 0, mxa[c], 0.0), max(solta, sob_telha, key=lambda q: q.rd) if anexo else solta))
                for momento, rd in lados:
                    pico = float(momento[dentro].max())
                    razao_x[c, dentro] = np.maximum(razao_x[c, dentro], momento[dentro] / rd.rd)
                    if pico > tol and (MX not in pior or pico / rd.rd > pior[MX].aproveitamento):
                        k = int(np.where(dentro, momento, -1.0).argmax())
                        pior.por(MX, pico, rd.rd, "kN·m", nomes[c], rd.modo, float(x[k]), "9.8" if dobrado else "5.4.2 e Anexo D", rd.passos)
    if calha is not None and calha.flexao is not None and MX in pior:             # D-4041: em qualquer seção, com Cb = 1
        a_mais, rd = calha.flexao[:, None], _rd_mx(s, aco, dobrado, round(lb, 4), 1.0).rd
        mxa, razao_x = mxa + a_mais, razao_x + a_mais / rd
        c, k = np.unravel_index(razao_x.argmax(), razao_x.shape)
        pior[MX] = replace(pior[MX], solicitante=float(mxa[c, k]), resistente=float(mxa[c, k] / razao_x[c, k]), aproveitamento=float(razao_x[c, k]), combinacao=nomes[c], x=float(x[k]),
                            passos=(*pior[MX].passos, ba.Passo("Momento da torção na quebra em planta", float(a_mais[c, 0]), "kN·m", "D-4046") if DO_VAO not in calha.de else
                                    ba.Passo("Momento das ligações do contorno do vão", float(a_mais[c, 0]), "kN·m", "D-4041")))
    if dobrado and tem_mx:                                                        # 9.8.4, sem enrijecedor transversal
        rd = _exigir(r["VY"])
        soma = (mxa / (s.wx * aco.fy / do.GAMA * 1e3)) ** 2 + (np.abs(vy) / rd.rd) ** 2
        c, k = np.unravel_index(soma.argmax(), soma.shape)
        pior.por("Momento com cortante", soma[c, k], 1.0, "", nomes[c], "", float(x[k]), "9.8.4")
    if (axial.max() > 1e-6) or (tem_mx and tem_my):
        momentos = razao_x + razao_y
        # 14762 (9.9.1) é a soma direta; 8800, 5.5.1.2
        total = axial + momentos if dobrado else np.where(axial >= 0.2, axial + 8 / 9 * momentos, axial / 2 + momentos)
        c, k = np.unravel_index(total.argmax(), total.shape)
        pior.por("Axial com flexão" if axial.max() > 1e-6 else "Flexão nos dois planos", total[c, k], 1.0, "", nomes[c], "", float(x[k]),
                 "9.9" if dobrado else "5.5.1.2",
                 (ba.Passo("Nsd/Nrd", float(axial[c, k])), ba.Passo("Mx,sd/Mx,rd", float(razao_x[c, k])),
                  ba.Passo("My,sd/My,rd", float(razao_y[c, k])), ba.Passo("B1x", float(b1x[c]), "", "C.2.2"),
                  ba.Passo("B1y", float(b1y[c]), "", "C.2.2")))
    if calha is not None:
        corte = sum(np.abs(v) / _exigir(r[chave]).rd for v, chave in ((vy, "VY"), (vx, "VX")))
        _por_torcao(pior, lambda direta: tdc.verificar(s, aco, p.L, direta, (axial, razao_x, razao_y), (mxa, mya), (_exigir(r["MY"]).rd, corte), calha.origem), calha, s, nomes, x)
    return pior, avisos


@dataclass(frozen=True)
class _DaCalha:
    """AS.9p e AS.9r: a torção da calha na peça, majorada, por combinação e estação."""
    direta: np.ndarray                      # (bimomento, T livre, T do empenamento)
    presa: np.ndarray | None = None         # a mesma, com a telha segurando o giro
    parafusos: tuple | None = None          # (tração, passos) de `telha_no_giro.nos_parafusos`
    na_terca: tg.NaTerca | None = None
    giro: float = 0.0
    conta: bool | None = None               # se a telha entra; None: decide a peça sozinha
    maiores: list = field(default_factory=list)       # o maior aproveitamento (sem a telha, com ela e os parafusos), para a decisão da terça inteira
    flexao: np.ndarray | None = None        # D-4041: por combinação, o momento Mx que a torção das peças do vão ainda dá, e o que segura o giro do apoio
    de: tuple[str, ...] = (tdc.DA_CALHA,)

    @property
    def origem(self) -> str:
        return " e ".join(self.de)


def _por_torcao(pior: _Pior, conta, calha: _DaCalha, s: SecaoAco, nomes: list[str], x) -> None:
    soma, passos = conta(calha.direta)
    if calha.presa is not None:                                                   # a telha entra se com ela a terça e os parafusos ficam melhor do que a terça sozinha
        presa, da_presa = conta(calha.presa)
        forca, dos_parafusos = calha.parafusos
        maiores = float(soma.max()), max(float(presa.max()), float(forca.max()) / calha.na_terca.rd)
        calha.maiores.append(maiores)
        if maiores[1] < maiores[0] if calha.conta is None else calha.conta:
            soma, passos = presa, da_presa
            c, k = np.unravel_index(forca.argmax(), forca.shape)
            pior.por(tg.NOME, forca[c, k], calha.na_terca.rd, "kN", nomes[c], calha.na_terca.modo, float(x[k]), "14762, 10.5.3", dos_parafusos(c, k))
    c, k = np.unravel_index(soma.argmax(), soma.shape)
    if soma[c, k] > 0.0:
        pior.por(tdc.NOME, soma[c, k], 1.0, "", nomes[c], "", float(x[k]), "8800, 5.5.2.2" if s.forma in tdc.tb.TUBOS else "8800, 5.5.2.3", passos(c, k))


def _se_torce(pior, calha, tipo: str) -> list[str]:
    """AS.9p, AS.9u3 e AS.9u6: o que fazer quando a peça não aguenta a torção da calha ou das peças do vão."""
    if calha is None or all(n not in pior or pior[n].ok for n in (tdc.NOME, tg.NOME)):
        return []
    na_borda = NA_COBERTURA if tipo in ("Terça", bm.BARROTE, "Viga de cobertura", "Banzo") else NO_PISO
    return [RESOLVE_NO_VAO if d == DO_VAO else na_borda if d == DA_BORDA else tq.RESOLVE if d == tq.DA_QUEBRA else tdc.RESOLVE for d in calha.de]


def _descidas(p: _Peca, snap, resultados, raras, ests, para=(0.0, 0.0, -1.0)) -> dict | None:
    """Caso → deslocamento (m) em cada estação na direção `para`, de partida a descida; None na barra quase nessa direção, em que não é
    flecha."""
    casos = {n for c in raras for n, _f in c.parcelas}
    if not casos:
        return None
    eixo = resultados[next(iter(casos))].eixos[p.barras[0].id][0]
    if abs(float(np.dot(eixo, para))) > 0.985:
        return None
    w = {}
    for caso in casos:
        r = resultados[caso]
        desl = [(cm.deslocamento_na_estacao(snap, r, e, com_momento=True), r.eixos[e.barra]) for e in ests]
        w[caso] = np.array([sum(d[k] * float(np.dot(ex[k], para)) for k in range(3)) for d, ex in desl])
    return w


def _flecha(p: _Peca, w: dict, raras, x, limite: float, pior: _Pior, fator: float = 1.0, nome: str = "Flecha") -> None:
    """`fator`: inércia do perfil do pórtico sobre a do perfil verificado."""
    L = p.L * (2.0 if p.livre else 1.0)                                           # Tabela B.1, nota a
    for c in raras:
        total = sum(f * w[n] for n, f in c.parcelas)
        reta = total[-1] if p.livre == "i" else total[0] if p.livre == "j" else total[0] + (total[-1] - total[0]) * x / p.L
        rel = np.abs(total - reta) * fator
        k = int(rel.argmax())
        if rel[k] > 1e-7:
            pior.por(nome, rel[k] * 1e3, L / limite * 1e3, "mm", c.nome, f"vão/{L / rel[k]:.0f}, limite vão/{limite:.0f}", float(x[k]),
                     "Tabela B.1")


def _em_ordem(pior: dict) -> tuple[Verificacao, ...]:
    return tuple(sorted(pior.values(), key=lambda v: (v.nome == "Esbeltez" and v.ok, -v.aproveitamento)))


def _sem_vento(combs) -> dict[int, float]:
    """D-3320: posição → fator da carga variável das combinações sem vento, as que se repetem com ela em vãos alternados."""
    return {k: f for k, c in enumerate(combs) if not any(n.startswith("Vento") for n, _f in c.parcelas)
            for n, f in c.parcelas if n == te.VARIAVEL and f > 0.0}


def _tercas_com_luz(edificio) -> set[str]:
    """AS.9d: os ids das terças sob uma cobertura com telha translúcida."""
    return {i for c in edificio.conjuntos_metalicos if c.tipo == cj.COBRIR and fc.tem_luz({**cj.padroes(c.tipo), **c.parametros})
            for m in fc.macros_de_apoio(edificio, c) for i in m.barras.values()}


class Verificador:
    """As peças de aço do pórtico com os esforços das combinações prontos. `peca(k)` verifica a peça com o perfil dela; `peca(k, nome)`, com
    outro perfil e os mesmos esforços, para a escolha do mais leve (MET.21b)."""

    def __init__(self, projeto, edificio, portico, checar=None):
        """`portico`: (snapshot, resultados dos casos, ...) de `portico_resolvido`. `checar`: chamada entre as peças, para cancelar."""
        self.snap, self.resultados = snap, resultados = portico[0], portico[1]
        self.checar, self._projeto = checar or (lambda: None), projeto
        self._v = lambda chave: cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id).valor
        um = next(iter(resultados.values()))
        self._juncoes = _Pecas(edificio, snap, um.eixos, self._v("metalicas_travamento_lateral") == NAS_PECAS)
        self.pecas = self._juncoes.todas()
        self._telha_nas_tercas(edificio, self._v("metalicas_telha_nas_tercas"))
        self.avisos: list[str] = []
        self._w: dict[int, list] = {}
        self._quebras: dict[int, tq.Eixo | None] = {}
        self._das_quebras: dict[tuple[int, str], tuple] = {}
        if not self.pecas:
            return
        self.ultimas, self.raras, self.avisos = combinacoes(projeto, edificio, snap, resultados)
        self.avisos += (vento_cobertura.avisos_do_edificio(edificio) if vento.ligado(projeto, edificio) else
                        vento_paredes.sem_vento(edificio, motivo="o vento está desligado no pórtico"))
        if vento.ligado(projeto, edificio) and vento_paredes.ligado(edificio):
            self.avisos += vento_paredes.Paredes(edificio, snap).avisos
        self.avisos += [*atravessadas(edificio), *aberturas_cobertura.avisos(edificio), *aberturas_piso.avisos(edificio)]
        if self._juncoes.emendadas:
            nomes = sorted(set(self._juncoes.emendadas))
            self.avisos.append(f"Barras emendadas em linha, sem nada que segure o nó da emenda: {', '.join(nomes[:8])}{'…' if len(nomes) > 8 else ''}. "
                               "A flambagem foi verificada no comprimento da linha inteira (D-3181); a flecha, em cada barra. Lance uma barra só.")
        self._calha = tdc.DaCalha(edificio, self._juncoes, self.pecas)             # AS.9p
        self._telha_conta: dict[tuple, bool] = {}
        self._telha_no_giro = self._v("metalicas_telha_no_giro") == SIM            # AS.9r
        self._psi2 = cm.coeficientes_do_projeto(projeto, edificio)[1][2]
        self._tipos = {c.id: c.tipo or cm.TIPO_DO_CASO.get(c.id, cb.VARIAVEL) for c in snap.casos}
        self.edificio = edificio
        self._sob_laje = mistas.por_peca(edificio, peso_especifico(projeto, edificio)) if edificio.conjuntos_metalicos else {}        # AS.9g
        casos = list(resultados)
        self._fatores = np.array([[sum(f for n, f in c.parcelas if n == caso) for caso in casos] for c in self.ultimas])
        grupos = [(b.id, cm.estacoes(snap, b.id, 8)) for p in self.pecas for b in p.barras]
        preparo: dict = {}
        blocos = np.stack([np.asarray(cm.esforcos_em_bloco(snap, resultados[c], grupos, preparo)) for c in casos])     # caso × estação × 6
        self._nomes = [c.nome for c in self.ultimas]
        self._locais = {x.id: q.nome for q in edificio.pavimentos for x in q.vigas}
        local, de_qual = vento_cobertura.com_succao_local(edificio, snap) if vento.ligado(projeto, edificio) else (None, {})
        self._local = (local, cm.resolver_casos(local)) if local is not None else (None, {})
        em_local = np.stack([np.asarray(cm.esforcos_em_bloco(local, self._local[1][c.id], grupos)) for c in local.casos]) if local is not None else None
        self._estacoes, i, g = [], 0, 0
        self._acrescimo: dict[int, np.ndarray] = {}              # terça → caso da sucção local × estação × 6
        self._em_local: list = []                                # peça → caso da sucção local × estação × 6
        for p in self.pecas:
            meus = grupos[g:g + len(p.barras)]
            ests = [e for _b, es in meus for e in es]
            x = np.array([p.x[k] + e.x for k, (_b, es) in enumerate(meus) for e in es])
            self._estacoes.append((ests, x, blocos[:, i:i + len(ests)]))
            self._em_local.append(em_local[:, i:i + len(ests)] if em_local is not None else None)
            if (p.tipo in NAS_TELHAS or p.tipo == bm.BARROTE) and em_local is not None and np.abs(em_local[:, i:i + len(ests)]).max() > 1e-6:
                self._acrescimo[len(self._estacoes) - 1] = em_local[:, i:i + len(ests)]
            g += len(p.barras)
            i += len(ests)
        self._do_conjunto: dict[int, list] = {}                  # peça → (estações, posição no esforço, acréscimo por combinação)
        self._com_succao(de_qual)
        self._so_tracao(edificio)
        self._trelicados(edificio)
        self._travamento = tv.Travamento(self)
        self.avisos += self._travamento.avisos + self.na_borda.avisos

    def _com_succao(self, de_qual: dict[str, str]) -> None:
        """D-3110: cada combinação com vento se repete nas terças com o acréscimo da sucção local da mesma direção, com o fator do vento."""
        ordem = {c.id: k for k, c in enumerate(self._local[0].casos)} if self._local[0] is not None else {}

        def do_vento(c):
            return next(((n, f) for n, f in c.parcelas if n in de_qual and f > 0.0), None)
        com = [(k, c, *do_vento(c)) for k, c in enumerate(self.ultimas) if do_vento(c)]
        self._repetidas = np.array([k for k, *_ in com], dtype=int)
        self._nomes_locais = [f"{c.nome} com sucção local" for _k, c, _n, _f in com]
        self._fatores_locais = np.zeros((len(com), len(ordem)))
        for i, (_k, _c, n, f) in enumerate(com):
            self._fatores_locais[i, ordem[de_qual[n]]] = f
        self._raras_locais = [replace(c, nome=f"{c.nome} com sucção local", parcelas=(*c.parcelas, (de_qual[v[0]], v[1])))
                              for c in self.raras if (v := do_vento(c))]

    def _nomes_da(self, k: int) -> list[str]:
        nomes = self._nomes + self._nomes_locais if k in self._acrescimo else self._nomes
        return nomes * 2 if k in self._do_conjunto else nomes

    def _raras_da(self, k: int) -> list:
        return self.raras + self._raras_locais if k in self._acrescimo else self.raras

    def _so_tracao(self, edificio) -> None:
        """D-3077: no X só à tração, a força da diagonal comprimida passa à outra e às peças da borda do painel. É um estado que se equilibra
        sozinho: +s nas duas diagonais, −s·cos nas travessas e −s·sen nos montantes, com s a compressão que some."""
        self._x: dict[int, int] = {}                             # peça → a outra diagonal
        self._borda: dict[int, list] = defaultdict(list)         # peça → (estações na borda, uma diagonal, razão dos comprimentos)
        pares = bm.pares_em_x(edificio)
        onde = {p.elemento.id: k for k, p in enumerate(self.pecas) if p.elemento.id in pares}
        frouxas = {k for k in onde.values() if all(b.modificadores == MEIA_AREA for b in self.pecas[k].barras)}
        self._x = {onde[a]: onde[b] for a, b in pares.items() if {onde.get(a), onde.get(b)} <= frouxas}
        sozinhas = [p.rotulo for k, p in enumerate(self.pecas) if getattr(p.elemento, "so_tracao", False) and k not in self._x]
        if sozinhas:
            self.avisos.append(f"Só à tração sem par em X (Contraventamento ou Tirante, mesmo perfil, cruzando no meio, sem outra peça ligada "
                               f"entre as pontas), verificadas também à compressão: "
                               f"{', '.join(sozinhas[:12])}{f' e mais {len(sozinhas) - 12}' if len(sozinhas) > 12 else ''}.")
        if not self._x:
            return
        self.avisos.append("Diagonais só à tração: nas bases dos painéis em X, as reações horizontais são as do pórtico elástico e dividem entre os "
                           "dois apoios a força que a diagonal tracionada leva a um só. Confira fundação e placa de base com a força inteira.")
        xyz = {n.id: np.array((n.x, n.y, n.z)) for n in self.snap.nos}
        apoios = [xyz[v.no] for v in self.snap.vinculos]
        incompletos = []
        for k, outra in self._x.items():
            if outra < k:
                continue
            a, b = self.pecas[k].elemento, self.pecas[outra].elemento
            lados = [(np.array(u), np.array(v)) for u in (a.inicio, a.fim) for v in (b.inicio, b.fim)]
            if not all(self._na_borda(xyz, apoios, u, v, k, a.comprimento) for u, v in lados):
                incompletos.append(f"{a.nome} e {b.nome}")
        if incompletos:
            self.avisos.append(f"Painel em X sem perfil de aço em toda a borda (peça que falta, de concreto ou a mais de {100 * NA_BORDA:.0f} cm das "
                               f"pontas): a compressão que as diagonais só à tração passam à borda não foi somada ali. {', '.join(incompletos[:12])}"
                               f"{f' e mais {len(incompletos) - 12}' if len(incompletos) > 12 else ''}.")

    def _na_borda(self, xyz, apoios, u, v, k: int, diagonal: float) -> bool:
        """Marca as barras de pilar, viga e outras peças que estão na borda de `u` a `v` do painel da diagonal `k`. Falso se elas não cobrem a
        borda; entre dois apoios não precisa de peça."""
        lado, coberto = float(np.linalg.norm(v - u)), 0.0
        if lado < 0.05 or all(any(np.linalg.norm(p - q) <= NA_BORDA for q in apoios) for p in (u, v)):
            return True
        eixo = (v - u) / lado
        for n, p in enumerate(self.pecas):
            if n in self._x:
                continue
            na_borda = set()
            for b in p.barras:
                s = [(float(np.dot(xyz[no] - u, eixo)), float(np.linalg.norm(xyz[no] - u - np.dot(xyz[no] - u, eixo) * eixo)))
                     for no in (b.no_i, b.no_j)]
                if all(-NA_BORDA <= t <= lado + NA_BORDA and d <= NA_BORDA for t, d in s) and abs(s[1][0] - s[0][0]) > NA_BORDA / 2:
                    na_borda.add(b.id)
                    coberto += abs(s[1][0] - s[0][0])
            if na_borda:
                self._borda[n].append((np.array([e.barra in na_borda for e in self._estacoes[n][0]]), k, lado / diagonal))
        return coberto >= lado - 2 * NA_BORDA

    def _trelicados(self, edificio) -> None:
        """D-3144: o pilar treliçado inteiro entre os travamentos (`pilar_trelicado`). O que a 2ª ordem dele acrescenta ao pórtico entra nas
        barras: axial nos banzos, cortante nas diagonais, e cortante com flexão nos banzos e nas travessas quando não há diagonal."""
        self.conjuntos: list[tuple] = []                         # (Conjunto ou None, PilarTrelicado, motivo, peças dos banzos, acréscimos)
        pilares, desfeitos = pilares_trelicados(edificio)
        if desfeitos:
            self.avisos.append(f"Pilar treliçado com banzo apagado ou mudado de lugar à mão ({', '.join(desfeitos)}): a flambagem do pilar inteiro "
                               "não foi verificada.")
        onde = {p.elemento.id: k for k, p in enumerate(self.pecas)}
        for q in pilares:
            ks = [onde.get(b.id) for b in q.banzos]
            if None in ks:
                self.conjuntos.append((None, q, "falta banzo no pórtico", [], []))
                continue
            presos, livre = self._travamentos(q, ks)
            try:
                c = pt.Conjunto(q, lambda b: secao(b.perfil), presos, livre, K_FLAMBAGEM[BALANCO])
            except ba.NaoPrevisto as erro:
                self.conjuntos.append((None, q, str(erro), ks, []))
                continue
            centros = (np.arange(round(q.comprimento / q.painel)) + 0.5) * q.painel
            normais = np.stack([[np.interp(centros, self._estacoes[k][1], -linha) for linha in self._esforcos(k)[..., 0]] for k in ks])
            da_alma = np.zeros(normais.shape[1:])
            for b, _eixo, papel in q.alma:
                if papel == "Diagonal" and b.id in onde:
                    reta = np.subtract(b.fim, b.inicio)
                    n = int(np.dot(np.add(b.inicio, reta / 2) - q.pe, q.t) / q.painel)
                    da_alma[:, n] -= self._esforcos(onde[b.id])[..., 0].mean(axis=1) * abs(float(np.dot(reta, q.t))) / b.comprimento
            achados = c.acrescimos(normais, centros, da_alma)
            self.conjuntos.append((c, q, "", ks, achados))
            self._somar_ao_conjunto(c, q, ks, onde, achados)

    def _travamentos(self, q, ks) -> tuple[list[list[float]], list[bool]]:
        """Por eixo do pilar treliçado: as abscissas seguras de fora, com a base, e se o topo está livre."""
        presos, livre = [], []
        for w in q.eixos:
            seguros = {0.0}
            for k in ks:
                p = self.pecas[k]
                for x, no in zip(p.x[1:], (b.no_j for b in p.barras)):
                    if self._juncoes.segura_pilar(no, q.ids, w):
                        seguros.add(q.comprimento if q.comprimento - x < pt.JUNTO else x)
            juntos: list[float] = []
            for x in sorted(seguros):
                if not juntos or x - juntos[-1] > pt.JUNTO:
                    juntos.append(x)
            presos.append(juntos)
            livre.append(juntos[-1] < q.comprimento)
        return presos, livre

    def _somar_ao_conjunto(self, c, q, ks, onde, achados) -> None:
        nb, nc = len(ks), len(self._nomes)

        def somar(k, dentro, posicao, valor):
            if dentro.any() and np.abs(valor).max() > 1e-9:
                self._do_conjunto.setdefault(k, []).append((dentro, posicao, valor))
        for i, k in enumerate(ks):
            x = self._estacoes[k][1]
            soma, curvas = np.zeros((nc, len(x))), np.zeros((nc, len(x)))
            for t, _n, _m1, curva, mais, _fora in achados:
                dentro = (x >= t.x0 - 1e-6) & (x <= t.x1 + 1e-6)
                braco = q.h[t.eixo] * c.lados
                soma = np.maximum(soma, np.where(dentro, (mais / braco)[:, None], 0.0)) if len(q.h) == 1 else \
                    soma + np.where(dentro, (mais / braco)[:, None], 0.0)
                curvas = np.maximum(curvas, np.where(dentro, (curva / braco)[:, None], 0.0))          # a curvatura inicial é num plano por vez
                if q.so_travessas:
                    v = t.cortante(curva + mais) / nb
                    _i, iv, im = pt.no_plano(q.banzos[i], q.eixos[t.eixo], secao(q.banzos[i].perfil))
                    somar(k, dentro, iv, v)
                    somar(k, dentro, im, v * q.painel / 2)
            somar(k, np.ones(len(x), dtype=bool), 0, soma + curvas)
        for b, eixo, papel in q.alma:
            k = onde.get(b.id)
            if k is None or papel == "Montante" and not q.so_travessas:
                continue
            z = float(np.dot(np.subtract([(u + v) / 2 for u, v in zip(b.inicio, b.fim)], q.pe), q.t))
            for t, _n, _m1, curva, mais, _fora in achados:
                if t.eixo != eixo or not t.x0 - 1e-6 <= z <= t.x1 + 1e-6:
                    continue
                v, h0, tudo = t.cortante(curva + mais) / c.lados, q.h[eixo], np.ones(len(self._estacoes[k][1]), dtype=bool)
                if papel == "Diagonal":
                    somar(k, tudo, 0, v * b.comprimento / h0)
                    continue
                _i, iv, im = pt.no_plano(b, q.t, secao(b.perfil))
                somar(k, tudo, iv, v * q.painel / h0)
                somar(k, tudo, im, v * q.painel / 2)

    def _pilar_inteiro(self, c, q, motivo: str, ks, achados) -> PerfilVerificado:
        """O pilar treliçado como uma peça: a compressão com a força crítica do conjunto e o banzo mais comprimido com a 2ª ordem."""
        b = q.banzos[0]
        perfis = Counter(x.perfil for x in q.banzos)
        dados = dict(elemento_id=b.id, nome=q.nome, tipo=PILAR_TRELICADO, perfil=" + ".join(f"{n} × {p}" for p, n in perfis.items()),
                     comprimento=q.comprimento, aco=buscar_aco(self._v(CRITERIO_DO_ACO[pf.perfil(b.perfil).familia])).nome,
                     flambagem=(0.0, 0.0), destravado=0.0, barras=(), banzos=tuple(x.id for x in q.banzos))
        if motivo:
            return PerfilVerificado(**dados, motivo=motivo)
        maiores = [max(t.kl for t in c.trechos if t.eixo == e) for e in range(len(q.h))]
        dados["flambagem"] = (maiores[0], maiores[1] if len(maiores) > 1 else self.pecas[ks[0]].ly)
        pior, area, rd0, rd1 = _Pior(), 0.0, 0.0, math.inf
        try:
            for k in ks:
                p, aco, _f = self._com(k, "")
                s, dobrado = secao(p.perfil), pf.perfil(p.perfil).familia in (pf.U_DOBRADO, pf.UE_DOBRADO)
                curto = _exigir(_rd_fixas(s, aco, dobrado, CURTO, CURTO, CURTO)["C"])
                area, rd0 = area + s.area * aco.fy * 1e3, rd0 + curto.rd
                r1 = _exigir(_rd_fixas(s, aco, dobrado, round(p.lx, 4), round(p.ly, 4), round(max(y - x for x, y in p.trechos), 4))["C"])
                rd1 = min(rd1, r1.rd)
        except ba.NaoPrevisto as erro:
            return PerfilVerificado(**dados, motivo=str(erro))
        for t, n, m1, curva, mais, fora in achados:
            if n.max() <= 1e-3:
                continue
            plano = "" if len(q.h) == 1 else f" ({'largura' if t.eixo == 0 else 'profundidade'})"
            lam0 = math.sqrt(area / t.ncr)
            chi, i = ba.fator_chi(lam0), int(n.argmax())
            passos = (ba.Passo("KL", t.kl, "m"), ba.Passo("Ne sem a alma", t.ne, "kN", "EN 1993-1-1, 6.4.2"),
                      ba.Passo("Sv", t.sv, "kN", "EN 1993-1-1, 6.4"), ba.Passo("Ne", t.ncr, "kN", "5.3.6.4"), ba.Passo("λ0", lam0, "", "5.3.3.2"),
                      ba.Passo("χ", chi, "", "5.3.3.1"), ba.Passo("Rd dos banzos sem flambagem", rd0, "kN"))
            pior.por("Compressão do conjunto", n[i], chi * rd0, "kN", self._nomes[i], f"Flambagem no plano do treliçado{plano}", None, "5.3.6.4", passos,
                     math.inf if fora.any() else None)
            pior.por("Esbeltez", math.pi * math.sqrt(E * 1e3 * sum(secao(x.perfil).area for x in q.banzos) / t.ncr), 200.0, "", "—", "", None, "5.3.7")
            banzo = n / len(ks) + (m1 + curva + mais) / (q.h[t.eixo] * c.lados)
            i = int(banzo.argmax())
            passos = (ba.Passo("N", float(n[i]), "kN"), ba.Passo("M do pórtico", float(m1[i]), "kN·m"),
                      ba.Passo("M da curvatura inicial", float(curva[i]), "kN·m", "EN 1993-1-1, 6.4.1"),
                      ba.Passo("M da 2ª ordem do pilar", float(mais[i]), "kN·m", "EN 1993-1-1, 6.4.1"))
            pior.por("Banzo mais comprimido", banzo[i], rd1, "kN", self._nomes[i], "Com a curvatura inicial e a 2ª ordem do pilar", None, "5.3",
                     passos, math.inf if fora.any() else None)
        return PerfilVerificado(**dados, verificacoes=tuple(sorted(pior.values(), key=lambda v: (v.nome == "Esbeltez" and v.ok, -v.aproveitamento))))

    def _com(self, k: int, perfil: str) -> tuple[_Peca, Aco, float]:
        """(peça com o perfil pedido, aço dele, fator da descida pela inércia)."""
        p, fator = self.pecas[k], 1.0
        if perfil and perfil != p.perfil:
            antes, depois = secao(p.perfil), secao(perfil)
            fator = antes.ix / depois.ix if not getattr(p.elemento, "angulo", 0.0) or p.tipo == "Viga" else \
                max(antes.ix / depois.ix, antes.iy / depois.iy)
            p = replace(p, perfil=perfil)
        return p, buscar_aco(self._v(CRITERIO_DO_ACO[pf.perfil(p.perfil).familia])), fator

    def _telha_nas_tercas(self, edificio, telha: str) -> None:
        """D-3321: só na terça com a altura da seção virada para cima, onde a telha fica na mesa de cima."""
        com_luz = _tercas_com_luz(edificio) if telha != SEM_TELHA else set()
        for p in self.pecas if telha != SEM_TELHA else ():
            if p.tipo != "Terça":
                continue
            if self._juncoes.eixos[p.barras[0].id][2][2] <= 0.5:
                p.notas = ("A telha não conta como travamento: a seção está girada, e a mesa de cima não é a da telha.",)
            elif com_luz.intersection(b.origem[0].elemento_id for b in p.barras):
                p.notas = ("A telha não conta como travamento: há telha translúcida entre as de aço, e ela não segura a mesa.",)
            else:
                e = p.elemento
                p.telha = telha
                p.um_vao = bool(e.articulada_inicio and e.articulada_fim) and not p.livre and abs(p.L - e.comprimento) < 1e-3 and p.lx < p.L + 1e-3

    def _parafusos_das_tercas(self) -> te.Parafusos:
        v = self._v
        return te.Parafusos(dict(ptr.DIAMETROS).get(v("metalicas_terca_parafuso"), 0.0), v("metalicas_terca_parafuso_classe"),
                            round(v("metalicas_terca_parafusos_ponta")), round(v("metalicas_terca_parafusos_suporte")),
                            v("metalicas_terca_parafuso_borda") / 1000)

    def _terca_continua(self, k: int, p: _Peca, aco: Aco, fator: float, so_flecha: bool = False) -> tuple[dict, list[str]]:
        """MET.9g: {nome: verificação} da linha inteira e as notas dela."""
        t = te.montar(p.continua, secao(p.perfil), aco, self._parafusos_das_tercas(), p.telha != SEM_TELHA, p.telha == TELHA_COM_ANEXO_F)
        ests, x, blocos = self._estacoes[k]
        pior, notas = (te.bc._Pior(), []) if so_flecha else te.verificar(t, p.continua, self._nomes_da(k), x, self._esforcos(k), _sem_vento(self.ultimas))
        if k not in self._w:
            self._w[k] = [("Flecha", w)] if (w := self._deslocamentos(k, p, ests, (0.0, 0.0, -1.0))) is not None else []
        for _nome, w in self._w[k]:
            raras, casos = self._raras_da(k), list(self.resultados)
            esf = {c: b for c, b in zip(casos, blocos)}
            if k in self._acrescimo:
                esf.update(zip((c.id for c in self._local[0].casos), self._acrescimo[k]))
            desce, forcas = (np.stack([sum(f * d[n] for n, f in c.parcelas) for c in raras]) for d in (w, esf))
            for v in te.flechas(t, p.continua, [c.nome for c in raras], x, desce, forcas, _sem_vento(self.raras),
                                self._v("metalicas_flecha_cobertura"), fator).itens.values():
                pior(v)
        return pior.itens, notas

    def _por_flecha(self, k: int, p: _Peca, fator: float, pior: _Pior) -> None:
        if p.tipo in ("Pilar", *SEM_TRAVAR, *ALMA, bm.CORRENTE, bm.MAO) or not self.raras or secao(p.perfil).forma == "L":
            return
        x = self._estacoes[k][1]
        limite = self._limite_da_flecha(p)
        for nome, w in self._descidas_da(k, p):
            _flecha(p, w, self._raras_da(k), x, limite, pior, fator, nome)

    def _de_lado(self, k: int, p: _Peca, notas: list[str]) -> dict[str, Verificacao]:
        """D-4045: a flecha de lado e o movimento no alto da borda do vão, com a força horizontal em serviço. O que fazer, se não passa, vai a `notas`."""
        pior = _Pior()
        if self.na_borda and p.tipo not in ("Pilar", *SEM_TRAVAR, *ALMA, bm.CORRENTE, bm.MAO) and secao(p.perfil).forma != "L":
            for q in self.na_borda.em_servico(k, p, self._limite_da_flecha(p)):
                pior.por(*q)
        if NO_ALTO in pior and not pior[NO_ALTO].ok and not {NO_PISO, NA_COBERTURA} & set(notas):
            notas.append(SE_MOVE)
        return pior

    def _limite_da_flecha(self, p: _Peca) -> float:
        return self._v("metalicas_flecha_cobertura" if p.tipo in COBERTURA else "metalicas_flecha_viga")

    def _descidas_da(self, k: int, p: _Peca) -> list[tuple[str, dict]]:
        if k not in self._w:
            self._w[k] = [(nome, w) for nome, para in self._direcoes(p) if (w := self._deslocamentos(k, p, self._estacoes[k][0], para)) is not None]
        return self._w[k]

    # --- viga mista (AS.9g) ---------------------------------------------------------------------------------------
    def _mista(self, k: int, p: _Peca, aco: Aco) -> tuple[object, str]:
        """(o vão com a laje, "") ou (None, por que a peça com pinos se verifica só com o perfil)."""
        da_peca = self._sob_laje.get((p.elemento.id, p.barras[0].origem[0].ocorrencia))
        if not da_peca:
            return None, ""
        onde = [self._no_eixo(p, da_peca[0], no) for no in (p.barras[0].no_i, p.barras[-1].no_j)]
        vao = mistas.do_vao(da_peca, min(onde), max(onde))
        if vao.laje is None:
            return None, vao.motivo
        if onde[0] > onde[1]:                                                     # a peça corre ao contrário do eixo do elemento
            vao = replace(vao, linhas=tuple(sorted(p.L - x for x in vao.linhas)), obra=tuple(replace(q, x0=p.L - q.x1, x1=p.L - q.x0) for q in vao.obra))
        s, esf = secao(p.perfil), self._esforcos(k)
        if pf.perfil(p.perfil).familia in (pf.U_DOBRADO, pf.UE_DOBRADO):
            return None, "o perfil é dobrado"
        if mistas.laje_de_concreto(self.edificio, da_peca[0]):
            return None, "há laje de concreto apoiada na viga, e o peso dela na concretagem não se separa"
        if porque := vmi.fora(s, aco, vao.laje):
            return None, porque
        if self._juncoes.eixos[p.barras[0].id][2][2] < 0.99:
            return None, "a alma do perfil não está de pé"
        ids = {p.elemento.id}
        if any(self._juncoes.outras(b.no_i, *ids) for b in p.barras[1:]):
            return None, "a viga recebe outra peça no vão, e a parte dela na concretagem não se separa"
        positivo = np.maximum(-esf[..., 4], 0.0).max()
        if p.livre or positivo < 1e-3 or np.abs(esf[:, [0, -1], 4]).max() > MOMENTO_NA_PONTA * positivo:
            return None, "as pontas não estão articuladas"
        if np.abs(esf[..., 0]).max() > AXIAL_DE_VIGA * s.area * aco.fy / ba.GAMA_A1 * 1e3:
            return None, "a viga tem força axial"
        return vao, ""

    def _no_eixo(self, p: _Peca, t, no: str) -> float:
        """A abscissa do nó no eixo do elemento, pelo trecho reto sob a laje."""
        _peca, eixo = p.elemento, (p.elemento.pontos if hasattr(p.elemento, "pontos") else [p.elemento.inicio[:2], p.elemento.fim[:2]])
        q, soma, melhor = np.array(self._juncoes.xyz[no][:2]), 0.0, (math.inf, 0.0)
        for a, b in zip(eixo, eixo[1:]):
            a, b = np.array(a), np.array(b)
            L = float(np.linalg.norm(b - a))
            if L > 0:
                s = min(max(float((q - a) @ (b - a)) / L, 0.0), L)
                melhor = min(melhor, (float(np.linalg.norm(a + (b - a) * s / L - q)), soma + s))
            soma += L
        return melhor[1]

    def _verificar_mista(self, k: int, p: _Peca, aco: Aco, vao, fator: float) -> tuple[dict[str, Verificacao], list[str], float]:
        s, x = secao(p.perfil), self._estacoes[k][1]
        obra = [*vao.obra, vmi.Obra(0.0, p.L, 77.0 * s.area, 0.0, 0.0)]
        w = next((w for nome, w in self._descidas_da(k, p) if nome == "Flecha"), {})
        blocos = dict(zip(self.resultados, self._estacoes[k][2]))
        raras = []
        for c in self.raras:
            partes = []
            for fixa in (True, False):
                deles = [(n, f) for n, f in c.parcelas if (self._tipos.get(n) == cb.PERMANENTE) == fixa]
                desce = sum((f * w[n] for n, f in deles if n in w), np.zeros(len(x)))
                partes += [sum((-f * blocos[n][:, 4] for n, f in deles), np.zeros(len(x))),
                           (desce - (desce[0] + (desce[-1] - desce[0]) * x / p.L)) * fator]
            raras.append(vmi.Rara(partes[0], partes[2], partes[1], partes[3]))
        r = vmi.verificar(s, aco, vao.laje, p.L, vao.linhas, obra, x, self._nomes_da(k), -self._esforcos(k)[..., 4], [c.nome for c in self.raras], raras,
                          self._psi2, self._limite_da_flecha(p))
        texto = f"{r.costura / 100:.2f}".replace(".", ",")
        n = len(vao.linhas) * vao.laje.linha
        borda = []
        if vao.borda < mistas.LACO:                                               # L.1.3.7: metade da força dos pinos
            laco = f"{0.5 * vmi.por_linha(vao.laje) / vmi.FSD * 10 / vao.laje.passo:.2f}".replace(".", ",")
            borda = [f"Borda da laje a menos de 30 cm dos pinos: armadura em laço de {laco} cm²/m (CA-50) em volta deles, 2,5 cm ou mais abaixo do topo do "
                     "pino (L.1.3.7)."]
        return {v.nome: v for v in r.verificacoes}, [*borda,
            f"Viga mista com a laje de {vao.macro}: {n} pinos no vão, sem escora. Armadura de costura de {texto} cm²/m (CA-50) atravessando a viga em cima "
            "da fôrma (L.1.3.4 e L.1.3.6).",
            "Prenda a fôrma à mesa a cada 45 cm ou menos (L.2.6.2 b). A vibração do piso (Anexo I) não entra na conta."], r.costura

    def _direcoes(self, p: _Peca):
        """As flechas da peça: a descida e, no fechamento, a do vento, na direção da altura da seção (Tabela B.1)."""
        yield "Flecha", (0.0, 0.0, -1.0)
        if p.tipo in bm.FECHAMENTO:
            yield "Flecha do vento", self._juncoes.eixos[p.barras[0].id][2]

    def _deslocamentos(self, k: int, p: _Peca, ests, para) -> dict | None:
        w = _descidas(p, self.snap, self.resultados, self.raras, ests, para)
        if w is not None and k in self._acrescimo:
            w.update(_descidas(p, *self._local, [replace(self.raras[0], parcelas=tuple((n, 1.0) for n in self._local[1]))], ests, para))
        return w

    def _esforcos(self, k: int) -> np.ndarray:
        """Combinação × estação × (N, Vy, Vz, T, My, Mz), com as diagonais em X só à tração e a força horizontal na borda dos vãos."""
        esf = self._sem_a_borda(k)
        return self.na_borda.somar(k, esf) if self.na_borda else esf

    def esforcos_nas_ligacoes(self, k: int) -> tuple[np.ndarray, list[str]]:
        """Os mesmos e os nomes das combinações, com a torção da conta da peça: a da quebra em planta e a da força na borda dos vãos, esta nos dois sentidos, como a normal dela (D-4047)."""
        return self._nas_ligacoes(k, self.pecas[k])

    def _nas_ligacoes(self, k: int, p: _Peca) -> tuple[np.ndarray, list[str]]:
        esf, nomes = self._sem_a_borda(k), list(self._nomes_da(k))
        if p.tipo == "Viga" and not p.motivo and not self._com_laje(k, p):
            try:
                da_quebra = self._da_quebra(k, p)
            except ba.NaoPrevisto:                               # a peça já sai como não verificada, com o motivo
                da_quebra = None
            if da_quebra is not None:
                solta, partes, como = np.abs(esf[..., 4]).max(axis=0) < SEM_MOMENTO, [], []                 # a ponta articulada continua sem momento
                for t, para in zip(da_quebra[2][0], ("menor", "maior")):
                    for mx, de in zip(da_quebra[2][1], ("menor", "maior")):
                        x = esf.copy()
                        x[..., 3], x[..., 4] = t, np.where(solta, esf[..., 4], -mx)
                        partes.append(x)
                        como.append(f"quebra com a {para} torção e o {de} momento")
                esf, nomes = np.concatenate(partes), [f"{n}, {c}" for c in como for n in nomes]
        return self.na_borda.nas_ligacoes(k, esf, nomes, p) if self.na_borda else (esf, nomes)

    def _com_laje(self, k: int, p: _Peca) -> bool:
        """Se a peça se verifica como viga mista: a laje com pinos segura o giro."""
        return bool(p.continua is None and self._sob_laje and self._mista(k, p, self._com(k, p.perfil)[1])[0] is not None)

    def _sem_a_borda(self, k: int) -> np.ndarray:
        esf = self._lineares(k)
        if k in self._x:
            some = self._compressao_que_some(k)
            frouxa = (some > 0.0) & (esf[..., 0].mean(axis=1) <= -some + 1e-9)
            esf[..., 0] = np.where(frouxa[:, None], 0.0, np.maximum(esf[..., 0] + some[:, None], 0.0))
        for dentro, diagonal, razao in self._borda.get(k, ()):
            some = self._compressao_que_some(diagonal)
            some = np.concatenate([some, some[self._repetidas]]) if k in self._acrescimo else some
            esf[..., 0] -= np.outer(some * razao, dentro)
        if k not in self._do_conjunto:
            return esf
        menos, mais = esf.copy(), esf.copy()                     # a curvatura do pilar treliçado pode ser para os dois lados
        for dentro, posicao, valor in self._do_conjunto[k]:
            valor = np.where(dentro, valor[:, None] if valor.ndim == 1 else valor, 0.0)
            if posicao == 0:
                menos[..., 0] -= valor
                mais[..., 0] += valor
            else:
                for x in (menos, mais):
                    x[..., posicao] += np.where(x[..., posicao] < 0, -valor, valor)
        return np.concatenate([menos, mais])

    def _lineares(self, k: int) -> np.ndarray:
        """As combinações da peça, na ordem de `_nomes_da`."""
        esf = np.tensordot(self._fatores, self._estacoes[k][2], axes=(1, 0))
        if k not in self._acrescimo:
            return esf
        return np.concatenate([esf, esf[self._repetidas] + np.tensordot(self._fatores_locais, self._acrescimo[k], axes=(1, 0))])

    def esforcos_com_succao(self, k: int) -> np.ndarray:
        """Todas as combinações da peça e, no fim, as da sucção local, na mesma ordem em todas as peças."""
        esf = self._esforcos(k)
        if k in self._acrescimo or not len(self._repetidas) or self._em_local[k] is None:
            return esf
        return np.concatenate([esf, esf[self._repetidas] + np.tensordot(self._fatores_locais, self._em_local[k], axes=(1, 0))])

    def _compressao_que_some(self, k: int) -> np.ndarray:
        """Por combinação, a compressão média da diagonal mais comprimida do X de `k`."""
        n = np.minimum(*(self._lineares(i)[..., 0].mean(axis=1) for i in (k, self._x[k])))
        return np.maximum(-n, 0.0)

    def nao_passa(self, k: int, perfil: str, limite: float) -> bool:
        """MET.21b: descarte rápido, sem a flambagem da seção: a flecha ou, no perfil dobrado, o momento com o escoamento da seção bruta,
        que é o teto da resistência. Falso não quer dizer que passa."""
        p, aco, fator = self._com(k, perfil)
        pior = _Pior()
        if p.continua is None and self._sob_laje and self._mista(k, p, aco)[0] is not None:
            return False                                                          # a viga mista se verifica inteira
        if p.continua is not None:
            try:
                pior.update(self._terca_continua(k, p, aco, fator, so_flecha=True)[0] if not p.motivo else {})
            except ba.NaoPrevisto:
                return True
        else:
            self._por_flecha(k, p, fator, pior)
        if any(q.aproveitamento > limite + 1e-6 for q in pior.values()):
            return True
        if pf.perfil(perfil).familia not in (pf.U_DOBRADO, pf.UE_DOBRADO):
            return False
        esf = np.abs(self._esforcos(k))
        esf = esf if p.continua is None else esf[:, te.fora_do_transpasse(p.continua, self._estacoes[k][1])]
        s, esf = secao(perfil), esf.max(axis=(0, 1))
        teto = aco.fy / do.GAMA * 1e3
        return max(esf[4] / (s.wx * teto), esf[5] / (s.wy * teto)) > limite + 1e-6

    def peca(self, k: int, perfil: str = "") -> PerfilVerificado:
        """A peça com o perfil dela ou com outro, sob os mesmos esforços; a flecha acompanha a inércia."""
        self.checar()
        p, aco, fator = self._com(k, perfil)
        dados = dict(elemento_id=p.elemento.id, nome=p.rotulo, local=self._locais.get(p.elemento.id, ""), tipo=p.tipo, perfil=p.perfil,
                     aco=aco.nome, comprimento=p.L, flambagem=(p.lx, p.ly), destravado=max(b - a for a, b in p.trechos),
                     barras=tuple(b.id for b in p.barras), lances=p.lances)
        if p.motivo:
            return PerfilVerificado(**dados, motivo=p.motivo)
        try:
            if p.continua is not None:
                pior, notas = self._terca_continua(k, p, aco, fator)
                calha, da_telha = self._da_calha(k, p, aco)
                if calha is not None:
                    pior = {**pior, **self._torcao_na_continua(k, p, aco, calha)}
                    notas = [*notas, *_se_torce(pior, calha, p.tipo), *([tg.nota(calha.giro)] if tg.NOME in pior else [])]
                notas = [*notas, *da_telha]
                pior = {**pior, **self._de_lado(k, p, notas)}
                mais = self._de_travamento(k, p, aco)
                return PerfilVerificado(**dados, verificacoes=_em_ordem({**pior, **mais[0]}), avisos=(*notas, *p.notas, *mais[1]))
            vao, dados["sem_laje"] = self._mista(k, p, aco) if self._sob_laje else (None, "")
            esforcos = self._esforcos(k)
            if vao is not None:                                                   # o perfil sozinho responde pelo resto, com a sucção do vento
                esforcos = esforcos.copy()
                esforcos[..., 4] = np.where(np.abs(esforcos[..., 4]) > MOMENTO_NA_PONTA * np.abs(esforcos[..., 4]).max(), np.maximum(esforcos[..., 4], 0.0), 0.0)
            calha, da_telha = self._da_calha(k, p, aco, com_laje=vao is not None)
            pior, notas = _verificar_peca(p, aco, self._nomes_da(k), self._estacoes[k][1], esforcos, self._alem(p, self._estacoes[k][1], esforcos[..., 4]), calha)
            notas = [*notas, *_se_torce(pior, calha, p.tipo), *da_telha, *([tg.nota(calha.giro)] if tg.NOME in pior else [])]
            if vao is not None:
                com_a_laje, mais_notas, dados["costura"] = self._verificar_mista(k, p, aco, vao, fator)
                pior.update(com_a_laje)
                notas = [*notas, *mais_notas]
            else:
                if porque := dados["sem_laje"]:
                    notas = [*notas, f"Viga mista não considerada: {porque}. A verificação é a do perfil sozinho."]
                self._por_flecha(k, p, fator, pior)
            pior.update(self._de_lado(k, p, notas))
        except ba.NaoPrevisto as erro:
            return PerfilVerificado(**dados, motivo=str(erro))
        mais = self._de_travamento(k, p, aco)
        return PerfilVerificado(**dados, verificacoes=_em_ordem({**pior, **mais[0]}), avisos=(*notas, *p.notas, *mais[1]))

    def _telha_melhora(self, p: _Peca, aco: Aco) -> bool | None:
        """D-3903: a mola corre a terça toda, e por isso a telha conta em todos os vãos dela ou em nenhum, pelo pior deles. None na terça de uma peça só."""
        ks, chave = self._calha.pecas_da(p.elemento.id), (p.elemento.id, p.perfil, aco.nome)
        if len(ks) < 2:
            return None
        if chave not in self._telha_conta:
            maiores = []
            try:
                for k in ks:
                    q, x, esf = replace(self.pecas[k], perfil=p.perfil), self._estacoes[k][1], self._esforcos(k)
                    calha, _notas = self._da_calha(k, q, aco, decidir=False)
                    _verificar_peca(q, aco, self._nomes_da(k), x, esf, self._alem(q, x, esf[..., 4]), calha)
                    maiores += calha.maiores
                sem, com = (max(m) for m in zip(*maiores))
                self._telha_conta[chave] = com < sem
            except ba.NaoPrevisto:                                                # um vão sem verificação: fica como sem a telha
                self._telha_conta[chave] = False
        return self._telha_conta[chave]

    @cached_property
    def na_borda(self):
        """AS.9u6: a força horizontal do guarda-corpo e o vento na parede da borda dos vãos."""
        return NaBorda(self, self.edificio, vento.ligado(self._projeto, self.edificio) and vento_cobertura.ligado(self.edificio))

    @cached_property
    def torcao_dos_vaos(self):
        from estructo.aco.torcao_do_requadro import DosVaos
        return DosVaos(self)

    def _da_calha(self, k: int, p: _Peca, aco: Aco, decidir: bool = True, com_laje: bool = False) -> tuple[_DaCalha | None, list[str]]:
        """A torção da calha, a da borda dos vãos e, na viga com quebra em planta que não é mista, a das cargas dela no pórtico (D-4046)."""
        calha, notas = self._da_calha_e_dos_vaos(k, p, aco, decidir)
        com_quebra = p.tipo == "Viga" and not com_laje and self._quebrada(k) is not None
        if p.tipo not in (bm.BARROTE, "Terça") and (com_quebra or self.na_borda and self.na_borda.na_peca(p.elemento.id)):          # nestas a cantoneira já é verificada
            notas = [*notas, *self._torcao_nas_pontas(k, p)]
        if not com_quebra:
            return calha, notas
        s = secao(p.perfil)
        direta, flexao, _inteiros = self._da_quebra(k, p)
        # a força da borda soma-se em módulo, sem a forma do diagrama: entra pela conta dela e, aqui, pela torção que põe na peça
        if self.na_borda:
            direta = direta + tq.no_limite(s, self._esforcos(k)[..., 3] - self._sem_a_borda(k)[..., 3])
        flexao = flexao + (0.0 if calha is None or calha.flexao is None else calha.flexao)
        flexao = flexao if flexao.any() else None
        if calha is None:
            return _DaCalha(direta, flexao=flexao, de=(tq.DA_QUEBRA,)), notas
        return replace(calha, direta=calha.direta + direta, presa=None if calha.presa is None else calha.presa + direta, flexao=flexao, de=(tq.DA_QUEBRA, *calha.de)), notas

    def _da_quebra(self, k: int, p: _Peca) -> tuple[np.ndarray, np.ndarray, np.ndarray] | None:
        """O de `tq.das_cargas` da peça com o perfil de `p`; None na viga reta."""
        if (eixo := self._quebrada(k)) is None:
            return None
        if not tq.tb.tem_conta(s := secao(p.perfil)):
            raise ba.NaoPrevisto("torção da viga com quebra em planta: só verifica I de mesas iguais, U, Ue e tubo")
        if (k, p.perfil) not in self._das_quebras:
            esf = self._sem_a_borda(k)
            self._das_quebras[k, p.perfil] = tq.das_cargas(s, eixo, self._estacoes[k][1], esf[..., 3], -esf[..., 4], bool(p.livre))
        return self._das_quebras[k, p.perfil]

    def _torcao_nas_pontas(self, k: int, p: _Peca) -> list[str]:
        """O que as ligações das pontas seguram, com o caminho para verificá-las."""
        maior = float(np.abs(self._nas_ligacoes(k, p)[0][:, [0, -1], 3]).max())
        if maior < SEM_MOMENTO:
            return []
        onde = "Ela está nos esforços das «Ligações do projeto»: dimensione-as lá ou, se o encontro não tiver cálculo lá, verifique-as à parte." if secao(p.perfil).forma == "I" else "As «Ligações do projeto» não têm viga deste perfil: verifique-as à parte."
        return [f"As ligações das pontas seguram torção de até {formatar_grandeza(maior, 'momento', 2, com_unidade=True)} de projeto. {onde}"]

    def _quebrada(self, k: int) -> tq.Eixo | None:
        if k not in self._quebras:
            self._quebras[k] = tq.da_viga(self, [k])
        return self._quebras[k]

    def _da_calha_e_dos_vaos(self, k: int, p: _Peca, aco: Aco, decidir: bool) -> tuple[_DaCalha | None, list[str]]:
        """A torção da calha, a das peças do contorno dos vãos (D-4041) e a da força horizontal na borda deles (D-4044), somadas em módulo, e as notas."""
        calha, notas = self._com_os_vaos(k, p, aco, decidir)
        if (da_borda := self.na_borda.direta(k, p, self._estacoes[k][1]) if self.na_borda else None) is None:
            return calha, notas
        direta, notas = np.repeat(da_borda[:, None], len(self._nomes_da(k)), axis=1), notas
        a_mais = self.na_borda.momento_da_quebra(k, p)                              # D-4046
        flexao = None if calha is None else calha.flexao
        if a_mais:
            flexao = np.full(direta.shape[1], a_mais) + (0.0 if flexao is None else flexao)
        if calha is None:
            return _DaCalha(direta, flexao=flexao, de=(DA_BORDA,)), notas
        de = calha.de if calha.direta.any() else ()                                # do contorno pode vir só o momento
        return replace(calha, direta=calha.direta + direta, presa=None if calha.presa is None else calha.presa + direta, flexao=flexao, de=(*de, DA_BORDA)), notas

    def _com_os_vaos(self, k: int, p: _Peca, aco: Aco, decidir: bool) -> tuple[_DaCalha | None, list[str]]:
        calha, notas = self._so_da_calha(k, p, aco, decidir)
        dos_vaos, mais = self.torcao_dos_vaos.na_peca(k, p, self._estacoes[k][1], len(self._nomes_da(k)))
        if dos_vaos is None:
            return calha, [*notas, *mais]
        direta, flexao = dos_vaos
        if p.continua is not None and not direta.any() and not self.na_borda.na_peca(p.elemento.id):
            valor = f"{flexao.max():.2f}".replace(".", ",")
            mais = [*mais, f"O momento de até {valor} kN·m que as ligações do contorno do vão põem nesta terça não está somado à flexão, porque ela tem transpasse."]
        if calha is None:
            return _DaCalha(direta, flexao=flexao, de=(DO_VAO,)), mais
        return replace(calha, direta=calha.direta + direta, presa=None if calha.presa is None else calha.presa + direta, flexao=flexao, de=(*calha.de, DO_VAO)), [*notas, *mais]

    def _so_da_calha(self, k: int, p: _Peca, aco: Aco, decidir: bool) -> tuple[_DaCalha | None, list[str]]:
        """A torção da calha cheia na peça e, pelo critério, com a telha segurando o giro; e a nota de quando a telha não conta."""
        x = self._estacoes[k][1]
        if (direta := self._calha.direta(k, p, x)) is None:
            return None, []
        casos = list(self.resultados)
        fatores = self._fatores[:, [casos.index(c) for c in tdc.CASOS]]
        if k in self._acrescimo:
            fatores = np.concatenate([fatores, fatores[self._repetidas]])
        livre = np.einsum("ci,iqe->qce", fatores, direta)
        if not self._telha_no_giro:
            return _DaCalha(livre), []
        com, porque = self._calha.com_telha(k, p, x, aco)
        if com is not None and self._juncoes.eixos[p.barras[0].id][2][2] <= 0.5:
            com, porque = None, "a seção está girada, e a mesa de cima não é a da telha"
        if com is None:
            return _DaCalha(livre), [f"A telha não conta como trava ao giro: {porque}."] if porque else []
        parafusos = tg.nos_parafusos(com.na_terca, fatores @ com.momento, self._succao(k, p, x))
        return _DaCalha(livre, np.einsum("ci,iqe->qce", fatores, com.direta), parafusos, com.na_terca, com.giro, self._telha_melhora(p, aco) if decidir else None), []

    def _succao(self, k: int, p: _Peca, x: np.ndarray) -> np.ndarray:
        """Combinação × estação: a maior carga distribuída para cima na peça, kN/m, da inclinação do cortante, e o peso da terça, que alivia o cortante mas não o parafuso."""
        dx = np.diff(x)
        usa = dx > 1e-3
        sobe = np.maximum(-np.diff(self._esforcos(k)[..., 2], axis=1)[:, usa] / dx[usa], 0.0).max(axis=1)
        peso = self._v("metalicas_gama_peso_proprio") * 77.0 * secao(p.perfil).area * (2.0 if p.continua else 1.0)      # no transpasse há dois perfis
        return np.repeat(np.where(sobe > 1e-6, sobe + peso, 0.0)[:, None], len(x), axis=1)

    def _torcao_na_continua(self, k: int, p: _Peca, aco: Aco, calha: np.ndarray) -> dict[str, Verificacao]:
        """A terça com transpasse como se tivesse um perfil só, com a menor resistência à flexão da linha (Cb = 1), a favor da segurança."""
        s, x, esf = secao(p.perfil), self._estacoes[k][1], self._esforcos(k).copy()
        i, maior, onde = te.em_pares(x), np.zeros((4, len(x))), (4, 5, 2, 1)
        for e in te.acrescimos(p.continua, p.continua.linha(), x[i]).values():    # a sobrecarga em vãos alternados
            for q, m in enumerate((e.mx, e.my, e.vy, e.vx)):
                np.maximum.at(maior[q], i, np.abs(m))
        for c, f in _sem_vento(self.ultimas).items():
            for q, j in enumerate(onde):
                esf[c, :, j] += np.copysign(f * maior[q], esf[c, :, j])
        dobrado = pf.perfil(p.perfil).familia in (pf.U_DOBRADO, pf.UE_DOBRADO)
        r = _rd_fixas(s, aco, dobrado, round(p.lx, 4), round(p.ly, 4), round(max(b - a for a, b in p.trechos), 4))
        n = -esf[..., 0]
        axial = np.zeros_like(n)
        for parte, chave in ((n, "C"), (-n, "T")):
            if parte.max() > 1e-3:
                axial = np.maximum(axial, np.maximum(parte, 0.0) / _exigir(r[chave]).rd)
        nc = np.maximum(n, 0.0).max(axis=1)
        nex, ney = (math.pi ** 2 * E * j / comp ** 2 * 1e3 for j, comp in ((s.ix, p.lx), (s.iy, p.ly)))
        mxa, mya = (np.abs(v) / np.maximum(1.0 - nc / ne, 1e-6)[:, None] for v, ne in ((esf[..., 4], nex), (esf[..., 5], ney)))
        my_rd = _exigir(r["MY"]).rd
        if calha.flexao is not None:
            mxa = mxa + calha.flexao[:, None]
        razao_x = mxa / _rd_mx(s, aco, dobrado, round(max(b - a for a, b in p.trechos), 4), 1.0).rd
        corte = sum(np.abs(esf[..., j]) / _exigir(r[chave]).rd for j, chave in ((2, "VY"), (1, "VX")))
        pior = _Pior()
        _por_torcao(pior, lambda direta: tdc.verificar(s, aco, p.L, direta, (axial, razao_x, mya / my_rd), (mxa, mya), (my_rd, corte), calha.origem), calha, s, self._nomes_da(k), x)
        return pior

    def _alem(self, p: _Peca, x: np.ndarray, mx: np.ndarray):
        """AS.9n: o diagrama de Mx da peça com o do trecho comum da outra água. Sem as mesmas combinações nas duas, não há Cb."""
        if not p.segue:
            return None
        for ponta, (outra, dela, quanto) in p.segue.items():
            j = next(j for j, q in enumerate(self.pecas) if q is outra)
            xo, mo = self._estacoes[j][1], self._esforcos(j)[..., 4]
            if len(mo) != len(mx):
                return x, None
            longe = xo if dela == 0 else outra.L - xo
            usa = np.flatnonzero((longe <= quanto + 1e-9) & (longe > 1e-6))
            usa = usa[np.argsort(longe[usa])]
            e, o = (self._juncoes.eixos[q.barras[0].id] for q in (p, outra))
            m = mo[:, usa] * (1.0 if float(np.dot(e[2], o[2])) > 0 else -1.0)      # o eixo da altura para o mesmo lado: o mesmo sinal
            if ponta == 0:
                x, mx = np.concatenate([-longe[usa][::-1], x]), np.concatenate([m[:, ::-1], mx], axis=1)
            else:
                x, mx = np.concatenate([x, p.L + longe[usa]]), np.concatenate([mx, m], axis=1)
        return x, mx

    def _de_travamento(self, k: int, p: _Peca, aco: Aco) -> tuple[dict[str, Verificacao], list[str]]:
        """D-3360: a força e a rigidez que a peça tem de ter para travar as outras (NBR 8800:2024, 4.12)."""
        if k not in self._travamento.exigido:
            return {}, []
        dobrado = pf.perfil(p.perfil).familia in (pf.U_DOBRADO, pf.UE_DOBRADO)
        rds = _rd_fixas(secao(p.perfil), aco, dobrado, round(p.lx, 4), round(p.ly, 4), round(max(b - a for a, b in p.trechos), 4))
        return self._travamento.verificar(k, secao(p.perfil), secao(self.pecas[k].perfil), rds)

    def resultado(self) -> ResultadoMetalicas:
        from estructo.aco.ligacoes_do_requadro import ligacoes
        return ResultadoMetalicas([self.peca(k) for k in range(len(self.pecas))]
                                  + [self._pilar_inteiro(*c) for c in (self.conjuntos if self.pecas else ())], self.avisos, ligacoes(self))


def verificar(projeto, edificio, portico, checar=None) -> ResultadoMetalicas:
    return Verificador(projeto, edificio, portico, checar).resultado()
