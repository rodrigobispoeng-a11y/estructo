"""As chapas de nó típicas dos contraventamentos e as pontas das barras das treliças, quando o modelo não tem a ligação delas (MET.22b). Sem Qt.

A geometria da chapa é a da macro «chapa de nó» (`geometria.ligacoes_metalicas`), com as medidas dos critérios do detalhe metálico; as ligações
entram só na cópia do edifício que a fabricação lê, nunca no modelo. As hipóteses estão nas dúvidas D-3400 e D-3401.
"""
from __future__ import annotations

import copy
import itertools
import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from functools import cached_property

import numpy as np

from estructo.aco import base_do_no as bn
from estructo.aco import chapa_de_no as cn
from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacoes as lg
from estructo.aco import monossimetricas as mono
from estructo.aco.ligacao_contravento import ponta_do_flexivel
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.secoes import secao
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria import no_do_banzo_u as nu
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import esticadores as es
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf

NO_BANZO, EM_TODOS = "Barras soldadas nos banzos", "Chapa de nó em todos os nós"
CHEGA = 0.10                     # m, da ponta da barra ao eixo do perfil que a recebe
SAI_DO_NO = 0.10                 # m, quanto a viga passa do nó para contar daquele lado
NO_MESMO_PLANO = 0.9995          # cosseno entre os planos das chapas das duas pontas (1,8°)
PARALELAS = 0.97                 # cosseno: a barra que corre ao longo do perfil não se prende nele
NO_ESQUADRO = 0.3                # seno: daí para baixo `trechos_da_barra` corta no esquadro, e a ponta pede chapa
RASANTE = 0.99                   # o mesmo na treliça baixa: até 8° a diagonal ainda se corta na face do banzo
NA_CHAPA = ("Banzo", "Banzo inferior", "Viga de cobertura", "Barra")         # as barras que recebem um contraventamento
NO_SUPORTE = ("Terça", *bm.SECUNDARIAS)      # correm por cima ou por fora do perfil que as recebe
TUBOS = ("TR", "TC")
DE_ABA = ("L", "U", "Ue")        # têm uma face para encostar no calço, com as duas abas ou a alma ao alcance do parafuso
DE_DOIS = "a chapa de nó do perfil duplo ainda não existe"          # vai entre os dois, ou no caixão, que não é tubo (D-3500)
ALEM = 0.005                     # m além da ponta, para o corte levar a barra até o fim
JUNTO_DA_VIGA, NO_EIXO = "Junto da viga, com a chapa menor", "No eixo da viga"             # onde a diagonal sob a viga aponta (D-3751)
FOLGA_NO_NO = 10.0               # mm, entre a barra e os perfis do nó
MEDIDAS = bn.MEDIDAS            # mm, de que as medidas da chapa são múltiplos
FOLGA = 0.005                    # m, de cada chapa ao plano que separa duas vizinhas, e do pé dela à ponta do perfil
ENCOSTA = 0.0005                 # m: menos do que isso é contato, não interferência
PE_DO_PILAR = 0.20               # m, do nó no pé ao topo da chapa de base
SOBRA_DO_TUBO = 100.0            # mm de tubo sem solda entre as duas chapas da mesma barra
PE_MAXIMO = 300.0                # mm, que o pé da chapa cresce para cada lado
COM_ESTICADOR = "Com esticador"
DO_PE_AO_ESTICADOR = 1.0         # m, da ponta de baixo da barra ao meio do esticador; na barra curta, um quarto dela
NA_NERVURA = "o lugar da chapa de nó está ocupado pela nervura ou pela travessa da placa de base: lance a chapa de nó no modelo, e ela dá lugar"
ENCOSTO_DAS_REDONDAS = 1.0       # mm: menos que isso é encostar, e não atravessar
LONGE_DO_X = 0.40                # m, do meio do esticador ao cruzamento das duas barras
LONGE_DO_LACO = 0.05             # m, do cruzamento ao laço do cabo
MENOR_PEDACO = 0.30              # m, da ponta da barra ao meio do esticador: a solda, a rosca e a chave
PRESILHA, PASSA_DA_ABA = 60.0, 15.0        # mm, ao longo da barra e além de cada borda das cantoneiras, onde a solda se apoia
VAO_DA_PRESILHA = 0.02           # m livres entre duas delas, no mínimo
DO_NO = "tipica:no:"              # começo do id das ligações daqui, que não estão no modelo
MESMO_NO = 2                     # casas do metro que separam dois nós


@dataclass
class Tipicos:
    """O que se acrescentou ao edifício."""
    edificio: object
    ids: set = field(default_factory=set)                    # das chapas, parafusos e soldas que não estão no modelo
    onde: dict[str, str] = field(default_factory=dict)       # id da chapa → o lugar dela, o mesmo em toda montagem, para a marca fixa (AS.2)
    chapas: int = 0
    sem_no: dict[str, str] = field(default_factory=dict)     # barra do modelo → por que a ponta ficou no eixo
    fora_das_mesas: set = field(default_factory=set)         # MET.37: as duas cantoneiras em U que não encostam nas mesas do banzo
    cruzadas: set = field(default_factory=set)               # as diagonais das treliças em X, uma de cada lado do plano
    contraventamentos: list = field(default_factory=list)    # [`ligacoes_metalicas.Feito`] das chapas deles
    cruzamentos: list = field(default_factory=list)          # [`ligacoes_metalicas.Feito`] das chapas em que um tubo atravessa o outro (MET.22b7)
    das_trelicas: list = field(default_factory=list)         # MET.37g: [`ligacoes_metalicas.Feito`] das chapas de nó nos banzos em U
    cantos: list = field(default_factory=list)               # MET.37g: [((montante, ponta), (banzo, ponta), normal do corte)] em meia-esquadria no apoio
    trelicas_sem_conta: list = field(default_factory=list)   # MET.37g: [[banzo, *barras]] dos nós de treliça com a chapa fora do U do banzo, sem a conta da resistência (D-4603)
    presilhas: dict = field(default_factory=dict)            # MET.37g: barra de duas cantoneiras de costas → quantas presilhas entre elas
    sem_viga: list = field(default_factory=list)             # barras com a chapa só no pilar, por não caber na viga do nó
    excentricos: dict = field(default_factory=dict)          # (barra, ponta) → (pilar, vetor em m do cruzamento dos eixos ao ponto de trabalho) (D-3751)
    esticadores: list = field(default_factory=list)          # [`ligacoes_metalicas.Feito`] do esticador de cada tirante de barra redonda (MET.39b)
    esticadas: dict = field(default_factory=dict)            # barra → (centro do esticador em mm, direção para cima, diâmetro)
    sem_esticador: list = field(default_factory=list)        # os tirantes curtos demais para ele, ou todos, com «Sem esticador» nos critérios
    terminais_no_cruzamento: list = field(default_factory=list)     # MET.39c: os cabos do X que se cruzam no esticador ou no laço de um deles
    redondas_juntas: list = field(default_factory=list)      # os tirantes do X que ocupam o mesmo lugar, por causa das chapas de nó do projetista
    sem_cruzamento: list = field(default_factory=list)       # as barras que se cruzam sem a solução do cruzamento


def completar(edificio, r, cobertos, trelicas, aco_do_perfil, bases=None) -> Tipicos:
    """`r`: `fabricacao.Regras`; `cobertos`: os elementos já detalhados num arquivo; `trelicas`: [[barra]] de cada tesoura ou pilar treliçado;
    `aco_do_perfil`: perfil → nome do aço, para o pé da chapa soldada numa borda só; `bases`: pilar → a `ligacoes_metalicas.Base`
    que vale no lugar da lançada ou da dos critérios."""
    saida = Tipicos(edificio)
    nas_trelicas = {b.id for bs in trelicas for b in bs}
    cat = pf.catalogo()
    soltas = [b for b in edificio.barras_metalicas if b.funcao in bm.PASSAM and b.id not in nas_trelicas and b.perfil in cat and b.comprimento > 2 * CHEGA]
    if not soltas and not trelicas:
        return saida
    novo = copy.copy(edificio)
    for campo in (*ps.CAMPOS, "barras_metalicas", "ligacoes_metalicas"):
        setattr(novo, campo, list(getattr(edificio, campo)))
    m = _Montagem(novo, edificio, r, cobertos, saida, bases or {})
    m.contraventar(soltas)
    m.calcar(soltas)
    m.esticar(soltas)
    with gl.muitas(novo, gl.MUITAS + 1 if trelicas else 0):          # MT.2g: os perfis lidos uma vez para todas elas
        for bs in trelicas:
            m.da_trelica([b for b in bs if b.perfil in cat])
    m.aumentar_os_pes(aco_do_perfil)
    m.juntar()
    if m.pares:
        saida.edificio = novo
    return saida


def cobre_do_tubo(largura: float) -> float:
    """mm, dos cordões do tubo na chapa: pelo menos a distância entre eles, o usual no tubo rasgado; a conta cobra a força que passa (D-3751)."""
    return gl._multiplo(max(60.0, largura), MEDIDAS)


def _meia_largura(perfil: str) -> float:
    p = pf.perfil(perfil)
    return max(p.b, p.h) / 2000


class _Montagem:
    def __init__(self, novo, original, r, cobertos, saida: Tipicos, bases: dict) -> None:
        self.bases = bases
        self.e, self.r, self.cobertos, self.saida = novo, r, cobertos, saida
        self.tipo = {i: t for i, (t, _p) in ps.pecas(original).items()}
        self.funcao = {b.id: b.funcao for b in original.barras_metalicas}
        self.prismas = [q for q in pa.prismas(original, inteiras=True) if self.tipo.get(q.id) in (ps.PILAR, ps.VIGA, ps.BARRA)]
        self.de: dict[str, list] = defaultdict(list)
        for q in self.prismas:
            self.de[q.id].append(q)
        self.pares: list[tuple] = []
        self.com_chapa = cj.com_chapas_de_no(original)       # MET.37e: as barras das tesouras que pedem a chapa em todos os nós
        self.nas_abas = cj.com_chapas_nas_abas(original)     # MET.37f: idem, as duas no alinhamento das abas do banzo → espessura
        self.prontas = _prontas(original)
        self.do_modelo = {(i, k): d for x in original.ligacoes_metalicas for i, k, d in x.desvios if float(np.linalg.norm(d)) > ENCOSTA}
        # barra → para que lado da chapa ela vai; a que uma ligação do modelo já encosta numa chapa fica do mesmo lado na outra ponta
        self.lado: dict[str, np.ndarray] = {i: np.array(d) for (i, _k), d in self.do_modelo.items()}
        self.soltas: list[tuple] = []                        # [(barra, ponta)] da treliça, sem ligação
        self.pares_em_x: list[tuple] = []                    # [(barra, barra)] dos contraventamentos
        self._postas: dict[int, tuple] = {}                  # id do objeto da chapa → (ela, o que o prisma lê dela, `_Convexo`)
        self.dos_nos: list[tuple] = []                       # [(apoio, ponto, dividido, Feito)] das chapas dos contraventamentos
        self.recortadas: set[tuple] = set()                  # (id() do Feito, chave) das chapas recortadas em volta do chumbador

    # -- contraventamentos
    def _apoios(self, b, ponta) -> list[tuple]:
        """[(ordem, distância, prisma, normal da chapa)] dos perfis que podem receber a ponta."""
        d = _uni(np.array(b.fim) - np.array(b.inicio))
        saida = []
        for q in self.prismas:
            tipo, a = self.tipo[q.id], q.R[:, 0]
            if q.id in self.cobertos or q.id == b.id or tipo == ps.BARRA and self.funcao[q.id] not in (*NA_CHAPA, bm.PILAR) or abs(float(a @ d)) > PARALELAS:
                continue
            longe = gl._da_reta(q, np.array(ponta, float))
            if longe <= CHEGA:
                pilar = tipo == ps.PILAR or self.funcao.get(q.id) == bm.PILAR
                saida.append((0 if pilar else 1, round(longe, 3), q, _para_um_lado(np.cross(a, d))))
        return sorted(saida, key=lambda x: x[:2])

    def contraventar(self, barras) -> None:
        """Cada ponta numa chapa soldada no perfil que a recebe, com as duas chapas da barra no mesmo plano."""
        self.pares_em_x, demais = _em_x(barras)
        self.saida.sem_cruzamento += demais
        outra_do_x = {a.id: b for p, q in self.pares_em_x for a, b in ((p, q), (q, p))}
        nos: dict[tuple, list] = defaultdict(list)
        giradas = {}
        for b in barras:
            livres = [k for k in (0, 1) if k not in self.prontas.get(b.id, ())]
            if not livres:
                continue
            if pf.perfil(b.perfil).forma.startswith("2"):
                self.saida.sem_no[b.nome] = DE_DOIS
                continue
            achados = [self._apoios(b, (b.inicio, b.fim)[k]) for k in livres]
            if not all(achados):
                self.saida.sem_no[b.nome] = "a ponta não chega ao eixo de um pilar, viga ou banzo de aço"
                continue
            if len(livres) == 2:                             # a já presa numa ponta pelo projetista não gira
                b = self._ponto_de_trabalho(b, livres, achados)
            escolhas = [(sum(x[0] for x in c), sum(x[1] for x in c), k, c) for k, c in enumerate(itertools.product(*achados))
                        if all(abs(float(c[0][3] @ x[3])) > NO_MESMO_PLANO for x in c)]
            if not escolhas:
                self.saida.sem_no[b.nome] = "os perfis das duas pontas não dão chapas no mesmo plano"
                continue
            c = min(escolhas, key=lambda x: x[:3])[3]
            n = c[0][3]
            giradas[b.id] = b
            if len(livres) == 2:                             # a barra já presa pelo projetista fica como ele a pôs
                outra = outra_do_x.get(b.id, b)
                lado = -1 if (_pe(outra), outra.id) < (_pe(b), b.id) else 1             # as duas do X, uma de cada lado da chapa
                if pf.flexivel(b.perfil) and any(i == outra.id for i, _k in self.do_modelo):       # MET.39b: a outra está onde o projetista a pôs
                    lado = -1 if float(self.lado[outra.id] @ n) > 0 else 1
                self.lado[b.id] = lado * n
                giradas[b.id] = replace(b, angulo=_giro_na_chapa(b, n, lado))
            for k, x in zip(livres, c):
                p = (b.inicio, b.fim)[k]
                nos[x[2].id, tuple(round(v, MESMO_NO) + 0.0 for v in p), tuple(np.round(n, 2) + 0.0)].append((b, x[2]))
        self.e.barras_metalicas[:] = [giradas.get(b.id, b) for b in self.e.barras_metalicas]
        with gl.muitas(self.e, len(nos)):
            for (apoio, ponto, n), chegam in nos.items():
                bs = [b for b, _q in chegam]
                vigas = list(dict.fromkeys(i for b in bs for i in self._no_canto(apoio, np.array(ponto), np.array(n), _para_dentro(b, np.array(ponto)))))
                motivo = ""
                for juntas in ([bs], [[b] for b in bs]) if len(bs) > 1 else ([bs],):
                    faltam = []
                    for g in juntas:
                        for v in ([vigas, []] if vigas else [[]]):
                            motivo = self._chapa(apoio, g, v, np.array(ponto), self._dividido((apoio, ponto, n), g, nos))
                            if not motivo:
                                self.saida.sem_viga += [b.nome for b in g] if vigas and not v else []
                                break
                        else:
                            faltam.append((g, motivo))
                    if not faltam:
                        break
                for g, motivo in faltam:
                    self.saida.sem_no.update({b.nome: motivo for b in g})

    def _ponto_de_trabalho(self, b, livres, achados):
        """A viga fica pendurada no nível do pavimento, e a barra que chega por baixo dela teria de desviar da altura toda. O ponto de trabalho vai
        para o cruzamento do eixo do pilar com o eixo da viga (D-3403) e daí desce só o que falta para a viga não afastar a barra mais do que o
        pilar já afasta, no máximo até a face dela; o pilar recebe o momento dessa excentricidade (D-3751). No pé, para o topo da chapa de base."""
        pontas = [np.array(b.inicio, float), np.array(b.fim, float)]
        lancadas = [q.copy() for q in pontas]                # uma ponta não depende do que já se fez na outra
        for k, apoios in zip(livres, achados):
            p, para = pontas[k], _uni(np.array((b.fim, b.inicio)[k], float) - np.array((b.inicio, b.fim)[k], float))
            for _d, _j, q, n in apoios:
                if self.tipo[q.id] != ps.PILAR:
                    continue
                for i in self._no_canto(q.id, p, n, para):
                    v = min((x for x in self.de[i]), key=lambda x: gl._da_reta(x, p))
                    g = _uni(np.cross(n, v.R[:, 0]))
                    g = g if g @ para > 0 else -g            # da viga para o lado da barra
                    ws = [float(y * (v.R[:, 1] @ g) + z * (v.R[:, 2] @ g)) for y, z in v.secao]
                    desce = float((v.origem - p) @ g) + (min(ws) + max(ws)) / 2
                    if desce > ALEM:
                        mais = self._alem_do_eixo(b, q, n, p + desce * g, g, (max(ws) - min(ws)) / 2, _uni(lancadas[1 - k] - p - desce * g))
                        pontas[k] = p + (desce + mais) * g
                        if mais:
                            self.saida.excentricos[b.id, k] = (q.id, mais * g)
                    break
                else:
                    continue
                break
            else:
                pontas[k] = self._no_topo_da_base(p, apoios, para)
        return replace(b, inicio=tuple(map(float, pontas[0])), fim=tuple(map(float, pontas[1])))

    def _alem_do_eixo(self, b, q, n, p, g, meia_viga: float, para) -> float:
        """m, de 5 em 5 mm: do eixo da viga ao ponto de trabalho em que a barra se afasta o mesmo tanto por causa da viga e do pilar `q`."""
        if self.r.ponto_de_trabalho != JUNTO_DA_VIGA:
            return 0.0
        fora = _uni(para - float(para @ g) * g)
        sobe, corre = float(para @ g), float(para @ fora)
        meia = _meia_largura(b.perfil)
        try:
            face = gl._face_do_apoio(q, gl._pe(q, p), fora, n, 0.0) / 1000
        except lm.LigacaoInvalida:
            return 0.0
        do_pilar = (max(0.0, face) + FOLGA_NO_NO / 1000 + meia * sobe) / corre
        falta = meia_viga + FOLGA_NO_NO / 1000 + meia * corre - do_pilar * sobe
        return min(meia_viga, max(0.0, 0.005 * math.ceil(falta / 0.005 - 1e-6)))

    def _no_topo_da_base(self, p, apoios, para):
        """A barra que sai do pé do pilar para cima aponta para o topo da chapa de base, que é onde o pilar acaba (D-3752)."""
        q = next((x[2] for x in apoios if self.tipo[x[2].id] == ps.PILAR), None)
        if q is None or para[2] <= 0:
            return p
        topo = self._base(self.de[q.id]).topo
        return np.array([p[0], p[1], topo]) if 0 < topo - p[2] < PE_DO_PILAR else p

    def calcar(self, barras) -> None:
        """No cruzamento do X, um calço da espessura das chapas de nó entre as duas barras e um parafuso que atravessa os três; nos tubos, que
        estão no mesmo plano, uma chapa que atravessa um deles e emenda o outro."""
        prontas = {(i, k) for _x, f in self.pares for i, k, _d in f.desvios}
        atuais = {b.id: b for b in self.e.barras_metalicas}
        for a, b in self.pares_em_x:
            if {a.nome, b.nome} & set(self.saida.sem_no):
                continue                                     # a ponta sem chapa já tem o seu aviso
            if all(pf.flexivel(x.perfil) for x in (a, b)):
                if self._se_atravessam(a, b):                # MET.39b: nas chapas daqui uma passa na frente da outra (`_espessura`); nas lançadas, nem sempre
                    self.saida.redondas_juntas += [a.nome, b.nome]
                elif not (self._no_cabo(a, b) and self._no_cabo(b, a)):
                    self.saida.terminais_no_cruzamento += [a.nome, b.nome]
                continue
            if any((x.id, k) not in prontas for x in (a, b) for k in (0, 1)) or not {a.id, b.id} <= set(self.lado):
                self.saida.sem_cruzamento += [a.nome, b.nome]                # presa pelo projetista, a barra fica onde ele a pôs
                continue
            a, b, n = atuais[a.id], atuais[b.id], self.lado[a.id]
            if all(pf.perfil(x.perfil).forma in TUBOS for x in (a, b)):
                if not self._cruzar_tubos(a, b, n):
                    self.saida.sem_cruzamento += [a.nome, b.nome]
                continue
            if any(pf.perfil(x.perfil).forma not in DE_ABA for x in (a, b)) or abs(float((np.array(a.inicio) - np.array(b.inicio)) @ n)) > ALEM:
                self.saida.sem_cruzamento += [a.nome, b.nome]
                continue
            parafuso = self._parafuso([a, b])
            borda = gl._borda(_diametro(parafuso)) / 1000.0
            f = self._calco(a, b, n, borda, borda)
            c = next(iter(f.chapas.values()))
            c.furos = []
            f.parafusar("PF1", [np.array(c.origem) + c.espessura / 2000.0 * n], -n, {"diametro": parafuso, "classe": self.r.classe})
            self.pares.append((lm.LigacaoMetalica(tipo=lm.NO, pecas=[a.id, b.id]), f))

    def _cruzar_tubos(self, a, b, n) -> bool:
        """MET.22b7: o tubo de maior área passa inteiro, rasgado, com a chapa soldada nele de fábrica; o outro para dos dois lados e entra rasgado nas pontas
        dela, com solda de obra, como nos nós das colunas (D-3407). Falso se não couber."""
        a, b = sorted((a, b), key=lambda q: (-pf.perfil(q.perfil).massa, _pe(q), q.id))
        (pa_, da), (pb, db) = ((np.array(q.inicio, float), _uni(np.array(q.fim) - np.array(q.inicio))) for q in (a, b))
        r = pb - pa_
        eixo = np.cross(da, db)
        sen, cos = float(np.linalg.norm(eixo)), abs(float(da @ db))
        if sen < NO_ESQUADRO or abs(float(r @ eixo)) / sen > ENCOSTA:
            return False
        centro = pa_ + float(np.cross(r, db) @ eixo) / sen ** 2 * da
        g = np.cross(n, da)
        g = g if g @ db > 0 else -g                          # da face do contínuo para fora
        ha, hb = 1000 * self._meia(a.id, g), 1000 * self._meia(b.id, np.cross(n, db))
        v = lm.conferir(lm.NO, {"prender": lm.SOLDADA, "onde": ps.OBRA, "espessura": self.r.t_simples, "aco": self.r.aco_chapas, "folga": FOLGA_NO_NO})
        para = gl._acima((ha + v["folga"] + hb * cos) / sen)                         # do cruzamento à ponta do tubo que para
        cobre = cobre_do_tubo(2 * hb)
        livre = [float((np.array(c) - centro) @ (z * db)) * 1000 for z in (-1, 1) for _x, f in self.pares for i, c, _z, d in f.cortes
                 if i == b.id and float(np.array(d) @ db) * z > 0]
        if min(livre, default=0.0) < para + cobre + SOBRA_DO_TUBO:
            return False
        largo, longo = gl._multiplo(2 * (hb + v["margem"]), MEDIDAS) / 2, para + cobre
        f, lado = gl.Feito(), np.cross(n, db)
        f.chapa("CH1", centro, db, lado, [(-longo, -largo), (longo, -largo), (longo, largo), (-longo, largo)], v["espessura"], v["aco"])
        f.cortar(b.id, centro - para / 1000 * db, centro + para / 1000 * db, db)
        # no tubo que passa inteiro a chapa entra inclinada: em cada parede o rasgo cobre o caminho dela da face de fora à de dentro
        cot, parede = float(g @ lado) / float(da @ lado), min(pf.perfil(a.perfil).tw, pf.perfil(a.perfil).tf)
        for k in (1, -1):
            meia = largo / abs(float(da @ lado)) + (parede * abs(cot) + gl.RASGO) / 2
            meio = centro + (k * ha * g - k * cot * (ha - parede / 2) * da) / 1000
            f.rasgar(a.id, meio - meia / 1000 * da, meio + meia / 1000 * da, n, v["espessura"])
        for z in (1, -1):
            for w in (hb, -hb):
                ponta = centro + (z * para * db + w * lado) / 1000
                f.rasgar(b.id, ponta, ponta + z * cobre / 1000 * db, n, v["espessura"])
        f.soldar("S1", a.id, ["CH1"], v, lados=ps.DOIS_LADOS)
        f.soldar("SB1", "CH1", [b.id], v, v["onde"], ps.DOIS_LADOS)
        fora = (float(g @ db), float(g @ lado))
        f.nos.append(gl.ChapaDeNo("CH1", ((a.id, fora, ha), (a.id, (-fora[0], -fora[1]), ha)), tuple(
            gl.PontaNaChapa(b.id, k, (0.0, 0.0), (z, 0.0), (z * para, 0.0), cobre, 2 * hb) for k, z in ((0, -1.0), (1, 1.0)))))
        if self._vizinhas(f):
            return False
        self.pares.append((lm.LigacaoMetalica(tipo=lm.NO, pecas=[a.id, b.id]), f))
        self.saida.cruzamentos.append(f)
        return True

    def _feitos(self) -> list:
        """O que as ligações daqui e as do projetista criam."""
        return [*(f for _x, f in self.pares), *self.e.ligacoes_metalicas]

    def _eixo_montado(self, b) -> tuple[np.ndarray, np.ndarray]:
        """m, as pontas do eixo da barra afastada pelas chapas de nó. A ponta sem desvio acompanha a outra."""
        desvios = {k: np.array(v, float) for f in self._feitos() for i, k, v in f.desvios if i == b.id}
        zero = next(iter(desvios.values()), np.zeros(3))
        a, z = (np.array(p, float) + desvios.get(k, zero) for k, p in enumerate((b.inicio, b.fim)))
        return a, z

    def _se_atravessam(self, a, b) -> bool:
        """As duas barras redondas do X, com os eixos mais perto do que a soma dos raios."""
        atuais = {x.id: x for x in self.e.barras_metalicas}
        (pa_, qa), (pb, qb) = (self._eixo_montado(atuais[x.id]) for x in (a, b))
        n = _uni(np.cross(qa - pa_, qb - pb))
        return 1000 * abs(float((pb - pa_) @ n)) < (pf.perfil(a.perfil).b + pf.perfil(b.perfil).b) / 2 - ENCOSTO_DAS_REDONDAS

    def _no_cabo(self, a, outra) -> bool:
        """MET.39c: o cruzamento fica no trecho de cabo entre os dois laços de `a`. Verdade nos outros perfis."""
        if not pf.do_cabo(a.perfil):
            return True
        d, onde = _uni(np.array(a.fim, float) - np.array(a.inicio, float)), _onde_cruza(a, outra)
        s = [(float((np.array(c, float) - onde) @ d), float(np.array(n, float) @ d)) for f in self._feitos() for i, c, _z, n in f.cortes if i == a.id]
        return all(x < -LONGE_DO_LACO if n < 0 else x > LONGE_DO_LACO for x, n in s)

    def esticar(self, barras) -> None:
        """MET.39b: o esticador de cada tirante de barra redonda, perto da ponta de baixo, ao alcance da mão, e longe do cruzamento do X (D-4303). A barra
        sai em dois pedaços, com rosca direita e esquerda nas pontas que entram nele."""
        cruza = {x.id: _onde_cruza(x, y) for p, q in self.pares_em_x for x, y in ((p, q), (q, p))}
        for b in (b for b in self.e.barras_metalicas if b.id in {x.id for x in barras if es.do_perfil(x.perfil)}):
            cortes = [(c, n) for f in self._feitos() for i, c, _z, n in f.cortes if i == b.id]
            if b.nome in self.saida.sem_no or len(cortes) < 2:             # a barra que ainda vai até o nó não tem detalhe de ponta
                continue
            if self.r.esticador != COM_ESTICADOR:
                self.saida.sem_esticador.append(b.nome)
                continue
            a, z = self._eixo_montado(b)
            if _pe(b) == _pe(replace(b, inicio=b.fim, fim=b.fim)):          # da ponta de baixo para a de cima
                a, z = z, a
            d = _uni(z - a)
            s = sorted(float((np.array(c, float) - a) @ d) for c, _n in cortes)
            livre, tem = s[-1] - s[0], es.ESTICADORES[es.do_perfil(b.perfil)]
            onde = s[0] + min(DO_PE_AO_ESTICADOR, livre / 4)
            if b.id in cruza and abs((meio := float((cruza[b.id] - a) @ d)) - onde) < LONGE_DO_X:
                onde = meio + LONGE_DO_X
            vao = es.VAO / 1000.0
            if min(onde - s[0], s[-1] - onde) < MENOR_PEDACO:
                self.saida.sem_esticador.append(b.nome)
                continue
            centro, n = a + onde * d, self.lado.get(b.id)
            n = _uni(np.cross(d, (0.0, 0.0, 1.0) if abs(d[2]) < 0.9 else (1.0, 0.0, 0.0))) if n is None else _uni(n - float(n @ d) * d)
            c, larg, w = tem.comprimento / 2, tem.largura / 2, tem.largura / 6
            f = gl.Feito()
            f.chapa("ES1", centro, d, np.cross(n, d), [(-c, w - larg), (w - c, -larg), (c - w, -larg), (c, w - larg), (c, larg - w), (c - w, larg), (w - c, larg), (-c, larg - w)],
                    tem.grossura, es.ACO)
            f.chapas["ES1"].oblongos = [(0.0, 0.0, tem.janela, es.ABERTURA, 0.0)]
            f.chapas["ES1"].esticador = es.do_perfil(b.perfil)
            f.cortar(b.id, centro - vao / 2 * d, centro + vao / 2 * d, d)
            self.pares.append((lm.LigacaoMetalica(tipo=lm.NO, pecas=[b.id]), f))
            self.saida.esticadores.append(f)
            self.saida.esticadas[b.id] = (1000 * centro, d, es.do_perfil(b.perfil))

    def _espessura(self, barras) -> float:
        """mm, da chapa de nó. Com barra redonda, a usual da calculadora, com que os dois tirantes do X passam um pelo outro sem se tocar."""
        pontas = [ponta_do_flexivel(b.perfil).t for b in barras if pf.flexivel(b.perfil)]
        return max(self.r.t_simples, lt._chapa(1.25 * max(pontas))) if pontas else self.r.t_simples

    def _calco(self, a, b, n, x: float, y: float) -> gl.Feito:
        """A chapa entre as duas barras, no esquadro com a primeira, com 2x por 2y (m) em volta de onde se cruzam os meios das faces de contato."""
        (pa_, da), (pb, db) = ((np.array(q.inicio) + _contato(q, lado * n)[1], _uni(np.array(q.fim) - np.array(q.inicio))) for q, lado in ((a, 1), (b, -1)))
        u, v = da, np.cross(n, da)
        r = pb - pa_
        s = float(np.cross(r, db) @ n) / float(np.cross(da, db) @ n)
        f = gl.Feito()
        f.chapa("CH1", pa_ + s * da, u, v, [(1000 * i * x, 1000 * j * y) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))], self.r.t_simples, self.r.aco_chapas)
        return f

    def _dividido(self, no: tuple, barras, nos) -> bool:
        """Outra chapa chega ao mesmo ponto do banzo, noutro plano, e as barras desta saem todas para o mesmo lado dele."""
        apoio, ponto, _n = no
        a = self.de[apoio][0].R[:, 0]
        outra = any(x != no and x[1] == ponto and abs(float(self.de[x[0]][0].R[:, 0] @ a)) > 0.9 for x in nos)
        return outra and len({float(((np.array(b.inicio) + np.array(b.fim)) / 2 - ponto) @ a) > 0 for b in barras}) == 1

    def _no_canto(self, apoio: str, p, n, para) -> list[str]:
        """A viga que chega ao mesmo nó no plano da chapa e sai do apoio para o lado da barra (`para`): a chapa se solda também nela."""
        a = self.de[apoio][0].R[:, 0]
        lado = para - float(para @ a) * a

        def sai(q) -> bool:
            return max(float((ponta - p) @ lado) for ponta, _fora in gl._pontas(q)) > SAI_DO_NO * float(np.linalg.norm(lado))

        def alcanca(q) -> float:
            """A viga fica pendurada no nível: o nó dista meia altura do eixo dela."""
            zs = [float(y * (q.R[:, 1] @ a) + z * (q.R[:, 2] @ a)) for y, z in q.secao]
            return max(0.30, (max(zs) - min(zs)) / 2 + CHEGA)
        perto = [(d, q.id) for q in self.prismas if self.tipo[q.id] == ps.VIGA and q.id != apoio and q.id not in self.cobertos
                 and abs(float(q.R[:, 0] @ n)) < 0.05 and abs(float(q.R[:, 0] @ a)) < 0.3 and sai(q)
                 and (d := gl._da_reta(q, p)) < alcanca(q)]
        return [i for _d, i in sorted(perto)[:1]]

    def _chapa(self, apoio: str, barras, vigas, p, dividido: bool = False) -> str:
        """Acrescenta a chapa de nó; «» ou o motivo de não caber."""
        motivo = self._uma_chapa(apoio, barras, vigas, p, dividido, None)
        if motivo not in (bn.DESCE, bn.NO_CHUMBADOR):
            return motivo
        # MET.22b5: soldada também na chapa de base, com a barra mais acima até passar dos chumbadores
        base = self._base(self.de[apoio])
        for folga in bn.FOLGAS:
            motivo = self._uma_chapa(apoio, barras, vigas, p, dividido, replace(base, folga=float(folga)))
            if motivo != bn.NO_CHUMBADOR:
                return motivo
        # MET.20r: com chumbador no plano dela, por cima das pontas deles, e entre eles e o pilar ela desce até a chapa de base (D-3559)
        if self._uma_chapa(apoio, barras, vigas, p, dividido, bn.por_cima(base)):
            return bn.NO_CHUMBADOR
        feito = self.pares[-1][1]
        for k in range(len(feito.nos)):                      # uma chapa de cada lado do pilar
            if bn.descer(self.e, apoio, base, feito, k, lambda: not self._vizinhas(feito)):
                self.recortadas.add((id(feito), feito.nos[k].chave))
        return ""

    def _uma_chapa(self, apoio: str, barras, vigas, p, dividido: bool, base) -> str:
        tubo = any(pf.perfil(b.perfil).forma in TUBOS for b in barras)
        # o tubo rasgado não tem onde parafusar: solda de obra
        v = {"prender": lm.SOLDADA, "onde": ps.OBRA} if tubo else {"quantidade": self.r.parafusos_contraventamento, "diametro": self._parafuso(barras),
                                                                  "classe": self.r.classe}
        if not tubo:
            v["passo"] = 5.0 * math.ceil(3 * _diametro(v["diametro"]) / 5.0 - 1e-9)
        x = lm.LigacaoMetalica(tipo=lm.NO, pecas=[apoio, *(b.id for b in barras), *vigas],
                               parametros={**v, "espessura": self._espessura(barras), "aco": self.r.aco_chapas, "medidas": MEDIDAS, "na_base": False})
        if tubo:
            v["cobre"] = cobre_do_tubo(2000 * max(_meia_largura(b.perfil) for b in barras))
            x.parametros["cobre"] = v["cobre"]
        eixo, folgas = self.de[apoio][0].R[:, 0], range(10, 215, 5) if dividido else (FOLGA_NO_NO,)
        # o mesmo lado nas duas pontas, também no perfil de duas faces iguais
        for lado, folga in itertools.product((lm.AUTOMATICO, lm.FRENTE, lm.ATRAS), folgas):
            try:
                x.parametros = lm.conferir(x.tipo, {**x.parametros, "lado": lado, "folga": float(folga)})
                feito = gl.gerar(self.e, x, base=base, ve_a_placa=False)
            except lm.LigacaoInvalida as erro:
                return str(erro)
            if (tubo or all(float(np.array(d) @ self.lado[i]) > 0 for i, _k, d in feito.desvios if i in self.lado)) and \
                    (not dividido or self._separar(feito, eixo, p)):
                break
        else:
            return "não cabe ao lado da chapa do outro painel" if dividido else "as barras não ficam do mesmo lado nas duas pontas"
        if self.tipo[apoio] == ps.PILAR and (motivo := self._acima_da_base(self.de[apoio], feito, p, base)):
            return motivo
        if self._vizinhas(feito):
            na_base = [self._posta(c) for c in self.e.chapas_metalicas if c.id in self._reforcos_da_base(apoio)]
            return NA_NERVURA if any(_convexos_se_atravessam(_da_chapa(a), b) for a in feito.chapas.values() for b in na_base) else "a chapa de nó bate noutra chapa"
        self.pares.append((x, feito))
        self.saida.contraventamentos.append(feito)
        self.dos_nos.append((apoio, p, dividido, feito))
        return ""

    def _reforcos_da_base(self, pilar: str) -> set[str]:
        """As nervuras e travessas da placa de base lançada."""
        return {i for x in self.e.ligacoes_metalicas if x.tipo == lm.BASE and x.pecas[:1] == [pilar] for k, i in x.criadas.items() if k[:2] in ("NV", "TV")}

    def _vizinhas(self, feito) -> bool:
        """Uma das chapas ocuparia o lugar de outra já posta."""
        postas = [self._posta(c) for c in (*self.e.chapas_metalicas, *(c for _x, f in self.pares if f is not feito for c in f.chapas.values()))]
        return any(_convexos_se_atravessam(a, b) for a in map(_da_chapa, feito.chapas.values()) for b in postas)

    def _posta(self, c) -> _Convexo:
        """MT.2g: o prisma da chapa já posta, feito outra vez só quando ela mudou."""
        agora = c.contorno, c.origem, c.u, c.v, c.espessura, c.posicao, c.dobras
        pronta = self._postas.get(id(c))
        if pronta is None or pronta[1] != agora:
            pronta = self._postas[id(c)] = c, (list(c.contorno), *agora[1:6], list(c.dobras)), _da_chapa(c)
        return pronta[2]

    # -- o pé da chapa soldada numa borda só (MET.22b6)
    def aumentar_os_pes(self, aco_do_perfil) -> None:
        """A chapa soldada só no perfil que a recebe ganha pé para o lado do nó, até a solda não ser a parte fraca (D-3406). Por último, para não
        tomar o lugar de outra chapa."""
        from estructo.aco import verificacao_chapas_de_no as vc
        perfis = {q.id: q.nome for q in self.prismas}
        for apoio, p, dividido, feito in self.dos_nos:
            for no in feito.nos:
                c = feito.chapas[no.chave]
                if len(no.apoios) != 1:
                    if (id(feito), no.chave) in self.recortadas:
                        self._subir_o_topo(apoio, p, dividido, feito, no, perfis, aco_do_perfil)
                    continue
                contorno = tuple((1000 * x, 1000 * y) for x, y in c.contorno)
                onde = vc.apoios_da_chapa(no, contorno)
                if len(onde) != 1:
                    continue
                chapa = vc.da_conta(perfis, feito, no, contorno, onde)
                pontas = [vc.ponta_na_conta(b, perfis[b.ident], buscar_aco(aco_do_perfil(perfis[b.ident])), chapa, feito.parafusos.get(f"PF{j}{no.chave[2:]}"))
                          for j, b in enumerate(no.barras, 1)]
                pe = cn.pe_maior(chapa, pontas, [b.eixo for b in no.barras], self._livre(apoio, p, dividido, feito, c, onde[0][1], [b.ident for b in no.barras]))
                if pe is not None:
                    c.contorno = _com_o_pe(c.contorno, pe)

    def _subir_o_topo(self, apoio: str, p, dividido: bool, feito, no, perfis, aco_do_perfil) -> None:
        """Na chapa recortada em volta do chumbador, a solda no pilar sobe de 5 em 5 mm até a altura acima do recorte aguentar a força mínima da ligação. Como o eixo da
        barra passa embaixo, é o outro lado da D-3406. Se nem assim aguenta, fica a altura em que ela trabalha menos."""
        from estructo.aco import verificacao_chapas_de_no as vc
        c = feito.chapas[no.chave]
        antes, (sobe, face) = c.contorno, (np.array(no.apoios[1][1], float), no.apoios[0][2])
        na_face = [k for k, q in enumerate(antes) if abs(1000 * float(np.dot(q, no.apoios[0][1])) - face) < 0.05]
        k = max(na_face, key=lambda i: float(np.dot(antes[i], sobe)))
        perto, serve, menor = None, antes, math.inf
        for passo in range(int(PE_MAXIMO / cn.PASSO_DO_PE) + 1):
            novo = [tuple(round(float(a), 7) for a in np.array(q) + passo * cn.PASSO_DO_PE / 1000 * sobe) if i == k else q for i, q in enumerate(antes)]
            contorno = tuple((1000 * x, 1000 * y) for x, y in novo)
            c.contorno = novo
            if passo:
                if perto is None:
                    c.contorno = _com_o_pe(antes, [1000 * (np.array(antes[k]) + PE_MAXIMO / 1000 * sobe)])
                    perto = self._em_volta(c, antes, {apoio, *(b.ident for b in no.barras)})
                    c.contorno = novo
                no_perfil = any(x.s0 + FOLGA <= float(x.local(c.ponto(*novo[k]))[0]) <= x.s1 - FOLGA for x in self.de[apoio])
                bate = any(_convexos_se_atravessam(_da_chapa(c), q) for q in perto) or self._vizinhas(feito) or \
                    dividido and (not self._separar(feito, self.de[apoio][0].R[:, 0], p) or c.contorno != novo)
                if not no_perfil or bate:
                    break
            chapa = vc.da_conta(perfis, feito, no, contorno, vc.apoios_da_chapa(no, contorno))
            pontas = [vc.ponta_na_conta(b, perfis[b.ident], buscar_aco(aco_do_perfil(perfis[b.ident])), chapa, feito.parafusos.get(f"PF{j}{no.chave[2:]}"))
                      for j, b in enumerate(no.barras, 1)]
            uso = cn.uso_da_minima(chapa, pontas, [b.eixo for b in no.barras])
            if uso < menor - 1e-9:
                serve, menor = novo, uso
            if uso <= 1.0:
                break
        c.contorno = serve

    def _livre(self, apoio: str, p, dividido: bool, feito, c, pe, barras) -> tuple[float, float]:
        """mm que o pé pode crescer além de cada ponta sem bater em nada nem passar de 5 mm da ponta do perfil: a mesma folga da cumeeira, para
        as chapas dos dois banzos saírem iguais."""
        antes, (a, b) = c.contorno, (np.array(q) for q in pe)
        u = _uni(b - a)
        c.contorno = _com_o_pe(antes, (a - PE_MAXIMO * u, b + PE_MAXIMO * u))
        perto = self._em_volta(c, antes, {apoio, *barras})
        saida = []
        for ponta, fora in ((a, -u), (b, u)):
            cabe, bate = 0, int(PE_MAXIMO / cn.PASSO_DO_PE) + 1             # em passos: quanto maior, mais bate
            while bate - cabe > 1:
                k = (cabe + bate) // 2
                q = ponta + k * cn.PASSO_DO_PE * fora
                c.contorno = _com_o_pe(antes, (q, ponta))
                no_perfil = any(x.s0 + FOLGA <= float(x.local(c.ponto(*(q / 1000)))[0]) <= x.s1 - FOLGA for x in self.de[apoio])
                cabe, bate = (k, bate) if no_perfil and not self._pe_bate(apoio, p, dividido, feito, c, perto) else (cabe, k)
            saida.append(cabe * cn.PASSO_DO_PE)
        c.contorno = antes
        return tuple(saida)

    def _pe_bate(self, apoio: str, p, dividido: bool, feito, c, perto) -> bool:
        minha = _da_chapa(c) if perto else None
        if any(_convexos_se_atravessam(minha, q) for q in perto) or self._vizinhas(feito):
            return True
        inteiro = c.contorno
        if dividido and (not self._separar(feito, self.de[apoio][0].R[:, 0], p) or c.contorno != inteiro):
            c.contorno = inteiro
            return True
        return self.tipo[apoio] == ps.PILAR and (bool(self._acima_da_base(self.de[apoio], feito, p)) or c.contorno != inteiro)

    def _em_volta(self, c, antes, meus: set) -> list[tuple]:
        """Os perfis perto da chapa `c` que ela não tocava com o contorno `antes`. As barras com chapa de nó, cortadas e no lugar em que encostam nela."""
        pontos = _da_chapa(c).pontos
        a, z = pontos.min(0) - 0.01, pontos.max(0) + 0.01
        menor = _da_chapa(replace(c, contorno=antes))
        return [s for q in self._no_lugar if q.id not in meus and (q.caixa[0] < z).all() and (q.caixa[1] > a).all()
                and not _convexos_se_atravessam(menor, s := _do_perfil(q))]

    @cached_property
    def _no_lugar(self) -> list:
        """Os perfis da fabricação, com as barras cortadas pelas ligações típicas. Fora os que o modelo põe no eixo do apoio e a obra põe por cima ou
        por fora dele, num suporte (D-3162): atravessariam a chapa só no desenho."""
        mudam = defaultdict(list)
        for f in (f for _x, f in self.pares if not any(f is q for q in (*self.saida.cruzamentos, *self.saida.esticadores))):               # a emenda no meio não muda as pontas
            for i, a, _z, n in f.cortes:
                mudam[i].append((np.array(a, float), np.array(n, float)))
        desvios = {i: np.array(d, float) for _x, f in self.pares for i, _k, d in f.desvios}
        saida = [q for q in self.prismas if q.id not in mudam and self.funcao.get(q.id) not in NO_SUPORTE]
        for q in pa.prismas(self.e, set(mudam), inteiras=True):
            s0, s1, d = q.s0, q.s1, q.R[:, 0]
            for a, n in mudam[q.id]:
                s = float((a - q.origem) @ d)
                s0, s1 = (s0, min(s1, s)) if float(n @ d) > 0 else (max(s0, s), s1)
            saida.append(replace(q, origem=q.origem + desvios.get(q.id, 0.0), s0=s0, s1=s1))
        return saida

    def _separar(self, feito, eixo, p) -> bool:
        """No banzo em arco e na cumeeira, as barras dos dois painéis chegam ao mesmo ponto em planos diferentes: cada chapa, com as barras dela,
        fica do seu lado do plano do nó. Falso se uma barra ainda passa dele."""
        lado = math.copysign(1.0, sum(float((np.array(a) - p) @ eixo) for _i, a, _z, _n in feito.cortes))
        for i, a, _z, _n in feito.cortes:
            if lado * float((np.array(a) - p) @ eixo) - self._meia(i, eixo) < FOLGA:
                return False
        de_ponta = bn.chapas_de_ponta(feito)
        if any(lado * float((np.array(c.ponto(x, y)) - p) @ eixo) < FOLGA for c in de_ponta for x, y in c.contorno):
            return False
        for c in (c for c in feito.chapas.values() if not any(c is q for q in de_ponta)):
            c.contorno = bn.aparar(c.contorno, [lado * float((np.array(c.ponto(x, y)) - p) @ eixo) - FOLGA for x, y in c.contorno])
        return True

    def _meia(self, i: str, d) -> float:
        return bn.meia(self.e, i, d)

    def _base(self, pilar) -> gl.Base:
        return self.bases.get(pilar[0].id) or bn.do_pilar(self.e, self.r, pilar)

    def _acima_da_base(self, pilar, feito, p, base=None) -> str:
        """No pé do pilar a chapa de nó para em cima da chapa de base."""
        pe = min(float(q.origem[2]) + q.s0 for q in pilar)
        if p[2] > pe + 1.0:
            return ""
        return bn.acima(self.e, base or self._base(pilar), feito)

    # -- treliças
    def _costas_com_costas(self, barras) -> list:
        """No treliçado em X, as diagonais que se cruzam ficam uma de cada lado do plano da treliça, com a maior face encostada nele."""
        self.cruzadas_aqui = []
        trocas = {}
        pares, demais = _em_x([b for b in barras if not b.funcao.startswith("Banzo") and b.id in self.de])
        self.saida.sem_cruzamento += demais
        for a, b in pares:
            if any(pf.perfil(q.perfil).forma not in DE_ABA for q in (a, b)) or any(self.prontas.get(q.id) for q in (a, b)):
                self.saida.sem_cruzamento += [a.nome, b.nome]
                continue
            n = _para_um_lado(np.cross(np.array(a.fim) - np.array(a.inicio), np.array(b.fim) - np.array(b.inicio)))
            a, b = sorted((a, b), key=lambda q: (_pe(q), q.id))
            for q, lado in ((a, 1), (b, -1)):
                self.lado[q.id] = lado * n
                trocas[q.id] = replace(q, angulo=_giro_na_chapa(q, n, lado))
            self.cruzadas_aqui.append((trocas[a.id], trocas[b.id], n))
        if not trocas:
            return barras
        self.saida.cruzadas |= set(trocas)
        self.e.barras_metalicas[:] = [trocas.get(b.id, b) for b in self.e.barras_metalicas]
        for i in trocas:
            self.de[i] = []
        for q in pa.prismas(self.e, set(trocas), inteiras=True):
            self.de[q.id].append(q)
        return [trocas.get(b.id, b) for b in barras]

    def _separar_as_cruzadas(self, soldadas, de_lado) -> None:
        """As duas encostadas uma na outra ou, com chapa de nó em alguma das pontas, com um calço da espessura dela no cruzamento."""
        for a, b, n in self.cruzadas_aqui:
            na_chapa = any((q.id, k) in de_lado for q in (a, b) for k in (0, 1))
            afasta = self.r.t_simples / 2000.0 if na_chapa else 0.0
            for q, lado in ((a, 1), (b, -1)):
                desvio = tuple(float(c) for c in lado * n * (afasta + _contato(q, lado * n)[2]))
                for pontas, f in soldadas:
                    f.desvios += [(q.id, x.k, desvio) for x in pontas if x.barra.id == q.id]
            if na_chapa:
                meia = [_contato(q, lado * n)[0] / 2000.0 for q, lado in ((a, 1), (b, -1))]
                f = self._calco(a, b, n, max(0.02, meia[1]), max(0.02, meia[0]))
                f.soldar("S1", a.id, ["CH1"], {"solda": ps.FILETE, "perna": None, "lados": ps.CONTORNO})
                f.soldar("S2", "CH1", [b.id], {"solda": ps.FILETE, "perna": None, "lados": ps.CONTORNO})
                self.pares.append((lm.LigacaoMetalica(tipo=lm.NO, pecas=[a.id, b.id]), f))

    def da_trelica(self, barras) -> None:
        """As barras da alma vão até a face do banzo, cortadas ao longo dela; onde elas se cruzariam antes disso, uma chapa de nó soldada."""
        banzos = [q for b in barras if b.funcao.startswith("Banzo") for q in self.de[b.id]]
        montantes = [q for b in barras if b.funcao == "Montante" for q in self.de[b.id]]
        curvos = {b.id: b for b in barras if b.flecha}
        ja = len(self.pares)
        self._chanfrar(barras)
        barras = self._costas_com_costas(barras)
        nos: dict[tuple, list] = defaultdict(list)
        self.soltas = []
        for b in barras:
            if b.funcao.startswith("Banzo") or b.id not in self.de:
                continue
            d = _uni(np.array(b.fim) - np.array(b.inicio))
            for k, p in enumerate((b.inicio, b.fim)):
                if k in self.prontas.get(b.id, ()):
                    continue
                p = np.array(p, float)
                # no treliçado em K, a diagonal que não chega ao banzo se prende no meio do montante, que é contínuo
                for recebem in (banzos, montantes):
                    perto = [(round(gl._da_reta(q, p), 3), j) for j, q in enumerate(recebem)
                             if q.id != b.id and abs(float(q.R[:, 0] @ d)) < RASANTE and (recebem is banzos or _no_meio(q, p))]
                    longe, j = min(perto, default=(math.inf, 0))
                    if longe <= CHEGA:
                        break
                else:
                    rasa = any(gl._da_reta(q, p) <= CHEGA for q in banzos)
                    self.saida.sem_no[b.nome] = "corre quase paralela ao banzo" if rasa else "a ponta não chega a um banzo nem a um montante"
                    self.soltas.append((b.id, k))
                    continue
                q = recebem[j]
                x = _Ponta(b, self.de[b.id][0], q, p, d if k == 0 else -d, k)
                if q.id in curvos:                           # AS.4q: a face é a tangente do arco onde o eixo da barra a encontra, e não a corda do trecho
                    x = replace(x, banzo=gl.em_frente(curvos[q.id], q, p + x.face / float(x.d @ x.G) * x.d))
                n = _para_um_lado(np.cross(q.R[:, 0], d))
                nos[q.id, j, tuple(np.round(p, MESMO_NO) + 0.0), tuple(np.round(n, 1) + 0.0)].append(x)
        # na quebra do banzo, a diagonal do outro lado pode cair no outro trecho dele, longe do montante do nó
        self.montantes_do_no = {_no_de(x.p): x for xs in nos.values() for x in xs if x.barra.funcao == "Montante"}
        nos = self._chapas_no_u(nos, banzos + montantes)
        soldadas = []
        dos_montantes = {q.id for q in montantes}
        do_meio = [x for k, x in nos.items() if k[0] in dos_montantes]
        nos_banzos = [x for k, x in nos.items() if k[0] not in dos_montantes]
        # a barra sozinha por último: onde a chapa dela não couber, ela se solda direto
        with gl.muitas(self.e, len(nos), de_novo=bool(self.saida.cruzadas)):             # as diagonais em X giraram depois da leitura
            soldadas += self._ligar_nos([x for x in nos_banzos if len(x) > 1 or not do_meio])
            de_lado = {i for _x, f in self.pares for i, _k, _d in f.desvios if i in dos_montantes}
            soldadas += self._ligar_nos(do_meio, de_lado)
            no_meio = [(x[0].banzo, f) for x in do_meio for y, f in self.pares if y.pecas[0] == x[0].banzo.id and f.chapas]
            for q, f in no_meio:                             # o montante vai para o outro lado da chapa, longe das diagonais
                if q.id not in de_lado and (d := next((d for _i, _k, d in f.desvios), None)) is not None:
                    self.lado[q.id] = -np.array(d)
            soldadas += self._ligar_nos([x for x in nos_banzos if len(x) == 1 and do_meio])
            agora = {i for _x, f in self.pares for i, _k, _d in f.desvios} - de_lado
            for q, f in no_meio:
                if q.id in agora:
                    _passar_por_tras(f, q)
        # a barra encostada numa chapa só numa das pontas vai junto na outra, para não ficar torta
        for i, k in self.soltas:
            for f, d in [(f, d) for _x, f in self.pares for j, z, d in f.desvios if (j, z) == (i, 1 - k)][:1]:
                f.desvios.append((i, k, d))
        de_lado = {**self.do_modelo, **{(i, k): d for _x, f in self.pares for i, k, d in f.desvios}}
        for pontas, f in soldadas:
            f.desvios += [(x.barra.id, x.k, d) for x in pontas if x.barra.id not in self.saida.cruzadas and (d := de_lado.get((x.barra.id, 1 - x.k))) is not None]
        self._separar_as_cruzadas(soldadas, de_lado)
        self._prender_as_cantoneiras(barras, self.pares[ja:])

    def _prender_as_cantoneiras(self, barras, daqui) -> None:
        """MET.37g: as presilhas, chapinhas soldadas entre as duas cantoneiras de costas, com vãos iguais de uma chapa de nó à outra (NBR 8800:2024, 5.3.6.1; D-4606). Duas cantoneiras em U trabalham soltas e não as levam (D-3830). `daqui`: os pares desta treliça."""
        dela: dict[str, list] = defaultdict(list)
        for x, f in (*daqui, *((x, x) for x in self.e.ligacoes_metalicas)):
            for i in x.pecas:
                dela[i].append(f)
        for b in barras:
            p = pf.perfil(b.perfil)
            if p.forma != "2L" or b.flecha or b.id not in self.de:
                continue
            s0, s1, presa = self._entre_as_chapas(b, dela[b.id])
            quantas = mono.ligacoes_minimas(secao(b.perfil), b.comprimento, b.comprimento, b.comprimento, True)
            vao = gl._abaixo(1000 * (s1 - s0) / (quantas + 1)) / 1000       # noqa: SLF001
            if not presa or vao < PRESILHA / 1000 + VAO_DA_PRESILHA:
                continue
            q, f = self.de[b.id][0], gl.Feito()
            z = [1000 * c for _y, c in q.secao]
            meio, alto = (min(z) + max(z)) / 2, gl._acima(max(z) - min(z) + 2 * PASSA_DA_ABA) / 2           # noqa: SLF001
            v = lm.conferir(lm.NO, {"prender": lm.SOLDADA, "espessura": p.folga, "aco": self.r.aco_chapas})
            for n in range(1, quantas + 1):
                lugar = np.array(b.inicio, float) + ((s0 + s1) / 2 + (n - (quantas + 1) / 2) * vao) * q.R[:, 0]
                f.chapa(f"PR{n}", lugar, q.R[:, 0], q.R[:, 2], [(x, meio + y) for x, y in ((-PRESILHA / 2, -alto), (PRESILHA / 2, -alto), (PRESILHA / 2, alto), (-PRESILHA / 2, alto))],
                        p.folga, self.r.aco_chapas)
                f.soldar(f"SP{n}", f"PR{n}", [b.id], v, v["onde"], ps.DOIS_LADOS)
            self.pares.append((lm.LigacaoMetalica(tipo=lm.NO, pecas=[b.id]), f))
            self.saida.presilhas[b.id] = quantas

    def _entre_as_chapas(self, b, feitos) -> tuple[float, float, bool]:
        """(m do começo da barra até onde ela se solta da ligação de cada ponta, se há chapa de nó em alguma delas)."""
        a, d, total = np.array(b.inicio, float), _uni(np.array(b.fim) - np.array(b.inicio)), b.comprimento
        pontas, presa = [0.0, total], False

        def ao_longo(c, q) -> float:                         # `q`: m, no plano da chapa
            return float((np.array(c.origem) + q[0] * np.array(c.u) + q[1] * np.array(c.v) - a) @ d)
        for f in feitos:
            ss = [float((np.array(c, float) - a) @ d) for i, c, _z, _n in f.cortes if i == b.id]
            if isinstance(f, gl.Feito):
                for c, q in ((f.chapas[no.chave], q) for no in f.nos for q in no.barras if q.ident == b.id):
                    x = ao_longo(c, [v / 1000 for v in q.inicio])
                    ss.append(x + math.copysign(q.comprimento / 1000, total / 2 - x))
                presa = presa or any(q.ident == b.id for no in f.nos for q in no.barras)
            else:                                            # a montada na biblioteca: a chapa soldada na barra, até onde ela vai
                juntas = {i for w in self.e.soldas_metalicas if w.id in f.criadas.values() and b.id in (w.principal, *w.secundarias) for i in (w.principal, *w.secundarias)}
                for c in (c for c in self.e.chapas_metalicas if c.id in juntas and c.id in f.criadas.values()):
                    pontos, presa = [ao_longo(c, q) for q in c.contorno], True
                    ss.append(max(pontos) if sum(pontos) / len(pontos) < total / 2 else min(pontos))
            for s in ss:
                pontas = [max(pontas[0], s), pontas[1]] if s < total / 2 else [pontas[0], min(pontas[1], s)]
        return pontas[0], pontas[1], presa

    def _chanfrar(self, barras) -> None:
        """MET.37d: no apoio da tesoura, o montante em U aberto para dentro dela e o banzo, também em U e da mesma largura, se cortam na bissetriz dos eixos, em
        meia-esquadria, com as costas de fora a fora."""
        self.chanfradas = set()                              # {(montante, ponta)}
        for m in (b for b in barras if b.funcao == "Montante" and pf.perfil(b.perfil).forma in ("U", "Ue") and self.de[b.id]):
            for z in (b for b in barras if b.funcao.startswith("Banzo") and b.perfil == m.perfil and self.de[b.id]):
                for k, j in ((k, j) for k in (0, 1) for j in (0, 1)):
                    p, q = (np.array((x.inicio, x.fim)[i], float) for x, i in ((m, k), (z, j)))
                    if np.linalg.norm(p - q) > ENCOSTA or k in self.prontas.get(m.id, ()) or j in self.prontas.get(z.id, ()):
                        continue
                    a, b = _rumo_da_ponta(m, k), _rumo_da_ponta(z, j)
                    abre_m, abre_z = self.de[m.id][0].R[:, 1], self.de[z.id][0].R[:, 1]
                    # cada um abre para o lado em que o outro está, no mesmo plano
                    if float(abre_m @ _uni(b - (b @ a) * a)) < 0.99 or float(abre_z @ _uni(a - (a @ b) * b)) < 0.99:
                        continue
                    n, f = _uni(a - b), gl.Feito()
                    f.cortar(m.id, p, p - ALEM * a, -n)
                    f.cortar(z.id, p, p - ALEM * b, n)
                    self.pares.append((lm.LigacaoMetalica(tipo=lm.NO, pecas=[z.id, m.id]), f))
                    self.chanfradas.add((m.id, k))
                    self.saida.cantos.append(((m.id, k), (z.id, j), tuple(map(float, n))))

    def _ligar_nos(self, nos, de_lado=frozenset()) -> list:
        """Põe as ligações de cada nó, [_Ponta], e devolve as sem chapa: [(pontas, Feito)]."""
        soldadas = []
        for todas in sorted(nos, key=len, reverse=True):    # o nó com mais barras escolhe primeiro o lado da chapa
            pontas = [x for x in todas if (x.barra.id, x.k) not in self.chanfradas]        # o montante chanfrado já está cortado, com o banzo
            if not pontas:
                continue
            if any(pf.perfil(x.barra.perfil).forma == "2LU" or _por_dentro(x) is not None for x in pontas):
                self.pares.append((lm.LigacaoMetalica(tipo=lm.NO, pecas=[pontas[0].banzo.id, *(x.barra.id for x in pontas)]), self._nas_mesas(todas)))
                continue
            if (self.r.no_trelica == EM_TODOS or any(x.barra.id in self.com_chapa for x in pontas) or _cruzam(pontas) or _rasa(pontas)) and self._chapa_soldada(pontas, pontas[0].banzo.id in de_lado):
                continue
            if _cruzam(pontas):
                self.saida.sem_no.update({x.barra.nome: "as barras se cruzam antes do apoio e não cabe a chapa de nó" for x in pontas})
                self.soltas += [(x.barra.id, x.k) for x in pontas]
                continue
            f = gl.Feito()
            soldadas.append((pontas, f))
            for x in pontas:
                # quase paralela ao banzo, a ponta sai no esquadro e para onde o canto dela encontra a face
                corte = x.p + (x.face + (x.meia * abs(float(x.d @ x.banzo.R[:, 0])) if _rasa([x]) else 0.0)) / float(x.d @ x.G) * x.d
                f.cortar(x.barra.id, corte, x.p - ALEM * x.d, -x.G)
            self.pares.append((lm.LigacaoMetalica(tipo=lm.NO, pecas=[pontas[0].banzo.id, *(x.barra.id for x in pontas)]), f))
        return soldadas

    def _chapas_no_u(self, nos: dict, perfis) -> dict:
        """MET.37e: a chapa de cada nó da tesoura que a pede, dentro do U dos banzos. Na quebra e no apoio ela se solda nos dois perfis que se encontram, e as
        barras dos dois lados ficam na mesma. Devolve os nós que sobram, [_Ponta] por chave."""
        juntos: dict[tuple, list] = defaultdict(list)
        for chave, xs in nos.items():
            if (xs[0].barra.id in self.com_chapa or xs[0].barra.id in self.nas_abas) and pf.largura_interna(pf.perfil(xs[0].banzo.nome)) and float(xs[0].banzo.R[:, 1] @ xs[0].G) > 0.99:
                juntos[_no_de(xs[0].p)].append(chave)
        prontos = set()
        for chaves in juntos.values():
            todas = [x for c in chaves for x in nos[c]]
            abas = todas[0].barra.id in self.nas_abas
            barras = [x for x in todas if pf.perfil(x.barra.perfil).forma == ("2LU" if abas else "2L")]
            if not barras:
                continue
            p, minhas = barras[0].p, {x.barra.id for x in barras}
            recebem = [barras[0].banzo, *(q for q in perfis if q.id not in minhas and q.id != barras[0].banzo.id and gl._da_reta(q, p) < CHEGA and not _no_meio(q, p))][:2]
            espessura = self.nas_abas[barras[0].barra.id] if abas else pf.perfil(barras[0].barra.perfil).folga
            try:
                f = gl.Feito()
                nu.gerar(f, barras, recebem, lm.conferir(lm.NO, {"prender": lm.SOLDADA, "espessura": espessura, "aco": self.r.aco_chapas, "medidas": MEDIDAS,
                                                                              "no_banzo": lm.NAS_ABAS if abas else lm.NO_MEIO}))
                if self._vizinhas(f):
                    raise lm.LigacaoInvalida("a chapa do outro banzo já ocupa o lugar: aumente a altura da tesoura")
            except lm.LigacaoInvalida as erro:
                self.saida.sem_no.update({x.barra.nome: f"sem chapa de nó: {erro}" for x in barras})
                continue
            outras = {x.barra.id for x in todas if (x.barra.id, x.k) not in self.chanfradas} - minhas
            f.cortes += [c for c in self._nas_mesas(todas).cortes if c[0] in outras]
            self.pares.append((lm.LigacaoMetalica(tipo=lm.NO, pecas=[*(q.id for q in recebem), *(x.barra.id for x in barras)]), f))
            self.saida.das_trelicas.append(f)
            prontos.update(chaves)
        return {c: xs for c, xs in nos.items() if c not in prontos}

    def _nas_mesas(self, pontas) -> gl.Feito:
        """MET.37: o nó sem chapa das cantoneiras em U, soldadas por dentro das mesas do banzo: o montante vai até junto da alma dele; a diagonal, até
        o montante ou, sem ele, até o meio do nó. No perfil que não as recebe por dentro, a barra para na face."""
        f = gl.Feito()
        montante = next((x for x in pontas if x.barra.funcao == "Montante"), None) or self.montantes_do_no.get(_no_de(pontas[0].p))
        chanfrado = montante is not None and (montante.barra.id, montante.k) in self.chanfradas
        for x in pontas:
            if x is montante and chanfrado:                  # já cortado, com o banzo
                continue
            fundo, sobe = _por_dentro(x), float(x.d @ x.G)
            t, n = (x.face if fundo is None else fundo) / sobe, -x.G
            if fundo is None and pf.perfil(x.barra.perfil).forma == "2LU":
                self.saida.fora_das_mesas.add(x.barra.nome)
            if fundo is not None and (x is montante or montante is None and len(pontas) == 1) and min(abs(float(x.banzo.local(x.p)[0]) - e) for e in (x.banzo.s0, x.banzo.s1)) < CHEGA:
                # na cumeeira, onde o outro banzo desce para o outro lado, a ponta sai no esquadro
                t, n = (fundo + x.meia * abs(float(x.d @ x.banzo.R[:, 0]))) / sobe, -x.d
            if fundo is not None and x is not montante and (montante is not None or len(pontas) > 1):
                # corte paralelo ao montante, ou no esquadro do banzo no meio do nó, com o canto de dentro aquém da alma
                # no montante em U que abre para ela, a diagonal entra nas mesas até junto da alma dele
                face = pf.fundo_livre(pf.perfil(montante.barra.perfil)) - pf.perfil(montante.barra.perfil).b / 2000 if chanfrado else montante.meia if montante is not None else 0.0
                ao_longo, meia = (montante.d, face + FOLGA) if montante is not None else (x.G, FOLGA / 2)
                n = _uni(x.d - float(x.d @ ao_longo) * ao_longo)
                t = meia / float(x.d @ n)
                canto = t * sobe - x.meia / float(x.d @ n) * abs(float(ao_longo @ x.G))
                t += max(0.0, fundo - canto) / sobe
                n = -n
            f.cortar(x.barra.id, x.p + t * x.d, x.p + (min(t, 0.0) - ALEM) * x.d, n)
        return f

    def _chapa_soldada(self, pontas, por_tras: bool = False) -> bool:
        """`por_tras`: o perfil que recebe a chapa está encostado de lado nela, que o atravessa de borda a borda."""
        x = lm.LigacaoMetalica(tipo=lm.NO, pecas=[pontas[0].banzo.id, *(x.barra.id for x in pontas)],
                               parametros={"prender": lm.SOLDADA, "espessura": self.r.t_simples, "aco": self.r.aco_chapas, "medidas": MEDIDAS})
        for lado in (lm.AUTOMATICO, lm.FRENTE, lm.ATRAS):
            try:
                x.parametros = lm.conferir(x.tipo, {**x.parametros, "lado": lado})
                feito = gl.gerar(self.e, x, self.lado)
            except lm.LigacaoInvalida:
                continue
            if por_tras:
                _passar_por_tras(feito, pontas[0].banzo)
            if self._vizinhas(feito):                        # no montante curto, a do outro banzo já ocupa o lugar
                continue
            if all(float(np.array(d) @ self.lado.get(i, d)) >= 0 for i, _k, d in feito.desvios):
                self.lado.update({i: np.array(d) for i, _k, d in feito.desvios})
                self.pares.append((x, feito))
                self.saida.trelicas_sem_conta.append(list(x.pecas))
                return True
        return False

    # -- o edifício da fabricação
    def _parafuso(self, barras) -> str:
        """O dos critérios ou, na aba estreita, o maior que respeita a borda mínima."""
        aba = min(ponta_do_flexivel(b.perfil).largura if pf.flexivel(b.perfil) else _maior_face(b, b.angulo)[0] for b in barras)
        menores = [k for k in lm.DIAMETROS if _diametro(k) <= _diametro(self.r.parafuso) + 0.01 and lg.borda_minima(_diametro(k)) <= aba / 2 + 0.5]
        return menores[-1] if menores else self.r.parafuso

    def juntar(self) -> None:
        from estructo.aco.ligacoes_tipicas import ids_fixos
        quantas: Counter = Counter()
        for k, (x, _f) in enumerate(self.pares, len(self.e.ligacoes_metalicas) + 1):
            x.nome = f"NT{k}"
            quantas[lugar := f"{x.pecas[0]}/{'/'.join(sorted(x.pecas[1:]))}"] += 1
            x.id = f"{DO_NO}{lugar}" + (f"/{quantas[lugar]}" if quantas[lugar] > 1 else "")
        self.saida.chapas = sum(len(f.chapas) for _x, f in self.pares)
        criados, _alterados, _apagados = lm._diferenca(self.e, self.pares)
        ids_fixos([e.objeto for e in criados])
        for e in criados:
            if e.tipo == "LigacaoMetalica":
                self.e.ligacoes_metalicas.append(e.objeto)
            else:
                getattr(self.e, lm._LISTA_DO_TIPO[e.tipo]).append(e.objeto)
                self.saida.ids.add(e.objeto.id)
        for x, _f in self.pares:
            self.saida.onde.update({i: f"{x.pecas[0]}/{chave}/{'/'.join(sorted(x.pecas[1:]))}" for chave, i in x.criadas.items()})


@dataclass
class _Ponta:
    """A ponta de uma barra da alma num banzo. `d` entra na barra; `G` sai do banzo para o lado dela."""
    barra: object
    prisma: object
    banzo: object
    p: np.ndarray
    d: np.ndarray
    k: int                                                   # 0 no começo da barra, 1 no fim

    def __post_init__(self) -> None:
        a = self.banzo.R[:, 0]
        self.G = _uni(self.d - (self.d @ a) * a)
        # m, do eixo da barra no nó até a face do banzo
        self.face = max(float((self.banzo.origem - self.p) @ self.G + u * (self.banzo.R[:, 1] @ self.G) + v * (self.banzo.R[:, 2] @ self.G))
                        for u, v in self.banzo.secao)

    @cached_property
    def meia(self) -> float:
        """m, a meia altura da barra no plano do nó."""
        lado = _vetoriais(self.d, _uni(_vetoriais(self.banzo.R[:, 0], self.G)))
        return max(abs(u * float(self.prisma.R[:, 1] @ lado) + v * float(self.prisma.R[:, 2] @ lado)) for u, v in self.prisma.secao)

    @cached_property
    def na_face(self) -> tuple[float, float]:
        """m, ao longo do banzo: o que a barra ocupa na face dele."""
        a, sen = self.banzo.R[:, 0], float(self.d @ self.G)
        meio = self.face * float(self.d @ a) / sen
        return meio - self.meia / sen, meio + self.meia / sen


def _no_de(p) -> tuple:
    return tuple(np.round(p, MESMO_NO) + 0.0)


def _rumo_da_ponta(b, k: int) -> np.ndarray:
    """O rumo da ponta `k` da barra para dentro dela."""
    return _uni(np.subtract(b.fim, b.inicio)) * (1 if k == 0 else -1)


def _por_dentro(x: _Ponta) -> float | None:
    """MET.37: m, do nó até onde a barra pode ir por dentro das mesas do banzo em U, na direção de `G`; nada quando elas não se abrem para a barra ou
    ela não cabe. O par de cantoneiras encosta nas duas mesas; a barra sozinha se solda na alma."""
    p, barra = pf.perfil(x.banzo.nome), pf.perfil(x.barra.perfil)
    livre = pf.largura_interna(p)
    if not livre or float(x.banzo.R[:, 1] @ x.G) < 0.99:
        return None
    if barra.forma == "2LU":
        if abs(livre - barra.b) > 0.5:
            return None
    elif max(abs(float((x.prisma.origem - x.p) @ x.banzo.R[:, 2]) + u * float(x.prisma.R[:, 1] @ x.banzo.R[:, 2]) + v * float(x.prisma.R[:, 2] @ x.banzo.R[:, 2]))
             for u, v in x.prisma.secao) > livre / 2000 + 1e-6:
        return None
    return float((x.banzo.origem - x.p) @ x.G) - p.b / 2000 + pf.fundo_livre(p)


def _cruzam(pontas) -> bool:
    faixas = sorted((*x.na_face, tuple(np.round(x.G, 1) + 0.0)) for x in pontas)
    return any(a[2] == b[2] and a[1] > b[0] + 0.001 for k, a in enumerate(faixas) for b in faixas[k + 1:])


def _rasa(pontas) -> bool:
    return any(float(x.d @ x.G) <= NO_ESQUADRO + 1e-6 for x in pontas)


def _prontas(edificio) -> dict[str, set[int]]:
    """barra → as pontas que uma ligação do modelo já corta."""
    barras, saida = {b.id: b for b in edificio.barras_metalicas}, defaultdict(set)
    for x in edificio.ligacoes_metalicas:
        for i, a, z, _n in x.cortes:
            if i not in barras:
                continue
            a, z = np.array(a, float), np.array(z, float)
            for k, p in enumerate((barras[i].inicio, barras[i].fim)):
                t = min(1.0, max(0.0, float((np.array(p) - a) @ (z - a)) / max(float((z - a) @ (z - a)), 1e-12)))
                if float(np.linalg.norm(a + t * (z - a) - p)) < CHEGA:
                    saida[i].add(k)
    return saida


def _no_meio(q, p) -> bool:
    s = float(q.local(p)[0])
    return q.s0 + CHEGA < s < q.s1 - CHEGA


def _passar_por_tras(feito, q) -> None:
    """As chapas dos dois lados do perfil `q`, no mesmo plano, viram uma só, que vai até a borda dele também do lado sem barras."""
    from shapely.geometry import MultiPoint
    primeira, *outras = feito.chapas.values()
    a = q.R[:, 0]
    g = _uni(np.cross(primeira.normal, a))
    ws = [float(u * (q.R[:, 1] @ g) + v * (q.R[:, 2] @ g)) for u, v in q.secao]
    pontos = [np.array(c.ponto(*p)) for c in (primeira, *outras) for p in c.contorno]
    fora = [float((p - q.origem) @ g) for p in pontos]
    if not outras:                                           # o pé da chapa, na face do perfil, vai até a outra borda
        lado = math.copysign(1.0, sum(fora))
        pe = min(lado * w for w in fora)
        borda = max(ws) if lado < 0 else min(ws)
        pontos += [p + (borda - w) * g for p, w in zip(pontos, fora) if lado * w < pe + 1e-4]
    casco = MultiPoint([primeira.no_plano(p)[:2] for p in pontos]).convex_hull
    primeira.contorno = [(round(x, 7), round(y, 7)) for x, y in casco.exterior.coords[:-1]]
    if casco.exterior.is_ccw is False:
        primeira.contorno.reverse()
    chaves = list(feito.chapas)
    for k in chaves[1:]:
        del feito.chapas[k]
    for k, s in list(feito.soldas.items()):
        if s.principal == q.id and s.secundarias != chaves[:1]:
            del feito.soldas[k]
        elif s.principal in chaves:
            s.principal = chaves[0]


def _com_o_pe(contorno, pe) -> list:
    """O contorno, em m, com o pé de `pe`, em mm: [(x, y)] das duas pontas na face do perfil."""
    from shapely.geometry import MultiPoint
    casco = MultiPoint([*contorno, *((x / 1000, y / 1000) for x, y in pe)]).convex_hull.simplify(1e-6)
    pontos = [(round(x, 7), round(y, 7)) for x, y in casco.exterior.coords[:-1]]
    return pontos if casco.exterior.is_ccw else pontos[::-1]


class _Convexo:
    """Um prisma convexo para o teorema do eixo separador. `lados`: a normal da seção e as arestas dela. A chapa recortada em volta do chumbador
    entra pelo casco dela, a favor da segurança."""

    def __init__(self, pontos: np.ndarray, lados: np.ndarray) -> None:
        self.pontos, self.lados = pontos, lados
        self.menor, self.maior = pontos.min(0).tolist(), pontos.max(0).tolist()

    @cached_property
    def eixos(self) -> np.ndarray:
        """As normais das faces dele."""
        n = self.lados[0]
        return _unitarios(np.vstack((n, _vetoriais(n, self.lados[1:]))))


def _vetoriais(a, b) -> np.ndarray:
    return np.stack((a[..., 1] * b[..., 2] - a[..., 2] * b[..., 1], a[..., 2] * b[..., 0] - a[..., 0] * b[..., 2],
                     a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]), -1)


def _unitarios(v) -> np.ndarray:
    m = np.sqrt((v * v).sum(-1))
    fica = m > 1e-6
    return v[fica] / m[fica, None]


def _da_chapa(c) -> _Convexo:
    m = len(c.contorno)
    if c.dobras:
        pontos = np.array([c.ponto(x, y, z) for z in c.faixa for x, y in c.contorno])
    else:                                                    # as contas de `ChapaMetalica.ponto`, na mesma ordem
        x, y, z = np.array([(x, y, z) for z in c.faixa for x, y in c.contorno], float).T[:, :, None]
        pontos = np.array(c.origem, float) + x * np.array(c.u, float) + y * np.array(c.v, float) + z * np.array(c.normal, float)
    return _Convexo(pontos, np.vstack((c.normal, np.roll(pontos[:m], -1, 0) - pontos[:m])))


def _do_perfil(q) -> _Convexo:
    """O prisma do perfil, com a seção sem reentrâncias: a favor da segurança."""
    from shapely.geometry import MultiPoint
    secao = np.array(MultiPoint(q.secao).convex_hull.exterior.coords[:-1])
    m = len(secao)
    pontos = np.array([(s, u, v) for s in (q.s0, q.s1) for u, v in secao]) @ q.R.T + q.origem
    return _Convexo(pontos, np.vstack((q.R[:, 0], np.roll(pontos[:m], -1, 0) - pontos[:m])))


def _convexos_se_atravessam(a: _Convexo, b: _Convexo) -> bool:
    """Dois prismas convexos ocupam o mesmo lugar (teorema do eixo separador). As caixas e as faces, que separam quase todos, vão primeiro."""
    if any(p > q for p, q in zip(a.menor, b.maior)) or any(p > q for p, q in zip(b.menor, a.maior)):
        return False

    def separa(eixos) -> bool:
        pa_, pb = a.pontos @ eixos.T, b.pontos @ eixos.T
        return bool((np.minimum(pa_.max(0), pb.max(0)) - np.maximum(pa_.min(0), pb.min(0)) <= ENCOSTA).any())
    return not (separa(a.eixos) or separa(b.eixos) or separa(_unitarios(_vetoriais(a.lados[:, None], b.lados[None]).reshape(-1, 3))))


def _uni(v) -> np.ndarray:
    return np.asarray(v, float) / float(np.linalg.norm(v))


def _onde_cruza(b, outra) -> np.ndarray:
    """m, o ponto do eixo de `b` mais perto do da outra."""
    a, d = np.array(b.inicio, float), np.array(b.fim, float) - np.array(b.inicio, float)
    e, r = np.array(outra.fim, float) - np.array(outra.inicio, float), np.array(outra.inicio, float) - a
    n = np.cross(d, e)
    return a + float(np.cross(r, e) @ n) / float(n @ n) * d


def _para_um_lado(n) -> np.ndarray:
    """A normal do plano com o sentido que não depende de quem a calculou; a da cobertura aponta para cima."""
    n = _uni(n)
    return n if next((c for c in (n[2], n[0], n[1]) if abs(c) > 1e-3), 1.0) > 0 else -n


def _para_dentro(b, p) -> np.ndarray:
    """Do nó em `p` para dentro da barra."""
    a, z = np.array(b.inicio, float), np.array(b.fim, float)
    return _uni(z - a if np.linalg.norm(a - p) < np.linalg.norm(z - p) else a - z)


def _diametro(nome: str) -> float:
    from estructo.aco.fabricacao import PARAFUSOS
    return PARAFUSOS[nome][0]


def _face_plana(b, angulo: float, n) -> tuple[float, float]:
    """mm: a maior face reta da seção girada, no lado de trás e no da frente da normal `n`."""
    _s, eu, ev = (np.array(e) for e in bm.eixos_locais(b.inicio, b.fim, angulo))
    m = np.cross(n, _s)
    ps_ = [(1000 * (u * float(eu @ n) + v * float(ev @ n)), 1000 * (u * float(eu @ m) + v * float(ev @ m))) for u, v in pf.contorno(pf.perfil(b.perfil))]
    saida = []
    for extremo in (min(p[0] for p in ps_), max(p[0] for p in ps_)):
        saida.append(max((abs(p[1] - q[1]) for p, q in zip(ps_, (*ps_[1:], ps_[0])) if abs(p[0] - extremo) < 0.05 and abs(q[0] - extremo) < 0.05), default=0.0))
    return tuple(saida)


def _contato(b, n) -> tuple:
    """(mm, a largura da face da barra virada contra `n`; m, do eixo da barra ao meio dessa face, no plano; m, do eixo até ela)."""
    s, eu, ev = (np.array(e) for e in bm.eixos_locais(b.inicio, b.fim, b.angulo))
    m = np.cross(n, s)
    ps_ = [(u * float(eu @ n) + v * float(ev @ n), u * float(eu @ m) + v * float(ev @ m)) for u, v in pf.contorno(pf.perfil(b.perfil))]
    fundo = min(p[0] for p in ps_)
    _l, w0, w1 = max((abs(p[1] - q[1]), *sorted((p[1], q[1]))) for p, q in zip(ps_, (*ps_[1:], ps_[0])) if max(p[0], q[0]) - fundo < 5e-5)
    return 1000 * (w1 - w0), (w0 + w1) / 2 * m, -fundo


def _em_x(barras) -> tuple[list, list]:
    """([(a, b)] das que se cruzam longe das pontas, até 5 cm uma da outra; os nomes das que ficam sem par, por uma delas cruzar mais de uma)."""
    if len(barras) < 2:
        return [], []
    P = np.array([b.inicio for b in barras], float)
    D = np.array([b.fim for b in barras], float) - P
    L = np.linalg.norm(D, axis=1)
    pares = []
    for k in range(len(barras) - 1):
        r, d = P[k + 1:] - P[k], D[k + 1:]
        n = np.cross(D[k], d)
        nn = (n * n).sum(1)
        ok = nn >= (0.1 * L[k] * L[k + 1:]) ** 2
        nn = np.where(ok, nn, 1.0)
        ta, tb = (np.cross(r, d) * n).sum(1) / nn * L[k], (np.cross(r, D[k]) * n).sum(1) / nn * L[k + 1:]
        ok &= abs((r * n).sum(1)) <= 0.05 * np.sqrt(nn)
        ok &= (CHEGA < ta) & (ta < L[k] - CHEGA) & (CHEGA < tb) & (tb < L[k + 1:] - CHEGA)
        pares += [(k, k + 1 + int(i)) for i in np.flatnonzero(ok)]
    vezes = Counter(i for par in pares for i in par)
    sos = [p for p in pares if vezes[p[0]] == 1 == vezes[p[1]]]
    return [(barras[i], barras[j]) for i, j in sos], sorted({barras[i].nome for p in pares if p not in sos for i in p})


def _maior_face(b, angulo: float) -> tuple[float, float]:
    """(a maior face reta em qualquer das posições no esquadro, a do outro lado dela)."""
    _s, eu, ev = bm.eixos_locais(b.inicio, b.fim, angulo)
    return max(tuple(sorted(_face_plana(b, angulo, np.array(n)), reverse=True)) for n in (eu, ev))


def _pe(b) -> tuple:
    """A ponta de baixo da barra: (y, x, z)."""
    x, y, z = min((b.inicio, b.fim), key=lambda p: (round(p[2], 3), round(p[1], 3), round(p[0], 3)))
    return round(y, 3), round(x, 3), round(z, 3)


def _aba_para_cima(b, angulo: float, n) -> float:
    """mm: quanto a aba livre está acima do meio da barra, no plano da chapa; 0 na seção simétrica e na barra que não tem lado de cima."""
    s, eu, ev = (np.array(e) for e in bm.eixos_locais(b.inicio, b.fim, angulo))
    m = np.cross(n, s)
    if abs(m[2]) < 0.02:
        return 0.0
    ws = [1000 * math.copysign(1.0, m[2]) * (u * float(eu @ m) + v * float(ev @ m)) for u, v in pf.contorno(pf.perfil(b.perfil))]
    return round(sum(ws) / len(ws) - (max(ws) + min(ws)) / 2, 1)


def _giro_na_chapa(b, n, lado: int) -> float:
    """O giro que encosta a maior face da barra na chapa de normal `n`, com a barra do lado `lado` dela. Entre os iguais, o da aba livre em cima,
    para os nós das duas águas saírem iguais, e o mais perto do modelo."""
    n = lado * np.asarray(n, float)
    base = bm.giro_para(b.inicio, b.fim, n)

    def chave(a: float) -> tuple:
        return -round(_face_plana(b, a, n)[0], 1), -_aba_para_cima(b, a, n), round(abs(math.remainder(a - b.angulo, 2 * math.pi)), 6)
    return min((base + k * math.pi / 2 for k in range(4)), key=chave)
