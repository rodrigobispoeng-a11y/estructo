"""Armadura do pilar pré-moldado por peça inteira (PRE.16b, D-2820): cálculo do modelo e prancha. Sem Qt.

No formato do módulo de pré-moldados do TQS, na arrumação de uma obra detalhada com ele: num quadro da altura da peça, a
seção com as barras, o estribo ao lado dela, as barras de ponta a ponta (a barra comercial emendada por traspasse) e as
faixas de estribos; à direita do quadro, na mesma escala, a fôrma da mesma peça. Embaixo, as notas de fabricação. A tabela de
ferros sai na folha, pela relação da prancha.
O cálculo da armadura única é o de `pilares.peca_unica`.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, replace

from estructo.aplicacoes import alca_da_peca as al
from estructo.aplicacoes import igualar_pecas as ip
from estructo.aplicacoes import impossivel_dimensionar as imp
from estructo.aplicacoes import peca_pre_moldada_desenho as pd
from estructo.aplicacoes import pilar_detalhe as pdt
from estructo.aplicacoes.ligacoes_do_pilar import nas_pecas
from estructo.colisao import consolo_no_pilar as c3p
from estructo.colisao import pilar_pre_3d as pp3
from estructo.desenho import documento as dd
from estructo.desenho.ferro_desenho import FORMATO_TQS, Ferro
from estructo.desenho.ferros import texto_bitola
from estructo.modelo import bainhas_da_capa as bc
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.modelo import pre_moldado as pm
from estructo.modelo import reacoes_montagem
from estructo.normas import pre_moldados_9062 as nb
from estructo.pilares import armacao as ar
from estructo.pilares import peca_ligacoes as plg
from estructo.pilares import peca_montagem as pmt
from estructo.pilares import peca_unica as pu

APLICACAO = "pilar_lance"           # sem os dados do pilar moldado no local: o editor não refaz por lances
COMPRIMENTO, NIVEL = 1.2, 2.4       # do quadro à cota do comprimento e ao começo da linha do nível (cm de papel)
MARGEM_SECAO = 1.3                  # do lado do quadro à seção
BARRA_1, BARRA_2 = 1.6, 0.9         # x das barras depois do estribo e entre elas
FAIXA, DIREITA = 1.2, 1.0           # da última barra à linha das faixas e dela ao lado do quadro
N_CALICE = 234                      # o 231 da fôrma é aqui a seção do lance de cima, tracejada
ENTRE_QUADROS = 3.0                 # do quadro da armadura à fôrma
ENTRE_DEITADAS = 0.36               # entre os textos deitados de faixas curtas vizinhas
ESPERA = 1.2                        # da última barra longitudinal às que saem do topo (PRE.23o)
CHAMADA_EM = 0.9                    # a chamada da barra acima do pé dela


class LanceDaPeca(ar.LanceArmacao):
    """A peça inteira como um lance, com a seção na posição da planta, a mesma do corte da fôrma."""
    como_na_planta = True


@dataclass
class PilarArmado:
    """A peça armada com o que o desenho pede: as posições de estribo e grampo e o lance da seção."""
    peca: object
    armada: pu.PecaArmada
    lance: ar.LanceArmacao          # a peça inteira como um lance, para a seção
    estribo: object
    grampos: list                   # [(posição, quantos por camada)]
    fck_fases: tuple[float, float]
    cinta: object = None            # posição do estribo do cintamento do topo, quando é mais grosso que o da peça (PRE.13b)
    esperas: tuple = ()             # as `EsperaDoTopo` da ligação com a capa do piso (PRE.23o)


    @property
    def marca_das_esperas(self) -> int:
        """Depois de todas as outras: elas não mudam de número."""
        return max([self.estribo.numero, *(g.numero for g, _n in self.grampos), *([self.cinta.numero] if self.cinta else [])]) + 1


# --- cálculo do modelo ------------------------------------------------------------------------------------
def dados_da_peca(edificio, peca, criterios=()) -> pu.DadosPeca:
    """Seção, comprimento e fases da peça; seção que muda ou que não é retangular não tem armadura única aqui."""
    t = peca.trechos[0]
    retangulo = {(round(u, 4), round(v, 4)) for u, v in t.poligono} == {
        (round(u, 4), round(v, 4)) for u in (t.u0, t.u1) for v in (t.v0, t.v1)}
    if not retangulo or any(not pc._mesma_secao(t, x) for x in peca.trechos[1:]):
        raise pu.PecaNaoCoberta("armadura única só na seção retangular constante em toda a peça")
    a, c = pc.pontos_do_pilar(edificio, peca.comprimento, criterios)
    q = peca.peso / peca.comprimento
    fases = pu.fases_da_peca(q, peca.comprimento, a, c,
                             *(pm.fck_da_fase(edificio, "pilar", f, criterios) for f in pm.FASES))
    return pu.DadosPeca(t.b, t.h, peca.comprimento, pm.cobrimento_da_peca(edificio, "pilar") / 1000.0, fases,
                        pc._criterio("pre_moldados_dinamico", edificio, criterios),
                        pc._criterio("pre_moldados_gama_f", edificio, criterios))


def dados_da_montagem(edificio, pilar, peca, dados: pu.DadosPeca, criterios=(), reacoes=None) -> pmt.DadosMontagem | None:
    """O pilar em pé sozinho, com as vigas que assentam nele; None com o critério desligado e no pilar inclinado."""
    if peca.cota_base is None or not pc._criterio("pre_moldados_pilar_montagem", edificio, criterios):
        return None
    from estructo.geometria.solidos import solidos_do_pilar
    contorno = min(solidos_do_pilar(edificio, pilar), key=lambda p: p.z0).contorno
    xs, ys = zip(*contorno)
    centro = ((min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0)
    cos, sen = math.cos(pilar.angulo), math.sin(pilar.angulo)
    reacoes = reacoes_montagem.reacoes(edificio, criterios) if reacoes is None else reacoes
    cargas = []
    for cota, x, y, r in reacoes.get(pilar.nome, ()):
        dx, dy = x - centro[0], y - centro[1]
        cargas.append(pmt.Carga(min(cota - peca.cota_base, peca.comprimento), dx * cos + dy * sen, dy * cos - dx * sen, r))
    return pmt.DadosMontagem(dados.b, dados.h, peca.comprimento, peca.embutimento, peca.peso / peca.comprimento,
                             pm.fck_da_fase(edificio, "pilar", pm.LEVANTAMENTO, criterios),
                             pc._criterio("pre_moldados_gama_f_montagem", edificio, criterios), tuple(cargas), dados.fyk)


def _filtro_da_montagem(dados: pu.DadosPeca, montagem: pmt.DadosMontagem, casos, estribo_mm: float):
    def recusa(arranjo):
        v = pmt.verificar(arranjo, dados, estribo_mm, montagem, casos)
        return None if v.atende else f"montagem: {v.indice:.2f} da resistência com o pilar sozinho"
    return recusa


def zonas_de_estribos(edificio, peca, criterios=()) -> list[tuple[float, float, float]]:
    """[(s0, s1, espaçamento cm)] das regiões de estribos mais juntos, as do TQS: abaixo de cada consolo, na altura dele, e no trecho dentro
    do cálice (D-2971)."""
    no_consolo, no_calice = (pc._criterio(f"pre_moldados_estribo_{c}", edificio, criterios) * 100.0 for c in ("consolo", "embutimento"))
    zonas = []
    for topo, *_onde, h_ponta, h_misula in peca.consolos:
        fundo = topo - h_ponta - h_misula
        s0, s1 = max(fundo - h_ponta - h_misula, 0.0), min(fundo, peca.comprimento)
        if s1 > s0:
            zonas.append((s0, s1, no_consolo))
    if peca.embutimento > pc.TOL:
        zonas.append((0.0, peca.embutimento, no_calice))
    return zonas


@dataclass
class ContaDoPilar:
    """O que o dimensionamento lê de um pilar; os de um grupo entram juntos em `armar_juntos` (PRE.15b)."""
    pilar: object
    peca: object
    dados: pu.DadosPeca
    ligacoes: plg.LigacoesDoPilar
    por: dict                       # {lance: esforços de ELU}
    cotas: dict                     # {lance: (começo, fim) ao longo da peça, no nível do edifício}
    lances: list
    montagem: pmt.DadosMontagem | None
    casos: list
    estavel: bool                   # sozinho em pé na montagem


def conta_do_pilar(edificio, pilar, peca, esforcos, criterios=(), reacoes=None, ligacoes=None) -> ContaDoPilar:
    from estructo.pilares.armacao_modelo import _ao_longo_do_eixo, _cotas
    dados = dados_da_peca(edificio, peca, criterios)
    por: dict[str, list] = {}
    for e in esforcos or ():
        if e.pilar == pilar.id and e.estado_limite == "ELU":
            por.setdefault(e.lance, []).append(e)
    if not por:
        raise pu.PecaNaoCoberta("sem esforços: processe o edifício")
    cotas = _cotas(esforcos, pilar.id)
    lances = sorted(por, key=lambda k: cotas[k][0])
    eixo = _ao_longo_do_eixo(edificio, pilar)               # no pilar inclinado, a cota vertical vira posição na peça
    cotas = {k: (eixo(z0), eixo(z1)) for k, (z0, z1) in cotas.items()}
    if any(abs(cotas[a][1] - cotas[b][0]) > pc.TOL for a, b in itertools.pairwise(lances)):
        raise pu.PecaNaoCoberta("falta o esforço de algum lance")
    montagem = dados_da_montagem(edificio, pilar, peca, dados, criterios, reacoes)
    casos = pmt.casos(montagem) if montagem is not None else []
    return ContaDoPilar(pilar, peca, dados, ligacoes or plg.LigacoesDoPilar(), por, cotas, lances, montagem, casos, all(c.estavel for c in casos))


def armar_dimensionado(edificio, pilar, peca, esforcos, criterios=(), arranque=None, reacoes=None, ligacoes=None) -> PilarArmado:
    """A armadura única da peça pelos esforços de ELU de todos os lances, com o concreto e o cobrimento da peça. `ligacoes`: as
    `peca_ligacoes.LigacoesDoPilar`, com o que as vigas trazem à face e ao topo dele."""
    return armar_juntos(edificio, [conta_do_pilar(edificio, pilar, peca, esforcos, criterios, reacoes, ligacoes)], criterios, arranque)[0]


def armar_juntos(edificio, contas: list[ContaDoPilar], criterios=(), arranque=None) -> list[PilarArmado]:
    """As peças de mesma fôrma com uma armadura só: as barras e o estribo servem a todos os lances de todas, e em cada altura vale o
    menor espaçamento."""
    from estructo.pilares.armacao_modelo import aco_do_estribo
    from estructo.pilares.dimensionamento import dimensionar_lance_do_modelo
    from estructo.pilares.opcoes import opcoes_dos_criterios
    dados, peca = contas[0].dados, contas[0].peca
    fck = edificio.pre_moldado.pilar.fck
    # as barras são retas: o estribo mais grosso do topo as recua na peça toda, e o laço do consolo, que passa por fora delas, também (D-3701)
    das_cintas = [x for c in contas if (x := _cintamento(edificio, dados, c.ligacoes, criterios, 5.0, 15.0)) is not None]
    recuo_mm = max([0.0, *(x.phi for x in das_cintas), *(r.phi_cost for c in contas for _i, _n, r in c.ligacoes.consolos)])
    da_peca = [replace(c.pilar, fck=fck, cobrimento=dados.cobrimento) for c in contas]
    lances = [(n, k) for n, c in enumerate(contas) for k in c.lances]

    def dimensionar(chave, restricao):
        n, lance_id = chave
        opcoes = opcoes_dos_criterios(criterios, edificio.norma, edificio=edificio.id,
                                      pavimento=lance_id.partition("#")[0], elemento=contas[n].pilar.id)
        return dimensionar_lance_do_modelo(edificio, da_peca[n], lance_id, contas[n].por[lance_id], opcoes=opcoes,
                                           cobrimento=dados.cobrimento + max(recuo_mm - 5.0, 0.0) / 1000.0, restricao=restricao)
    minima = pc._criterio("pre_moldados_taxa_minima_pilar", edificio, criterios) * dados.b * dados.h
    sozinhas, sem_arranjo = [c for c in contas if c.casos and c.estavel], []      # as que a montagem também dimensiona
    na_face = ([t for c in contas for t in c.ligacoes.tirantes]
               if pc._criterio("pre_moldados_face_do_consolo", edificio, criterios) else [])

    def da_montagem(estribo_mm):
        filtros = [_filtro_da_montagem(dados, c.montagem, c.casos, estribo_mm) for c in sozinhas]
        return lambda arranjo: next((x for f in filtros if (x := f(arranjo)) is not None), None)

    def arranjos(estribo_mm):
        if na_face:
            try:
                return _arranjos(estribo_mm, tuple(na_face))
            except ValueError:                              # nenhum arranjo iguala o tirante: fica o aviso da face
                na_face.clear()
        return _arranjos(estribo_mm, ())

    def _arranjos(estribo_mm, tirantes):
        filtro = pu.FiltroPeca(dados, estribo_mm, minima, tirantes=tirantes)
        if sozinhas and not sem_arranjo:
            try:
                return pu.arranjo_unico(lances, dimensionar, replace(filtro, montagem=da_montagem(estribo_mm)))
            except ValueError:                              # nenhum arranjo serve sozinho: a armadura é a das outras situações
                sem_arranjo.append("na montagem, o pilar sozinho não resiste com as vigas de um lado só: escore-o até ligar as vigas ou, se houver vigas dos dois lados, monte-as juntas")
        return pu.arranjo_unico(lances, dimensionar, filtro)
    phi_t = max(5.0, recuo_mm)
    while True:                                             # o estribo mais grosso recua as barras: confere de novo com ele
        res = arranjos(phi_t)
        recusados = [k for k in lances if not res[k].ok]        # biela, estribo ou torção: nunca sai armado
        if recusados:
            raise pu.PecaNaoCoberta(f"o dimensionamento não atende em {len(recusados)} de {len(lances)} lances")
        arranjo = res[lances[0]].escolha.arranjo
        if arranjo.bitola_canto_mm is not None:
            raise pu.PecaNaoCoberta("bitola de canto diferente das outras")
        transversais = {k: res[k].transversal for k in lances}
        if any(t is None or t.phi_t is None for t in transversais.values()):
            raise pu.PecaNaoCoberta("sem estribo adotado em algum lance")
        adotado = max(t.phi_t for t in transversais.values())
        if adotado <= phi_t or (all(v.atende for v in pu.verificar_fases(arranjo, dados, adotado)) and (
                sem_arranjo or da_montagem(adotado)(arranjo) is None)):
            phi_t = adotado
            break
        phi_t = adotado
    geral = pc._criterio("pre_moldados_estribo_pilar", edificio, criterios) * 100.0
    trechos, *dos_outros = [_trechos(c, {k: transversais[n, k].s / 10.0 for k in c.lances}, geral) for n, c in enumerate(contas)]
    trechos = pu.apertar(trechos, [*(t for x in dos_outros for t in x), *zonas_de_estribos(edificio, peca, criterios)])
    no_topo = min(s for _a, b, s in trechos if b > dados.comprimento - min(dados.b, dados.h) + 1e-6)
    cintas = [x for c in contas if (x := _cintamento(edificio, dados, c.ligacoes, criterios, phi_t, no_topo)) is not None]
    cintamento = max(cintas, key=lambda x: (x.area, x.phi, -x.espacamento_cm), default=None)
    saida = []
    for c in contas:
        armado = _montar(edificio, c.peca, dados, fck, arranjo, phi_t, trechos, aco_do_estribo(phi_t), arranque, cintamento, recuo_mm)
        sem_apoio = [] if c.estavel else ["na montagem, o pilar sozinho perde a estabilidade: escore-o até ligar as vigas"]
        _fechar(edificio, armado, c, cintamento, max(phi_t, recuo_mm), sem_apoio, sem_arranjo, criterios)
        saida.append(armado)
    return saida


def _trechos(c: ContaDoPilar, espacamentos: dict, geral: float) -> list[tuple[float, float, float]]:
    base = (c.peca.cota_base if c.peca.cota_base is not None and not getattr(c.pilar, "inclinado", False)
            else c.cotas[c.lances[0]][0] - c.peca.embutimento)
    trechos = [(max(c.cotas[k][0] - base, 0.0), c.cotas[k][1] - base, min(espacamentos[k], geral)) for k in c.lances]
    trechos[0] = (0.0, *trechos[0][1:])                     # o trecho no cálice segue o primeiro lance (D-2820)
    trechos[-1] = (trechos[-1][0], c.dados.comprimento, trechos[-1][2])
    return trechos


def _fechar(edificio, armado: PilarArmado, c: ContaDoPilar, cintamento, recuo_mm: float, sem_apoio: list, sem_arranjo: list, criterios) -> None:
    """O que é de cada pilar, com a armadura já escolhida: as ligações dele, a montagem, as alças e os avisos."""
    a, ligacoes, dados = armado.armada, c.ligacoes, c.dados
    a.cintamento, a.tirantes = cintamento, ligacoes.tirantes
    a.contatos = tuple(plg.contatos(ligacoes.topo, dados.cobrimento, pc._criterio("pre_moldados_tensao_almofada_topo", edificio, criterios)))
    a.avisos += _avisos_das_ligacoes(a.arranjo, ligacoes, cintamento) + _avisos_do_contato(a.contatos)
    if bc.encontram_barras(ligacoes.bainhas, a.arranjo, dados.b, dados.h, dados.cobrimento, recuo_mm):
        a.avisos.append(AVISO_BAINHA)
    a.alca, a.sem_alca, a.alcas_fora = al.do_pilar(c.peca, *dados.fases, dados.cobrimento, a.arranjo, recuo_mm,
                                                   pc._criterio("pre_moldados_angulo_do_cabo", edificio, criterios))            # PRE.23g
    armado.peca = replace(c.peca, alcas_fora=a.alcas_fora)
    a.avisos += al.aviso(a.sem_alca)
    if c.casos:
        a.dados_montagem = c.montagem
        a.montagem = pmt.verificar(a.arranjo, dados, recuo_mm, c.montagem, c.casos)
    a.avisos += sem_apoio or (sem_arranjo if a.montagem is not None and not a.montagem.atende else [])
    armado.esperas = ligacoes.esperas


def _cintamento(edificio, dados, ligacoes, criterios, estribo_mm: float, espacamento_cm: float) -> plg.Cintamento | None:
    if not ligacoes.topo or not pc._criterio("pre_moldados_cintamento_topo", edificio, criterios):
        return None
    return plg.cintar(dados.b, dados.h, ligacoes.topo, cobrimento=dados.cobrimento, estribo_mm=estribo_mm, fyk=dados.fyk,
                      espacamento_cm=espacamento_cm, fracao_hd=pc._criterio("pre_moldados_hd_apoio", edificio, criterios),
                      gama_n=pc._criterio("pre_moldados_ponta_gama_n", edificio, criterios))


def _avisos_das_ligacoes(arranjo, ligacoes, cintamento) -> list[str]:
    """PRE.13b: a face com menos aço que o tirante do consolo e o cintamento que não cabe."""
    def cm2(v):
        return f"{pc._numero(v * 1e4, 2)} cm²"
    avisos = [f"consolo {t.consolo}: a face do pilar tem {cm2(area)} de armadura, menos que o tirante dele, {cm2(t.area)}; aumente a armadura do pilar"
              for t, area in plg.faces_fracas(arranjo, ligacoes.tirantes)]
    if cintamento is not None and not cintamento.atende:
        avisos.append(f"cintamento do topo: os estribos ø {texto_bitola(cintamento.phi)} a cada {texto_bitola(cintamento.espacamento_cm)} cm não dão "
                      f"{cm2(cintamento.area)}; reforce o topo do pilar ou reduza a reação da viga nele")
    return avisos + list(ligacoes.avisos)


def _avisos_do_contato(contatos) -> list[str]:
    """D-3626: a almofada da viga no topo do pilar."""
    saida = []
    for c in contatos:
        if c.atende:
            continue
        if math.isinf(c.tensao):
            saida.append(f"{c.viga} no topo: não sobra lugar para a almofada depois do recuo das bordas; aumente o apoio da viga no pilar")
        else:
            saida.append(f"{c.viga} no topo: {pc._numero(c.tensao, 1)} MPa em serviço na almofada de {pc._numero(c.a * 100, 0)} × {pc._numero(c.b * 100, 0)} cm, "
                         f"mais que {pc._numero(c.limite, 1)} MPa; aumente o apoio da viga ou use almofada fretada e informe a tensão dela nos critérios")
    return saida


def _montar(edificio, peca, dados, fck, arranjo, phi_t, trechos, aco_t, arranque=None, cintamento=None, recuo_mm: float = 0.0) -> PilarArmado:
    from estructo.aplicacoes.pilares_do_modelo import grampos as opcao_de_grampos
    c = dados.cobrimento
    fases = tuple(f.fck for f in dados.fases)
    traspasse = ar.traspasse_tracao_cm(min(fck, fases[1]), arranjo.bitola_mm)      # emenda solicitada no levantamento
    barras = pu.cortar_barra(dados.comprimento, c, traspasse)
    faixas = pu.faixas_de_estribos(trechos, dados.comprimento, c)
    grossa = cintamento is not None and cintamento.phi > phi_t + 1e-9
    if grossa:
        faixas = pu.com_a_cinta(faixas, dados.comprimento, c, cintamento.altura, cintamento.espacamento_cm, cintamento.phi)
    elif cintamento is not None:
        faixas = pu.faixas_de_estribos(pu.apertar(trechos, [(dados.comprimento - cintamento.altura, dados.comprimento, cintamento.espacamento_cm)]),
                                       dados.comprimento, c)
    lance = LanceDaPeca(peca.nome, 0.0, dados.comprimento, dados.b, dados.h, arranjo.n_barras, arranjo.bitola_mm, phi_t,
                            min(f.espacamento_cm for f in faixas) / 100.0, aco_estribo=aco_t,
                            arranjo=(arranjo.nx, arranjo.ny))
    camadas = sum(f.quantidade for f in faixas)
    arm = ar.armar_pilar([lance], fck=fck, cobrimento=c, prolongamento_topo=0.0, fim_no_topo=True,
                         estribos_traspasse=ar.TRASPASSE_CONSTANTE, grampos=opcao_de_grampos(arranque))
    estribo = next(p for p in arm.posicoes if p.tipo == "estribo")
    n = len(barras)
    grampos = [(replace(p, numero=n + 2 + k), p.quantidade // estribo.quantidade)
               for k, p in enumerate(p for p in arm.posicoes if p.tipo == "grampo")]
    grampos = [(replace(p, quantidade=g * camadas, quantidades=[g * camadas]), g) for p, g in grampos]
    unico = faixas[0].espacamento_cm if len({f.espacamento_cm for f in faixas}) == 1 and not grossa else None
    cinta, da_cinta = None, sum(f.quantidade for f in faixas if f.cinta_mm)
    if grossa:                                              # numerada depois dos grampos: as outras posições não mudam
        cinta = replace(estribo, numero=n + 2 + len(grampos), bitola_mm=cintamento.phi, quantidade=da_cinta, quantidades=[da_cinta], espacamento_cm=None,
                        comprimento_cm=ar._comprimento_estribo_cm(*(v / 100.0 for v in estribo.medidas_cm), cintamento.phi,
                                                                 pdt.ACO_FERRO[_aco_da_cinta(replace(estribo, bitola_mm=cintamento.phi))]))
    estribo = replace(estribo, numero=n + 1, quantidade=camadas - da_cinta, quantidades=[camadas - da_cinta], espacamento_cm=unico)
    verificacoes = pu.verificar_fases(arranjo, dados, max(phi_t, recuo_mm, cintamento.phi if grossa else 0.0))
    avisos = [f"{v.fase.nome}: não atende com o estribo ø {texto_bitola(phi_t)}" for v in verificacoes if not v.atende]
    avisos += [f"{fase.nome}: VSd = {v:.0f} kN maior que a parcela do concreto, {vc:.0f} kN; conferir os estribos"
               for fase, v, vc in pu.cortante_do_icamento(dados) if v > vc]
    armada = pu.PecaArmada(peca.nome, dados, fck, arranjo, phi_t, barras, faixas, traspasse, verificacoes,
                           list(dict.fromkeys(avisos)))
    return PilarArmado(peca, armada, lance, estribo, grampos, fases, cinta)


AVISO_BAINHA = ("a bainha da armadura da capa encontra uma barra longitudinal do pilar: afaste as barras da capa ou mude o número de barras "
                "do pilar")
CRITERIO_IGUALAR = "pre_moldados_igualar_pilares"


def armar_pilares(edificio, esforcos, criterios=(), arranque=None, ligacoes=None, resultados=None, pilar_ids=None) -> list[tuple]:
    """[(peça, `PilarArmado` ou o motivo, em texto, da que este cálculo não cobre)], na ordem do modelo, já com as de mesma fôrma igualadas
    pelo critério (PRE.15b). Ficam fora a de armadura importada e as que não são de `pilar_ids`; a que a Central recusa (`resultados`) não
    entra em grupo."""
    ligacoes = ligacoes or {}
    a_mais = pc._criterio(CRITERIO_IGUALAR, edificio, criterios)
    lista = nas_pecas([p for p in pc.pecas(edificio, criterios) if p.elemento == pc.PILAR
                       and (pilar_ids is None or a_mais > 0.0 or p.elemento_id in pilar_ids)],
                      {k: x.bainhas for k, x in ligacoes.items()}, {k: x.esperas for k, x in ligacoes.items()})
    if not lista or not esforcos:
        return []
    pilares, reacoes = {p.id: p for p in edificio.pilares}, reacoes_montagem.reacoes(edificio, criterios)
    saida, contas = [], {}
    for peca in lista:
        pilar = pilares[peca.elemento_id]
        if getattr(pilar, "armadura_tqs", None):
            continue
        try:
            conta = conta_do_pilar(edificio, pilar, peca, esforcos, criterios, reacoes, ligacoes.get(pilar.id))
            armado = armar_juntos(edificio, [conta], criterios, arranque)[0]
        except (ValueError, KeyError) as erro:
            saida.append((peca, str(erro)))
            continue
        saida.append((peca, armado))
        contas[id(armado)] = conta

    def juntas(xs):
        novas = armar_juntos(edificio, [contas[id(x)] for x in xs], criterios, arranque)
        for x, n in zip(xs, novas):
            if perdidas := _faltas(n, contas[id(x)]) - _faltas(x, contas[id(x)]):
                raise pu.PecaNaoCoberta(f"com a armadura do grupo, o {x.peca.nome} deixa de atender: {', '.join(sorted(perdidas))}")
        return novas
    livres = [x for _p, x in saida if not isinstance(x, str) and imp.recusa_pilar(None, edificio, resultados, x.peca.elemento_id) is None]
    novas = dict(zip(map(id, livres), ip.igualar(livres, a_mais, familia=_familia, assinatura=assinatura, massa=massa, armar=juntas)))
    return [(p, novas.get(id(x), x)) for p, x in saida if pilar_ids is None or p.elemento_id in pilar_ids]


def _faltas(p: PilarArmado, c: ContaDoPilar) -> set[str]:
    """O que só gera aviso e a peça não atende: a armadura do grupo não pode acrescentar nenhuma."""
    a = p.armada
    return ({f"a face do consolo ({t.eixo})" for t, _area in plg.faces_fracas(a.arranjo, c.ligacoes.tirantes)}
            | {nome for nome, falta in (("a montagem", a.montagem is not None and not a.montagem.atende), ("a alça", bool(a.sem_alca)),
                                        ("a bainha da capa", AVISO_BAINHA in a.avisos),
                                        ("o cintamento do topo", a.cintamento is not None and not a.cintamento.atende)) if falta})


def _familia(p: PilarArmado) -> tuple:
    """Peças de mesma chave têm a mesma fôrma, os mesmos materiais e as mesmas fases de içamento."""
    return p.peca.forma, p.armada.fck, p.fck_fases, ip.chave(p.armada.dados)


def massa(p: PilarArmado) -> float:
    """kg das barras, estribos e grampos da peça, sem as alças e as esperas do topo."""
    a = p.armada
    total = a.arranjo.n_barras * plg._area(a.arranjo.bitola_mm) * 1e4 * sum(b.comprimento_cm for b in a.barras)
    total += sum(x.quantidade * plg._area(x.bitola_mm) * 1e4 * x.comprimento_cm
                 for x in (p.estribo, *(g for g, _n in p.grampos), *([p.cinta] if p.cinta else [])))
    return ip.KG * total / 100.0


def pecas_da_memoria(edificio, esforcos, criterios=(), arranque=None, pilar_ids=None, ligacoes=None, resultados=None) -> dict[str, list]:
    """{id do pilar: [peça armada, ou o motivo, em texto, da que este cálculo não cobre]}, para o memorial dos pilares pedidos."""
    saida: dict[str, list] = {}
    for peca, armado in armar_pilares(edificio, esforcos, criterios, arranque, ligacoes, resultados, pilar_ids):
        saida.setdefault(peca.elemento_id, []).append(armado if isinstance(armado, str) else armado.armada)
    return saida


def assinatura(p: PilarArmado) -> tuple:
    """O que precisa coincidir para duas peças saírem no mesmo desenho."""
    a = p.armada
    return (p.peca.forma, a.fck, p.fck_fases, a.dados.cobrimento, a.arranjo, a.estribo_mm, a.alca and a.alca.medidas, a.sem_alca, a.alcas_fora,
            tuple((b.inicio, b.comprimento_cm) for b in a.barras),
            tuple((round(f.s0, 4), round(f.s1, 4), f.espacamento_cm, f.quantidade, f.cinta_mm) for f in a.faixas))


# --- documentos -------------------------------------------------------------------------------------------
def documentos(edificio, esforcos, criterios=(), arranque=None, so_do_detalhe=None, resultados=None,
               estribos_traspasse=ar.TRASPASSE_CONSTANTE, ligacoes=None) -> tuple[list, list[str], set[str]]:
    """(um documento por grupo de peças de fôrma e armadura iguais, avisos, ids dos pilares desenhados aqui). A peça que
    este cálculo não cobre fica fora dos ids, com o aviso, e sai pelo detalhe por lance; a do
    pilar que a Central recusa (`resultados`) também fica fora, para sair como impossível de dimensionar."""
    grupos: dict[tuple, list[PilarArmado]] = {}
    avisos, feitos = [], set()
    for peca, armado in armar_pilares(edificio, esforcos, criterios, arranque, ligacoes, resultados):
        ident = peca.elemento_id
        if imp.recusa_pilar(None, edificio, resultados, ident) is not None:
            continue
        if isinstance(armado, str):
            avisos.append(f"{peca.nome}: sem a armadura única da peça ({armado}); sai o detalhe por lance")
            avisos += [f"{peca.nome}: {x}" for x in (ligacoes or {}).get(ident, plg.LigacoesDoPilar()).avisos]
            continue
        feitos.add(ident)
        if len(armado.armada.barras) > 1 and estribos_traspasse != ar.TRASPASSE_CONSTANTE:
            avisos.append(f"{peca.nome}: a peça sai com o estribo constante no traspasse, sem o critério «{estribos_traspasse}»")
        avisos += [f"{peca.nome}: {x}" for x in armado.armada.avisos]
        grupos.setdefault(assinatura(armado), []).append(armado)
    docs = []
    for k, membros in enumerate(grupos.values(), 1):
        nome = "=".join(m.peca.nome for m in membros)
        if so_do_detalhe in (None, nome):
            docs.append(documento(edificio, membros, criterios, f"PP{k}", ligacoes))
    return docs, avisos, feitos


def documento(edificio, membros: list[PilarArmado], criterios=(), marca: str = "PP1", ligacoes=None) -> dd.DocumentoDesenho:
    """A prancha do grupo: o quadro da armadura e, pelo critério, a fôrma ao lado. `marca`: o nome do grupo no título;
    `ligacoes`: {id do pilar: `LigacoesDoPilar`}, com os consolos calculados, que podem mudar de um pilar para outro do grupo."""
    E = round(pc._criterio("pre_moldados_escala_armadura", edificio, criterios))
    S = round(pc._criterio("pre_moldados_escala_armadura_secao", edificio, criterios))
    primeiro = membros[0]
    d = _quadro_da_armadura(primeiro, E, S, marca, [m.peca.nome for m in membros])
    com_forma = bool(pc._criterio("pre_moldados_forma_com_armadura", edificio, criterios))
    if com_forma:
        _forma_ao_lado(d, edificio, [m.peca for m in membros], criterios)
    if primeiro.armada.alca is not None:
        x0, y0, _x1, _y1 = pdt.caixa_de(d.objetos, d.m)
        al.detalhe(d, primeiro.armada.alca, primeiro.armada.dados.h, x0 / d.m, y0 / d.m - 0.9)
    _notas(d, edificio, primeiro)
    nome = "=".join(m.peca.nome for m in membros)
    proprios = {n for n, _t in pdt.NIVEIS}
    proprios.add(N_CALICE)
    niveis = [*pdt.NIVEIS, (N_CALICE, "Trecho no cálice"), *(x for x in pd.NIVEIS if x[0] not in proprios)]
    doc = dd.DocumentoDesenho(tipo="armadura_pilar", nome=nome, escala=E,
                              niveis=[dd.NivelDesenho(n, t) for n, t in niveis], objetos=d.objetos)
    a = primeiro.armada
    doc.pasta = pd.PASTA
    doc.multiplicador = len(membros)
    doc.aplicacao = {"tipo": APLICACAO, "pilar": primeiro.peca.nome, "peca_pre_moldada": True, "formato": FORMATO_TQS,
                     "escala": E, "escala_secao": S, "titulo": marca, "marca": marca, "forma_ao_lado": com_forma,
                     "pecas": [m.peca.nome for m in membros], "elementos": [m.peca.elemento_id for m in membros],
                     "modelo_3d": pp3.dados(primeiro), "comprimento": round(primeiro.peca.comprimento, 6),
                     "icamento": [{"fase": v.fase.nome, "face": v.face, "msd": round(v.msd, 3), "mrd": round(v.mrd, 3),
                                   "sigma": round(v.sigma, 1), "limite": v.limite} for v in a.verificacoes],
                     "objetos": [o.id for o in d.objetos]}
    consolos = {m.peca.elemento_id: c3p.dados(m.peca, {i: (n, r) for i, n, r in ligacoes[m.peca.elemento_id].consolos})
                for m in membros if m.peca.elemento_id in (ligacoes or {})}
    if any(consolos.values()):
        doc.aplicacao["modelo_3d"]["consolos"] = consolos
    return doc


# --- quadro da armadura -----------------------------------------------------------------------------------
def _quadro_da_armadura(p: PilarArmado, E: int, S: int, marca: str, nomes: list[str]) -> pdt._Det:
    """Base da peça em y = 0 e o lado esquerdo do quadro em x = 0; tudo em cm de papel."""
    a, estilo = p.armada, pdt.ESTILOS[pdt.MODELO_LANCE]
    d = pdt._Det(E, S, estilo)
    alto = a.dados.comprimento * 100.0 / E
    posicoes = [ar.PosicaoPilar(k + 1, "longitudinal", a.arranjo.bitola_mm, b.comprimento_cm, a.arranjo.n_barras)
                for k, b in enumerate(a.barras)]
    barras = [pdt._Barra(x, a.arranjo.n_barras, "cheia", b.inicio * 100.0 / E) for x, b in zip(posicoes, a.barras)]
    g, info = pdt._grupo_secao(E, S, estilo, p.lance, p.lance.arranjo, barras, [], p.estribo, p.estribo.quantidade, p.grampos,
                               a.dados.cobrimento, p.lance.aco_estribo, pdt.MODELO_LANCE, pdt.ESTRIBO_AO_LADO, None)
    if p.estribo.espacamento_cm is None:
        _sem_espacamento_na_chamada(g)
    _quantidades(info, p)
    if p.cinta is not None:
        _croqui_da_cinta(g, p, min(q[0] for q in info["estribo"].pontos[2:6]) / g.m, info["chamada"])
    x0, y0, x1, y1 = (v / d.m for v in pdt.caixa_de(g.objetos, g.m))
    livre = 0.7                                             # embaixo, a linha das escalas dentro do quadro
    pdt._anexar(d, g, MARGEM_SECAO - min(x0 + 0.5, 0.0), max(alto / 2.0 - (y0 + y1) / 2.0, livre - y0))
    primeira = MARGEM_SECAO - min(x0 + 0.5, 0.0) + x1 + BARRA_1
    xs = [primeira + BARRA_2 * (len(barras) - 1 - k) for k in range(len(barras))]      # a de baixo à direita
    faixa = primeira + BARRA_2 * (len(barras) - 1) + FAIXA + (ESPERA if p.esperas else 0.0)
    direita = faixa + DIREITA + (0.9 if len(a.faixas) > 1 else 0.0)        # o comprimento das faixas, uma linha a mais
    deitadas = [pdt.comprimento_linha(_palavras_deitadas(p, f)) for f, y0, y1 in _trechos_das_faixas(p, E, alto) if not _cabe_em_pe(p, f, y0, y1)]
    if deitadas:
        direita = max(direita, faixa + pdt.FAIXA_B + max(deitadas) + 0.3)         # e a escala no canto
    d.poli(pdt.N_INDICACAO, [(0.0, 0.0), (direita, 0.0), (direita, alto), (0.0, alto), (0.0, 0.0)])
    d.cota((0.0, 0.0), (0.0, alto), (-1.0, 0.0), f"{round(a.dados.comprimento * 100):d}", afastamento=COMPRIMENTO)
    for y, valor in ((0.0, "0"), (alto, f"{round(a.dados.comprimento * 100):d}")):
        _nivel(d, y, valor)
    for k, (b, x) in enumerate(zip(barras, xs)):
        _barra(d, b, x, alto)
        if k:                                               # do topo da peça ao pé da barra emendada
            d.cota((x, b.pe), (x, alto), (-1.0, 0.0), f"{round(a.dados.comprimento * 100 - a.barras[k].inicio * 100):d}",
                   afastamento=0.45)
    if p.esperas:
        _esperas(d, p, primeira + BARRA_2 * (len(barras) - 1) + ESPERA, alto)
    _faixas(d, p, faixa, alto)
    fundo = 0.12
    for texto, pos, giro in ((f"1:{S}", (direita * 0.3, fundo), 0.0), (f"1:{E}", (direita - 0.08, fundo), 90.0)):
        d.texto(pdt.N_INDICACAO, texto, pos, estilo.escala_texto, giro)
    y = alto + 0.5 + (p.esperas[0].para_fora * 100.0 / E if p.esperas else 0.0)
    for linha in reversed(pd.lista_de_nomes(nomes)):
        d.texto(pdt.N_TEXTOS, linha, (0.0, y), pd.SUBTITULO_MM / 10.0)
        y += 0.46
    pdt._titulo(d, marca, len(nomes), 0.0, y + 0.06)
    return d


def _quantidades(info: dict, p: PilarArmado) -> None:
    """As quantidades da peça inteira nos croquis: as faixas são só desenho, porque o espaçamento muda entre elas."""
    info["estribo"].quantidade = p.estribo.quantidade
    for ferro, por_camada in info["grampos"]:
        ferro.grupos = 1
        ferro.quantidade = por_camada * (p.estribo.quantidade + (p.cinta.quantidade if p.cinta else 0))


def _croqui_da_cinta(g, p: PilarArmado, x: float, y: float) -> None:
    """O estribo do cintamento do topo, na mesma forma do da peça e no prumo dele (`x`), abaixo de `y`, com a chamada."""
    cinta = p.cinta
    larg, alt = (v / 100.0 for v in cinta.medidas_cm)
    W, H = g.sec(larg), g.sec(alt)
    r, gancho = g.sec(pdt.raio_dobra_cm(cinta.bitola_mm) / 100.0), g.sec(pdt.gancho_cm(cinta.bitola_mm) / 100.0)
    pontos, arcos, perna = pdt.croqui_estribo(W, H, r, gancho)
    y = y - pdt.CROQUI_GAP - pdt.T - pdt.MEDIDA_DIST - H
    palavras = [str(cinta.quantidade), f"N{cinta.numero}", pdt.palavras_bitola(cinta.bitola_mm),
                f"C/{texto_bitola(p.armada.cintamento.espacamento_cm)}", f"C={cinta.comprimento_cm}"]
    with g.no_conjunto(f"N{cinta.numero}"):
        g.ferro(Ferro(pontos=[(x + a, y + b) for a, b in pontos], bitola=cinta.bitola_mm, aco=pdt.ACO_FERRO[_aco_da_cinta(cinta)], uso="estribo",
                      marca=cinta.numero, quantidade=cinta.quantidade, tipo="estribo", comprimento_cm=cinta.comprimento_cm, arcos=arcos,
                      esquematico=True, ampliacao=g.E / g.S))
        pdt._medidas_croqui(g, pontos, perna, x, y, larg, alt, W, H, False)
        y -= pdt.CHAMADA_CROQUI
        for linha in ([palavras] if pdt.comprimento_linha(palavras) <= W + 0.2 else [palavras[:3], palavras[3:]]):
            g.palavras(pdt.N_TEXTOS_ARMACAO, linha, (x + pdt.CROQUI_RECUO, y))
            y -= pdt.CHAMADA_CROQUI


def _aco_da_cinta(cinta) -> str:
    from estructo.pilares.armacao_modelo import aco_do_estribo
    return aco_do_estribo(cinta.bitola_mm)


def _sem_espacamento_na_chamada(g) -> None:
    """Com mais de um espaçamento na peça, a chamada do estribo e a do grampo saem sem o «C/s», que está nas faixas."""
    for k, o in enumerate(g.objetos):
        a = o.anotacao
        if a is None or a.tipo != "Texto" or not str(a.texto).startswith("C/"):
            continue
        seguinte = g.objetos[k + 1].anotacao
        dx, dy = a.pontos[0][0] - seguinte.pontos[0][0], a.pontos[0][1] - seguinte.pontos[0][1]
        seguinte.pontos = [(x + dx, y + dy) for x, y in seguinte.pontos]
        a.texto = ""
    g.objetos = [o for o in g.objetos if o.anotacao is None or o.anotacao.tipo != "Texto" or o.anotacao.texto]


def _nivel(d, y: float, valor: str) -> None:
    """O nível contado da base da peça, na linha que sai do quadro para a esquerda."""
    d.poli(pdt.N_INDICACAO, [(-NIVEL, y), (0.0, y)])
    x = -NIVEL + 0.35
    d.poli(pdt.N_INDICACAO, [(x, y), (x - 0.12, y + 0.22), (x + 0.12, y + 0.22), (x, y)])
    d.texto(pdt.N_TEXTOS, valor, (-NIVEL, y + 0.3), pdt.T)


@pdt._do_conjunto(lambda b, *_a: pdt._n(b))
def _barra(d, b, x: float, alto: float) -> None:
    """A barra em pé com a chamada ao longo dela, à direita."""
    topo = b.pe + b.pos.comprimento_cm / d.E
    d.ferro(Ferro(pontos=[(x, b.pe), (x, topo)], bitola=b.pos.bitola_mm, aco=pdt.ACO_FERRO["CA-50"], marca=b.pos.numero,
                  quantidade=b.q, tipo="reto", comprimento_cm=b.pos.comprimento_cm, arcos=[]))
    palavras = [str(b.q), f"N{b.pos.numero}", pdt.palavras_bitola(b.pos.bitola_mm), f"C={b.pos.comprimento_cm}"]
    comprimento = pdt.comprimento_linha(palavras)
    inicio = min(b.pe + CHAMADA_EM, max(topo - 0.2 - comprimento, b.pe + 0.4))
    d.palavras(pdt.N_TEXTOS, palavras, (x + pdt.CHAMADA_BARRA, inicio), pdt.T, 90.0)
    d.simbolo((x + pdt.SIMBOLO, inicio - pdt.SIMBOLO), b.simbolo)


def _esperas(d, p: PilarArmado, x: float, alto: float) -> None:
    """As barras que saem retas do topo, com o trecho de fora e o de dentro cotados à esquerda e a chamada embaixo delas."""
    e, n = p.esperas[0], p.marca_das_esperas
    corte = round(e.comprimento * 100)
    pe, topo = alto - e.embutida * 100.0 / d.E, alto + e.para_fora * 100.0 / d.E
    with d.no_conjunto(f"N{n}"):
        d.ferro(Ferro(pontos=[(x, pe), (x, topo)], bitola=e.phi, aco=pdt.ACO_FERRO["CA-50"], marca=n, quantidade=len(p.esperas), tipo="reto",
                      comprimento_cm=corte, arcos=[]))
        palavras = [str(len(p.esperas)), f"N{n}", pdt.palavras_bitola(e.phi), f"C={corte}"]
        d.palavras(pdt.N_TEXTOS, palavras, (x + pdt.T / 2.0, pe - 0.2 - pdt.comprimento_linha(palavras)), pdt.T, 90.0)
    for a, b, v in ((pe, alto, e.embutida), (alto, topo, e.para_fora)):
        d.cota((x, a), (x, b), (-1.0, 0.0), f"{round(v * 100):d}", afastamento=0.45)


def _trechos_das_faixas(p: PilarArmado, E: int, alto: float) -> list[tuple]:
    """[(faixa, pé, topo em cm de papel)]; a primeira e a última vão até as pontas da peça."""
    faixas = p.armada.faixas
    return [(f, 0.0 if k == 0 else f.s0 * 100.0 / E, alto if k == len(faixas) - 1 else f.s1 * 100.0 / E) for k, f in enumerate(faixas)]


def _dados_da_faixa(p: PilarArmado, f) -> tuple:
    da_faixa = p.cinta if f.cinta_mm else p.estribo
    return f.quantidade, da_faixa.numero, da_faixa.bitola_mm, texto_bitola(f.espacamento_cm), [(g.numero, n) for g, n in p.grampos]


def _cabe_em_pe(p: PilarArmado, f, y0: float, y1: float) -> bool:
    """O texto ao longo da linha cabe na faixa, com o «C/s» na segunda linha se for preciso."""
    maior = max(pdt.comprimento_linha(palavras) for palavras, *_x in pdt._linhas_da_faixa(y0, y1, *_dados_da_faixa(p, f)))
    return maior - pdt.T <= y1 - y0                         # o último avanço é só o espaço depois da palavra


def _comprimento_da_faixa(f) -> str:
    return f"({round((f.s1 - f.s0) * 100):d})"


def _palavras_deitadas(p: PilarArmado, f) -> list[str]:
    q, marca, phi, s, grampos = _dados_da_faixa(p, f)
    return [str(q), f"N{marca}", *(f"{n}XN{m}" if n > 1 else f"N{m}" for m, n in grampos), pdt.palavras_bitola(phi), f"C/{s}", _comprimento_da_faixa(f)]


def _faixas(d, p: PilarArmado, x: float, alto: float) -> None:
    """A linha dos estribos com um ponto em cada fim de faixa e, por faixa, «N3 N4» de um lado e «37 ø 8 C/12» do outro; com
    mais de uma faixa, o comprimento delas embaixo, em cm. Na faixa mais curta que o texto (junto do consolo) ele sai deitado."""
    marcas = [g.numero for g, _n in p.grampos]
    ocupado = -math.inf
    with d.no_conjunto(*(f"N{n}" for n in (p.estribo.numero, *marcas, *([p.cinta.numero] if p.cinta else [])))):
        d.linha(pdt.N_TEXTOS, (x, -0.3), (x, alto + 0.3))
        for f, y0, y1 in _trechos_das_faixas(p, d.E, alto):
            for y in (y0, y1):
                d.circulo(pdt.N_TEXTOS, (x, y), pdt.R_BARRA)
            if not _cabe_em_pe(p, f, y0, y1):
                ocupado = max((y0 + y1 - pdt.T) / 2.0, ocupado + ENTRE_DEITADAS)
                d.palavras(pdt.N_TEXTOS, _palavras_deitadas(p, f), (x + pdt.FAIXA_B - pdt.T, ocupado), pdt.T)
                continue
            dados = _dados_da_faixa(p, f)
            pdt._texto_faixa(d, x, y0, y1, *dados)
            if len(p.armada.faixas) > 1:
                depois = len(pdt._linhas_da_faixa(y0, y1, *dados)) - 1          # na faixa curta, o «C/» já ocupa outra linha
                texto = _comprimento_da_faixa(f)
                y = (y0 + y1) / 2.0 + pdt.FAIXA_CENTRO - pdt.largura(texto) / 2.0
                d.texto(pdt.N_TEXTOS, texto, (x + pdt.FAIXA_B + pdt.FAIXA_LINHA * depois, y), pdt.T, 90.0)


# --- fôrma ao lado e notas ----------------------------------------------------------------------------------
def _forma_ao_lado(d, edificio, pecas, criterios) -> None:
    """O desenho de fôrma da peça, na escala dele, à direita do quadro e com a base alinhada."""
    da_forma = pd.documento_do_grupo(edificio, pc.GrupoPecas(pecas[0], list(pecas)), criterios, com_titulo=False)
    k = d.E / da_forma.escala
    xs = pd.caixa(da_forma)
    dx = pdt.caixa_de(d.objetos, d.m)[2] + ENTRE_QUADROS * d.m - xs[0] * k
    for o in da_forma.objetos:
        if o.nivel == pd.N_CALICE:
            o.nivel = N_CALICE
        alvo = o.primitiva if o.primitiva is not None else o.anotacao
        alvo.pontos = [(x * k + dx, y * k) for x, y in alvo.pontos]
        if o.primitiva is not None and o.primitiva.raio:
            o.primitiva.raio *= k
    d.objetos += da_forma.objetos


def _acos_dos_estribos(p: PilarArmado) -> str:
    peca, cinta = p.lance.aco_estribo, _aco_da_cinta(p.cinta) if p.cinta else None
    return peca if cinta in (None, peca) else f"{peca} e {cinta} (N{p.cinta.numero})"


def _notas(d, edificio, p: PilarArmado) -> None:
    """O que a fábrica precisa e o desenho não mostra (NBR 9062:2017, 5.6 e 11.2)."""
    a, dados = p.armada, p.armada.dados
    saque, levantamento = dados.fases

    def n(v, casas=1):
        return pc._numero(v, casas).removesuffix(",0")
    comprimento = nb.tolerancia_comprimento(dados.comprimento)
    menos, mais = nb.TOLERANCIA_SECAO
    linhas = [(f"Concreto: fck {n(a.fck)} MPa; no saque e transporte {n(saque.fck)} MPa; no levantamento "
               f"{n(levantamento.fck)} MPa"),
              f"Aço: CA-50; estribos {_acos_dos_estribos(p)}; cobrimento {n(dados.cobrimento * 100)} cm",
              (f"Içamento: alças a {n(saque.apoio * 100, 0)} cm das pontas; furo de levantamento a "
               f"{n(levantamento.apoio * 100, 0)} cm do topo"),
              *al.notas(a.alca, a.sem_alca, "com o laço ao longo do pilar" + (
                  f", a {n(abs(a.alcas_fora) * 100)} cm do meio da face, uma de cada lado, por causa dos furos" if a.alcas_fora else "")),
              f"Tolerâncias: comprimento ± {n(comprimento)} mm; seção {n(menos)} e + {n(mais)} mm"]
    if len(a.barras) > 1:
        linhas.append(f"Emenda das barras longitudinais: traspasse de {a.traspasse_cm} cm")
    if p.esperas:
        e = p.esperas[0]
        linhas.append(f"N{p.marca_das_esperas}: sai reta do topo; dobrar na obra a 90°, com pino de {n(5.0 * e.phi / 10.0)} cm, para dentro da capa do piso")
    x0, y0, _x1, _y1 = pdt.caixa_de(d.objetos, d.m)
    for k, linha in enumerate(linhas):
        d.texto(pdt.N_TEXTOS, linha, (x0 / d.m, y0 / d.m - 0.6 - 0.36 * k), pdt.T)
