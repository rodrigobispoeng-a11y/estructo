"""Processamento das lajes maciças de um pavimento (fatia 1 de lajes, 21/11/2026). Sem Qt.

Cadeia, como a das vigas (`vigas.processamento`): grelha do pavimento com as cargas e as combinações do projeto →
`lajes.painel` → `lajes.esforcos.momentos` (envoltória de ELU por metro) → `lajes.dimensionamento.dimensionar` →
`lajes.armacao.armar`. Laje fora do escopo (não retangular, furo, borda livre) fica com `erro` e não
derruba as outras. Treliçada unidirecional (fatia 5, 22/11/2026): `lajes.trelicada` (vigotas e negativos na capa); os
negativos saem pelo mesmo `armacao.armar` da maciça.
"""
from __future__ import annotations

import dataclasses
import functools

from dataclasses import dataclass, field, replace

from estructo import criterios as cr
from estructo.lajes import armacao as am
from estructo.lajes import balanco as bl
from estructo.lajes import cortante_macica as cmc
from estructo.lajes import dimensionamento as dm
from estructo.lajes import do_portico as ldp
from estructo.lajes import esforcos as es
from estructo.lajes import estribos_do_shaft as eds
from estructo.lajes import faixas as fx
from estructo.lajes import faixas_apoio as fap
from estructo.lajes import lisa as ls
from estructo.lajes import painel as pn
from estructo.lajes import pavplus
from estructo.lajes import macica_recortada as mr
from estructo.lajes import recorte as rc
from estructo.lajes import negativos_bi as nb
from estructo.lajes import nervurada as nv
from estructo.lajes import trelicada as tl
from estructo.lajes import wood_armer as wa
from estructo.modelo.elementos import ALVEOLAR, LAJE_PI


@dataclass
class LajeProcessada:
    laje_id: str
    nome: str
    painel: pn.Painel | None = None
    momentos: es.MomentosLaje | None = None
    dimensionamento: dm.DimensionamentoLaje | None = None
    armacao: am.ArmacaoLaje | None = None
    erro: str | None = None
    avisos: list = field(default_factory=list)
    faixas_editadas: list = field(default_factory=list)   # as do modelo (Laje.faixas_editadas)
    trelicada: tl.DimensionamentoTrelicada | None = None  # fatia 5: vigotas da treliçada
    cubetas: list = field(default_factory=list)           # fatia 5: enchimentos da laje (planta de montagem)
    nervuras_aberturas: list = field(default_factory=list)   # S.5: nervuras transversais dos shafts (planta)
    contorno_recortado: list = field(default_factory=list)   # TR.2 (D-1392) e D-2914: o contorno não retangular
    partes: list = field(default_factory=list)               # D-2914: `macica_recortada.Parte`, as tiras e os trechos de lado
    nervuras_armadas: list = field(default_factory=list)     # S.5: `aberturas.ArmaduraNervura` de cada nervura
    reforcos_aberturas: list = field(default_factory=list)   # S.5: `aberturas.ReforcoAbertura` (capa, 4 faces)
    nervura_do_bloco: object = None                          # CT.3: `aberturas.ArmaduraNervura` da pior nervura da calha
    nervuras_do_bloco: list = field(default_factory=list)    # CT.6: `aberturas.TransversalDoBloco`, uma por trecho
    tiras_do_shaft: list = field(default_factory=list)       # CT.9: `tiras_do_shaft.TiraDoShaft`, a armadura de baixo delas
    cruzamentos_do_shaft: list = field(default_factory=list)  # CT.10 (D-2549): `grampos_do_shaft.Cruzamento`
    estribos_do_shaft: list = field(default_factory=list)    # CT.10: `nervurada.FaixaEstribos` da treliçada junto dos shafts
    # CT.4 (`transversais_bloco`): onde passam essas nervuras, os painéis de apoio a apoio delas e as barras
    transversais_do_bloco: list = field(default_factory=list)
    passo_transversais: float = 0.0
    paineis_transversais: list = field(default_factory=list)
    transversais: list = field(default_factory=list)         # `armacao.PosicaoLaje`, fora de `armacao`
    vazios_laje: list = field(default_factory=list)          # S.5: contornos dos shafts e furos dentro da laje
    nervurada: nv.DimensionamentoNervurada | None = None     # fatia 6: nervuras da nervurada bidirecional
    radier: bool = False                                     # SE.4b: armada como radier (`fundacoes.radier`), fora da planta de lajes
    passiva_rpus: object = None                              # VI.10e9: `passiva_rpus.Laje`, a protendida armada pelas RPUs
    faixas_pilar: list = field(default_factory=list)         # L.7c1 (D-1031): `lisa.FaixaPilar` da laje lisa maciça
    alveolar: object = None                                  # PRE.8b: `paineis_alveolares.VerificacaoLaje`, sem `armacao`
    pi: object = None                                        # PRE.23: `paineis_pi.VerificacaoPi`, sem `armacao`
    altura_alveolar: float = 0.0                             # m, painel mais capa
    gama_n: float = 1.0                                      # D-4172: γn da laje em balanço, já nos momentos
    cortante: cmc.CortanteMacica | None = None               # D-4174: 19.4.1 da maciça; None sem seção fora dos apoios

    @property
    def ok(self) -> bool:
        return self.erro is None and self.armacao is not None


@dataclass
class ProcessamentoLajes:
    pavimento_id: str
    grelha: object
    lajes: dict = field(default_factory=dict)
    avisos: list = field(default_factory=list)


def _crit(projeto, edificio, chave, pavimento=None):
    return cr.valor_efetivo(chave, getattr(projeto, "criterios", ()) or (), edificio.norma, edificio=edificio.id,
                            pavimento=pavimento).valor


def cobrimento_da_laje(edificio) -> float:
    """m: o do usuário no edifício para «laje»; senão o nominal da Tabela 7.2 pela CAA (como `cobrimento_do_pilar`)."""
    usuario = getattr(edificio, "cobrimentos_usuario", {}).get("laje")
    if usuario is not None:
        return float(usuario) / 1000.0
    from estructo.normas.durabilidade_6118 import cobrimento_nominal
    return cobrimento_nominal(edificio.caa, "laje", edificio.norma,
                              controle_rigoroso=edificio.controle_rigoroso).valor / 1000.0


def _bitolas(projeto, edificio, chave, pavimento=None) -> tuple[float, ...]:
    """Bitolas do critério de lajes restritas às disponíveis do escritório (`ferros.filtrar`, otimização item 6)."""
    from estructo.desenho import ferros
    return ferros.filtrar(tuple(float(b) for b in _crit(projeto, edificio, chave, pavimento)),
                          ferros.bitolas_disponiveis(projeto, edificio.norma))


def parametros(projeto, edificio, pavimento) -> dm.ParametrosLaje:
    return dm.ParametrosLaje(
        fck=float(edificio.fck_do_pavimento(pavimento)), cobrimento=cobrimento_da_laje(edificio),
        bitolas=_bitolas(projeto, edificio, "lajes_bitolas", pavimento.id),
        espacamento_minimo=float(_crit(projeto, edificio, "lajes_espacamento_minimo", pavimento.id)),
        negativo_de_borda=bool(_crit(projeto, edificio, "lajes_negativo_de_borda", pavimento.id)),
        fracao_continuidade=float(_crit(projeto, edificio, "lajes_negativo_continuidade_fracao", pavimento.id)),
        faixas_economia_minima=float(_crit(projeto, edificio, "lajes_faixas_economia_minima", pavimento.id)),
        faixas_largura_minima=float(_crit(projeto, edificio, "lajes_faixas_largura_minima", pavimento.id)),
        espacamentos=dm.SERIE_ESCRITORIO if str(_crit(projeto, edificio, "lajes_espacamentos", pavimento.id))
        == "Série do escritório" else (),
        bitola_minima_negativo=float(_crit(projeto, edificio, "lajes_negativo_bitola_minima", pavimento.id)),
        espacamento_minimo_phi5=float(_crit(projeto, edificio, "lajes_phi5_espacamento_minimo", pavimento.id)),
        minima_borda=1.0 if str(_crit(projeto, edificio, "lajes_negativo_borda_minima", pavimento.id)).startswith("ρmín")
        else 0.67,
        acao_local=_acao_local(projeto, edificio, pavimento),
        bitola_minima_positivo=float(_crit(projeto, edificio, "lajes_garagem_bitola_minima", pavimento.id))
        if area_de_veiculos(edificio, pavimento) else 0.0,
        positivo_espacamento=(float(_crit(projeto, edificio, "lajes_conferencia_positivo_s_min", pavimento.id)),
                              float(_crit(projeto, edificio, "lajes_conferencia_positivo_s_max", pavimento.id)))
        if bool(_crit(projeto, edificio, "lajes_positivo_espacamento_franca", pavimento.id)) else (),
        malha_dupla=float(_crit(projeto, edificio, "lajes_conferencia_casa_maquinas_as", pavimento.id))
        if pavimento.tipo == CASA_DE_MAQUINAS
        and bool(_crit(projeto, edificio, "lajes_casa_maquinas_malha_dupla", pavimento.id)) else 0.0,
        trelicada_tolerancia_ln=float(_crit(projeto, edificio, "lajes_trelicada_tolerancia_ln", pavimento.id)) / 100.0,
        materiais_kgf_tqs=bool(_crit(projeto, edificio, "lajes_materiais_kgf_tqs", pavimento.id)),   # D-2430
        camadas_tqs=bool(_crit(projeto, edificio, "lajes_altura_util_camadas_tqs", pavimento.id)),   # D-2463
        uni_minima_alma=bool(_crit(projeto, edificio, "lajes_nervurada_uni_minima_alma", pavimento.id)),     # D-2555
        nervura_minima_media=bool(_crit(projeto, edificio, "lajes_nervurada_minima_bw_medio", pavimento.id)),    # D-2617
        borda_retangular=bool(_crit(projeto, edificio, "lajes_nervurada_borda_retangular", pavimento.id)),       # D-2640
        nervuras_agrupadas_tqs=bool(_crit(projeto, edificio, "lajes_nervurada_faixas_tqs", pavimento.id)),       # D-2641
        nervura_md_min_negativo=bool(_crit(projeto, edificio, "lajes_nervurada_md_min_negativo", pavimento.id)),   # D-2642
        nervura_negativo_faixas=bool(_crit(projeto, edificio, "lajes_nervurada_negativo_faixas_tqs", pavimento.id)),     # D-2643
        linha_do_pilar_separada=bool(_crit(projeto, edificio, "lajes_nervurada_linha_do_pilar_tqs", pavimento.id)),     # D-2644
        capitel_em_faixas=bool(_crit(projeto, edificio, "lajes_nervurada_capitel_faixas_tqs", pavimento.id)),    # D-4330
        bitolas_pilar=tuple(b for b in _bitolas(projeto, edificio, "lajes_negativo_pilar_bitolas", pavimento.id)
                            if b >= float(_crit(projeto, edificio, "lajes_negativo_pilar_bitola_minima", pavimento.id)) - 1e-9),
        largura_minima_pilar=float(_crit(projeto, edificio, "lajes_negativo_pilar_largura_minima", pavimento.id)),
        negativo_percentuais=tuple(float(_crit(projeto, edificio, f"lajes_faixas_negativas_{k}", pavimento.id))
                                   for k in ("pm1", "pm2", "pc1", "pc2"))
        if bool(_crit(projeto, edificio, "lajes_faixas_negativas_tqs", pavimento.id)) else None,
        minima_md_min_tqs=bool(_crit(projeto, edificio, "lajes_minima_md_min_tqs", pavimento.id)))     # D-2463


# FR.5c1 (procedimento França 9501, D-1240): o pavimento da malha dupla (o mesmo tipo da conferência FR-LAJ-09)
CASA_DE_MAQUINAS = "Casa de Máquinas"


def area_de_veiculos(edificio, pavimento) -> bool:
    """FR.5b (D-1168, D-1169): área de circulação de veículos = pavimento Garagem ou Subsolo, ou o edifício inteiro com
    uso «Garagem e estacionamento» (hipótese; a mesma da conferência FR-LAJ-17)."""
    return pavimento.tipo in ("Garagem", "Subsolo") or getattr(edificio, "uso", "") == "Garagem e estacionamento"


def _acao_local(projeto, edificio, pavimento):
    """FR.3b2 (D-1163): os parâmetros do balancim, gancho e impacto (critérios `vigas_acao_local_*`)."""
    from estructo.vigas import acao_local as al
    return al.parametros(lambda k: _crit(projeto, edificio, k, pavimento.id))


def processar_pavimento(projeto, edificio, pavimento_id: str, ocorrencia: int = 1, proc=None,
                        lajes: list[str] | None = None) -> ProcessamentoLajes:
    """As lajes maciças da planta (ou só as de `lajes`, ids). `proc`: a grelha já resolvida
    (`vigas.processamento.resolver_grelha`), para não resolver de novo."""
    from estructo.modelo import pavimento_tipo as pt
    from estructo.pilares.dimensionamento import cobrimento_do_pilar
    from estructo.vigas import processamento as vp
    if proc is None:
        proc = vp.resolver_grelha(projeto, edificio, pavimento_id, ocorrencia)
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    res = ProcessamentoLajes(pavimento_id, proc)
    proc, avisos = ldp.com_o_portico(projeto, edificio, pavimento_id, proc)      # D-3944: no Modelo VI, os esforços do pórtico
    res.avisos += avisos
    par = parametros(projeto, edificio, pav)
    lam = float(_crit(projeto, edificio, "lajes_lambda_uma_direcao", pav.id))
    malha = float(_crit(projeto, edificio, "grelha_espacamento_macica", pav.id))
    dobra = bool(_crit(projeto, edificio, "lajes_positivo_dobra_extremo", pav.id))
    submultiplo = bool(_crit(projeto, edificio, "lajes_negativo_submultiplo_usina", pav.id))
    minimo = round(float(_crit(projeto, edificio, "lajes_negativo_comprimento_minimo", pav.id)) * 100)
    pm1 = float(_crit(projeto, edificio, "lajes_faixas_pm1", pav.id))
    pm2 = float(_crit(projeto, edificio, "lajes_faixas_pm2", pav.id))
    demais = str(_crit(projeto, edificio, "lajes_faixas_demais", pav.id))
    media_unica = bool(_crit(projeto, edificio, "lajes_faixa_unica_media_tqs", pav.id))     # D-2463
    media_piso = bool(_crit(projeto, edificio, "lajes_faixas_media_md_min_tqs", pav.id))    # D-2464
    # D-2466: só as maciças somam a torção (o TQS não grava o .WOD das plantas nervuradas e treliçadas)
    torcao = wa.TorcaoDaGrelha(proc) if bool(_crit(projeto, edificio, "lajes_wood_armer_tqs", pav.id)) else None
    bases = es.larguras_das_secoes(proc.snapshot) \
        if bool(_crit(projeto, edificio, "lajes_momento_largura_secao_tqs", pav.id)) else None        # D-2467
    dobra_viga = round(float(_crit(projeto, edificio, "lajes_negativo_dobra_viga", pav.id)) * 100)
    # maciça: a ponta do negativo dentro da laje reta (prancha 016 do escritório, D-960) ou dobrada h − 2c (TQS)
    dobra_vao = bool(_crit(projeto, edificio, "lajes_macica_negativo_dobra_no_vao", pav.id))
    trelicas = tuple(str(t) for t in _crit(projeto, edificio, "lajes_trelicas", pav.id))
    adicionais = _bitolas(projeto, edificio, "lajes_trelicada_bitolas_adicional", pav.id)
    tela = str(_crit(projeto, edificio, "lajes_trelicada_tela", pav.id))
    apoio_vigota = float(_crit(projeto, edificio, "lajes_trelicada_apoio_vigota", pav.id))
    largura_vigota = float(_crit(projeto, edificio, "lajes_trelicada_largura_vigota", pav.id))
    nervuradas = (_bitolas(projeto, edificio, "lajes_nervurada_bitolas", pav.id),
                  int(round(float(_crit(projeto, edificio, "lajes_nervurada_barras_por_nervura", pav.id)))),
                  float(_crit(projeto, edificio, "lajes_nervurada_mesa_intereixo", pav.id)),
                  str(_crit(projeto, edificio, "lajes_nervurada_tela", pav.id)),
                  str(_crit(projeto, edificio, "lajes_nervurada_estribo_ramos", pav.id)),
                  _bitolas(projeto, edificio, "lajes_nervurada_estribo_bitolas", pav.id),
                  float(_crit(projeto, edificio, "lajes_nervurada_estribo_s_min", pav.id)),
                  float(_crit(projeto, edificio, "lajes_nervurada_macico_m_neg_lim", pav.id)),
                  float(_crit(projeto, edificio, "lajes_borda_livre_retorno", pav.id)),
                  str(_crit(projeto, edificio, "lajes_nervurada_estribo_trecho", pav.id)))
    estribos_shaft = eds.Opcoes(str(_crit(projeto, edificio, "lajes_trelicada_estribo_shaft", pav.id)), *nervuradas[4:7],
                                str(_crit(projeto, edificio, "lajes_trelicada_estribo_espacamento", pav.id)),
                                str(_crit(projeto, edificio, "lajes_trelicada_estribo_arranjo", pav.id)))
    reforco = (float(_crit(projeto, edificio, "lajes_trelicada_reforco_bitola_minima", pav.id)),
               float(_crit(projeto, edificio, "lajes_trelicada_reforco_alem_da_face", pav.id)))

    def cob_viga(v):
        return float(v.cobrimento) if getattr(v, "cobrimento", None) is not None else \
            cobrimento_do_pilar(edificio, vp._SemCobrimento())

    from estructo.analitico import rampas
    juntas = rampas.juntas(edificio, pavimento_id, ocorrencia)
    livre_do_balanco = bl.fracao_do_criterio(projeto, edificio, pav)
    pilares_da_planta = functools.cache(lambda: [q[2] for q in _pilares_da_planta(edificio, pav)])
    da_laje = {}                                    # D-4172: id → (grelha, parâmetros) com o γn da laje em balanço
    recortadas = _macicas_recortadas(pav, ocorrencia, cob_viga, par.cobrimento, juntas)
    do_pi = None                                    # {id da laje: verificação dos painéis π}, uma vez por pavimento
    protendidas: list = []
    for laje in sorted(pav.lajes, key=lambda x: x.nome):
        if lajes is not None and laje.id not in lajes:
            continue
        lp = LajeProcessada(laje.id, laje.nome, faixas_editadas=[dict(f) for f in laje.faixas_editadas])
        res.lajes[laje.id] = lp
        if _e_radier(edificio, pav, laje, ocorrencia):
            lp.radier = True
            lp.avisos.append("radier: a armadura sai no detalhe do radier, nas fundações")
        sob_rpus = pavplus.fracao_sob_rpus(pav, pt.ler(laje, pav.id, ocorrencia)) if pav.rpus else 0.0
        protendida = sob_rpus > pavplus.FRACAO_PROTENDIDA
        if protendida and laje.tipo != "Treliçada":             # D-2919: armá-la sem a protensão, como laje comum, seria errado
            lp.erro = f"{laje.nome}: laje protendida sem a armadura passiva das RPUs"          # sai no fim (VI.10e9), depois das de concreto armado
            protendidas.append((lp, laje))
            continue
        if laje.tipo == "Treliçada":
            if protendida:                                       # a vigota de fábrica tem a armadura dela de qualquer modo
                lp.avisos.append(f"laje treliçada protendida (RPUs em {round(100 * sob_rpus)} % da área): a armadura das vigotas foi "
                                 "calculada sem a protensão; confira")
            _trelicada(lp, laje, edificio, pav, ocorrencia, proc, par, malha, cob_viga, lam, trelicas, adicionais,
                       dobra, submultiplo, minimo, dobra_viga, (pm1, pm2, demais), tela, reforco, apoio_vigota,
                       largura_vigota=largura_vigota, estribos=estribos_shaft, projeto=projeto)
            continue
        if laje.tipo == "Nervurada":
            _nervurada(lp, laje, edificio, pav, ocorrencia, proc, par, malha, cob_viga, lam, dobra, submultiplo,
                       minimo, dobra_viga, (pm1, pm2, demais), nervuradas)
            continue
        if laje.tipo == ALVEOLAR:
            _alveolar(lp, edificio, pav.id, pt.ler(laje, pav.id, ocorrencia), ocorrencia)
            continue
        if laje.tipo == LAJE_PI:
            if do_pi is None:
                do_pi = _paineis_pi(projeto, edificio, pav.id, ocorrencia)
            _de_paineis_pi(lp, do_pi, pt.ler(laje, pav.id, ocorrencia))
            continue
        if laje.tipo != "Maciça" or laje.nervura is not None:
            lp.erro = f"laje {laje.tipo.lower()} fica para a L.10"
            continue
        try:
            # L.10n7b (D-507): o lado sem viga nenhuma é borda livre (20.2), como na lisa nervurada (D-504)
            lida = pt.ler(laje, pav.id, ocorrencia)
            lp.gama_n = _gama_n_do_balanco(lp, lida, pav, pilares_da_planta, livre_do_balanco)
            proc_l = bl.com_gama_n(proc, lp.gama_n)
            par_l = replace(par, gama_n=lp.gama_n) if lp.gama_n > 1.0 else par
            da_laje[laje.id] = proc_l, par_l
            como_armar = dict(negativo_submultiplo=submultiplo, negativo_minimo_cm=minimo, negativo_dobra_viga_cm=dobra_viga,
                              negativo_dobra_no_vao=dobra_vao,
                              negativo_borda_fracao=float(_crit(projeto, edificio, "lajes_negativo_borda_fracao", pav.id)),
                              negativo_borda_ancoragem=bool(_crit(projeto, edificio, "lajes_negativo_continuidade_ancoragem",
                                                                  pav.id)))
            if laje.id in recortadas:                                     # VI.10e5 (D-2914)
                def media(mom, painel, capiteis=tuple(_retangulos_dos_capiteis(lida))):
                    _medias(mom, painel, par_l, media_piso, media_unica, capiteis)
                _macica_recortada(lp, lida, edificio, pav, ocorrencia, recortadas, juntas, par_l, cob_viga,
                                  lambda painel: es.momentos(proc_l, painel, malha, pm1, pm2, demais, torcao, bases), media,
                                  malha=malha, lambda_lim=lam, dobra_extremo=dobra, como_armar=como_armar, retorno_h=nervuradas[8])
                lp.avisos += lp.dimensionamento.avisos + lp.armacao.avisos
                continue
            lp.painel = _painel(edificio, pav, ocorrencia, par_l, lida, cob_viga, lam, cobrimento_borda=par_l.cobrimento,
                                  furos=_furos_da_macica(edificio, pav, lida, ocorrencia), furo_na_viga=True,
                                  juntas=_juntas_da_laje(juntas, laje.id))
            lp.momentos = es.momentos(proc_l, lp.painel, malha, pm1, pm2, demais, torcao, bases)
            # L.7c6 (D-1142): o pico junto do furo vai para o reforço, não para a camada inteira
            from estructo.lajes import furos as fu
            lp.avisos += fu.tirar_pico_do_furo(
                lp.momentos, lp.painel, float(_crit(projeto, edificio, "lajes_furo_zona_pico", pav.id)),
                float(_crit(projeto, edificio, "lajes_furo_reforco_alem_da_face", pav.id)), pm1, pm2, demais)
            _medias(lp.momentos, lp.painel, par_l, media_piso, media_unica, [*lp.painel.furos, *_retangulos_dos_capiteis(lida)])
            lp.dimensionamento = dm.dimensionar(lp.painel, lp.momentos, par_l)
            lp.armacao = am.armar(lp.dimensionamento, dobra_extremo=dobra, **como_armar)
            # L.10n7b (D-507): U e 2 barras de canto na borda livre (20.2, figura 20.1)
            lp.armacao.avisos += am.armar_borda_livre(lp.armacao, nervuradas[8], par_l.fck)
            # L.7c1 (D-1031): laje lisa maciça, negativo sobre os pilares internos sem viga
            internos = ls.pilares_internos(edificio, pav, lp.painel)
            if internos:
                lp.faixas_pilar = ls.faixas_sobre_pilares(
                    proc_l, lp.painel, internos, par_l, malha, submultiplo, minimo,
                    _bitolas(projeto, edificio, "lajes_negativo_pilar_bitolas", pav.id),
                    float(_crit(projeto, edificio, "lajes_negativo_pilar_largura_minima", pav.id)),
                    float(_crit(projeto, edificio, "lajes_negativo_continuidade_fracao", pav.id)),
                    bool(_crit(projeto, edificio, "lajes_negativo_continuidade_ancoragem", pav.id)),
                    float(_crit(projeto, edificio, "lajes_negativo_pilar_bitola_minima", pav.id)),
                    # D-2462: o pilar dentro do capitel da maciça, com a altura dele (D-2460)
                    tuple((c, float(getattr(lida, "espessura_capitel", 0.0) or 0.0))
                          for c in (getattr(lida, "capiteis_macica", None) or ()) if len(c) >= 3), torcao, bases)
                lp.dimensionamento.camadas += [f.camada for f in lp.faixas_pilar]
                novas = ls.posicoes(lp.faixas_pilar)
                # D-1031 item 8: as bordas sem continuidade da laje lisa também em faixas
                for lado, ap in lp.painel.apoios.items():
                    if ap.vizinha_id or ap.livre or lp.dimensionamento.camada(dm.NEGATIVA_BORDA, lado) is None:
                        continue
                    bordas = ls.faixas_de_borda(
                        proc_l, lp.painel, lado, internos, par_l, malha,
                        float(_crit(projeto, edificio, "lajes_faixas_largura_minima", pav.id)),
                        float(_crit(projeto, edificio, "lajes_negativo_borda_fracao", pav.id)),
                        bool(_crit(projeto, edificio, "lajes_negativo_continuidade_ancoragem", pav.id)),
                        dobra_viga, submultiplo, minimo, torcao, bases)
                    if not bordas:
                        continue
                    velha = lp.dimensionamento.camada(dm.NEGATIVA_BORDA, lado)
                    lp.dimensionamento.camadas.remove(velha)
                    lp.armacao.posicoes = [p for p in lp.armacao.posicoes
                                           if not (p.papel == dm.NEGATIVA_BORDA and p.faixas
                                                   and p.faixas[0].chave == lado)]
                    lp.faixas_pilar += [f for f, _p in bordas]
                    lp.dimensionamento.camadas += [f.camada for f, _p in bordas]
                    novas += [p for _f, p in bordas]
                for k, p in enumerate(lp.armacao.posicoes, start=1):
                    p.marca = k
                for pos in novas:
                    pos.marca = len(lp.armacao.posicoes) + 1
                    lp.armacao.posicoes.append(pos)
                lp.avisos += [a for f in lp.faixas_pilar for a in f.avisos]
        except es.SemBarras as erro:
            lp.erro = _porque_sem_barras(edificio, pav, lida, ocorrencia) or str(erro)
            continue
        except (pn.ErroPainel, ValueError) as erro:
            lp.erro = str(erro)
            continue
        lp.avisos += lp.dimensionamento.avisos + lp.armacao.avisos
    from estructo.modelo import desnivel_do_nivel
    separa = bool(_crit(projeto, edificio, "lajes_desnivel_negativo_separado", pav.id))
    _continuidades(res, par, submultiplo, minimo,
                   float(_crit(projeto, edificio, "lajes_negativo_continuidade_fracao", pav.id)), dobra_vao,
                   bool(_crit(projeto, edificio, "lajes_negativo_continuidade_ancoragem", pav.id)),
                   {la.id: desnivel_do_nivel(pav, getattr(la, "nivel_auxiliar", 0)) + float(la.rebaixo or 0.0)
                    for la in pav.lajes},
                   float(_crit(projeto, edificio, "lajes_desnivel_negativo_minimo", pav.id)) if separa else None,
                   dobra_viga, {v.id: (float(v.h), desnivel_do_nivel(pav, getattr(v, "nivel_auxiliar", 0))
                                       + float(getattr(v, "dfs", 0.0) or 0.0)) for v in pav.vigas},
                   fap.Percentuais(*par.negativo_percentuais) if par.negativo_percentuais is not None else None,
                   juntas)
    from estructo.lajes import transversais_bloco as tb
    tb.negativas(res, par, {"negativo_submultiplo": submultiplo, "negativo_minimo_cm": minimo,
                            "negativo_dobra_viga_cm": dobra_viga, "negativo_dobra_no_vao": False},
                 float(_crit(projeto, edificio, "lajes_negativo_continuidade_fracao", pav.id)))
    _pelas_faixas(res, malha)
    _furos(res, par, float(_crit(projeto, edificio, "lajes_furo_reforco_alem_da_face", pav.id)), nervuradas[8],
           bool(_crit(projeto, edificio, "lajes_furo_faces_borda_livre", pav.id)), dobra_viga)
    _balancos_da_trelicada(res, par, submultiplo, minimo,
                           float(_crit(projeto, edificio, "lajes_negativo_continuidade_fracao", pav.id)), ocorrencia, edificio, pav)
    _shafts_da_trelicada(res, par, tela, reforco, dobra_viga)
    apoiados = bool(_crit(projeto, edificio, "lajes_canto_armadura", pav.id))
    volvente = bool(_crit(projeto, edificio, "lajes_volvente_cortina", pav.id))
    if apoiados or volvente:
        _cantos(res, par, float(_crit(projeto, edificio, "lajes_canto_fracao_as", pav.id)),
                float(_crit(projeto, edificio, "lajes_canto_extensao", pav.id)),
                _bitolas(projeto, edificio, "lajes_bitolas", pav.id), dobra_viga, dobra_vao, submultiplo, minimo,
                apoiados=apoiados,
                volvente=(edificio, pav, float(_crit(projeto, edificio, "lajes_volvente_cortina_fracao_as", pav.id)),
                          float(_crit(projeto, edificio, "lajes_volvente_cortina_extensao", pav.id)))
                if volvente else None)
    for laje in pav.lajes:
        lp = res.lajes.get(laje.id)
        if laje.id in da_laje and lp is not None and lp.erro is None and lp.armacao is not None and not lp.radier:
            _cortante_da_macica(lp, pt.ler(laje, pav.id, ocorrencia), pav, *da_laje[laje.id], pilares_da_planta())
    for lp in res.lajes.values():
        if lp.partes and lp.erro is None:            # D-2914: o momento negativo onde os lados e a continuidade não chegam
            try:
                proc_l, par_l = da_laje[lp.laje_id]
                novos = mr.negativos_internos(lp, es.negativos_nos_pontos(proc_l, lp.laje_id, torcao, bases), par_l, malha, dobra_viga, [
                    q for q in res.lajes.values() if q is not lp and q.armacao is not None])
            except ValueError as erro:               # o momento não cabe na laje com armadura simples: não sai incompleta
                lp.erro, lp.armacao, lp.partes = f"{lp.nome}: negativo interno: {erro}", None, []
                continue
            lp.armacao.avisos += novos
            lp.avisos += novos
    if bool(_crit(projeto, edificio, "puncao_colapso_barras", pav.id)):
        _colapso(res, projeto, edificio, pav, res.grelha, _bitolas(projeto, edificio, "puncao_colapso_bitolas", pav.id),
                 int(round(float(_crit(projeto, edificio, "puncao_colapso_max_barras", pav.id)))))
    if protendidas:
        _passiva_das_rpus(projeto, edificio, pav, ocorrencia, proc, protendidas, par, cob_viga, lam, nervuradas, dobra, dobra_viga, submultiplo)
    forma = str(_crit(projeto, edificio, "lajes_nervurada_estribo_forma", pav.id))      # D-2547: só muda o desenho e o comprimento
    for lp in res.lajes.values():
        nd = lp.nervurada
        estribos = [] if nd is None else [e for ns in nd.nervuras.values() for n in ns for e in n.estribos] + [
            fe.estribo for fe in nd.faixas_estribos]
        for e in (*estribos, *(fe.estribo for fe in lp.estribos_do_shaft)):
            e.forma = forma
    return res


def _passiva_das_rpus(projeto, edificio, pav, ocorrencia, proc, protendidas, par, cob_viga, lam, nervuradas, dobra, dobra_viga, submultiplo) -> None:
    """VI.10e9 (D-3100): as protendidas saem com a passiva de cada RPU em barras de laje (`lajes.passiva_rpus`)."""
    from estructo.lajes import passiva_rpus as prp
    opcoes = prp.Opcoes(
        bitolas_nervura=nervuradas[0], barras_por_nervura=nervuradas[1],
        bitolas_pilar=_bitolas(projeto, edificio, "lajes_negativo_pilar_bitolas", pav.id), dobra_extremo=dobra, dobra_viga=dobra_viga,
        submultiplo=submultiplo, fracao_continuidade=float(_crit(projeto, edificio, "lajes_negativo_continuidade_fracao", pav.id)),
        retorno_h=nervuradas[8])
    prp.armar_no_pavimento(projeto, edificio, pav, ocorrencia, proc, protendidas, par, opcoes, cob_viga, _pilares_da_planta(edificio, pav),
                           lambda lida: _furos_da_macica(edificio, pav, lida, ocorrencia, pela_area=True), lam)


def _medias(mom, painel, par, piso_md_min: bool, unica: bool, retangulos) -> None:
    """As médias das faixas positivas como o TQS, nos momentos `mom` do `painel` (`retangulos`: furos e capitéis)."""
    if piso_md_min:
        # D-2464: cada linha da grelha entra na média com pelo menos o Md,mín, como o TQS
        piso = dm.md_minimo(painel.h, par)
        for d, g in list(mom.agrupamentos.items()):
            mom.agrupamentos[d] = fx.agrupar(g.faixas, g.pm1, g.pm2, g.regra_demais, piso)
    if unica:
        # D-2463: a direção com todas as faixas até Mlim vira uma faixa só com M̄, como o TQS
        # (D-2465: média dentro de cada faixa entre as bordas dos furos e dos capitéis)
        for d, g in mom.agrupamentos.items():
            g.media_na_unica(tuple((r[1], r[3]) if d == "x" else (r[0], r[2]) for r in retangulos))
            if g.unica and g.faixas:
                mom.positivo[d] = min(mom.positivo[d], g.md_zona_max)


def _juntas_da_laje(juntas, laje_id: str) -> frozenset:
    """Os ids das lajes que se juntam à laje sem viga (`rampas.juntas`)."""
    return frozenset(i for par in juntas if laje_id in par for i in par if i != laje_id)


def _negativo_proprio(pav, ocorrencia: int, par, lida, apoio):
    """D-2919: a vizinha protendida não sai armada na planta; na viga comum, a laje leva o negativo dela ancorado na viga, com o momento
    dela na grelha e o comprimento do de continuidade, em vez dele. Sem viga entre as duas, ou com o negativo de borda desligado, o apoio
    não muda (o lado sai com aviso)."""
    from estructo.modelo import pavimento_tipo as pt
    if not (pav.rpus and par.negativo_de_borda and apoio.vizinha_id and apoio.viga_id):
        return apoio
    viz = next((la for la in pav.lajes if la.id == apoio.vizinha_id), None)
    if viz is None or viz.tipo == "Treliçada":
        return apoio
    viz = pt.ler(viz, pav.id, ocorrencia)
    if pavplus.fracao_sob_rpus(pav, viz) <= pavplus.FRACAO_PROTENDIDA:
        return apoio
    lx = max(min(max(q[k] for q in la.contorno) - min(q[k] for q in la.contorno) for k in (0, 1)) for la in (lida, viz))
    return dataclasses.replace(apoio, vizinha_id="", vizinha="", alem_minimo=par.fracao_continuidade * lx)


def _painel(edificio, pav, ocorrencia: int, par, lida, *args, **kw):
    """O painel da laje (`painel.painel`), com o negativo próprio nos lados da vizinha protendida."""
    p = pn.painel(edificio, pav, lida, *args, **kw)
    return dataclasses.replace(p, apoios={lado: _negativo_proprio(pav, ocorrencia, par, lida, a) for lado, a in p.apoios.items()})


def _macicas_recortadas(pav, ocorrencia: int, cob_viga, cobrimento: float, juntas) -> dict:
    """D-2914: {id: laje lida na ocorrência} das maciças que não cabem no painel retangular (contorno recortado ou inclinado,
    lado em parte sobre viga, junta da rampa com o patamar em parte do lado)."""
    from estructo.modelo import pavimento_tipo as pt
    saida = {}
    for laje in pav.lajes:
        if pn._tipo(laje) != "Maciça":
            continue
        lida = pt.ler(laje, pav.id, ocorrencia)
        try:
            pn.painel(None, pav, lida, cob_viga, cobrimento_borda=cobrimento, furos=[], juntas=_juntas_da_laje(juntas, laje.id))
        except pn.ErroContorno:
            saida[laje.id] = lida
        except (pn.ErroPainel, ValueError):
            continue
    return saida


def _macica_recortada(lp, lida, edificio, pav, ocorrencia, recortadas, juntas, par, cob_viga, ler, media, **como) -> None:
    """VI.10e5 (D-2914): a maciça de contorno recortado, por tiras e trechos de lado (`lajes.macica_recortada`)."""
    from estructo.geometria import poligonos as pg
    if lp.radier:
        raise pn.ErroPainel(f"{lp.nome}: contorno recortado: a armadura sai só no detalhe do radier")
    if _furos_da_macica(edificio, pav, lida, ocorrencia):
        raise pn.ErroPainel(f"{lp.nome}: furo em laje de contorno recortado fica para depois (D-2914)")
    pilares = _pilares_da_planta(edificio, pav)
    c = mr.contorno(pav, lida, cob_viga, par.cobrimento, pilares, mr.lados_comuns(pav, lida, recortadas), juntas,
                    lambda apoio: _negativo_proprio(pav, ocorrencia, par, lida, apoio))
    caixa = mr.painel_da_laje(lida, c, como["lambda_lim"])
    internos = [p.nome for p in ls.pilares_internos(edificio, pav, caixa) if pg.ponto_no_poligono(p.centro, c.pts) == pg.DENTRO]
    if internos:
        raise pn.ErroPainel(f"{lp.nome}: pilar sem viga dentro da laje de contorno recortado ({', '.join(internos)}) fica para depois (D-2914)")
    try:
        mr.armar(lp, lida, c, par, ler, media, **como)
    except (pn.ErroPainel, ValueError):
        lp.armacao, lp.partes = None, []             # recusada no meio (momento que não cabe): nada pela metade
        raise
    if lp.faixas_editadas:
        lp.avisos.append("faixas de esforços editadas não valem na laje de contorno recortado (D-2914)")


def _porque_sem_barras(edificio, pav, lida, ocorrencia: int) -> str | None:
    """VI.10e6 (D-2919): o motivo de a laje não ter barra na grelha do pavimento. O patamar que só os lances da escada sustentam fica
    fora da grelha (D-1428); a laje de nível auxiliar está na grelha desse nível, que este processamento não lê."""
    from estructo.analitico import escadas, rampas
    nivel = getattr(lida, "nivel_auxiliar", 0)
    if not nivel:
        return None
    if lida.id in escadas.patamares_soltos(edificio, pav.id, ocorrencia):
        return (f"{lida.nome}: patamar de escada sem viga, pilar nem laje que o apoie no nível auxiliar {nivel}: só os lances o "
                "sustentam. Ele fica fora da grelha e a armadura sai no detalhe da escada, junto com os lances, no «Gerar detalhamento»")
    if rampas.nivel_na_grelha(lida, rampas.grupo(edificio, pav.id, ocorrencia)):
        return (f"{lida.nome}: laje no nível auxiliar {nivel}, fora da grelha do nível do pavimento, a única que a armadura das lajes lê: "
                "a armadura dela não é calculada")
    return None


def _alveolar(lp, edificio, pav_id: str, lida, ocorrencia: int) -> None:
    """PRE.8b: o painel vem armado da fábrica; aqui só se verifica a sobrecarga dele na tabela do fabricante."""
    from estructo.lajes import paineis_alveolares as lpa
    from estructo.modelo.pecas_alveolares import texto_da_falta
    v = lp.alveolar = lpa.verificar(edificio, pav_id, lida, ocorrencia)
    lp.altura_alveolar = lida.espessura
    p = v.pior
    motivo = v.motivo or (p.motivo if p is not None else "sem painéis")
    if motivo:
        lp.erro = f"{lp.nome}: laje alveolar NÃO VERIFICADA: {motivo}"
    elif not p.ok:
        lp.erro = f"{lp.nome}: painel alveolar não atende a tabela do fabricante: {texto_da_falta(p)}"


def _paineis_pi(projeto, edificio, pav_id: str, ocorrencia: int) -> dict:
    from estructo.lajes import paineis_pi as lpi
    return lpi.verificar(edificio, pav_id, ocorrencia, tuple(getattr(projeto, "criterios", ()) or ()))


def _de_paineis_pi(lp, verificadas: dict, lida) -> None:
    """PRE.23: a armadura é a da peça de fábrica, a mesma em todas as lajes em que ela entra."""
    from estructo.lajes import paineis_pi as lpi
    v = lp.pi = verificadas.get(lp.laje_id) or lpi.VerificacaoPi()
    lp.altura_alveolar = lida.espessura
    p = v.pior
    if p is None or p.motivo:
        lp.erro = f"{lp.nome}: laje π NÃO VERIFICADA: {p.motivo if p is not None else 'sem painéis'}"
    elif not p.ok:
        lp.erro = f"{lp.nome}: painel π {p.peca.nome} não atende: {p.peca.texto_da_falta}"
    lp.avisos += [f"{x.nome}: contraflecha de {x.contraflecha * 100:.1f} cm na fôrma".replace(".", ",") for x in v.pecas if x.contraflecha > 0.0]


def _e_radier(edificio, pav, laje, ocorrencia: int) -> bool:
    """SE.4: laje sobre base elástica com pilar nascendo nela, detalhada como radier nas fundações (`fundacoes.radier`), fora da planta de lajes."""
    from estructo.analitico import pilares_nascendo as pn
    from estructo.fundacoes import kv_nspt
    from estructo.geometria import poligonos as pg
    if not kv_nspt.no_solo(laje):
        return False
    contorno = [tuple(q[:2]) for q in laje.contorno]
    centros = (pn.centro_da_base(edificio, p) for p in pn.nascendo_na_planta(edificio, pav.id, ocorrencia, ("Laje",)))
    return any(c is not None and pg.ponto_no_poligono(c, contorno) != pg.FORA for c in centros)


def _furos_da_macica(edificio, pav, lida, ocorrencia, pela_area: bool = False) -> list:
    """L.7c4 (D-508): os furos da laje maciça e as aberturas do pavimento hospedadas nela (contornos, m). `pela_area`: também
    a abertura sem a laje gravada que cai nela, como a malha da unidirecional a acha (D-2558)."""
    from estructo.geometria import poligonos as pg
    from estructo.modelo import pavimento_tipo as pt
    furos = [list(f) for f in lida.furos if len(f) >= 3]
    for a in getattr(pav, "aberturas", ()):
        if a.laje_id == lida.id or pela_area:
            c = pt.ler(a, pav.id, ocorrencia).contorno
            if len(c) >= 3 and (not pela_area or pg.area_comum(c, lida.contorno) > 1e-6):
                furos.append(list(c))
    return furos


def _furos(res, par, alem_da_face: float, retorno_h: float = 2.0, faces_borda: bool = True,
           dobra_viga_cm: int = 15) -> None:
    """L.7c4 (D-508): nas lajes maciças com furo, as barras que o atravessam (desta laje e das vizinhas, o negativo de
    continuidade) são cortadas nele e repostas por reforço dos dois lados (`lajes.furos`)."""
    from estructo.lajes import furos as fu
    validas = [lp for lp in res.lajes.values() if lp.erro is None and lp.armacao is not None and lp.painel is not None
               and lp.trelicada is None and lp.nervurada is None]
    for lp in validas:
        if not lp.painel.furos:
            continue
        r = fu.armar(lp, par.cobrimento, par.fck, par.fyk, alem_da_face,
                     outras=[o for o in validas if o is not lp], retorno_h=retorno_h,
                     faces_borda=faces_borda, dobra_viga_cm=dobra_viga_cm)
        lp.avisos += r.avisos
    # D-2558: na unidirecional os positivos já param no furo; o negativo que chega até ele é cortado e reposto como na maciça
    capas = [lp for lp in res.lajes.values() if lp.erro is None and lp.armacao is not None and lp.nervurada is not None]
    for lp in capas:
        for furo in lp.painel.furos:
            cortadas: dict = {}
            for alvo in capas:
                de_cima = [p for p in alvo.armacao.posicoes if p.papel in (dm.NEGATIVA_BORDA, dm.NEGATIVA_CONTINUIDADE)]
                novas, c, avisos = fu.interromper(de_cima, alvo.painel, furo, par.cobrimento, lp.painel, dobra_viga_cm,
                                                    ponta_solta=True)
                if not c:
                    continue
                alvo.armacao.posicoes = fu.remarcar(
                    [p for p in alvo.armacao.posicoes if all(p is not q for q in de_cima)] + novas)
                lp.avisos += avisos
                for k, v in c.items():
                    cortadas.setdefault(k, []).extend(v)
            if cortadas:
                reforcos, avisos = fu.reforcar(cortadas, lp.painel, furo, par.cobrimento, par.fck, par.fyk, alem_da_face,
                                                 dobra_viga_cm=dobra_viga_cm)
                lp.armacao.posicoes = fu.remarcar(lp.armacao.posicoes + reforcos)
                lp.avisos += avisos


def _balancos_da_trelicada(res, par, submultiplo: bool, minimo: int, fracao: float, ocorrencia, edificio, pav) -> None:
    """D-2735: o negativo das vigotas que o furo deixa em balanço (`trelicada.balancos_no_furo`), da viga até a borda do furo. No apoio em
    que as vigotas da vizinha correm na outra direção não havia negativo nenhum (D-448: a vigota inteira pode trabalhar articulada; a
    cortada, não); nos outros, o que havia tinha o aço, mas parava antes do fim do balanço."""
    from types import SimpleNamespace
    from estructo.modelo import pavimento_tipo as pt
    por_id = {la.id: la for la in pav.lajes}
    for lp in sorted(res.lajes.values(), key=lambda x: x.nome):
        if lp.trelicada is None or lp.armacao is None or lp.erro is not None or not lp.cubetas:
            continue
        d, k = lp.trelicada.direcao, 0 if lp.trelicada.direcao == "x" else 1
        shafts = _furos_da_macica(edificio, pav, pt.ler(por_id[lp.laje_id], pav.id, ocorrencia), ocorrencia)
        pontas = tl.pontas_nos_furos(lp.cubetas, d, shafts)
        lp.avisos += tl.balancos_no_recorte(lp.contorno_recortado, lp.painel, d, pontas)
        for lado, linhas in tl.balancos_no_furo(lp.momentos, lp.painel, d, pontas).items():
            ap, vao = lp.painel.apoios[lado], max(v for _f, v in linhas)
            lb = res.lajes.get(ap.vizinha_id) if ap.vizinha_id else None
            # a posição pode ter também as barras iguais do lado oposto: vale a faixa deste
            achada = next(((p, f) for q, la in ((lp, lado), (lb, pn.oposto(lado))) if q is not None and q.armacao is not None
                           for p in q.armacao.posicoes if p.papel in (dm.NEGATIVA_BORDA, dm.NEGATIVA_CONTINUIDADE)
                           and p.direcao == d for f in p.faixas if f.chave == la), None)
            if achada is not None:
                pos = dataclasses.replace(achada[0], trechos=list(achada[0].trechos), faixas=[dataclasses.replace(achada[1])])
            elif lb is None or lb.painel is None:
                lp.avisos.append(f"{lado}: vigota em balanço de {_br2(vao)} m até o furo sem o negativo "
                                 + ("(a vizinha não foi detalhada)" if ap.vizinha_id else "(o negativo de borda está desligado)"))
                continue
            else:
                try:
                    cam = tl.negativo(lp.painel, lado, d, max(f.m for f, _v in linhas), lp.trelicada.secao, par, borda=False,
                                      papel=dm.NEGATIVA_CONTINUIDADE, faixas=[
                                          (f.m, f.largura, tl.largura_comprimida(lp.cubetas, d, f.coord, f.largura)) for f, _v in linhas])
                except tl.ErroTrelicada as erro:
                    lp.erro = (f"vigota cortada pelo furo fica em balanço de {_br2(vao)} m: {erro}; aumente a altura, apoie a borda do "
                               "furo numa viga ou use faixa maciça ao lado dele")
                    for la, outra in lp.painel.apoios.items():        # o negativo comum com a vizinha estava guardado nesta laje
                        viz = res.lajes.get(outra.vizinha_id) if outra.vizinha_id else None
                        if viz is not None and any(c.papel == dm.NEGATIVA_CONTINUIDADE and c.lado == la for c in lp.dimensionamento.camadas):
                            viz.avisos.append(f"{pn.oposto(la)}: continuidade com {lp.nome} sem o negativo ({lp.nome} recusada)")
                    break
                lp.dimensionamento.camadas.append(cam)
                lp.avisos += [f"{cam.papel} {lado}: {a}" for a in cam.avisos]
                pos = am.armar_continuidade(lp.painel, lado, lb.painel, cam, par.cobrimento, submultiplo, minimo, fracao,
                                            dobra_no_vao=False)
            f, inicio = pos.faixas[0], lado in ("x0", "y0")
            face = lp.painel.faces(d)[0 if inicio else 1]
            # 5 mm além do cobrimento: a barra que acaba no próprio limite contaria como cortada pelo furo, e o reforço a repunha
            fim = face + (vao - par.cobrimento - 0.005) * (1 if inicio else -1)
            i = max((0, -1), key=lambda j: f.eixo[j][k] * (1 if inicio else -1))        # a ponta dentro desta laje
            falta = (fim - f.eixo[i][k]) * (1 if inicio else -1)
            if achada is not None and falta <= 0.01:
                continue
            pontos = [list(p) for p in f.eixo]
            pontos[i][k] = fim
            f.eixo = [tuple(p) for p in pontos]
            pos.trechos[1] += round(falta * 100)
            nv.restringir_as_faixas(pos, [SimpleNamespace(coord=q.coord, faixa=q.largura) for q, _v in linhas])
            pos.marca = len(lp.armacao.posicoes) + 1
            lp.armacao.posicoes.append(pos)


def _shafts_da_trelicada(res, par, tela: str, reforco: tuple, dobra_viga: int) -> None:
    """D-2545: os negativos que atravessam os shafts das treliçadas, delas e das vizinhas, cortados e repostos."""
    from estructo.aplicacoes.trelicada_desenho import TELAS
    from estructo.lajes import aberturas as ab
    from estructo.lajes import tiras_do_shaft as ts
    phi_t, s_t, _kg = TELAS.get(tela, TELAS["Q61"])
    alvos = [lp for lp in res.lajes.values() if lp.erro is None and lp.armacao is not None and lp.painel is not None]
    for lp in alvos:
        for v in (lp.vazios_laje if lp.trelicada is not None else ()):
            lp.avisos += ab.cortar_negativos(lp, v, alvos, par, dobra_viga, ab.area_tela(phi_t, s_t), *reforco)
        lp.avisos += ts.repor_em_cima(lp.tiras_do_shaft, lp.reforcos_aberturas, ab.area_tela(phi_t, s_t), reforco[0])


def _br2(v: float) -> str:
    return f"{v:.2f}".replace(".", ",")


def _colapso(res, projeto, edificio, pav, proc, bitolas, max_barras: int = 0) -> None:
    """L.7c3 (D-495 item 4, D-496): nos pilares internos da laje lisa maciça com o negativo sobre o pilar (L.7c1), a
    punção (`puncao.do_modelo`) diz o As,ccp que falta além da positiva que cruza (19.5.4); as barras de baixo
    adicionais completam só essa falta (`lajes.colapso`)."""
    from estructo.lajes import colapso as cl
    from estructo.puncao import do_modelo as pdm
    from estructo.puncao import do_portico as dp
    do_portico = pdm.esforcos_do_portico(projeto, edificio, pav, [
        p for p in edificio.pilares if any(p.nome == f.pilar and f.camada.papel == dm.NEGATIVA_PILAR
                                           for lp in res.lajes.values() for f in lp.faixas_pilar)])
    das_etapas = dp.das_etapas_na_planta(projeto, edificio, pav.id)
    for lp in res.lajes.values():
        if lp.erro is not None or lp.armacao is None:
            continue
        nomes = sorted({f.pilar for f in lp.faixas_pilar if f.camada.papel == dm.NEGATIVA_PILAR})
        novas, sols = [], []
        for nome in nomes:
            pilar = next((p for p in edificio.pilares if p.nome == nome), None)
            if pilar is None:
                continue
            try:
                pp = pdm.puncao_do_pilar(projeto, edificio, pav.id, pilar, proc, lajes=res, do_portico=do_portico, das_etapas=das_etapas)
            except pdm.ErroPuncao:
                continue
            if pp.laje_id != lp.laje_id:
                continue
            col, lj = pp.resultado.colapso, pp.entrada.laje
            if col is None or not col.verificado or col.ok or lj.pos_x is None or lj.pos_y is None:
                continue
            verticais = [n for (face, n, _phi), (vert, _l) in zip(col.barras, col.faces) if vert]
            horizontais = [n for (face, n, _phi), (vert, _l) in zip(col.barras, col.faces) if not vert]
            caixa = pdm._caixa(pdm.secao_do_pilar(edificio, pav, pilar)[0])
            bx, by = caixa[1] - caixa[0], caixa[3] - caixa[2]
            sol = cl.barras_contra_colapso(
                col.as_nec - col.as_det, bx, by, len(verticais), len(horizontais),
                (max(verticais, default=0), lj.pos_x.phi), (max(horizontais, default=0), lj.pos_y.phi),
                (lj.dx + lj.dy) / 200.0, lj.fck, bitolas, max_por_direcao=max_barras)
            if sol is None:
                lp.avisos.append(f"{nome}: as barras contra colapso progressivo não cabem na largura do pilar "
                                 f"(faltam {_br2(col.as_nec - col.as_det)} cm² de As,ccp; 19.5.4, D-496)")
                continue
            sols.append((nome, sol, caixa))
            lp.avisos.append(f"{nome}: barras de baixo contra colapso progressivo (19.5.4, D-496): {sol.texto}, para "
                             f"os {_br2(col.as_nec - col.as_det)} cm² de As,ccp que a positiva não dá")
        # D-496 item 6: na mesma bitola, o maior comprimento para todos (uma posição só; diferença de 1 a 2 cm)
        cmax = {}
        for _n, sol, _c in sols:
            cmax[sol.bitola] = max(cmax.get(sol.bitola, 0), sol.cx, sol.cy)
        p = lp.painel
        for nome, sol, caixa in sols:
            sol = dataclasses.replace(sol, cx=cmax[sol.bitola], cy=cmax[sol.bitola])
            novas += cl.posicoes(sol, nome, caixa, (p.faces("x")[0], p.faces("x")[1], p.faces("y")[0],
                                                    p.faces("y")[1]))
        for pos in novas:
            pos.marca = len(lp.armacao.posicoes) + 1
            lp.armacao.posicoes.append(pos)


def _nervuras_do_bloco(lp, forma, altura, dv, proc, par, dobras: dict, paineis, estribos=None, shafts=(), antes=lambda: None) -> None:
    """CT.3 (D-2541), CT.4 (D-2543) e CT.6 (D-2544): armadura de cada nervura transversal que os blocos com calha
    formam e as barras de baixo delas; as de cima dependem das vizinhas e saem no fim do pavimento
    (`transversais_bloco.negativas`). `antes`: os estribos das outras peças junto dos shafts, que passam os cruzamentos a estas (D-2549)."""
    from estructo.lajes import aberturas as ab
    from estructo.lajes import transversais_bloco as tb
    from estructo.modelo import enchimentos as en
    lp.transversais_do_bloco = tb.coordenadas(lp.cubetas, dv, forma.calha)
    lp.passo_transversais = forma.comprimento + 2 * forma.calha
    lp.paineis_transversais = paineis
    dt = "y" if dv == "x" else "x"
    f0, f1 = lp.painel.faces(dt)
    armadas = ab.armar_transversais_do_bloco(proc, lp.laje_id, forma, dv, altura, par,
                                             tb.trechos(lp, dt, 2 * forma.calha), f1 - f0,
                                             max(en.base_da_vigota(forma) - par.cobrimento, 0.0))
    lp.nervura_do_bloco, lp.nervuras_do_bloco = armadas or (lp.nervura_do_bloco, lp.nervuras_do_bloco)
    antes()
    if armadas is None:
        if lp.transversais_do_bloco:
            lp.trelicada.avisos.append("nervuras transversais dos blocos fora da grelha: saem sem armadura (ligue as nervuras "
                                       "de travamento da treliçada nos critérios da grelha)")
        return
    if estribos is not None:
        eds.das_transversais(lp, proc, par, estribos, shafts, tl.JUNTO_DO_SHAFT * lp.passo_transversais)
    for n in lp.nervuras_do_bloco:
        lp.trelicada.avisos += [f"{dv} = {n.coord:.2f} m: {t}" for t in n.armadura.avisos]
    lp.transversais = tb.positivas(lp, par, dobras)
    lp.trelicada.avisos += am.avisos_corte_dobra(lp.transversais)


def _da_vigota_pre_moldada(edificio, par: dm.ParametrosLaje) -> dm.ParametrosLaje:
    """PRE.8e (D-3310): no edifício pré-moldado, o cobrimento da peça na vigota e o menor fck entre ela e a capa; as mínimas, pelo maior."""
    from estructo.modelo import pre_moldado as pm
    if not pm.e_pre_moldado(edificio):
        return par
    fcks = (par.fck, float(edificio.pre_moldado.laje.fck))
    return dataclasses.replace(par, fck=min(fcks), fck_minimas=max(fcks), cobrimento_vigota=pm.cobrimento_da_peca(edificio, "laje") / 1000.0)


def _encostadas_no_lado_sem_viga(pav, laje, ocorrencia, painel) -> list[str]:
    """D-3312: avisos das lajes que encostam num lado sem viga: a treliçada é calculada solta ali e não as apoia."""
    from shapely.geometry import Polygon, box

    from estructo.modelo import pavimento_tipo as pt
    faixas = [box(*{"x0": (painel.x0 - 0.05, painel.y0, painel.x0, painel.y1), "x1": (painel.x1, painel.y0, painel.x1 + 0.05, painel.y1),
                    "y0": (painel.x0, painel.y0 - 0.05, painel.x1, painel.y0), "y1": (painel.x0, painel.y1, painel.x1, painel.y1 + 0.05)}[lado])
              for lado, apoio in painel.apoios.items() if apoio.livre]
    avisos = []
    for outra in pav.lajes if faixas else ():
        contorno = pt.ler(outra, pav.id, ocorrencia).contorno if outra.id != laje.id else ()
        if len(contorno) > 2 and any(Polygon(contorno).buffer(0).intersection(f).area > 0.05 * 0.05 for f in faixas):
            avisos.append(f"encosta na {outra.nome} sem viga entre elas: a borda foi calculada solta; ponha uma viga ou confira a ligação à mão")
    return avisos


def _trelicada(lp, laje, edificio, pav, ocorrencia, proc, par, malha, cob_viga, lam, trelicas, adicionais, dobra,
               submultiplo, minimo, dobra_viga, agrupamento, tela: str = "Q61",
               reforco: tuple = (12.5, 0.50), apoio: float = 0.0, largura_vigota: float | None = None, estribos=None,
               projeto=None) -> None:
    """Fatia 5 (22/11/2026): vigotas (`lajes.trelicada`) e os negativos da capa pelo motor da maciça."""
    from estructo.modelo import enchimentos as en
    from estructo.modelo import pavimento_tipo as pt
    lida = pt.ler(laje, pav.id, ocorrencia)
    par = _da_vigota_pre_moldada(edificio, par)
    try:
        dv = "y" if lida.nervura is not None and round(lida.nervura.angulo / 90.0) % 2 == 1 else "x"
        subs = None
        if pn.retangular(lida.contorno) or lida.furos:
            # TR.4c (D-1440): o lado sobre várias vigas em seguida, com o pilar entre elas, é apoio (OBRA-9 L202)
            # D-2735: o furo desenhado na laje segue o caminho da abertura da planta (`vazios`, `ab.cortar_negativos`)
            lp.painel = _painel(edificio, pav, ocorrencia, par, dataclasses.replace(lida, furos=[]) if lida.furos else lida, cob_viga, lam,
                                  cobrimento_borda=par.cobrimento, pilares=[poli for _i, _n, poli in _pilares_da_planta(edificio, pav)])
            soltos = [lado for lado in lp.painel.lados_da_direcao(dv) if lp.painel.apoios[lado].livre]
            if soltos:                    # D-3312: só o lado paralelo às vigotas pode ficar sem viga
                raise pn.ErroPainel(f"{laje.nome}: as vigotas terminam no lado {' e no '.join(soltos)} sem viga embaixo: ponha uma viga "
                                    "nesse lado ou mude a direção das vigotas")
        else:
            # TR.2 (D-1392): contorno com degraus; a laje se divide em retângulos ao longo das vigotas. TR.2b (D-1397):
            # o lado inclinado (chanfro) vira degraus, um por vigota, depois que as vigotas estão posicionadas
            lido = rc.contorno_com_chanfros(lida.contorno)
            if lido is None:
                raise pn.ErroPainel(f"{laje.nome}: contorno da treliçada degenerado (TR.2)")
            pts, chanfros = lido
            if chanfros:
                chanfros = rc.chanfros_com_pilares(chanfros, _pilares_da_planta(edificio, pav))
            lp.painel = rc.painel_da_caixa(pav, lida, pts, cob_viga, lam)
            subs = []
        continuas = sum(1 for lado in lp.painel.lados_da_direcao(dv) if lp.painel.apoios[lado].vizinha_id)
        lp.cubetas = en.cubetas_da_laje(lida)
        outra = "y" if dv == "x" else "x"
        posicoes = tl.vigotas_dos_enchimentos(lp.cubetas, dv, lp.painel.faces(outra),
                                              en.base_da_vigota(lida.nervura.forma),
                                              largura_vigota) if lp.cubetas else None
        bases = tl.larguras_das_linhas(proc.snapshot, laje.id, dv, tl.larguras_das_vigotas(
            posicoes, tl.secao_da_vigota(lida.nervura, lp.painel, dv, continuas).intereixo)) if posicoes else None    # D-2545
        lp.momentos = es.momentos(proc, lp.painel, malha, *agrupamento, bases=bases, bases_em_cima=False)
        shafts = _furos_da_macica(edificio, pav, lida, ocorrencia)
        if posicoes and largura_vigota:
            lp.momentos.tiras = [t["tira"] for t in tl.tiras_dos_shafts(
                lp.cubetas, dv, shafts, largura_vigota)]
        trechos, avisos_trechos = None, []
        if posicoes:
            # S.5 (22/11/2026): vigotas cortadas pelos shafts apoiam nas nervuras transversais das faces (P.14f)
            vigas, pilares, aberturas = en.obstaculos_da_planta(edificio, pav.id)
            nervuras = en.nervuras_das_aberturas_da_laje(lida, vigas, pilares, aberturas)
            trechos, avisos_trechos = tl.trechos_das_vigotas(lp.painel, dv, posicoes,
                                                             [*[f for f in lida.furos if len(f) >= 3], *aberturas],
                                                             nervuras, apoio)
            lp.nervuras_aberturas = nervuras
            vazios = [list(v) for v in (*[f for f in lida.furos if len(f) >= 3], *aberturas)
                      if _no_painel(v, lp.painel)]
            lp.vazios_laje = vazios
        if subs is not None:
            # TR.2 (D-1392): cada vigota com o vão do retângulo dela; as de fora da laje saem
            coords = posicoes or sorted({f.coord for f in lp.momentos.faixas.get(dv, [])})
            if chanfros:
                pts = rc.escalonar(pts, dv, coords)
                if pts is None:
                    raise pn.ErroPainel(f"{laje.nome}: o chanfro da treliçada não vira degraus (TR.2b)")
            subs = [rc.painel_do_retangulo(pav, lida, r, dv, cob_viga, lam, lp.painel.lx,
                                           exige=("x0", "x1") if dv == "x" else ("y0", "y1"), chanfros=chanfros)
                    for r in rc.retangulos(pts, dv)]
            lp.contorno_recortado = pts
            intereixo = tl.secao_da_vigota(lida.nervura, lp.painel, dv, continuas).intereixo
            do_contorno = rc.trechos_do_contorno(subs, dv, coords, apoio, intereixo, chanfros)
            trechos = rc.cruzar_trechos(do_contorno, trechos or {})
            dentro = [c for c in coords if round(c, 4) in trechos and trechos[round(c, 4)]]
            if not dentro:
                raise pn.ErroPainel(f"{laje.nome}: nenhuma vigota dentro do contorno (TR.2)")
        if subs is None:
            lp.trelicada = tl.dimensionar(lp.painel, lp.momentos, lida.nervura, par, proc, trelicas, adicionais,
                                          continuas, posicoes, trechos, apoio=apoio, cubetas=lp.cubetas, shafts=shafts)
        else:
            lp.trelicada = _trelicada_recortada(lp, lida, subs, dv, dentro, trechos, proc, par, malha, agrupamento,
                                                trelicas, adicionais, continuas, apoio, shafts)
        lp.trelicada.avisos += avisos_trechos
        lp.dimensionamento = dm.DimensionamentoLaje(lp.painel, lp.momentos, par, list(lp.trelicada.negativos))
        if subs is None:                          # na recortada, os lados do painel são os da caixa, não os da laje
            lp.trelicada.avisos += _encostadas_no_lado_sem_viga(pav, laje, ocorrencia, lp.painel)
        if par.cobrimento_vigota is not None and projeto is not None:
            from estructo.lajes import vigota_montagem as vm
            lp.trelicada.montagem = vm.verificar(projeto, edificio, pav, lp, lida.nervura)
            lp.trelicada.avisos += lp.trelicada.montagem.avisos
        lp.armacao = am.armar(lp.dimensionamento, dobra_extremo=dobra, negativo_submultiplo=submultiplo,
                              negativo_minimo_cm=minimo, negativo_dobra_viga_cm=dobra_viga,
                              negativo_dobra_no_vao=False)
        if subs is not None and par.negativo_de_borda:
            # TR.2 (D-1392): um negativo de borda por trecho de apoio, com o momento na face das linhas dele (D-1390)
            for sp, lado in rc.segmentos_de_apoio(pav, lida, subs, dv, cob_viga, lam, lp.painel.lx, chanfros):
                mom = es.momentos(proc, sp, malha, *agrupamento)
                m_face, faixas_face = tl.negativo_na_face(mom, lado, lp.cubetas, dv)
                cam = tl.negativo(sp, lado, dv, m_face, lp.trelicada.secao, par, borda=True, faixas=faixas_face)
                lp.trelicada.negativos.append(cam)
                lp.trelicada.avisos += [f"{cam.papel} {lado} ({sp.apoios[lado].viga}): {a}" for a in cam.avisos]
                parte = am.armar(dm.DimensionamentoLaje(sp, mom, par, [cam]), dobra_extremo=dobra,
                                 negativo_submultiplo=submultiplo, negativo_minimo_cm=minimo,
                                 negativo_dobra_viga_cm=dobra_viga, negativo_dobra_no_vao=False)
                _so_no_trecho(parte.posicoes)
                _juntar_posicoes(lp.armacao, parte.posicoes)
            # TR.2b (D-1397): um negativo de borda por chanfro, com o momento na face do degrau mais solicitado
            for sg, lado, degraus, (ca, cb) in rc.segmentos_de_chanfro(pav, lida, subs, dv, cob_viga, lam,
                                                                       lp.painel.lx, chanfros):
                pior = None
                for sp in degraus:
                    m_face, faixas_face = tl.negativo_na_face(es.momentos(proc, sp, malha, *agrupamento), lado,
                                                              lp.cubetas, dv)
                    if pior is None or abs(m_face) > abs(pior[0]):
                        pior = (m_face, faixas_face)
                mom = es.momentos(proc, sg, malha, *agrupamento)
                cam = tl.negativo(sg, lado, dv, pior[0], lp.trelicada.secao, par, borda=True, faixas=pior[1])
                lp.trelicada.negativos.append(cam)
                lp.trelicada.avisos += [f"{cam.papel} {lado} ({sg.apoios[lado].viga}): {a}" for a in cam.avisos]
                parte = am.armar(dm.DimensionamentoLaje(sg, mom, par, [cam]), dobra_extremo=dobra,
                                 negativo_submultiplo=submultiplo, negativo_minimo_cm=minimo,
                                 negativo_dobra_viga_cm=dobra_viga, negativo_dobra_no_vao=False)
                _so_no_trecho(parte.posicoes)
                # pedido do Eng. Rodrigo (09/12/2026): a barra perpendicular ao chanfro
                u_ap = (sg.x0 if lado == "x0" else sg.x1) if dv == "x" else (sg.y0 if lado == "y0" else sg.y1)
                for pos in parte.posicoes:
                    for f in pos.faixas:
                        rc.girar_para_o_chanfro(f, ca, cb, lado, dv, u_ap, pos.espacamento)
                _juntar_posicoes(lp.armacao, parte.posicoes)
        def estribar_junto_dos_shafts():
            # as nervuras por último: levam também os grampos dos cruzamentos (D-2549)
            from estructo.lajes import tiras_do_shaft as ts
            if not posicoes:
                return
            alcance = tl.JUNTO_DO_SHAFT * lp.trelicada.secao.intereixo
            transversais = eds.transversais_do_shaft(lp, proc, par, estribos, shafts, alcance)
            eds.das_vigotas(lp, proc, par, estribos, shafts, alcance, transversais)
            eds.das_tiras(lp, proc, par, estribos, transversais)
            eds.das_nervuras(lp, proc, par, estribos)
            for a in lp.nervuras_armadas:
                lp.trelicada.avisos += a.avisos
            lp.trelicada.avisos += ts.avisos(lp.tiras_do_shaft)
        if posicoes:
            # S.5 (pedido de 22/11/2026): armadura das nervuras transversais e reforço das aberturas na capa (D-447)
            from estructo.aplicacoes.trelicada_desenho import TELAS
            from estructo.lajes import aberturas as ab
            alcance = tl.JUNTO_DO_SHAFT * lp.trelicada.secao.intereixo
            lp.nervuras_armadas = ab.armar_nervuras(lp, proc, par, en.base_da_vigota(lida.nervura.forma),
                                                    estribos.onde == eds.TUDO, estribos.como_tqs)
            phi_t, s_t, _kg = TELAS.get(tela, TELAS["Q61"])
            for v in vazios:
                lp.reforcos_aberturas += ab.reforcar_abertura(v, lp.painel, ab.area_tela(phi_t, s_t), par.fck,
                                                              par.cobrimento, par.fyk, bitola_min=reforco[0],
                                                              alem_da_face=reforco[1])
            lp.reforcos_aberturas = ab.juntar_reforcos_nas_nervuras(lp.nervuras_armadas, lp.reforcos_aberturas)
            lp.trelicada.avisos += eds.macicos_sem_peca(lp, proc, par, shafts, alcance)
            if largura_vigota:
                from estructo.lajes import tiras_do_shaft as ts
                lp.tiras_do_shaft = ts.armar(proc, subs or [lp.painel], dv, lp.cubetas, shafts, par, largura_vigota,
                                             estribos.onde != eds.SO_AVISO, estribos.como_tqs)
        if lida.nervura.forma.calha > 0:
            paineis = [lp.painel]
            if subs is not None:                # recortada: a nervura vai de apoio a apoio na transversal
                paineis = [rc.painel_do_retangulo(pav, lida, r, outra, cob_viga, lam, lp.painel.lx, exige=(),
                                                  chanfros=chanfros)
                           for r in rc.retangulos(lp.contorno_recortado, outra)]
            _nervuras_do_bloco(lp, lida.nervura.forma, lida.espessura, dv, proc, par,
                              {"dobra_extremo": dobra, "negativo_submultiplo": submultiplo,
                               "negativo_minimo_cm": minimo, "negativo_dobra_viga_cm": dobra_viga,
                               "negativo_dobra_no_vao": False}, paineis, estribos, shafts, estribar_junto_dos_shafts)
        else:
            estribar_junto_dos_shafts()
        if estribos is not None and estribos.simples:
            lp.trelicada.avisos += eds.avisos_de_cruzamento(lp, par)
    except es.SemBarras as erro:
        lp.erro = _porque_sem_barras(edificio, pav, lida, ocorrencia) or str(erro)
        return
    except (pn.ErroPainel, ValueError) as erro:
        lp.erro = str(erro)
        return
    lp.avisos += lp.trelicada.avisos + lp.armacao.avisos


def _trelicada_recortada(lp, lida, subs, dv, coords, trechos, proc, par, malha, agrupamento, trelicas, adicionais,
                         continuas, apoio: float = 0.0, shafts=()) -> tl.DimensionamentoTrelicada:
    """TR.2 (D-1392): cada retângulo da laje recortada é dimensionado como uma laje retangular (as vigotas dele, o
    agrupamento %M1/%M2 só das linhas dele: a vigota curta não leva o momento da comprida, como no TQS, OBRA-3 VT309C
    sem adicional e VT309A com 2 ø 8); os tipos saem da laje inteira. Os negativos ficam para os trechos de apoio."""
    sec = tl.secao_da_vigota(lida.nervura, lp.painel, dv, continuas)
    tr = tl.escolher_trelica(trelicas, lida.nervura.forma.altura)
    res = tl.DimensionamentoTrelicada(lp.painel, dv, sec, tr)
    for sp in subs:
        cs = [c for c in coords if any(p is sp for p in rc.retangulos_da_vigota(subs, dv, c))]
        if not cs:
            continue
        u0, u1 = sp.eixos(dv)                          # na laje em U a linha tem uma vigota em cada perna: aqui, só a deste retângulo
        aqui = {round(c, 4): [t for t in trechos[round(c, 4)] if u0 < (t[0] + t[1]) / 2 < u1] for c in cs}
        vizinhas = _vizinhas_de_outro_retangulo(cs, coords, trechos)
        bases = tl.larguras_das_linhas(proc.snapshot, lp.laje_id, dv, tl.larguras_das_vigotas(cs, sec.intereixo, vizinhas))
        mom = es.momentos(proc, sp, malha, *agrupamento, bases=bases, bases_em_cima=False)
        parte = tl.dimensionar(sp, mom, lida.nervura, par, proc, trelicas, adicionais, continuas, cs,
                               aqui, negativos_de_borda=False, apoio=apoio,
                               cubetas=lp.cubetas, vizinhas=vizinhas, shafts=shafts)
        res.vigotas += parte.vigotas
        res.avisos += [a for a in parte.avisos if a not in res.avisos]
    res.vigotas.sort(key=lambda v: (v.coord, (v.trecho or (0,))[0]))
    res.tipos = tl.tipos(lp.painel, dv, res.vigotas, tr, apoio)
    return res


def _vizinhas_de_outro_retangulo(cs, coords, trechos, fracao: float = 0.5) -> list:
    """TR.5d (D-1455): as vigotas de outros retângulos da recortada (`coords` fora de `cs`) que correm ao lado de alguma
    de `cs`: a sobreposição ao longo do vão (`trechos`, {c: [(início, fim, …)]}) é de pelo menos `fracao` da mais curta
    das duas (hipótese D-1455). Entram só como vizinhas na largura de cada vigota (`trelicada.larguras_das_vigotas`):
    na OBRA-9 Superior L210 a justaposta da borda do 1.º retângulo (−0,078, 32,43–37,39 m) tem a vizinha a 11,7 cm, no
    2.º (0,039, 32,63–37,39 m), e levava meio intereixo (24,5 cm) desse lado."""
    def faixa(c):
        return [(min(t[0], t[1]), max(t[0], t[1])) for t in trechos.get(round(c, 4)) or []]

    def comprimento(ts):
        return sum(b - a for a, b in ts)

    def sobreposicao(ta, tb):
        return sum(max(0.0, min(a1, b1) - max(a0, b0)) for a0, a1 in ta for b0, b1 in tb)

    dentro = {round(c, 4) for c in cs}
    saida = []
    for c2 in coords:
        if round(c2, 4) in dentro:
            continue
        t2 = faixa(c2)
        for c in cs:
            t = faixa(c)
            curta = min(comprimento(t), comprimento(t2))
            if curta > 1e-9 and sobreposicao(t, t2) >= fracao * curta - 1e-9:
                saida.append(c2)
                break
    return saida


def _so_no_trecho(posicoes) -> None:
    """TR.2b: a faixa do negativo de um trecho de apoio da recortada (ou de um chanfro) é desenhada só na largura do
    trecho, não de face a face da laje inteira (a planta negativa da OBRA-10 L205 tinha 7 linhas de 22,57 m)."""
    for p in posicoes:
        for f in p.faixas:
            f.parcial = True


def _juntar_posicoes(arm, novas) -> None:
    """As `novas` posições na armação `arm`: iguais (face, bitola, espaçamento, trechos, papel) dividem a marca, como
    em `armacao.armar`; as outras ganham a marca seguinte."""
    for p in novas:
        igual = next((q for q in arm.posicoes if (q.face, q.bitola, q.espacamento, q.trechos, q.papel)
                      == (p.face, p.bitola, p.espacamento, p.trechos, p.papel)), None)
        if igual is not None:
            igual.faixas += p.faixas
        else:
            p.marca = len(arm.posicoes) + 1
            arm.posicoes.append(p)


def _pilares_da_planta(edificio, pav) -> list:
    """TR.2b (D-1397): [(id, nome, polígono)] das seções dos pilares que cortam a planta `pav`."""
    from estructo.puncao import do_modelo as pdm
    saida = []
    for p in sorted(edificio.pilares, key=lambda x: x.nome):
        sec = pdm.secao_do_pilar(edificio, pav, p)
        if sec is not None:
            saida.append((p.id, p.nome, [tuple(q) for q in sec[0]]))
    return saida


def _pilares_sem_viga(edificio, pav, laje) -> list:
    """L.10n4 (D-503): (nome, polígono) dos pilares que apoiam a planta dentro de um capitel da laje e sem viga
    chegando (laje lisa nervurada: o capitel sobre o pilar)."""
    from estructo.geometria import poligonos as pg
    from estructo.puncao import do_modelo as pdm
    caps = [c for c in (getattr(laje.nervura, "capiteis", None) or ()) if len(c) >= 3]
    if not caps:
        return []
    saida = []
    for p in sorted(edificio.pilares, key=lambda x: x.nome):
        sec = pdm.secao_do_pilar(edificio, pav, p)
        if sec is None:
            continue
        c = pg.centroide(sec[0])
        if any(pg.ponto_no_poligono(c, cap) != pg.FORA for cap in caps) and not pdm.vigas_no_pilar(pav, sec[0]):
            saida.append((p.nome, [tuple(q) for q in sec[0]]))
    return saida


def _nervurada(lp, laje, edificio, pav, ocorrencia, proc, par, malha, cob_viga, lam, dobra, submultiplo, minimo,
               dobra_viga, agrupamento, nervuradas) -> None:
    """Fatia 6 (22/11/2026, D-500): nervurada bidirecional com cubetas: nervuras das duas direções
    (`lajes.nervurada`), positivos por nervura e negativos na capa pelo motor da maciça."""
    from estructo.modelo import enchimentos as en
    from estructo.modelo import pavimento_tipo as pt
    lida = pt.ler(laje, pav.id, ocorrencia)
    n = lida.nervura
    if n is None or not n.vazios:
        lp.erro = "nervurada sem as cubetas distribuídas (Lajes › Enchimentos)"
        return
    try:
        # L.10n5 (D-504): laje lisa nervurada (com capitel) pode ter borda livre, sem viga de contorno
        uni = n.forma.tipo != "bidirecional"
        furos = _furos_da_macica(edificio, pav, lida, ocorrencia, pela_area=True)

        def painel_com(rets):
            return _painel(edificio, pav, ocorrencia, par, lida, cob_viga, lam,
                             cobrimento_borda=par.cobrimento if getattr(n, "capiteis", None) else None, furos=rets,
                             furo_na_viga=True)
        lp.painel = painel_com(furos or None) if uni else _painel_da_bidirecional(lp, painel_com, furos)
        lp.momentos = es.momentos(proc, lp.painel, malha, *agrupamento)
        trechos = _trechos_uni(lp, lida, proc) if uni and (furos or getattr(n, "capiteis", None)) else None
        if uni and furos and trechos is None:
            raise ValueError(f"{lp.nome}: nervurada unidirecional com furo fora dos casos lidos no TQS (retangular, longe "
                             "da primeira e da última peça de cada fileira; D-2556)")
        continuas = {d: sum(1 for lado in lp.painel.lados_da_direcao(d) if lp.painel.apoios[lado].vizinha_id)
                     for d in ("x", "y")}

        vazados = [v for v in (*lida.furos, *(a.contorno for a in getattr(pav, "aberturas", ())))
                   if len(v) >= 3 and _toca_o_painel(v, lp.painel)]

        def largura_borda(d: str, coord: float, largura: float, intereixo: float) -> float:
            """D-2612: só a nervura com V > VRd1 pergunta, por isso a planta é lida aqui dentro."""
            return nv.largura_macica_na_borda(n, lp.painel, d, coord, en.obstaculos_da_planta(edificio, pav.id)[0], vazados,
                                              largura, intereixo)
        contornos_vigas: list = []

        def borda_macica(d: str, coord: float, no_furo: bool):
            """D-2640: na faixa que o furo interrompe, a largura é a dos trechos dos dois lados dele."""
            if not contornos_vigas:
                contornos_vigas.append(en.obstaculos_da_planta(edificio, pav.id)[0])
            return nv.faixa_da_borda(n, lp.painel, d, coord, contornos_vigas[0], () if no_furo else vazados)
        lp.cubetas = en.cubetas_da_laje(lida)
        do_furo = _furos_da_bidirecional(lp, n, proc, furos) if furos and not uni else None
        lp.nervurada = nv.dimensionar(lp.painel, lp.momentos, n, par, proc, continuas, nervuradas[0], nervuradas[1],
                                      *nervuradas[4:8], estribo_trecho=nervuradas[9], largura_borda=largura_borda, aberturas=vazados,
                                      pilares=_pilares_sem_viga(edificio, pav, laje),
                                      larguras_faixas=_larguras_das_faixas_uni(lp, lida, proc) if uni else None,
                                      trechos=trechos, furos=do_furo,
                                      borda_macica=borda_macica if par.borda_retangular and not uni else None)
        lado = max(s.intereixo for s in lp.nervurada.secoes.values())
        lp.nervurada.mesa = uni or lado > nervuradas[2] + 1e-9       # D-2552: na unidirecional a capa sempre com tela
        if lp.nervurada.mesa and nervuradas[3] == "Nenhuma":
            lp.nervurada.avisos.append(("capa da nervurada unidirecional" if uni else
                                        f"cubeta acima de {nervuradas[2] * 100:g} cm")
                                       + " pede armadura de mesa na capa e o critério da tela está em «Nenhuma»")
        elif lp.nervurada.mesa:
            # 19h14: a mesa dimensionada à flexão com a carga da laje; a tela sugerida é a menor quadrada que atende
            q = sum(float(c.valor) for c in (getattr(lida, "cargas", None) or []) if hasattr(c, "valor"))
            hf = min(s.hf for s in lp.nervurada.secoes.values())
            as_nerv = max(x.arranjo.area for x in lp.nervurada.nervuras[lp.nervurada.ordem[0]] if not x.faixa) / lado \
                if uni else None
            lp.nervurada.mesa_dim = nv.dimensionar_mesa(lado, hf, q, par.fck, nervuradas[3], as_nerv)
            lp.nervurada.avisos += lp.nervurada.mesa_dim.avisos
            if getattr(lida, "cargas_lineares", None):
                lp.nervurada.avisos.append("parede sobre a laje: a carga linear não entra na mesa (D-500 item 11); "
                                           "conferir a mesa sob a parede")
        lp.dimensionamento = dm.DimensionamentoLaje(lp.painel, lp.momentos, par, list(lp.nervurada.negativos))
        lp.armacao = am.armar(lp.dimensionamento, dobra_extremo=dobra, negativo_submultiplo=submultiplo,
                              negativo_minimo_cm=minimo, negativo_dobra_viga_cm=dobra_viga,
                              negativo_dobra_no_vao=False)
        if uni:                                        # D-2552: no lado paralelo às nervuras, só nas faixas maciças
            transversal = lp.nervurada.ordem[1]
            for p in lp.armacao.posicoes:
                if p.direcao == transversal:
                    nv.restringir_as_faixas(p, lp.nervurada.faixas_no_apoio(p.faixas[0].chave))
            _capiteis_na_borda(lp, par, dobra_extremo=dobra, negativo_submultiplo=submultiplo, negativo_minimo_cm=minimo,
                               negativo_dobra_viga_cm=dobra_viga, negativo_dobra_no_vao=False)
        # os positivos por nervura primeiro (N1, N2...), depois os negativos
        positivos = nv.armar_positivos(lp.nervurada, par.cobrimento, dobra)
        # fatia 8 (D-502): complementares e negativos das regiões maciças
        positivos += nv.armar_regioes(lp.nervurada, par.cobrimento, nervuradas[8], par.fck)
        lp.armacao.posicoes = positivos + lp.armacao.posicoes
        for i, p in enumerate(lp.armacao.posicoes, start=1):
            p.marca = i
        lp.armacao.avisos += am.avisos_corte_dobra(positivos)
    except es.SemBarras as erro:
        lp.erro = _porque_sem_barras(edificio, pav, lida, ocorrencia) or str(erro)
        return
    except (pn.ErroPainel, ValueError) as erro:
        lp.erro = str(erro)
        if lp.painel is not None and any(a.livre for a in lp.painel.apoios.values()) and "aumente a altura" in lp.erro:
            lp.erro += " ou faça uma faixa maciça na borda livre (Lajes › Capitéis; L.10n5, D-504)"
        return
    lp.avisos += lp.nervurada.avisos + lp.armacao.avisos


def _painel_da_bidirecional(lp, painel_com, furos: list):
    """D-2616: o painel da nervurada bidirecional com os furos que as barras de cima desviam. O furo que não é retângulo entra pela
    caixa dele; o que fica a menos de 5 cm da viga ou sai da laje fica fora do painel, com aviso: as nervuras param nele, mas a
    barra de cima não é cortada."""
    from estructo.lajes import macicos_bi as mb
    lp.painel = painel_com([])
    rets = []
    for c in furos:
        x0, x1, y0, y1 = mb.caixa(c)
        ret = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        try:
            painel_com([ret])
        except pn.ErroPainel:
            lp.avisos.append(f"furo em x = {_br2((x0 + x1) / 2)} e y = {_br2((y0 + y1) / 2)} m a menos de 5 cm da viga ou fora da laje: as "
                             "barras de cima não são cortadas nele; conferir (D-2616)")
        else:
            rets.append(ret)
    return painel_com(rets) if rets else lp.painel


def _furos_da_bidirecional(lp, nervura, proc, furos: list):
    """D-2616: o que os furos mudam nas nervuras e as tiras maciças em volta deles, lidos na grelha."""
    from estructo.lajes import macicos_bi as mb
    from estructo.lajes import trechos_uni as tu
    p = lp.painel
    saida = mb.ler(tu.ler(proc, p), furos, [(x0, x1, y0, y1) for x0, y0, x1, y1 in nv.caixas_das_cubetas(nervura)],
                   tu.B_MINIMA,
                   [mb.caixa(c) for c in (getattr(nervura, "capiteis", None) or ()) if len(c) >= 3],
                   {d: tuple(None if p.apoios[f"{k}{i}"].livre else p.faces(k)[i] for i in (0, 1))      # D-2733
                    for d, k in (("y", "x"), ("x", "y"))})
    for c in saida.fora:
        x0, x1, y0, y1 = mb.caixa(c)
        lp.avisos.append(f"furo em x = {_br2((x0 + x1) / 2)} e y = {_br2((y0 + y1) / 2)} m sem nervura inteira ou faixa maciça nos quatro "
                         "lados: calculado com o concreto que há em volta, sem caso conferido (D-2616)")
    for t in saida.perdidas:
        if max(t.md, t.md_neg) > nv.MD_NEG_DESPREZIVEL:
            raise ValueError(f"{lp.nome}: concreto junto do furo em {'y' if t.direcao == 'x' else 'x'} = {_br2(t.coord)} m sem barra que "
                             "leve o momento dele (contorno do furo reentrante; D-2616)")
    for t, q in saida.finas:
        if t.md_neg > nv.MD_NEG_DESPREZIVEL:
            lp.avisos.append(f"tira de {t.b * 100:.0f} cm junto do furo em {'y' if t.direcao == 'x' else 'x'} = {_br2(t.coord)} m com tração "
                             f"em cima (Md = {_br2(t.md_neg)} kN·m), sem barra: conferir a linha em {_br2(q.coord)} m (D-2616)")
    return saida


def _trechos_uni(lp, lida, proc) -> list | None:
    """D-2558: os trechos da malha da unidirecional com furo ou capitel; None quando a malha não é a lida no TQS (D-2556,
    D-2557). Tira do negativo de cada apoio as linhas do capitel: ele tem o negativo dele."""
    from estructo.analitico import cargas as cg
    from estructo.lajes import trechos_uni as tu
    snap = proc.snapshot
    barras = [b for b in snap.barras if b.tipo == "grelha_laje" and b.origem[0].elemento_id == lp.laje_id]
    if not cg.nervurada_uni_tqs(snap, lida, barras):
        return None
    caixas = [nv.caixa_ate_as_cubetas(lida.nervura, nv.caixa_do_capitel(c), lp.painel)
              for c in (getattr(lida.nervura, "capiteis", None) or ()) if len(c) >= 3]
    trechos = tu.ler(proc, lp.painel, caixas)
    tu.juntar_tiras(trechos)
    for lado in lp.painel.apoios:
        d, k = lado[0], int(lado[1])
        eixo = lp.painel.eixos(d)[k]
        no_capitel = {t.coord for t in trechos if t.capitel is not None and t.direcao == d
                      and abs((t.u0, t.u1)[k] - eixo) <= lp.painel.apoios[lado].b / 2 + tu.PERTO_DO_APOIO}
        fora = [f for f in lp.momentos.faixas.get(lado, []) if f.coord not in no_capitel]
        lp.momentos.negativo[lado] = max((f.m for f in fora), default=0.0)
    return trechos


def _larguras_das_faixas_uni(lp, lida, proc) -> dict:
    """D-2552: {coordenada: largura} das faixas maciças das pontas da nervurada unidirecional na grelha; vazio quando a
    malha montada não é a do TQS (D-2550), em que as transversais são só linhas da capa."""
    from estructo.analitico import cargas as cg
    snap = proc.snapshot
    barras = [b for b in snap.barras if b.tipo == "grelha_laje" and b.origem[0].elemento_id == lp.laje_id]
    if not cg.nervurada_uni_tqs(snap, lida, barras):
        return {}
    formas = {s.id: s.forma for s in snap.secoes}
    larguras = es.larguras_das_secoes(snap)
    return {es._alinhamento(snap, b, d, lp.painel): larguras[b.id] for b in barras
            if formas[b.secao_id] != "T_nervura" and b.id in larguras and (d := es._direcao(b)) is not None}


def _negativo_nas_faixas(lp, lado, lb, lado_b, d, par, existente: float = 0.0):
    """(camada, faixas maciças) do negativo de continuidade nas faixas das duas unidirecionais do apoio (D-2552); None
    se nenhuma tem faixa na direção `d` ou se o negativo existente basta."""
    com = [(q, la, q.nervurada.faixas_no_apoio(la)) for q, la in ((lp, lado), (lb, lado_b)) if q.nervurada is not None]
    com = [c for c in com if c[2]]
    if not com:
        return None
    fina = min((q for q, _la, _f in com), key=lambda q: q.painel.h)
    m = max(q.momentos.negativo.get(la, 0.0) for q, la, _f in com)
    cam = nv.negativo_das_faixas(fina.painel, lado, d, None, par, borda=False, existente=existente, m=m)
    if cam.as_necessaria <= 1e-9:
        return None
    faixas: list = []
    for _q, _la, fs in com:            # as das duas lajes no mesmo alinhamento são uma só
        faixas += [f for f in fs if all(abs(f.coord - g.coord) > (f.faixa + g.faixa) / 2 for g in faixas)]
    return cam, faixas


def _uni_com_bi(lp, lb, d) -> bool:
    """Unidirecional e bidirecional de mesma altura, as duas com nervuras na direção `d` do negativo?"""
    na, nb = lp.nervurada, lb.nervurada
    return (na is not None and nb is not None and na.unidirecional != nb.unidirecional and d in na.secoes and d in nb.secoes
            and abs(na.secoes[d].h - nb.secoes[d].h) < 1e-3)


def _negativo_uni_com_bi(lp, lado, lb, lado_b, d, par):
    """D-2730: cada laje com a seção, o momento, a altura útil e a mínima dela, como o TQS; a barra que cruza a viga leva o maior."""
    camadas = []
    for q, la in ((lp, lado), (lb, lado_b)):
        sec = q.nervurada.secoes[d].como_vigota()
        camadas.append(tl.negativo(q.painel, la, d, q.momentos.negativo.get(la, 0.0), sec, par, borda=False,
                                   papel=dm.NEGATIVA_CONTINUIDADE))
    cam = max(camadas, key=lambda c: c.as_necessaria)
    calc, minima = max(camadas, key=lambda c: c.as_calc), max(camadas, key=lambda c: c.as_min)
    # a memória mostra o maior momento calculado e a maior mínima do apoio; a posição fica na `lp`
    return dataclasses.replace(cam, lado=lado, md=calc.md, d=calc.d, as_calc=calc.as_calc, as_min=minima.as_min,
                               regra_min=minima.regra_min)


def _negativo_por_faixa(lp, lado, lb, lado_b, par) -> list | None:
    """D-2643: as camadas do negativo de continuidade por faixa, na laje bidirecional de menor altura do apoio, com o maior momento das duas;
    None fora do critério ou quando a outra não é bidirecional nem maciça (a regra delas continua)."""
    lados = ((lp, lado), (lb, lado_b))
    if not par.nervura_negativo_faixas or any(q.trelicada is not None or (q.nervurada is not None and q.nervurada.unidirecional)
                                              for q, _la in lados):
        return None
    bi = [(q, la) for q, la in lados if q.nervurada is not None]
    dona, la_dona = min(bi, key=lambda c: c[0].painel.h)
    linhas = [q.momentos.faixas.get(la) for q, la in sorted(lados, key=lambda c: c[0] is not dona)]
    cams = nb.camadas(dona.nervurada, la_dona, linhas, par, dm.NEGATIVA_CONTINUIDADE,
                      [q.nervurada.secoes[lado[0]].como_vigota() for q, _la in bi])
    for c in cams or ():
        c.lado = lado                                      # a camada fica guardada em `lp`
    if cams:
        lp_nd = lp.nervurada or lb.nervurada
        lp_nd.negativos_faixas[lado if lp_nd is lp.nervurada else lado_b] = dona.nervurada.negativos_faixas[la_dona]
    return cams


def _falta_junto_da_viga(lp, lado, lb, lado_b, par, existente: float) -> list:
    """D-2643: no apoio de bidirecional com unidirecional (ou treliçada), as camadas do que falta nas faixas maciças da
    bidirecional junto das vigas além do negativo que cruza o apoio inteiro (`existente`, cm²/m)."""
    if not par.nervura_negativo_faixas:
        return []
    saida, linhas = [], [q.momentos.faixas.get(la) for q, la in ((lp, lado), (lb, lado_b))]
    for q, la in ((lp, lado), (lb, lado_b)):
        if q.nervurada is None or q.nervurada.unidirecional:
            continue
        for cam in nb.faltam_nas_macicas(q.nervurada, la, linhas, par, dm.NEGATIVA_CONTINUIDADE, existente):
            cam.lado = lado
            saida.append(cam)
    return saida


def _fora_das_regioes(falta, junto):
    """D-2730: `falta` (camada, faixas) sem as faixas da unidirecional que caem na faixa da bidirecional junto da viga (`junto`), no mesmo
    lugar do outro lado do apoio: a dela já leva o maior momento das duas lajes, e somar as duas dobraria a barra."""
    if falta is None:
        return None
    regioes = [r for c in junto for r in c.regioes]
    faixas = [f for f in falta[1] if not any(r[0] - 0.01 <= f.coord - f.faixa / 2 and f.coord + f.faixa / 2 <= r[1] + 0.01 for r in regioes)]
    return (falta[0], faixas) if faixas else None


def _negativos_dos_capiteis(lados, d, par, existente: float) -> list:
    """D-2558: [(camada, [faixa])] do negativo dos capitéis da unidirecional num apoio; `lados`: [(laje processada, lado)] das
    lajes dele. Por metro na largura do capitel, com o maior momento das duas lajes, menos o `existente` (cm²/m)."""
    juntos: list = []
    for t0, t1, m, q, la in sorted((t0, t1, m, q.nome, (q, la)) for q, la in lados if q.nervurada is not None
                                   for t0, t1, m in q.nervurada.negativos_capitel.get(la, ())):
        if juntos and t0 < juntos[-1][1] - 1e-6:            # o capitel das duas lajes no mesmo canto
            juntos[-1][1:3] = max(juntos[-1][1], t1), max(juntos[-1][2], m)
        else:
            juntos.append([t0, t1, m, la])
    saida = []
    for t0, t1, m, (q, la) in juntos:
        cam = nv.negativo_das_faixas(q.painel, la, d, None, par, borda=False, existente=existente, m=m)
        if cam.as_necessaria > 1e-9:
            saida.append((cam, [nv.FaixaDoApoio((t0 + t1) / 2, t1 - t0)]))
    return saida


def _capiteis_na_borda(lp, par, **como_armar) -> None:
    """D-2558: o negativo de borda do capitel da unidirecional junto da viga sem laje do outro lado, por metro na largura dele: a
    mínima de borda da seção cheia, menos o negativo geral do apoio que já passa ali (só na direção das nervuras)."""
    d_nerv = lp.nervurada.ordem[0]
    gerais = {c.lado: c.as_efetiva for c in lp.dimensionamento.camadas if c.papel == dm.NEGATIVA_BORDA and c.direcao == d_nerv}
    for lado, partes in lp.nervurada.negativos_capitel.items():
        ap = lp.painel.apoios[lado]
        if ap.vizinha_id or ap.livre or not par.negativo_de_borda:
            continue
        for t0, t1, m in partes:
            cam = nv.negativo_das_faixas(lp.painel, lado, lado[0], None, par, borda=True, existente=gerais.get(lado, 0.0), m=m)
            if cam.as_necessaria <= 1e-9:
                continue
            for p in am.armar(dm.DimensionamentoLaje(lp.painel, lp.momentos, par, [cam]), **como_armar).posicoes:
                nv.restringir_as_faixas(p, [nv.FaixaDoApoio((t0 + t1) / 2, t1 - t0)])
                lp.armacao.posicoes.append(p)
            lp.dimensionamento.camadas.append(cam)
            lp.avisos += [f"{cam.papel} {lado}: {a}" for a in cam.avisos]


def _toca_o_painel(contorno, painel) -> bool:
    """A caixa da abertura (contorno, m) entra no retângulo do painel?"""
    return (max(q[0] for q in contorno) > painel.x0 and min(q[0] for q in contorno) < painel.x1
            and max(q[1] for q in contorno) > painel.y0 and min(q[1] for q in contorno) < painel.y1)


def _no_painel(contorno, painel) -> bool:
    """A abertura (contorno, m) fica dentro do retângulo do painel (centro dentro)?"""
    cx = (min(q[0] for q in contorno) + max(q[0] for q in contorno)) / 2
    cy = (min(q[1] for q in contorno) + max(q[1] for q in contorno)) / 2
    return painel.x0 < cx < painel.x1 and painel.y0 < cy < painel.y1


def _gama_n_do_balanco(lp, lida, pav, pilares, fracao: float) -> float:
    """D-4172: o γn da maciça em balanço (13.2.4.1); 1 na apoiada e na de 19 cm ou mais."""
    h = float(lida.espessura)
    if bl.gama_n(h) <= 1.0:
        return 1.0
    livre = bl.fracao_livre(lida, pav, pilares())
    if livre < fracao - 1e-9:
        return 1.0
    valor = bl.gama_n(h)
    lp.avisos.append(f"laje em balanço ({100 * livre:.0f} % do contorno livre) com h = {h * 100:g} cm: esforços de cálculo × "
                     f"γn = {f'{valor:.2f}'.replace('.', ',')} (NBR 6118, 13.2.4.1)")
    if h < bl.H_MINIMA - 1e-9:
        lp.avisos.append(f"h = {h * 100:g} cm abaixo dos 10 cm que a norma pede na laje em balanço (13.2.4.1): aumente a espessura")
    return valor


def _cortante_da_macica(lp, lida, pav, proc, par, pilares) -> None:
    """D-4174: VSd ≤ VRd1 (19.4.1) na maciça, sem armadura transversal; a que não atende sai com aviso."""
    d = min((c.d for c in lp.dimensionamento.camadas), default=0.0)
    if d <= 0:
        return
    zonas = cmc.zonas_dos_apoios(pav, lida.contorno, pilares, getattr(lida, "capiteis_macica", None) or (), d)
    lp.cortante = c = cmc.verificar(proc, lp.laje_id, d, par.fck, zonas)
    if c is not None and not c.ok:
        def br(v: float) -> str:
            return f"{v:.2f}".replace(".", ",")
        lp.avisos.append(f"força cortante (NBR 6118, 19.4.1): VSd = {br(c.v)} kN/m > VRd1 = {br(c.vrd1)} kN/m em ({br(c.ponto[0])}; {br(c.ponto[1])}) "
                         f"({c.combinacao}): aumente a espessura ou arme a laje para o cortante")


def _continuidades(res, par, submultiplo: bool, minimo: int, fracao: float, dobra_vao: bool = True,
                   ancoragem: bool = False, topos: dict | None = None, desnivel_minimo: float | None = None,
                   dobra_viga: int = 15, vigas: dict | None = None, percentuais=None, juntas=frozenset()) -> None:
    """Fatia 3 (22/11/2026): um negativo por viga comum a duas lajes processadas, na laje de nome menor; a outra só
    deixa de ter o negativo de borda daquele lado. Vizinha sem processamento: aviso (o lado fica sem negativo).
    `juntas`: pares {rampa, patamar} que se encontram na mesma cota (D-2910). `percentuais` (`faixas_apoio.Percentuais`): entre maciças, as faixas do apoio como o TQS (D-2468; None: o pico)."""
    feitas = set()
    guardadas = []                                 # (laje que guarda o negativo, a vizinha, o lado dela)
    for inteira in sorted(res.lajes.values(), key=lambda x: x.nome):
        if inteira.armacao is None:
            continue
        for lp, lado, ap in mr.apoios_com_vizinha(inteira):
            par_id = frozenset((lp.laje_id, ap.vizinha_id))
            if mr.chave_do_apoio(lp, lado) in feitas:
                continue
            lado_b = pn.oposto(lado)
            lb = mr.do_outro_lado(res.lajes.get(ap.vizinha_id), lado_b, lp, lado)
            if lb is None or lb.armacao is None:
                lp.avisos.append(f"{lado}: continuidade com {ap.vizinha} sem o negativo (a vizinha não foi detalhada)")
                continue
            feitas.add(mr.chave_do_apoio(lb, lado_b))
            so_nas_faixas = None                   # D-2552: faixas maciças em que o negativo fica
            por_faixa = None                       # D-2643: as camadas do apoio da bidirecional, cada uma com as regiões dela
            topos = topos or {}
            desnivel = 0.0 if par_id in juntas else abs(topos.get(lp.laje_id, 0.0) - topos.get(ap.vizinha_id, 0.0))
            # treliçada e nervurada: pontas retas, sem dobra na laje (D-553 item 2)
            capa = any(q.trelicada is not None or q.nervurada is not None for q in (lp, lb))
            if desnivel_minimo is not None and not capa and desnivel >= desnivel_minimo - 1e-9 and desnivel > 1e-3:
                novas = _negativos_no_desnivel(res, inteira, lp, lado, lb, lado_b, desnivel, topos, par, vigas, ancoragem, dict(
                    dobra_viga_minima_cm=dobra_viga, negativo_submultiplo=submultiplo, negativo_minimo_cm=minimo, fracao_vao=fracao,
                    dobra_no_vao=dobra_vao), percentuais)
                _guardar_continuidade(novas, lp, lado, lb, lado_b)
                guardadas.append((inteira, lb, lado_b))
                continue
            if lp.trelicada is not None:
                # fatia 5: treliçada com treliçada, só nas vigas onde as vigotas das duas se apoiam (D-448)
                ta, tb = lp.trelicada, lb.trelicada
                if lado not in lp.painel.lados_da_direcao(ta.direcao) or ta.direcao != tb.direcao:
                    continue
                sec = ta.secao if ta.secao.h <= tb.secao.h else tb.secao
                # D-1390/D-1391: na face do apoio de cada lado, nervura a nervura (Md = m·b da barra da grelha)
                # TR.4 (D-1435): cada linha com a largura de concreto embaixo pelos enchimentos da laje dela
                ma, fa = tl.negativo_na_face(lp.momentos, lado, lp.cubetas, ta.direcao)
                mb, fb = tl.negativo_na_face(lb.momentos, lado_b, lb.cubetas, tb.direcao)
                faixas = None if fa is None or fb is None else fa + fb
                try:
                    cam = tl.negativo(lp.painel, lado, ta.direcao, max(ma, mb), sec, lp.dimensionamento.parametros, borda=False,
                                      papel=dm.NEGATIVA_CONTINUIDADE, faixas=faixas)
                except tl.ErroTrelicada as erro:
                    # 08/12/2026: a recusa é da laje, não do pavimento (OBRA-13 03-COBERTURA perdia todas as lajes)
                    inteira.erro = f"{lado}: continuidade com {ap.vizinha}: {erro}"
                    lb.avisos.append(f"{lado_b}: continuidade com {lp.nome} sem o negativo ({lp.nome} recusada)")
                    continue
            elif lp.nervurada is not None or lb.nervurada is not None:
                # fatia 6 (D-500 item 6): nervurada com vizinha: a nervura com a mesa tracionada governa (a de menor
                # altura quando as duas são nervuradas)
                d = "x" if lado in ("x0", "x1") else "y"
                secs = [q.nervurada.secoes[d] for q in (lp, lb) if q.nervurada is not None
                        and d in q.nervurada.secoes]
                try:
                    por_faixa = _negativo_por_faixa(lp, lado, lb, lado_b, par)
                    if por_faixa:
                        cam = por_faixa[0]
                    elif _uni_com_bi(lp, lb, d):
                        cam = _negativo_uni_com_bi(lp, lado, lb, lado_b, d, par)
                    elif secs:
                        sec = min(secs, key=lambda q: q.h)
                        if not all(q.nervurada is not None and q.nervurada.unidirecional for q in (lp, lb)):
                            sec = dataclasses.replace(sec, minima_alma=False)      # D-2555: só entre duas unidirecionais
                        sec = sec.como_vigota()
                        # D-2552: o momento da faixa maciça da unidirecional fica nela, não na nervura da vizinha
                        m = max(q.momentos.negativo.get(la, 0.0) for q, la in ((lp, lado), (lb, lado_b))
                                if q.nervurada is None or d in q.nervurada.secoes)
                        cam = tl.negativo(lp.painel, lado, d, m, sec, par, borda=False,
                                          papel=dm.NEGATIVA_CONTINUIDADE, minimas=[q.como_vigota() for q in secs])
                    else:
                        so_nas_faixas = _negativo_nas_faixas(lp, lado, lb, lado_b, d, par)
                        if so_nas_faixas is None:
                            continue
                        cam = so_nas_faixas[0]
                except ValueError as erro:           # `ErroTrelicada` e o Md que não cabe na faixa maciça
                    inteira.erro = f"{lado}: continuidade com {ap.vizinha}: {erro}"
                    lb.avisos.append(f"{lado_b}: continuidade com {lp.nome} sem o negativo ({lp.nome} recusada)")
                    continue
            else:
                par_c = _com_gama_n(par, res, lp, lb)

                def dimensionar(ma, mb=0.0, a=(lp.painel, lado), b=(lb.painel, lado_b)):
                    return dm.dimensionar_continuidade(*a, ma, *b, mb, par_c)

                try:
                    cam = dimensionar(lp.momentos.negativo.get(lado, 0.0), lb.momentos.negativo.get(lado_b, 0.0))
                except ValueError as erro:           # a recusa é da laje, não do pavimento (D-4170)
                    inteira.erro = f"{lado}: continuidade com {ap.vizinha}: {erro}"
                    lb.avisos.append(f"{lado_b}: continuidade com {lp.nome} sem o negativo ({lp.nome} recusada)")
                    continue
                linhas = fap.linhas_do_apoio(lp.momentos.faixas.get(lado, []), lb.momentos.faixas.get(lado_b, []))
                # a recortada fica com o pico: as faixas do apoio só se armam na retangular (`_pelas_faixas`)
                if percentuais is not None and linhas and not isinstance(lp, mr.Parte):
                    apoio = fap.agrupar(linhas, percentuais, dm.md_minimo(max(lp.painel.h, lb.painel.h), par_c))
                    cam = dimensionar(apoio.md)
                    fap.homogeneizar(apoio, cam, dimensionar, par.faixas_largura_minima, par.faixas_economia_minima)
                    lp.momentos.apoios[lado] = apoio
            lp.dimensionamento.camadas += por_faixa or [cam]
            anc_m = 0.0
            if ancoragem and not capa:
                from estructo.concreto import ancoragem as anc
                agrupado = lp.momentos.apoios.get(lado)
                # a mesma barra em toda a largura: a maior ancoragem entre a faixa central e os lados separados (D-2468)
                anc_m = max(anc.lb_nec(par.fck, c.bitola, min(c.as_necessaria / c.as_efetiva, 1.0) if c.as_efetiva > 0 else 1.0,
                                       1.0, "CA-60" if par.fyk >= 600 else "CA-50", True)
                            for c in (cam, *(agrupado.lados.values() if agrupado is not None else ()))) / 1000.0
            novas = [am.armar_continuidade(lp.painel, lado, lb.painel, c, par.cobrimento, submultiplo, minimo,
                                           fracao, dobra_no_vao=dobra_vao and not capa, ancoragem=anc_m) for c in por_faixa or [cam]]
            if so_nas_faixas is not None:
                nv.restringir_as_faixas(novas[0], so_nas_faixas[1])
            elif capa and not por_faixa:
                # D-2643: a faixa da bidirecional junto da viga; D-2552: o que falta nas faixas maciças da unidirecional
                # além do negativo que cruza a viga
                junto, falta = [], None
                try:
                    junto = _falta_junto_da_viga(lp, lado, lb, lado_b, par, cam.as_efetiva)
                    falta = _fora_das_regioes(
                        _negativo_nas_faixas(lp, lado, lb, lado_b, cam.direcao, par, existente=cam.as_efetiva), junto)
                except ValueError as erro:
                    inteira.erro = f"{lado}: continuidade com {ap.vizinha}: {erro}"
                lp.dimensionamento.camadas += junto
                novas += [am.armar_continuidade(lp.painel, lado, lb.painel, c, par.cobrimento, submultiplo, minimo, fracao,
                                                dobra_no_vao=False) for c in junto]
                novas += _so_nas_faixas_da_continuidade(lp, lado, lb, [falta] if falta is not None else [], par,
                                                        submultiplo, minimo, fracao)
            if capa and not por_faixa:                 # D-2558: o capitel da unidirecional, por metro
                existente = 0.0 if so_nas_faixas is not None else cam.as_efetiva
                try:
                    faltam = _negativos_dos_capiteis(((lp, lado), (lb, lado_b)), cam.direcao, par, existente)
                except ValueError as erro:
                    inteira.erro, faltam = f"{lado}: continuidade com {ap.vizinha}: {erro}", []
                novas += _so_nas_faixas_da_continuidade(lp, lado, lb, faltam, par, submultiplo, minimo, fracao)
            lp.avisos += [f"{c.papel} {lado}: {a}" for c in por_faixa or [cam] for a in c.avisos]
            _guardar_continuidade(novas, lp, lado, lb, lado_b)
            guardadas.append((inteira, lb, lado_b))
        mr.fechar_continuidade(inteira)
    # a laje recusada não é desenhada, nem os negativos comuns que ela guarda: a vizinha avisa (D-4170)
    for dona, lb, lado_b in guardadas:
        if dona.erro is not None:
            lb.avisos.append(f"{lado_b}: continuidade com {dona.nome} sem o negativo ({dona.nome} recusada)")


def _com_gama_n(par, res, *lajes):
    """Os parâmetros com o maior γn das `lajes` (D-4172): o Md,mín da barra que passa de uma para a outra."""
    maior = max(res.lajes[q.laje_id].gama_n for q in lajes)
    return replace(par, gama_n=maior) if maior > 1.0 else par


def _guardar_continuidade(novas: list, lp, lado: str, lb, lado_b: str) -> None:
    """As posições do negativo de continuidade na armação de `lp`, com as marcas seguintes."""
    mr.aparar_continuidade(novas, lp, lado, lb, lado_b)
    for pos in novas:
        pos.marca = len(lp.armacao.posicoes) + 1
        lp.armacao.posicoes.append(pos)
    lp.avisos += am.avisos_corte_dobra(novas)


def _negativos_no_desnivel(res, inteira, lp, lado: str, lb, lado_b: str, desnivel: float, topos: dict, par, vigas, ancoragem: bool,
                           como_armar: dict, percentuais=None) -> list:
    """FR.4c (procedimento França 9504, D-1166): as duas barras ancoradas na viga de desnível, cada uma com o momento e a altura da laje
    dela (D-4170), em faixas ao longo da viga como as do apoio no mesmo nível (`percentuais`, D-4175). A laje em que o momento não cabe é recusada; a outra fica com a barra dela."""
    from estructo.concreto import ancoragem as anc
    aco = "CA-60" if par.fyk >= 600 else "CA-50"
    ap = lp.painel.apoios[lado]
    cams, na_viga, na_laje, faixas = [], [], [], []
    for q, la, dona, outra in ((lp, lado, inteira, lb), (lb, lado_b, res.lajes[ap.vizinha_id], lp)):
        par_q, apoio = _com_gama_n(par, res, q), None

        def dimensionar(md, painel=q.painel, la=la, par_q=par_q):
            return dm.dimensionar_no_desnivel(painel, la, md, par_q)

        linhas = sorted(q.momentos.faixas.get(la, []), key=lambda f: f.coord)
        try:
            # D-4175: as linhas só da própria laje; a recortada fica com o pico, como na continuidade (D-2468)
            if percentuais is not None and linhas and not isinstance(q, mr.Parte):
                apoio = fap.agrupar(linhas, percentuais, dm.md_minimo(q.painel.h, par_q))
                cam = dimensionar(apoio.md)
                fap.homogeneizar(apoio, cam, dimensionar, par.faixas_largura_minima, par.faixas_economia_minima)
                q.momentos.apoios[la] = apoio
            else:
                cam = dimensionar(q.momentos.negativo.get(la, 0.0))
        except ValueError as erro:
            dona.erro, cam = f"{la}: negativo na viga de desnível {ap.viga}, com {outra.nome}: {erro}", None
        cams.append(cam)
        if cam is None:
            na_viga.append(0.0)
            na_laje.append(0.0)
            faixas.append(())
            continue
        lados = apoio.lados if apoio is not None else {}
        outra_direcao = "y" if la[0] == "x" else "x"
        faixas.append([(lados.get(nome, cam), t0, t1) for nome, _ls, t0, t1 in
                       apoio.trechos_ate_as_faces(*q.painel.faces(outra_direcao))] if lados else ())
        q.dimensionamento.camadas.append(cam)
        q.avisos += [f"{cam.papel} {la}: {a}" for a in cam.avisos]
        # a mesma barra em toda a largura: a maior ancoragem entre as faixas (D-2468)
        todas = [(c.bitola, min(c.as_necessaria / c.as_efetiva, 1.0) if c.as_efetiva > 0 else 1.0) for c in (cam, *lados.values())]
        # a barra fica no topo da viga: má aderência (9.3.1, η1 = 0,7), CONSERVADOR (D-1166)
        na_viga.append(max(anc.lb_nec(par.fck, phi, razao, 1.0, aco, False) for phi, razao in todas) / 1000.0)
        na_laje.append(max(anc.lb_nec(par.fck, phi, razao, 1.0, aco, True) for phi, razao in todas) / 1000.0 if ancoragem else 0.0)
    novas = am.armar_continuidade_desnivel(lp.painel, lado, lb.painel, cams, par.cobrimento, na_viga, ancoragens=na_laje, faixas=faixas,
                                           **como_armar)
    lp.avisos.append(f"{lado}: desnível de {desnivel * 100:g} cm com {ap.vizinha}; negativo em duas barras "
                     f"ancoradas na viga {ap.viga} (procedimento França 9504)")
    # a dobra dentro da viga tem de caber até o fundo dela (cobrimento de baixo), partindo do topo de cada laje (D-1166)
    h_v, dfs_v = (vigas or {}).get(ap.viga_id, (None, 0.0))
    if h_v is not None:
        for q, la in ((lp, lado), (lb, lado_b)):
            pos = next((p for p in novas if p.faixas[0].lado == la), None)      # as faixas da laje têm a mesma barra
            if pos is None:
                continue
            livre = dfs_v + h_v - 2 * ap.cobrimento - topos.get(q.laje_id, 0.0)
            dobra = max(pos.trechos[0], pos.trechos[2]) / 100
            if dobra > livre + 1e-9:
                lp.avisos.append(f"{lado}: a dobra de {dobra * 100:.0f} cm do negativo de {q.nome} na viga {ap.viga} "
                                 f"passa do fundo dela ({livre * 100:.0f} cm livres); rever a ancoragem")
    return novas


def _so_nas_faixas_da_continuidade(lp, lado, lb, faltam, par, submultiplo, minimo, fracao) -> list:
    """As posições das camadas de `faltam` [(camada, faixas)] sobre a viga do `lado`, cada uma só nas faixas dela."""
    novas = []
    for cam, faixas in faltam:
        lp.dimensionamento.camadas.append(cam)
        pos = am.armar_continuidade(lp.painel, lado, lb.painel, cam, par.cobrimento, submultiplo, minimo, fracao,
                                    dobra_no_vao=False)
        nv.restringir_as_faixas(pos, faixas)
        novas.append(pos)
        lp.avisos += [f"{cam.papel} {lado}: {a}" for a in cam.avisos]
    return novas


def _cantos(res, par, fracao: float, extensao: float, bitolas, dobra_viga: int, dobra_vao: bool,
            submultiplo: bool, minimo: int, apoiados: bool = True, volvente=None) -> None:
    """L.7c5 (D-1140): armadura de canto nas lajes maciças apoiadas em vigas (não na lisa, que apoia nos pilares).
    FR.5c2 (D-1240): com `volvente` = (edifício, pavimento, fração, extensão), também nos cantos junto a cortina,
    muro ou pilar-parede (`lajes.volvente`), com o As do maior positivo em ℓx/3."""
    from estructo.lajes import cantos as ct
    from estructo.lajes import volvente as vo
    for lp in sorted(res.lajes.values(), key=lambda x: x.nome):
        if (lp.armacao is None or lp.painel is None or lp.trelicada is not None or lp.nervurada is not None
                or lp.faixas_pilar):
            continue
        if lp.partes:                                  # D-2914: canto a canto do contorno
            for canto in mr.cantos(lp) if apoiados else ():
                novos = ct.armar(canto, par.fck, par.fyk, fracao, extensao, bitolas, dobra_viga, dobra_vao, submultiplo, minimo,
                                 par.cobrimento)
                lp.armacao.avisos += novos
                lp.avisos += novos
            continue
        rigidos, fr, ext = {}, 1.0, 1 / 3
        if volvente is not None:
            ed, pav, fr, ext = volvente
            rigidos = vo.cantos_rigidos(ed, pav, lp.painel, ext)
        avisos = ct.armar(lp, par.fck, par.fyk, fracao, extensao, bitolas, dobra_viga, dobra_vao, submultiplo,
                          minimo, par.cobrimento, apoiados=apoiados, rigidos=rigidos, fracao_rigido=fr,
                          extensao_rigido=ext)
        lp.armacao.avisos += avisos
        lp.avisos += avisos


def _retangulos_dos_capiteis(laje) -> list[tuple]:
    """(x0, y0, x1, y1) dos capitéis da maciça (`Laje.capiteis_macica`), pela envolvente em planta (D-2465)."""
    if float(getattr(laje, "espessura_capitel", 0.0) or 0.0) <= 0:
        return []
    return [(min(x for x, _y in c), min(y for _x, y in c), max(x for x, _y in c), max(y for _x, y in c))
            for c in (getattr(laje, "capiteis_macica", None) or ()) if len(c) >= 3]


def _pelas_faixas(res, malha: float) -> None:
    """Fatia 4 (22/11/2026): as lajes com faixas separadas ou editadas armam pelas faixas de esforços."""
    for lp in sorted(res.lajes.values(), key=lambda x: x.nome):
        if lp.armacao is None or lp.trelicada is not None or lp.nervurada is not None or lp.partes:
            continue
        regioes = fx.desenho_da_laje(lp, malha, res.lajes)
        if any(r.laje_id == lp.laje_id and (r.editada or r.separada) for r in regioes):
            lp.avisos += am.armar_pelas_faixas(lp, regioes)
