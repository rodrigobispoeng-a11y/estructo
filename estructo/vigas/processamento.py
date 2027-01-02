"""Fatia 1 (17/11/2026): processamento das vigas de um pavimento pela grelha do pavimento. Sem Qt; kN, m.

Ordem do Eng. Rodrigo (17/11/2026): viga lançada no modelador → esforços da grelha do pavimento (análise POR
PAVIMENTO, como no TQS) → dimensionamento NBR 6118:2023 com o motor do FNSvigas (fases V.1 a V.6) → armação real →
detalhe. Sem 2ª ordem, sem estabilidade global e sem pórtico nesta fase.

Cadeia (cada passo é um módulo que já existe, com os testes de oráculo dele; aqui só se ligam as pontas):
1. `analitico.grelha.gerar` + `analitico.cargas.carregar_grelha`: a grelha da planta com as cargas lançadas;
2. `analitico.combinacoes`: casos resolvidos pelo solver próprio (ADR-0009) e as combinações do projeto (S.4a);
3. `vigas.leitura.esforco_do_solver`: o `EsforcoViga` de cada viga, um diagrama por combinação (D-289);
4. `vigas.entrada.entrada_da_viga` + `vigas.dimensionamento.dimensionar_viga` (V.5): flexão, cortante, torção;
5. `vigas.armacao.armar_viga` (V.6): barras, estribos e ancoragens; `cortes` para o desenho;
   5b. `vigas.armacao.suspender` (V.6c1/V.6c3a): suspensão na viga que recebe outra, com a reação de cálculo da apoiada;
   5c. `pilares_nascendo` (D-410): pilar que nasce na viga, só para o desenho (a carga entra na grelha, D-995);
6. ELS pela grelha (D-287): flecha na grelha não linear com a armadura real (`servico`), fissuração (`fissuracao`).

D-401: os esforços do solver passam a dimensionar (a D-282 os segurava até as combinações do G06, que entraram no
S.4a). O formato de dados entre tela e cálculo está em `docs/fatias/FORMATO-DADOS-ELEMENTO.md`.
"""
from __future__ import annotations

import math

from dataclasses import dataclass, field, replace

from estructo import processos_trabalho as _pt
from estructo.analitico import aco, carga_concentrada_piso, grelha, secao_peca
from estructo.analitico import combinacoes as cm
from estructo.analitico import steel_deck_por_ocorrencia as sdo
from estructo.fundacoes.blocos import cargas as cb
from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas import entrada as en
from estructo.vigas import guarda_corpo
from estructo.vigas import leitura as lt
from estructo.vigas.central import ResultadoVigaEdificio
from estructo.vigas import esforcos as esf
from estructo.vigas.esforcos import EsforcoViga
from estructo.modelo import elementos as el
from estructo.modelo import ligacoes_pre_moldadas as lig
from estructo.modelo.ligacao_calculada import conferir_armadura
from estructo.modelo.pre_moldado import fck_final_da_peca


@dataclass
class VigaProcessada:
    """Tudo o que o processamento do pavimento produziu para uma viga (o registro da fatia, seção 3 do formato)."""
    viga_id: str
    nome: str
    entrada: en.VigaEntrada | None = None
    esforco: EsforcoViga | None = None
    dimensionamento: dm.ResultadoViga | None = None
    armacao: am.ArmacaoViga | None = None
    armacao_calculo: am.ArmacaoViga | None = None  # D-4551: a de antes das edições gravadas na viga; None sem edição
    flechas: tuple = ()
    # M.3b (28/11/2026): abertura de fissuras (17.3.3.2) com o momento frequente e a armadura real (`fissuracao`)
    fissuracao: object = None
    erro: str | None = None
    # D-1013 (T.5N2d): o Estructo não dimensionou a viga (o motivo), mas ela tem a armadura do TQS e sai no detalhe com
    # ela; a Central recebe o erro e nenhum dimensionamento
    erro_calculo: str | None = None
    # viga protendida (W, 23/11/2026): `protensao.processamento.ProtensaoDaViga` com o resultado do VigaCalc; a passiva
    # fica em `dimensionamento`/`armacao`, como nas vigas de concreto armado (este pacote não importa o de protensão)
    protensao: object = None
    avisos: list[str] = field(default_factory=list)
    sem_barra: tuple[str, ...] = ()   # D-2707: trechos com momento e nenhuma barra (`armacao.sem_barra`); não atende
    falta_no_apoio: tuple[str, ...] = ()           # D-4451: lados de apoio com menos aço em cima que o pedido; não atende
    ligacao: tuple[str, ...] = ()                  # PRE.6c: a armadura de cima contra a da ligação calculada
    flechas_da_peca: tuple = ()                    # PRE.11c: ((nome da peça, `peca_flecha.FlechaDaPeca`), ...), do detalhe por peça
    bainhas_da_capa: tuple | None = None           # PRE.13b: (chave do modelo, as `modelo.bainhas_da_capa.BainhaDaCapa` da viga)
    carga_de_fora: tuple = ()                      # D-4226: a carga concentrada do piso que chega por fora da grelha (`carga_concentrada_piso.de_fora_da_grelha`)
    icamentos_da_peca: tuple = ()                  # PRE.11d: ((nome da peça, `peca_icamento.Icamento`), ...)

    @property
    def ok(self) -> bool:
        return self.erro is None and self.dimensionamento is not None

    @property
    def calculada(self) -> bool:
        """Dimensionada pelo Estructo (D-1013: `ok` sem `erro_calculo`; a viga do TQS sem cálculo só se desenha)."""
        return self.ok and self.erro_calculo is None

    def resultado_central(self, pavimento_id: str) -> ResultadoVigaEdificio:
        if self.erro_calculo is not None:
            return ResultadoVigaEdificio(pavimento_id, self.viga_id, None, (), self.erro_calculo)
        return ResultadoVigaEdificio(pavimento_id, self.viga_id, self.dimensionamento, tuple(self.flechas), self.erro,
                                     fissuracao=self.fissuracao, sem_barra=tuple(self.sem_barra),
                                     falta_no_apoio=tuple(self.falta_no_apoio), ligacao=self.ligacao)


@dataclass
class ProcessamentoGrelha:
    """A grelha de um pavimento resolvida (snapshot com as cargas, casos e combinações) e as vigas dela."""
    pavimento_id: str
    snapshot: object
    resultados: dict
    combinacoes: list
    vigas: dict[str, VigaProcessada] = field(default_factory=dict)
    avisos: list[str] = field(default_factory=list)
    ligacoes: dict | None = None                   # PRE.6c: `ligacoes_pre_moldadas.ligacoes` da planta, lidas uma vez
    deslocamentos_absurdos: tuple = ()        # D-2911: diagnósticos para a Central
    # D-3010: (laje, viga, {laje: fator}) da inércia à flexão da grelha das RPUs no Modelo VI (`grelha_das_rpus`);
    # None = a própria grelha
    inercia_rpus: tuple | None = None

    def __getstate__(self):
        return {k: v for k, v in self.__dict__.items() if k not in ("_das_rpus", "_carga_concentrada", "_outras_ocorrencias")}      # se refazem

    def combinacao(self, nome: str):
        return next(c for c in self.combinacoes if c.nome == nome)


def parametros_da_viga(projeto, edificio, pavimento, viga, entrada=None) -> dm.ParametrosViga:
    """Concreto da planta (`Edificio.fck_do_pavimento`), aço CA-50 nos dois (o modelo ainda não tem aço por elemento)
    e o cobrimento da viga, senão o do usuário para «viga/pilar», senão o nominal da Tabela 7.2 pela CAA (mesma regra
    de `pilares.dimensionamento.cobrimento_do_pilar`)."""
    from estructo.pilares.dimensionamento import cobrimento_do_pilar
    c = float(viga.cobrimento) if viga.cobrimento is not None else cobrimento_do_pilar(edificio, viga)
    fck = fck_final_da_peca(edificio, viga, "Viga") or edificio.fck_do_pavimento(pavimento)          # PRE.6d (D-2920)
    par = dm.ParametrosViga(fck=float(fck), cobrimento=c)
    com_acao = (getattr(viga, "acao_local", "Nenhuma") or "Nenhuma") != "Nenhuma"
    from dataclasses import replace
    from estructo import criterios as cr
    from estructo.vigas import acao_local as al
    crit = getattr(projeto, "criterios", ()) or ()

    def valor(k):
        return cr.valor_efetivo(k, crit, edificio.norma, edificio=edificio.id, elemento=viga.id).valor
    par = replace(par, furo_estribo_banzo_min=float(valor("vigas_furo_estribo_banzo_min")),  # FR.6a (D-1241)
                  torcao_limite_trd2=float(valor("vigas_torcao_limite_trd2")),              # VI.10b8 (D-1229)
                  torcao_pontos_leitura=int(round(float(valor("vigas_torcao_pontos_leitura")))),  # VI.10b9b (D-1281)
                  cortante_pontos_leitura=int(round(float(valor("vigas_cortante_pontos_leitura")))),  # VI.11l (D-2306)
                  cortante_vao_efetivo=bool(valor("vigas_cortante_vao_efetivo")),           # VI.11r (D-2312)
                  cortante_eixo_apoio_tqs=bool(valor("vigas_cortante_eixo_apoio_tqs")),     # VI.11c3i (D-2496)
                  cortante_yg_tqs=bool(valor("vigas_cortante_yg_tqs")),                     # VI.11d3c9 (D-2454)
                  positivo_pontos_leitura=int(round(float(valor("vigas_positivo_pontos_leitura")))),  # D-2492
                  extremo_em_viga_no_eixo=bool(valor("vigas_extremo_em_viga_no_eixo")),     # D-2624
                  negativo_por_lado=bool(valor("vigas_negativo_por_lado")),                 # VI.11s (D-2313)
                  negativo_ponto_l12=bool(valor("vigas_negativo_ponto_l12")),               # VI.11c2o (D-2423)
                  negativo_desprezivel_apoio_viga=float(valor("vigas_negativo_desprezivel_apoio_viga")),  # D-2352
                  fracao_vao_apoio_sem_negativo=float(valor("vigas_fracao_vao_apoio_sem_negativo")),      # D-3134
                  compatibilizacao=(getattr(viga, "detalhar", "") == el.DETALHAR_VIGA[2]                   # D-3152
                                    and bool(valor("vigas_compatibilizacao_armadura_minima"))),
                  torcao_faixa_media=float(valor("vigas_torcao_faixa_media")),                 # VI.10b9c (D-1282)
                  torcao_leitura_tqs=bool(valor("vigas_torcao_leitura_tqs")),                  # VI.11c3b (D-2438)
                  s_minimo_estribo=float(valor("vigas_estribo_s_minimo")),                       # CAL.1 (D-1731)
                  estribo_trechos=int(round(float(valor("vigas_estribo_trechos")))),             # CAL.4 (D-1821)
                  estribo_trecho_minimo=float(valor("vigas_estribo_trecho_minimo")),
                  torcao_minima_unica=bool(valor("vigas_torcao_minima_unica")),                  # CAL.5 (D-1822)
                  torcao_por_trecho=bool(valor("vigas_torcao_por_trecho")),                      # CAL.5 (D-1823)
                  estribo_trecho_economia=int(round(float(valor("vigas_estribo_trecho_economia")))),  # CAL.5 (D-1824)
                  materiais_kgf_tqs=bool(valor("vigas_materiais_kgf_tqs")),                     # VI.11c2u (D-2429)
                  crit=replace(par.crit, as_min_t_pela_alma=bool(valor("vigas_as_min_t_pela_alma")),   # D-2251
                               wk_maior=bool(valor("vigas_wk_maior")),                                  # D-2250
                               mesa_apoio_extremo_tqs=bool(valor("vigas_mesa_apoio_extremo")),         # D-2305
                               mesa_extremo_eixo_efetivo=bool(valor("vigas_mesa_extremo_eixo_efetivo")),  # D-2323
                               mesa_extremo_a_eixo_efetivo=bool(valor("vigas_mesa_extremo_a_eixo_efetivo")),
                               mesa_extremo_pelo_momento=bool(valor("vigas_mesa_extremo_pelo_momento"))))     # D-2620
    if bool(valor("vigas_d_pelo_arranjo")):                                             # VI.11q (D-2311)
        menor = str(valor("vigas_bitola_flexao_modo")).startswith("Menor")
        par = replace(par, bitolas_d=tuple(float(b) for b in valor("vigas_bitolas_flexao")) if menor else (par.phi_long,),
                      max_barras_d=int(round(float(valor("vigas_flexao_max_barras")))),
                      vibrador_d=float(valor("vigas_d_vibrador_negativo")) / 10.0,   # VI.11w (D-2317), mm → cm
                      camada_uma_barra_d=bool(valor("vigas_d_camada_uma_barra")),
                      espacamentos_tqs_d=bool(valor("vigas_d_espacamentos_tqs")),    # VI.11c2p (D-2424)
                      tabela_barras_d=dm.TABELA_BARRAS_TQS if bool(valor("vigas_d_tabela_barras_tqs")) else (),
                      tolerancia_barras_d=float(valor("vigas_d_tolerancia_barras")),   # VI.11c2y (D-2435)
                      bitola_unica_apoio_d=bool(valor("vigas_d_bitola_unica_apoio")),  # VI.11c2z (D-2436)
                      cg_minimo_d=float(valor("vigas_d_cg_minimo")),                   # VI.11c3a (D-2437)
                      cg_minimo_positivo_d=bool(valor("vigas_d_cg_minimo_positivo")),  # VI.11c3h (D-2495)
                      escolha_direta_d=bool(valor("vigas_d_escolha_direta")),         # VI.11c3d (D-2490)
                      comprimida_fixa_d=bool(valor("vigas_d_comprimida_fixa")),       # VI.11d2h (D-2443)
                      phi_comprimida_d=float(valor("vigas_d_comprimida_bitola")),     # VI.11d3c18 (D-2607)
                      estribo_do_vao_d=bool(valor("vigas_d_estribo_do_vao")),           # VI.11y (D-2320)
                      s_minimo_estribo_d=float(valor("vigas_d_estribo_s_minimo")))        # D-2321
    if com_acao:
        par = replace(par, acao_local=al.parametros(valor))                             # FR.3a (D-1163)
    if entrada is not None and bool(valor("vigas_envoltoria_janela")) \
            and recebe_pilar_nascendo(entrada, pilares_nascendo(edificio, pavimento.id, entrada)):
        # VI.11z12 (D-2336): na viga de transição (recebe pilar que nasce), a envoltória dos 13 pontos na janela de ±Δ/2
        par = replace(par, envoltoria_janela=True)
    return par


def parametros_armacao(projeto, edificio, viga) -> am.ParametrosArmacao:
    """O tipo do estribo da viga e a abertura do vibrador dos critérios (D-540: diâmetro da agulha em mm, só a face de
    cima por padrão)."""
    from estructo import criterios as cr
    crit = getattr(projeto, "criterios", ()) or ()

    def v(chave):
        return cr.valor_efetivo(chave, crit, edificio.norma, edificio=edificio.id, elemento=viga.id).valor
    from estructo.desenho import ferros
    from estructo.vigas import parametros as vpm
    return am.ParametrosArmacao(tipo_estribo=getattr(viga, "tipo_estribo", "Automático"),
                                bitolas=ferros.filtrar(vpm.BITOLAS_MM, ferros.bitolas_disponiveis(projeto, edificio.norma)),
                                vibrador=float(v("vigas_diametro_vibrador")) / 10.0,
                                vibrador_todas_as_faces=bool(v("vigas_vibrador_todas_as_faces")),
                                bitolas_impostas=tuple(sorted((str(k), float(x)) for k, x in
                                                              (getattr(viga, "bitolas_impostas", None) or {}).items())),
                                # D-1030: a bitola de flexão por seção, de menor área, como o TQS
                                bitolas_flexao=(tuple(float(b) for b in v("vigas_bitolas_flexao"))
                                                if str(v("vigas_bitola_flexao_modo")).startswith("Menor") else ()),
                                max_barras_flexao=int(round(float(v("vigas_flexao_max_barras")))),
                                folga_bitola_flexao=float(v("vigas_flexao_folga_menos_barras")),
                                # D-1732: porta-estribos ancorados entram no MRd da face (calibração CAL.1)
                                porta_na_capacidade=bool(v("vigas_porta_estribos_na_capacidade")),
                                # D-1735: negativo longo escalonado (calibração CAL.2)
                                negativo_escalonado=bool(v("vigas_negativo_escalonado")),
                                # D-1736/D-1737: porta-estribo ancorado no lugar do reforço da ponta; junto da principal
                                porta_como_reforco=bool(v("vigas_porta_estribos_como_reforco")),
                                juntar_porta_estribos=bool(v("vigas_juntar_porta_estribos")),
                                # D-1739: positivo cortado do tamanho do que vai aos apoios (calibração CAL.4)
                                juntar_positivo_cortado=bool(v("vigas_juntar_positivo_cortado")),
                                # D-2002: grampos de suspensão da bitola mais leve (calibração CAL.11)
                                grampo_mais_leve=bool(v("vigas_suspensao_grampo_mais_leve")),
                                # D-1828: positivos iguais corridos pelos apoios internos (calibração CAL.7)
                                juntar_positivos_apoios=bool(v("vigas_juntar_positivos_apoios")),
                                # D-1829: emenda sobre o apoio onde a cadeia parte por 12 m (calibração CAL.8)
                                emendar_positivos_apoio=bool(v("vigas_emendar_positivos_apoio")),
                                # D-2000: parte dos positivos corrida pelo apoio quando a quantidade muda (CAL.9)
                                juntar_parte_positivos=bool(v("vigas_juntar_parte_positivos")),
                                # D-2001: ponta das barras de baixo nos apoios internos sem continuidade (CAL.10)
                                positivo_apoio_interno=str(v("vigas_positivo_apoio_interno")),
                                # D-2704: positivos contínuos no apoio interno com momento positivo (CAL.17)
                                positivo_continuo_no_apoio=bool(v("vigas_positivo_continuo_no_apoio")),
                                # D-2621: barras de baixo até a As′ do negativo com armadura dupla (VI.11d2s7)
                                comprimida_do_apoio=bool(v("vigas_comprimida_do_apoio_embaixo")),
                                # D-2003: trecho reto no apoio extremo até o ℓb,nec, o resto em grampos (CAL.12)
                                ancoragem_reta_no_apoio=bool(v("vigas_ancoragem_reta_no_apoio")),
                                # D-2110: força a ancorar com a cortante do próprio apoio extremo (CAL.13)
                                ancoragem_cortante_do_apoio=bool(v("vigas_ancoragem_cortante_do_apoio")),
                                # D-2111: mínimo do trecho reto reduzido pelo gancho, como o TQS (CAL.13)
                                ancoragem_minimo_como_tqs=bool(v("vigas_ancoragem_minimo_como_tqs")),
                                # D-2112: momento positivo do apoio extremo na força a ancorar (CAL.14)
                                ancoragem_momento_apoio=bool(v("vigas_ancoragem_momento_apoio")),
                                # D-2113: bitola dos grampos de ancoragem pela quantidade, como o TQS (CAL.15)
                                grampo_ancoragem_pela_quantidade=bool(v("vigas_ancoragem_grampo_pela_quantidade")),
                                # D-1826/D-1827: porta-estribos e bitolas finas (calibração CAL.6)
                                phi_porta=_bitola_comercial(float(v("vigas_bitola_porta_estribos"))),
                                porta_ao_menos_estribo=True,
                                comparar_sem_finas=bool(v("vigas_bitolas_finas_so_se_economizam")),
                                max_barras_finas=int(round(float(v("vigas_bitolas_finas_max_barras")))),
                                # FR.6 (procedimento França 9452, D-1241): regras do reforço de furos
                                estribo_banzo_furo_min=float(v("vigas_furo_estribo_banzo_min")) * 100.0,
                                estribos_banzo_pela_largura=str(v("vigas_furo_estribos_banzo_modo")).startswith("Pela"),
                                dispensa_asw_banzo_furo=float(v("vigas_furo_dispensa_asw_banzo")),
                                suspensao_quatro_ramos_bw=float(v("vigas_furo_suspensao_quatro_ramos_bw")) * 100.0,
                                ancoragem_furo_50phi=bool(v("vigas_furo_ancoragem_50phi")))


def _bitola_comercial(phi: float) -> float:
    """A bitola da NBR 7480 mais próxima de `phi` (mm), para um valor digitado nos critérios (D-1826)."""
    from estructo.vigas import parametros as vpm
    return min(vpm.BITOLAS_MM, key=lambda b: (abs(b - phi), b))


class _SemCobrimento:
    cobrimento = None


def grelha_carregada(projeto, edificio, pavimento_id: str, ocorrencia: int = 1, normais: dict | None = None):
    """A grelha da planta com as cargas dela (`cargas.carregar_grelha`) e, D-995, a dos pilares que nascem em viga
    nela: o acúmulo das reações das grelhas de cima (cada uma pela mesma regra, de cima para baixo). S.13c (D-1055):
    `normais` (`normais_e_aco_solto`) dá a carga pela normal do pórtico enrijecido, como o TQS, e a das barras de aço
    soltas que se apoiam nas vigas (AS.9i9, D-4360)."""
    from estructo.analitico import barras_na_grelha as bg
    from estructo.analitico import pilares_nascendo as pn
    snap = grelha.carregada(projeto, edificio, pavimento_id, ocorrencia)      # PG.16: a da transferência, no global
    if snap.erros:
        return snap

    def de_cima(pav_id, k):
        s = grelha_carregada(projeto, edificio, pav_id, k, normais)
        if s.erros:
            raise ValueError(f"a grelha de cima não monta ({s.erros[0]})")
        # PG.39 (P4 do ranking): os casos da grelha de cima pelo `grelha.resolvido` (no global, os já resolvidos da
        # transferência e da própria planta; fora dele, a mesma `resolver_snapshot` de `cm.resolver_casos`)
        return s, {c.id: grelha.resolvido(s, c.id) for c in s.casos}
    if tem_pilar_nascendo(edificio, pavimento_id, ocorrencia):
        snap = pn.com_pilares_nascendo(projeto, edificio, snap, pavimento_id, ocorrencia, de_cima, normais)
    return bg.carregar(edificio, snap, pavimento_id, ocorrencia, normais)


def normais_e_aco_solto(edificio, portico) -> dict:
    """O que a grelha tira do pórtico resolvido: a normal dos pilares que nascem nela (D-1055) e as forças das barras e dos
    nós de aço soltos nas vigas (D-4360)."""
    from estructo.analitico import barras_na_grelha as bg
    from estructo.analitico import pilares_nascendo as pn
    return {**pn.normais_do_portico(edificio, portico), **bg.forcas_do_portico(edificio, portico)}


def muda_com_o_portico(edificio, pavimento_id: str, ocorrencia: int = 1) -> bool:
    """A grelha da planta tem carga que sai do pórtico: a de pilar que nasce nela ou a de aço solto apoiado nas vigas."""
    from estructo.analitico import barras_na_grelha as bg
    return tem_pilar_nascendo(edificio, pavimento_id, ocorrencia) or bool(bg.vigas_com_aco(edificio, pavimento_id))


def tem_pilar_nascendo(edificio, pavimento_id: str, ocorrencia: int = 1) -> bool:
    """S.13c: a planta recebe pilar que nasce em viga (a grelha dela muda com o pórtico, D-1055) ou segura um tirante
    (D-3853)."""
    from estructo.analitico import pilares_nascendo as pn
    return bool(pn.nascendo_na_planta(edificio, pavimento_id, ocorrencia) or pn.tirantes_na_planta(edificio, pavimento_id, ocorrencia))


def inercia_das_rpus(projeto, edificio, pavimento, ocorrencia: int = 1) -> tuple | None:
    """D-3010: no Modelo VI o TQS grava a grelha de esforços do pavimento (FOR<nnnn>M.GRE) com a inércia à flexão da
    análise global (NBR 6118:2023, 15.7.3: lajes 0,3·Ic e vigas 0,4·Ic) e as molas dos pilares inteiras; é dela que as RPUs
    tiram os momentos e o hiperestático. A grelha de serviço (GREELSM.GRE) e as do Modelo IV têm a inércia inteira.
    (laje, viga, {laje: fator do radier}) ou None."""
    from estructo.criterios import valor_efetivo
    from estructo.analitico import mola_laje
    if getattr(edificio, "modelo_estrutural", "IV") != "VI" or not getattr(pavimento, "rpus", None) or \
            valor_efetivo("lajes_prot_grelha_inercia_vi", projeto.criterios, edificio.norma,
                          edificio=edificio.id, pavimento=pavimento.id).valor != "Sim":
        return None
    return (*mola_laje.reducoes(projeto, edificio), mola_laje.redutores_proprios(projeto, edificio, pavimento.id, ocorrencia))


def grelha_das_rpus(proc: ProcessamentoGrelha) -> ProcessamentoGrelha:
    """D-3010: a grelha de que as RPUs tiram os esforços: `proc` com a inércia de `inercia_rpus` (Modelo VI) e os mesmos
    casos e combinações, resolvida uma vez e guardada com `proc`; sem ela, o próprio `proc`. As flechas, a fissuração e as
    outras lajes seguem com `proc`."""
    from estructo.analitico import mola_laje
    fatores = getattr(proc, "inercia_rpus", None)
    if not fatores:
        return proc
    guardada = proc.__dict__.get("_das_rpus")
    if guardada is None or guardada[0] is not proc.snapshot:
        snap = mola_laje.reduzida(proc.snapshot, *fatores)
        das_rpus = ProcessamentoGrelha(proc.pavimento_id, snap, {c.id: grelha.resolvido(snap, c.id) for c in snap.casos},
                                       proc.combinacoes, avisos=proc.avisos)
        guardada = proc.__dict__["_das_rpus"] = (proc.snapshot, das_rpus)
    guardada[1].combinacoes = proc.combinacoes
    return guardada[1]


def resolver_grelha(projeto, edificio, pavimento_id: str, ocorrencia: int = 1, portico=None,
                    hiperestatico: bool = True, automatico: bool = True, normais: dict | None = None) -> ProcessamentoGrelha:
    """Passos 1 e 2: a grelha da planta com as cargas, os casos resolvidos e as combinações do projeto. D-995: com a
    carga dos pilares que nascem em viga nesta planta (as grelhas de cima resolvem antes, `pilares_nascendo`).
    `portico` (`portico_resolvido`), S.13c (D-1055): a carga desses pilares pela normal do pórtico enrijecido, e a do aço solto nas vigas
    (D-4360); `normais` (`normais_e_aco_solto`): elas já lidas.
    `hiperestatico` False (VI.10b3d): sem o caso do hiperestático de protensão (a grelha de que ele sai). As RPUs sem
    o «Calcular hiperestático» (LP.4) entram com o cálculo do processamento (`hiperestatico.pavimento_efetivo`), o
    mesmo do pórtico (D-2103, critério `lajes_prot_hiperestatico_grelha`); `automatico` False, só as calculadas (o
    editor de lajes protendidas, em que o «Calcular hiperestático» parte da grelha sem o caso, como o EAGLPRO)."""
    from estructo.analitico import barras_na_grelha as bg
    if normais is None and portico is not None and (bg.tem_aco_solto(edificio) or tem_pilar_nascendo(edificio, pavimento_id, ocorrencia)):
        normais = normais_e_aco_solto(edificio, portico)
    snap = grelha_carregada(projeto, edificio, pavimento_id, ocorrencia, normais)
    if snap.erros:
        raise ValueError(f"a grelha do pavimento não monta ({snap.erros[0]})")
    coef, psi = cm.coeficientes_do_projeto(projeto, edificio)
    combs, avisos = cm.combinacoes(snap.casos, coef, psi, excepcional=cm.excepcionais_do_projeto(projeto, edificio),
                                pares_que_somam=cm.pares_do_projeto(projeto, edificio),
                                variaveis_sempre=cm.variaveis_sempre_do_projeto(projeto, edificio))     # D-469: tipo e ψ do caso do usuário
    # LP.4: hiperestático de protensão das lajes (só nesta grelha; a da transferência ao pórtico fica sem ele, D-1159)
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    fatores = inercia_das_rpus(projeto, edificio, pav, ocorrencia) if pav is not None else None      # D-3010
    if hiperestatico and pav is not None and getattr(pav, "rpus", None):
        from estructo.lajes import hiperestatico as hp
        if automatico and hp.na_grelha(projeto, edificio, pav):
            # D-2103: as RPUs sem o «Calcular hiperestático» com o do processamento, como o caso HIPER do .GRE do TQS
            base = ProcessamentoGrelha(pavimento_id, snap, {c.id: grelha.resolvido(snap, c.id) for c in snap.casos},
                                       list(combs), avisos=list(avisos), inercia_rpus=fatores)
            pav = hp.pavimento_efetivo(projeto, edificio, pav, base=lambda: base, ligado=True)
        com = hp.com_hiperestatico(snap, pav)
        if com is not snap:
            grelha.herdar_resolvidos(snap, com)
            snap = com
            combs = hp.combinacoes_com_hiperestatico(combs, *hp.gamas(projeto, edificio, pav))
        avisos = [*avisos, *hp.avisos(pav)]
    resultados = {c.id: grelha.resolvido(snap, c.id) for c in snap.casos}      # = cm.resolver_casos(snap)
    from estructo.analitico import deslocamento_absurdo as da
    return ProcessamentoGrelha(pavimento_id, snap, resultados, list(combs), avisos=list(avisos),
                               deslocamentos_absurdos=da.diagnosticos(projeto, edificio, snap, resultados),
                               inercia_rpus=fatores)


# D-379 (29/11/2026, rodada R1 da ponte TQS × Estructo): o TQS dimensiona as vigas pelos esforços do pórtico espacial
# (no edifício-exemplo, `frameBeamsTrnsf` = 1, «transferir esforços do pórtico para as vigas»); a grelha fica para as
# lajes e as flechas. Critério `vigas_esforcos`; padrão como o TQS (D-373)
# R1 da ponte (29/11/2026, Exemplo 3D, V5 do Tipo, vão 2, característico): grelha do TQS sozinha Mk+ +40,4 e −55,8 na
# face do P6; VGESFS +30,2 e −55,0; pórtico do Estructo +29,6 e −52,1. O VGESFS é o pórtico, não o maior dos dois
# modelos (o −55,0 perto da grelha era coincidência da face do P6). Padrão: pórtico; a envoltória fica como opção.
ESFORCOS_ENVOLTORIA = "Envoltória da grelha e do pórtico"
ESFORCOS_PORTICO, ESFORCOS_GRELHA = "Pórtico espacial", "Grelha do pavimento"


def modo_dos_esforcos(projeto, edificio) -> str:
    """D-379: de onde saem os esforços de dimensionamento das vigas (critério `vigas_esforcos`)."""
    from estructo import criterios as cr
    return str(cr.valor_efetivo("vigas_esforcos", projeto.criterios, edificio.norma, edificio=edificio.id).valor)


def esforcos_do_portico(projeto, edificio) -> bool:
    """D-379: o pórtico entra nos esforços das vigas (sozinho ou na envoltória com a grelha)."""
    return modo_dos_esforcos(projeto, edificio) != ESFORCOS_GRELHA


def esforco_do_portico(edificio, pavimento_id: str, viga_id: str, portico, eixo=None, segunda_ordem=None,
                       elastico: bool = False, auxiliares: dict | None = None, gama_q: float = 1.4) -> EsforcoViga:
    """D-379: `EsforcoViga` da viga pelas barras «portico» do pórtico resolvido (`portico_resolvido`: snapshot,
    resultados, combinações, avisos), lidas como as da grelha (`leitura.esforco_do_solver`, V.1c). Pavimento repetido
    (tipo): os diagramas de TODAS as ocorrências entram no mesmo esforço, com o número da ocorrência no nome, e o
    dimensionamento toma a envoltória delas (hipótese D-379, a favor da segurança: o TQS dimensiona a viga do tipo
    uma vez para todos os pisos).
    `segunda_ordem` (VI.10b3f, D-1850): {combinação: `segunda_ordem.FatorViga`}; os horizontais de cada combinação de
    ELU × 0,95·γz (15.7.2), nos três pórticos (principal, enrijecido e VTN), como a transferência do TQS. `auxiliares`
    (D-2623, `segunda_ordem.dos_auxiliares`): os fatores do enrijecido e do VTN pelo FAVt de cada um; sem eles, os mesmos.
    `elastico` (D-2310, critério `vigas_portico_elastico_com_transicao`): com o pórtico enrijecido, as combinações que
    ele resolve saem só dele e do VTN, como o TQS (o FOR0001.RSX tem os casos verticais do modelo com MULETR e os do VTN,
    sem os do elástico); True guarda também os do elástico (S.13b2, D-996)."""
    from estructo.analitico import carga_concentrada_piso as ccp
    snap, resultados, combs, _avisos = portico
    concentrada = ccp.nas_vigas(edificio, portico)                          # AS.9i4 (D-4221)
    fatores = ccp._fatores_por_nome(combs, ccp._tipos(snap), gama_q) if concentrada else {}
    if concentrada:
        snap = concentrada.snap
    # o pórtico só entra no ELU das vigas (a flecha e o serviço ficam na grelha): com vento ou desaprumo, as combinações
    # de serviço somariam casos de ELU_vertical e ELU_horizontal, que só se superpõem no ELU (Modelo IV, CAR2)
    combs = [c for c in combs if c.finalidade == cb.ELU]
    combs_aux = {"enrijecido": combs, "vtn": combs}
    if segunda_ordem:
        from estructo.vigas import segunda_ordem as so
        combs_aux = {q: so.majorar(snap, combs, (auxiliares or {}).get(q, segunda_ordem)) for q in combs_aux}
        combs = so.majorar(snap, combs, segunda_ordem)
    ocorrencias = [i.indice for i in edificio.instancias_de(pavimento_id)] or [1]
    esforcos = [lt.esforco_do_solver(snap, resultados, combs, viga_id, tipo=lt.PORTICO, ocorrencia=k, eixo=eixo)
                for k in ocorrencias]
    enrijecido = getattr(portico, "enrijecido", None)
    if enrijecido is not None:
        # S.13b2 (D-996): com pilar que nasce em viga, as vigas tomam também os diagramas do pórtico com as vigas de
        # transição enrijecidas (MULETR do TQS), e o dimensionamento, a envoltória dos dois, como o TQS: a viga de
        # transição ganha no enrijecido; as de cima, que «penduram» o pilar, no elástico
        s2, r2 = enrijecido
        if concentrada:
            s2 = ccp.nas_vigas(edificio, portico, " (transição enrijecida)").snap
        extras = [lt.esforco_do_solver(s2, r2, combs_aux["enrijecido"], viga_id, tipo=lt.PORTICO, ocorrencia=k, eixo=eixo)
                  for k in ocorrencias]
        # D-2310: obra-padrão, Cobertura, V5 no P16 (pilar que nasce na V5 da Transição): a VGESFS do TQS dá Mk− no
        # P7 −39,7 kN·m = VTN (−39,5); o elástico daria −43,7 e a reação no P16 −33,9 contra −27,6. Do elástico fica só
        # a combinação que o enrijecido não monta (2ª ordem, D-996)
        def _sem_as_do_enrijecido(e, x):
            if elastico:
                return e.diagramas
            nomes = {d.nome for d in x.diagramas}
            return tuple(d for d in e.diagramas if d.nome not in nomes)
        esforcos = [replace(e, diagramas=_sem_as_do_enrijecido(e, x) +
                            tuple(replace(d, nome=f"{d.nome} (transição enrijecida)") for d in x.diagramas),
                            avisos=e.avisos + tuple(a for a in x.avisos if a not in e.avisos))
                    for e, x in zip(esforcos, extras)]
    vtn = getattr(portico, "vtn", None)
    if vtn is not None:
        # S.11e3g (D-1054): também os diagramas do VTN (verticais com a área dos pilares × MULAXI), envoltória como o TQS
        s3, r3 = vtn
        if concentrada:
            s3 = ccp.nas_vigas(edificio, portico, " (VTN)").snap
        extras = [lt.esforco_do_solver(s3, r3, combs_aux["vtn"], viga_id, tipo=lt.PORTICO, ocorrencia=k, eixo=eixo)
                  for k in ocorrencias]
        esforcos = [replace(e, diagramas=e.diagramas + tuple(replace(d, nome=f"{d.nome} (VTN)") for d in x.diagramas),
                            avisos=e.avisos + tuple(a for a in x.avisos if a not in e.avisos))
                    for e, x in zip(esforcos, extras)]
    if concentrada:
        esforcos = [replace(e, diagramas=e.diagramas + ccp.dos_porticos(edificio, portico, e.diagramas, viga_id, k, eixo, fatores))
                    for k, e in zip(ocorrencias, esforcos)]
    if segunda_ordem:
        from estructo.vigas import segunda_ordem as so
        extra = so.avisos(segunda_ordem) + so.avisos_dos_auxiliares(auxiliares)
        esforcos = [replace(e, avisos=e.avisos + tuple(a for a in extra if a not in e.avisos)) for e in esforcos]
    from estructo.aplicacoes import etapas_no_calculo as ec
    das_etapas = ec.diagramas_da_viga(portico, pavimento_id, viga_id)          # PRE.10: a envoltória com as etapas de montagem
    if len(esforcos) == 1:
        return replace(esforcos[0], diagramas=esforcos[0].diagramas + das_etapas) if das_etapas else esforcos[0]
    diagramas = tuple(replace(d, nome=f"{d.nome} (ocorrência {k})")
                      for k, e in zip(ocorrencias, esforcos) for d in e.diagramas) + das_etapas
    avisos = tuple(a for e in esforcos for a in e.avisos)
    return EsforcoViga(viga_id, esforcos[0].origem, diagramas,
                       f"{esforcos[0].identificacao}; ocorrências {', '.join(map(str, ocorrencias))}", avisos)


def _elastico_com_transicao(projeto, edificio) -> bool:
    """D-2310: critério `vigas_portico_elastico_com_transicao` (0, como o TQS; 1 = envoltória com o elástico, D-996)."""
    from estructo import criterios as cr
    return float(cr.valor_efetivo("vigas_portico_elastico_com_transicao", projeto.criterios, edificio.norma,
                                  edificio=edificio.id).valor) >= 0.5


def envoltoria_grelha_portico(grelha: EsforcoViga, portico: EsforcoViga) -> EsforcoViga:
    """D-379: um esforço com os diagramas da grelha e os do pórtico (nomes com a origem); o dimensionamento toma a
    envoltória entre eles (`EsforcoViga.envoltoria`). Opção do critério, a favor da segurança; o TQS usa o pórtico."""
    diagramas = tuple(replace(d, nome=f"{d.nome} (grelha)") for d in grelha.diagramas) + \
        tuple(replace(d, nome=f"{d.nome} (pórtico)") for d in portico.diagramas)
    return EsforcoViga(grelha.viga_id, grelha.origem, diagramas,
                       f"envoltória: {grelha.identificacao} | {portico.identificacao}", grelha.avisos + portico.avisos)


def processar_pavimento(projeto, edificio, pavimento_id: str, ocorrencia: int = 1,
                        vigas: list[str] | None = None, servico: bool = True, andamento=None,
                        portico=None) -> ProcessamentoGrelha:
    """Passos 1 a 6 para as vigas (não protendidas) da planta, ou só as de `vigas` (ids). Uma viga que não fecha
    fica com `erro` e não derruba as outras (VIG-01 na Central). `andamento(feitos, total, texto)`: chamado antes de
    cada viga no ELU e na flecha (janela de andamento do processamento global, 22/11/2026); a exceção que ele levantar
    (cancelamento) interrompe o processamento. `portico`: o pórtico resolvido (`portico_resolvido`); com ele e o
    critério `vigas_esforcos` no pórtico (D-379), o ELU das vigas sai do pórtico e a flecha continua pela grelha."""
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    escolhidas = [v for v in pav.vigas if not v.perfil and not el.viga_protendida_no_detalhe(v) and (vigas is None or v.id in vigas)]
    total = 1 + len(escolhidas) * (2 if servico else 1)
    feitos = 0

    def avisar(texto):
        if andamento is not None:
            andamento(feitos, total, texto)
    avisar("resolvendo a grelha")
    proc = resolver_grelha(projeto, edificio, pavimento_id, ocorrencia, portico=portico)
    feitos += 1
    figuras = en.figuras_ativas(edificio, pavimento_id) if escolhidas else None      # PG.23: uma vez por planta
    for v in escolhidas:
        avisar(f"{v.nome}: esforços e dimensionamento")
        feitos += 1
        vp = VigaProcessada(v.id, v.nome)
        proc.vigas[v.id] = vp
        _dimensionar(proc, projeto, edificio, pav, v, vp, ocorrencia, portico, figuras)
        _avisar_detalhada_como_armada(v, vp)
    suspensoes(proc, projeto, edificio)
    _pilares_nascendo(proc, edificio, pavimento_id)
    if servico and not flechas_ligadas(projeto, edificio):
        _avisar_sem_flechas(proc)
        return proc
    if servico:
        def por_flecha(texto, n=1):
            nonlocal feitos
            avisar(texto)
            feitos += n
        _flechas_da_planta(proc, projeto, edificio, ocorrencia, por_flecha)
    return proc


def _avisar_detalhada_como_armada(v, vp: VigaProcessada) -> None:
    if el.protendida_detalhada_como_armada(v):
        vp.avisos.append("protendida no TQS sem cabos do TQS: detalhada como concreto armado, com a armadura "
                         "do TQS (D-1542)")


def trocar_pelo_portico(proc: ProcessamentoGrelha, projeto, edificio, portico, ocorrencia: int = 1) -> None:
    """D-379: refaz o ELU (esforço, dimensionamento, armação e suspensões) das vigas já processadas pela grelha com os
    esforços do pórtico, quando o critério pede. É o caminho do processamento global com processos: a grelha de cada
    planta roda num processo enquanto o pórtico roda em outro, e a troca vem depois, antes das flechas."""
    if portico is None or not esforcos_do_portico(projeto, edificio):
        return
    pav = next(p for p in edificio.pavimentos if p.id == proc.pavimento_id)
    figuras = None
    for v in pav.vigas:
        vp = proc.vigas.get(v.id)
        if vp is None or el.viga_protendida_no_detalhe(v):
            continue
        if figuras is None:
            figuras = en.figuras_ativas(edificio, pav.id)                          # PG.23: uma vez por planta
        novo = VigaProcessada(v.id, v.nome, protensao=vp.protensao)
        _dimensionar(proc, projeto, edificio, pav, v, novo, ocorrencia, portico, figuras)
        _avisar_detalhada_como_armada(v, novo)
        proc.vigas[v.id] = novo
    suspensoes(proc, projeto, edificio)
    _pilares_nascendo(proc, edificio, proc.pavimento_id)


def _flechas_da_planta(proc, projeto, edificio, ocorrencia, avisar=lambda texto, n=1: None) -> None:
    """Passo 6 (ELS pela grelha, D-287; com o critério, uma grelha não linear por pavimento, D-825)."""
    from estructo.analitico import carga_concentrada_piso as ccp
    if grelha_por_pavimento(projeto, edificio):
        # L.6g (D-825): uma grelha não linear para todas as vigas da planta, com o aço real de todas
        avisar("flechas: grelha não linear do pavimento", len(proc.vigas))
        com = ccp.na_flecha(projeto, edificio, proc, _dados_das_vigas(proc), ocorrencia)              # D-4226
        _gravar_flechas(proc, flechas_do_pavimento(com.snapshot, com.combinacoes, projeto, edificio,
                                                   _dados_das_vigas(proc), ocorrencia,
                                                   armaduras_das_lajes(proc, projeto, edificio, ocorrencia)))
        return
    for vp in proc.vigas.values():
        avisar(f"{vp.nome}: flecha")
        if vp.ok and vp.armacao is not None:
            try:
                vp.flechas = tuple(_flechas(proc, projeto, edificio, vp, ocorrencia))
            except (ValueError, KeyError, RuntimeError) as erro:   # ELS que não fecha não desfaz o ELU: fica como aviso
                vp.avisos.append(f"flecha não calculada ({erro})")


def esforco_de_calculo(proc, projeto, edificio, vp: VigaProcessada, ocorrencia: int, portico,
                       combinacoes=None) -> tuple[EsforcoViga, bool]:
    """D-379: (esforço de dimensionamento da viga, se o pórtico entra nele): do pórtico, da grelha ou a envoltória, pelo
    critério `vigas_esforcos`. `combinacoes`: as da grelha para esta viga (None = as do pavimento)."""
    pelo_portico = None
    if portico is not None and esforcos_do_portico(projeto, edificio):
        try:
            from estructo.analitico.combinacoes import coeficientes_do_projeto
            from estructo.vigas import segunda_ordem as so              # VI.10b3f (D-1850): 0,95·γz, 15.7.2
            pelo_portico = esforco_do_portico(edificio, proc.pavimento_id, vp.viga_id, portico, eixo=vp.entrada.eixo,
                                              segunda_ordem=so.do_projeto(projeto, edificio, portico),
                                              elastico=_elastico_com_transicao(projeto, edificio),
                                              auxiliares=so.dos_auxiliares(projeto, edificio, portico),
                                              gama_q=coeficientes_do_projeto(projeto, edificio)[0].gama_q)
        except lt.ErroLeitura as erro:            # D-379: sem a viga no pórtico, fica a grelha, com aviso
            vp.avisos.append(f"esforços pela grelha: a viga não sai do pórtico ({erro})")
    if pelo_portico is not None and modo_dos_esforcos(projeto, edificio) == ESFORCOS_PORTICO:
        return pelo_portico, True
    combs = proc.combinacoes if combinacoes is None else combinacoes
    if (outras := sdo.outras(projeto, edificio, proc)) is None:
        snap, resultados = proc.snapshot, proc.resultados
    else:                                         # D-4228: o steel deck das outras ocorrências do piso
        snap, resultados, combs = outras.snapshot, outras.resultados, [*combs, *outras.repetidas(combs)]
    esforco = lt.esforco_do_solver(snap, resultados, combs, vp.viga_id, ocorrencia=ocorrencia, eixo=vp.entrada.eixo)
    if pelo_portico is not None:                  # D-379: opção envoltória (o padrão é o pórtico, como o TQS)
        return envoltoria_grelha_portico(esforco, pelo_portico), True
    return esforco, False


def regra_das_vigas_soltas(projeto, edificio) -> tuple[float, bool] | None:
    """D-3917: (distância livre que ainda liga duas vigas, lançamento do Estructo e não lido do TQS), como o pórtico e a grelha as usam;
    None com o critério desligado."""
    from estructo import criterios as cr

    def valor(k):
        return float(cr.valor_efetivo(k, getattr(projeto, "criterios", ()) or (), edificio.norma, edificio=edificio.id).valor)
    if valor("portico_vigas_sem_contato_soltas") < 0.5:
        return None
    return valor("portico_vigas_sem_contato_folga"), valor("vigas_canto_desenhado_liga") >= 0.5


def _dimensionar(proc, projeto, edificio, pav, v, vp: VigaProcessada, ocorrencia: int, portico,
                 figuras: list | None = None) -> None:
    """Passos 3 a 5 de uma viga: esforço (da grelha ou, D-379, do pórtico), dimensionamento e armação. `figuras`: as
    do pavimento (`entrada.figuras_ativas`), calculadas uma vez para a planta (PG.23)."""
    pavimento_id = pav.id
    try:
        vp.entrada = en.entrada_da_viga(edificio, pavimento_id, v.id, figuras, soltas=regra_das_vigas_soltas(projeto, edificio))
        _desnivel_de_laje(proc, projeto, edificio, pav, v, vp)                  # FR.4c2 (D-1167)
        _mesas(proc, projeto, edificio, v, vp, ocorrencia)                      # VT.1 (D-1630)
        _secao_da_peca(proc, projeto, edificio, pav, v, vp)                     # PRE.6d (D-2923)
        _lajes_do_corte(pav, v, vp)                                             # VT.1b (D-1633)
        vp.esforco, do_portico = esforco_de_calculo(proc, projeto, edificio, vp, ocorrencia, portico)
        if do_portico:
            vp.carga_de_fora = carga_concentrada_piso.de_fora_da_grelha(edificio, proc, portico, vp.entrada, ocorrencia)
        if vp.entrada.inclinacao:                 # rampa: abscissas da grelha em verdadeira grandeza (D-417)
            vp.esforco = esf.em_verdadeira_grandeza(vp.esforco, 1.0 / math.cos(vp.entrada.inclinacao))
        par = parametros_da_viga(projeto, edificio, pav, v, vp.entrada)
        if guarda_corpo.aplicar(projeto, edificio, v, vp):                      # AS.5e (D-3725): torção de equilíbrio, nunca desprezada
            par = replace(par, torcao_limite_trd2=0.0)
        try:
            vp.dimensionamento = dm.dimensionar_viga(vp.entrada, vp.esforco, par)
        except ValueError as erro:                       # ErroDimensionamento e os erros de entrada dos motores
            if not getattr(v, "armadura_tqs", None) or not _tem_torcao(vp.esforco):
                raise
            # D-1013 (T.5N2d): a viga com a armadura do TQS sai com o detalhe dele mesmo quando o Estructo não a
            # dimensiona por causa da torção (OBRA-5: vigas de 12 cm, A/u > bw − 2·c1, 17.5.1.4.1). O erro
            # continua no resultado da viga (Central, `erro_calculo`); o dimensionamento sem a torção serve só para
            # montar o desenho (cortes), que sai sem as exigências do cálculo (`viga_desenho.documento(sem_calculo=)`),
            # que seriam contra a segurança
            vp.erro_calculo = str(erro)
            vp.dimensionamento = dm.dimensionar_viga(vp.entrada, _sem_torcao(vp.esforco), par)
            vp.avisos.append(f"não dimensionada pelo Estructo ({erro}); detalhe com a armadura do TQS, sem a "
                             "conferência do cálculo (D-1013)")
        if getattr(v, "armadura_tqs", None):              # T.5N2: posições do TQS no lugar da armação calculada
            from estructo.tqs.armadura_vigas import armacao_importada
            pv = vp.dimensionamento.parametros
            vp.armacao = armacao_importada(vp.entrada, v.armadura_tqs, am.ACO_TABELA.get(pv.fyk, "50A"),
                                           pv.cobrimento * am.CM)
        else:
            vp.armacao = am.armar_viga(vp.dimensionamento, parametros_armacao(projeto, edificio, v))
        if getattr(v, "edicoes_armadura", None) and not getattr(v, "armadura_tqs", None):           # «Juntar ferros»/«Agrupar» do editor (23/11/2026)
            from estructo.vigas import juncao
            vp.armacao_calculo = vp.armacao
            vp.armacao, avisos_juncao = juncao.aplicar(vp.armacao, vp.dimensionamento, v.edicoes_armadura)
            vp.dimensionamento = am.refazer_furos(vp.dimensionamento, vp.armacao,
                                                  parametros_armacao(projeto, edificio, v))      # V.6c4b2
            vp.avisos += avisos_juncao
        if vp.erro_calculo is None:                       # V.6c4b2: a alínea d) de 13.2.5.1 nas barras da armação
            vp.dimensionamento = am.conferir_furos(vp.dimensionamento, vp.armacao,
                                                   parametros_armacao(projeto, edificio, v))
    except (en.ErroEntradaViga, lt.ErroLeitura, dm.ErroDimensionamento, ValueError) as erro:
        vp.erro = str(erro)
        return
    if vp.erro_calculo is None:
        # D-2707: com os critérios da armação; sem eles o porta-estribos ancorado não contava e saía aviso falso
        par_arm = parametros_armacao(projeto, edificio, v)
        barras = vp.armacao.barras
        if getattr(v, "armadura_tqs", None):          # as do TQS vêm sem o MRd por barra: sem a marca «resistiam 0,00»
            barras = [replace(b, mrd_barra=1e-3) if b.papel == am.PRINCIPAL and b.mrd_barra <= 0 else b for b in barras]
        vp.avisos += list(vp.dimensionamento.avisos) + list(am.cobertura(barras, vp.dimensionamento, par_arm, final=True))
        if barras is vp.armacao.barras:               # no desenho do TQS a falta fica só no aviso (a ponta dele é a referência)
            vp.sem_barra = am.sem_barra(barras, vp.dimensionamento, par_arm)
            vp.falta_no_apoio = am.falta_no_apoio(barras, vp.dimensionamento)
        if secao_peca.trabalha_como_peca(edificio, v) and lig.solidarizada(v):
            if proc.ligacoes is None:
                proc.ligacoes = lig.ligacoes(edificio, pavimento_id, ocorrencia, getattr(projeto, "criterios", ()) or ())
            vp.ligacao = conferir_armadura(proc.ligacoes.get(v.id, ()), vp.entrada, vp.dimensionamento, vp.armacao.barras)          # PRE.6c
        _fissuracao(projeto, edificio, v, vp, esforco_de_servico(proc, v.id, vp, ocorrencia, projeto, edificio))


def secao_t_ligada(projeto, edificio, viga) -> bool:
    """VT.1 (D-1630): critério `vigas_secao_t` (padrão 1, como o TQS)."""
    from estructo import criterios as cr
    return float(cr.valor_efetivo("vigas_secao_t", getattr(projeto, "criterios", ()) or (), edificio.norma,
                                  edificio=edificio.id, elemento=viga.id).valor) >= 0.5


def mesas_da_viga(snapshot, viga_id: str, inclinacao: float = 0.0, todas: bool = False, inferior: bool = False) -> tuple:
    """VT.1 (D-1630): ((s0, s1, b_esq, hf_esq, b_dir, hf_dir), ...) em m das barras de viga da grelha com seção T
    (`grelha_secao_t`: a mesa do pórtico pela 14.6.2.2, K.3d7a), pelo trecho do eixo de cada barra (`OrigemAnalitica.
    intervalo`); barra retangular entra com abas nulas. Na rampa, as abscissas em verdadeira grandeza (D-417). `todas`: também as da
    peça pré-moldada em I, T, L, calha ou com capa, medidas a partir da alma dela (PRE.6d). `inferior`: as abas de baixo da viga
    invertida (D-3153), no mesmo formato."""
    if snapshot is None:
        return ()
    secoes = {s.id: s for s in snapshot.secoes}
    k = 1.0 / math.cos(inclinacao) if inclinacao else 1.0
    saida = []
    for b in snapshot.barras:
        if b.tipo != "grelha_viga":
            continue
        o = next((o for o in b.origem if o.elemento_id == viga_id and o.motivo == "trecho_viga"
                  and o.intervalo is not None), None)
        if o is None:
            continue
        sec = secoes.get(b.secao_id)
        dims = dict(sec.dimensoes) if sec is not None and sec.forma in ("T", secao_peca.FORMA) else {}
        if sec is not None and sec.forma == secao_peca.FORMA and not todas and not secao_peca.e_o_retangulo(dims):
            dims = {}
        if inferior:
            # a da flexão existe também ao lado da treliçada, onde a rigidez é a da alma
            be, bd, hf = (float(dims.get(f"{c}_flexao", dims.get(c, 0.0))) for c in ("b_esq_inf", "b_dir_inf", "hf_inf"))
            saida.append((o.intervalo[0] * k, o.intervalo[1] * k, be, hf, bd, hf))
            continue
        # D-2363: a mesa da flexão, quando maior que a da rigidez (meio vazio da nervurada só na grelha/pórtico)
        saida.append((o.intervalo[0] * k, o.intervalo[1] * k, float(dims.get("b_esq_flexao", dims.get("b_esq", 0.0))),
                      float(dims.get("hf_esq_flexao", dims.get("hf_esq", 0.0))), float(dims.get("b_dir_flexao", dims.get("b_dir", 0.0))),
                      float(dims.get("hf_dir_flexao", dims.get("hf_dir", 0.0)))))
    saida.sort()
    if not any(m[2] > 0 or m[4] > 0 for m in saida):
        return ()
    return tuple(saida)


def _mesas(proc, projeto, edificio, v, vp: VigaProcessada, ocorrencia: int = 1) -> None:
    """VT.1 (D-1630): a mesa colaborante da grelha vai na entrada da viga (`VigaEntrada.mesas`) para a flexão em T. A viga do nível
    auxiliar não está na grelha do piso: a mesa dela (o patamar da escada) sai da grelha do nível dela (D-3876)."""
    if not secao_t_ligada(projeto, edificio, v):
        return
    snapshot, nivel = proc.snapshot, getattr(v, "nivel_auxiliar", 0)
    if snapshot is not None and nivel:
        from estructo.analitico import grelha
        try:
            snapshot = grelha.carregada(projeto, edificio, proc.pavimento_id, ocorrencia, nivel)
        except (ValueError, KeyError) as erro:      # a grelha do nível que não sai não derruba o dimensionamento da viga
            vp.avisos.append(f"viga do nível auxiliar dimensionada sem a mesa da laje ({erro})")
            return
    mesas = mesas_da_viga(snapshot, v.id, vp.entrada.inclinacao)
    mesas_inf = mesas_da_viga(snapshot, v.id, vp.entrada.inclinacao, inferior=True)
    if mesas or mesas_inf:
        from estructo import criterios as cr
        curta = cr.valor_efetivo("portico_mesa_ponta_curta", getattr(projeto, "criterios", ()) or (), edificio.norma,
                                 edificio=edificio.id)
        vp.entrada = replace(vp.entrada, mesas=mesas, mesas_inf=mesas_inf, ponta_curta=float(curta.valor))


def _secao_da_peca(proc, projeto, edificio, pav, v, vp: VigaProcessada) -> None:
    """PRE.6d (D-2923): a seção da peça pré-moldada, com a capa, que a grelha usou vai na entrada da viga: a alma, as larguras das
    faces, a mesa de cima e a seção bruta da armadura mínima. A caixa da entrada sobe até o topo da capa."""
    secoes = {s.id: dict(s.dimensoes) for s in proc.snapshot.secoes if s.forma == secao_peca.FORMA} if proc.snapshot else {}
    dims = [secoes[b.secao_id] for b in proc.snapshot.barras if b.secao_id in secoes
            and any(o.elemento_id == v.id and o.motivo == "trecho_viga" for o in b.origem)] if secoes else []
    if not dims:
        return

    def menor(chave: str) -> float:
        return min(d[chave] for d in dims)
    # o trecho em que a peça é o retângulo, noutra seção da mesma viga
    ret = {s.id: dict(s.dimensoes) for s in proc.snapshot.secoes if s.forma == "Retangular"}
    lisos = [(d["b"], d["h"]) for d in (ret[b.secao_id] for b in proc.snapshot.barras if b.secao_id in ret and any(
        o.elemento_id == v.id and o.motivo == "trecho_viga" for o in b.origem))]
    w_liso, a_liso = max((b * h * h / 6.0 for b, h in lisos), default=0.0), max((b * h for b, h in lisos), default=0.0)

    def maior(chave: str) -> float:
        return max(d[chave] for d in dims)
    caixa = all(secao_peca.e_o_retangulo(d) for d in dims)
    acima = max(d["h"] - d["h_peca"] for d in dims)
    fck = float(edificio.fck_do_pavimento(pav)) if any(d["topo_local"] for d in dims) else 0.0
    ent = vp.entrada
    vp.entrada = replace(
        ent, h=ent.h + acima, furos=tuple(replace(f, topo=f.topo + acima) for f in ent.furos), secoes=tuple((s, b, h + acima) for s, b, h in ent.secoes),
        mesas=ent.mesas if caixa else mesas_da_viga(proc.snapshot, v.id, ent.inclinacao, todas=True),
        peca=en.SecaoDaPeca(None if caixa else menor("bw"), menor("b_fundo"), menor("b_topo"), max(maior("w_inf"), w_liso),
                            max(maior("w_sup"), w_liso), max(maior("area_peca"), a_liso), fck, fck if acima > 1e-6 else 0.0, acima,
                            menor("mesa_fundo"), maior("envolve_fundo"), maior("envolve_topo"), int(menor("paredes"))))


def lajes_ao_lado(pav, viga, entrada) -> tuple:
    """VT.1b (D-1633): as lajes encostadas na viga, por vão, para o corte (`VigaEntrada.lajes_lado`): no meio de cada
    vão, um ponto a meia largura da viga mais 2 cm de cada lado do eixo; a laje (sem furo nem abertura ali) que contém
    o ponto entra com o topo relativo ao topo da viga e a espessura (a capa, na nervurada e na treliçada, como a mesa
    da grelha, D-1056). A laje que não toca a altura da viga fica de fora."""
    from estructo.geometria import poligonos as pg
    from estructo.modelo import desnivel_do_nivel
    eixo = [tuple(map(float, q)) for q in entrada.eixo]
    if len(eixo) < 2:
        return ()
    k = math.cos(entrada.inclinacao) if entrada.inclinacao else 1.0       # s da entrada em verdadeira grandeza
    furos = {}
    for a in getattr(pav, "aberturas", ()) or ():
        if len(getattr(a, "contorno", ()) or ()) >= 3:
            furos.setdefault(a.laje_id, []).append([tuple(map(float, q)) for q in a.contorno])
    lajes = [la for la in pav.lajes if len(la.contorno or ()) >= 3]
    saida = []
    for vao in entrada.vaos:
        s = 0.5 * (vao.s0 + vao.s1) * k
        acc, m, d = 0.0, None, None
        for a, b in zip(eixo, eixo[1:]):
            L = math.dist(a, b)
            if L > 1e-9 and (acc + L >= s - 1e-9 or (a, b) == (eixo[-2], eixo[-1])):
                t = min(max((s - acc) / L, 0.0), 1.0)
                m, d = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
                break
            acc += L
        if m is None:
            continue
        sv = 0.5 * (vao.s0 + vao.s1)
        b_v, h_v = entrada.secao_vao(vao) if entrada.secoes else (entrada.b, entrada.h)
        topo_v = desnivel_do_nivel(pav, getattr(viga, "nivel_auxiliar", 0)) + (
            entrada.desnivel(sv) + min(dd for _s, dd in entrada.desniveis) if entrada.desniveis else float(viga.dfs or 0.0))
        for lado, n in (("esq", (-d[1], d[0])), ("dir", (d[1], -d[0]))):
            q = (m[0] + n[0] * (b_v / 2 + 0.02), m[1] + n[1] * (b_v / 2 + 0.02))
            for la in lajes:
                if pg.ponto_no_poligono(q, la.contorno) == pg.FORA:
                    continue
                vazios = [f for f in (getattr(la, "furos", ()) or ()) if len(f) >= 3] + furos.get(la.id, [])
                if any(pg.ponto_no_poligono(q, f) != pg.FORA for f in vazios):
                    continue
                esp = float(la.espessura)
                capa = float(getattr(getattr(la, "nervura", None), "capa", 0.0) or 0.0)
                if la.tipo != "Maciça" and capa > 0.0:
                    esp = capa
                topo = desnivel_do_nivel(pav, getattr(la, "nivel_auxiliar", 0)) + float(la.rebaixo or 0.0) - topo_v
                if esp > 0.0 and topo < h_v - 1e-6 and topo + esp > 1e-6:
                    saida.append((vao.s0, vao.s1, lado, round(topo, 4), round(esp, 4)))
                break
    return tuple(saida)


def _lajes_do_corte(pav, v, vp: VigaProcessada) -> None:
    """VT.1b (D-1633): as lajes encostadas vão na entrada da viga para o desenho do corte."""
    try:
        lajes = lajes_ao_lado(pav, v, vp.entrada)
    except (ValueError, AttributeError, TypeError) as erro:     # o desenho do corte não derruba o dimensionamento
        vp.avisos.append(f"corte da viga sem as lajes ao lado ({erro})")
        return
    if lajes:
        vp.entrada = replace(vp.entrada, lajes_lado=lajes)


def _desnivel_de_laje(proc, projeto, edificio, pav, v, vp: VigaProcessada) -> None:
    """FR.4c2 (procedimento França 9504, D-1167): o negativo da laje junto da viga de desnível, pela grelha, vai na
    entrada da viga (`VigaEntrada.desnivel_laje`) para somar num ramo do estribo. Na rampa, o eixo da entrada já está
    em planta e as abscissas em verdadeira grandeza."""
    import dataclasses
    from estructo.vigas import desnivel_laje as dl
    try:
        est = dl.do_pavimento(proc, projeto, edificio, pav, v, list(vp.entrada.eixo), vp.entrada.inclinacao)
    except (ValueError, KeyError) as erro:      # a extração que falha não derruba o dimensionamento da viga
        vp.avisos.append(f"viga de desnível: o negativo da laje não foi lido da grelha ({erro}); conferir o estribo "
                         "à mão (D-1167)")
        return
    if est:
        vp.entrada = dataclasses.replace(vp.entrada, desnivel_laje=est,
                                         desnivel_laje_minima=dl.minima(projeto, edificio, v))
        md = max(m for _s, m in est)
        vp.avisos.append(f"viga de desnível entre lajes: o negativo da laje (até {md:.2f} kN·m/m) entra num ramo do "
                         "estribo (procedimento França 9504, D-1167)".replace(".", ","))


def esforco_de_servico(proc, viga_id: str, vp: VigaProcessada, ocorrencia: int | None, projeto, edificio) -> EsforcoViga:
    """VT.2 (D-1681): o esforço da abertura de fissuras. Com os esforços pelo pórtico (D-379, o padrão), o ELU vem do
    pórtico e o serviço fica na grelha do pavimento (o pórtico só leva as combinações de ELU, ver
    `esforco_do_portico`): os diagramas ELS-FREQ da grelha entram junto dos do pórtico, como a flecha (D-287). Antes,
    sem ELS-FREQ, a abertura de fissuras não era verificada em nenhuma viga do edifício. Sem grelha ou com o serviço
    já no esforço, fica o esforço da viga. Com a carga concentrada do steel deck, também os da frequente com ela (D-4226); com
    outro steel deck noutra ocorrência do piso, os da frequente dela (D-4228)."""
    from estructo.analitico import carga_concentrada_piso as ccp
    from estructo.vigas.esforcos import ELS_FREQ
    esforco = vp.esforco
    if esforco is None or getattr(proc, "snapshot", None) is None:
        return esforco
    proc = sdo.com_as_outras(projeto, edificio, proc)
    concentradas = [n for n in (ccp.na_grelha_das_vigas(edificio, proc), ccp.na_grelha_de_fora(proc, [vp])) if n is not None]
    ja_tem = bool(esforco.do_tipo(ELS_FREQ))
    if ja_tem and not concentradas:
        return esforco

    def ler(snap):
        return lt.esforco_do_solver(snap, proc.resultados, proc.combinacoes, viga_id, ocorrencia=ocorrencia, eixo=vp.entrada.eixo)
    try:
        grelha = ler(proc.snapshot)
    except (lt.ErroLeitura, ValueError, KeyError):
        return esforco
    if concentradas:
        psi1 = cm.coeficientes_do_projeto(projeto, edificio)[1][1]
        fatores = {c.nome: f for c, f in zip(proc.combinacoes, ccp._fatores_das(proc.combinacoes, ccp._tipos(proc.snapshot), 0.0, psi1)) if c.finalidade == cb.FREQUENTE}
        try:
            com_ela = [d for n in concentradas for d in n.diagramas(ler(n.snap).do_tipo(ELS_FREQ), viga_id, ocorrencia, vp.entrada.eixo, fatores)]
        except (lt.ErroLeitura, ValueError, KeyError) as erro:
            vp.avisos.append(f"abertura de fissuras sem a carga concentrada do steel deck ({erro})")
            com_ela = []
        grelha = replace(grelha, diagramas=(*(() if ja_tem else grelha.diagramas), *com_ela))
    if vp.entrada.inclinacao:                     # rampa: abscissas da grelha em verdadeira grandeza (D-417)
        grelha = esf.em_verdadeira_grandeza(grelha, 1.0 / math.cos(vp.entrada.inclinacao))
    freq = grelha.do_tipo(ELS_FREQ)
    if not freq:
        return esforco
    return replace(esforco, diagramas=tuple(esforco.diagramas) + tuple(freq))


def esforco_do_peso_proprio(proc, viga_id: str, vp: VigaProcessada, ocorrencia: int | None) -> EsforcoViga | None:
    """PRE.11a (D-2925): o esforço da viga pré-moldada na montagem, sem γf: o caso do peso próprio (peça, laje e capa), que a grelha
    resolve com a viga articulada. None sem a grelha ou sem esse caso."""
    from estructo.analitico import combinacoes as cm
    snap = getattr(proc, "snapshot", None)
    if snap is None or "PP" not in proc.resultados or all(c.id != "PP" for c in snap.casos):
        return None
    soma = cm.CombinacaoAnalise("montagem", cb.ELU, (("PP", 1.0),))
    try:
        esforco = lt.esforco_do_solver(snap, proc.resultados, [soma], viga_id, ocorrencia=ocorrencia, eixo=vp.entrada.eixo)
    except (lt.ErroLeitura, ValueError, KeyError):
        return None
    return esf.em_verdadeira_grandeza(esforco, 1.0 / math.cos(vp.entrada.inclinacao)) if vp.entrada.inclinacao else esforco


def esforcos_da_flecha_da_peca(proc, projeto, edificio, viga_id: str, vp: VigaProcessada, ocorrencia: int | None) -> list[tuple]:
    """PRE.11c (D-2929): [(demais permanentes, tudo menos o peso próprio)], um par de `EsforcoViga` por quase permanente, com as cargas
    vezes o fator do módulo (D-2603). Vazia sem a grelha ou sem a combinação."""
    from estructo.analitico import carga_concentrada_piso as ccp
    from estructo.analitico import combinacoes as cm
    from estructo.analitico import els_grelha as eg
    from estructo.fundacoes.blocos.processamento import tipos_dos_casos
    from estructo.lajes import hiperestatico as hp
    snap = getattr(proc, "snapshot", None)
    if snap is None:
        return []
    proc = ccp.na_flecha(projeto, edificio, proc, [(viga_id, vp.armacao, vp.dimensionamento, vp.entrada)], ocorrencia)
    snap = proc.snapshot

    def ler(parcelas):
        soma = cm.CombinacaoAnalise("flecha", cb.ELU, tuple(parcelas))
        e = lt.esforco_do_solver(snap, proc.resultados, [soma], viga_id, ocorrencia=ocorrencia, eixo=vp.entrada.eixo)
        return esf.em_verdadeira_grandeza(e, 1.0 / math.cos(vp.entrada.inclinacao)) if vp.entrada.inclinacao else e
    saida, tipos = [], tipos_dos_casos(snap)
    for variante in hp.variantes_de_flecha(proc.combinacoes):
        qp = hp.qp_de_flecha(variante, projeto, edificio)
        if qp is None:
            continue
        imediata, permanentes, _resto = eg.grupos_da_flecha(qp, tipos)
        try:
            saida.append((ler([(c, k if c in permanentes else 0.0) for c, k in qp.parcelas]),
                          ler([(c, 0.0 if c in imediata else k) for c, k in qp.parcelas])))
        except (lt.ErroLeitura, ValueError, KeyError):
            return []
    return saida


def _fissuracao(projeto, edificio, viga, vp: VigaProcessada, esforco: EsforcoViga | None = None) -> None:
    """Passo 6 (ELS, D-287): abertura de fissuras de 17.3.3.2 com o momento da combinação frequente e as barras da
    armação (`fissuracao.verificar_fissuracao`, testada em test_vigas_v4b2_fissuracao.py); wk,lim da Tabela 13.4 pela
    CAA do projeto. Conta por seção, sem grelha: vai junto do ELU (serve também ao processamento global). `esforco`:
    o de serviço (`esforco_de_servico`); sem ele, o da viga."""
    from estructo.vigas import els
    from estructo.vigas import fissuracao as fs
    caa = getattr(edificio, "caa_projeto", "II")
    try:
        vp.fissuracao = fs.verificar_fissuracao(vp.dimensionamento, vp.armacao, esforco or vp.esforco,
                                                fs.ParametrosServico(caa=caa if caa in els.CAA else "II"),
                                                parametros_armacao(projeto, edificio, viga))
    except (ValueError, KeyError, ZeroDivisionError) as erro:      # ELS que não fecha não desfaz o ELU
        vp.avisos.append(f"abertura de fissuras não verificada ({erro})")


def viga_do_tqs_sem_esforcos(projeto, edificio, pav, v, motivo: str) -> VigaProcessada:
    """T.10b (05/12/2026, aceite do G11T): a viga com a armadura do TQS sai no detalhe mesmo sem os esforços do
    Estructo (grelha do pavimento que não resolve, viga que não dimensiona). Como na D-1013: o dimensionamento com
    esforço nulo serve só para montar o desenho (apoios, vãos, cortes); `erro_calculo` leva o motivo à Central e o
    detalhe sai sem as exigências do cálculo (`viga_desenho.documento(sem_calculo=)`). Levanta o erro da entrada da
    viga (sem apoio, geometria) como o processamento normal."""
    from estructo.tqs.armadura_vigas import armacao_importada
    vp = VigaProcessada(v.id, v.nome)
    vp.entrada = en.entrada_da_viga(edificio, pav.id, v.id)
    _lajes_do_corte(pav, v, vp)                                                 # VT.1b (D-1633)
    ent = vp.entrada
    xs = (ent.s_inicio, ent.s_fim)
    vp.esforco = EsforcoViga(v.id, esf.SOLVER, (esf.DiagramaViga("sem esforços", esf.ELU, xs, (0.0, 0.0),
                                                                 (0.0, 0.0)),),
                             identificacao="sem esforços: só para desenhar a armadura do TQS (T.10b)")
    vp.dimensionamento = dm.dimensionar_viga(ent, vp.esforco, parametros_da_viga(projeto, edificio, pav, v))
    pv = vp.dimensionamento.parametros
    vp.armacao = armacao_importada(ent, v.armadura_tqs, am.ACO_TABELA.get(pv.fyk, "50A"), pv.cobrimento * am.CM)
    vp.erro_calculo = motivo
    vp.avisos.append(f"não dimensionada pelo Estructo ({motivo}); detalhe com a armadura do TQS, sem a conferência "
                     "do cálculo (T.10b)")
    return vp


def _tem_torcao(esforco: EsforcoViga) -> bool:
    return any(abs(t) > 1e-9 for d in esforco.diagramas for t in d.t)


def _sem_torcao(esforco: EsforcoViga) -> EsforcoViga:
    """Os mesmos esforços sem o momento de torção (D-1013: só para desenhar a viga importada do TQS)."""
    return replace(esforco, diagramas=tuple(replace(d, t=()) for d in esforco.diagramas))


def reacao_de_calculo(esforco: EsforcoViga, s: float, eps: float = 1e-6, s0: float | None = None,
                      s1: float | None = None, no_eixo: bool = False) -> tuple[float, str]:
    """(Rd em kN, combinação) no apoio em s: a maior reação para cima entre as combinações ELU, pelo equilíbrio do
    trecho sobre o apoio, como `vigas.diagramas.DiagramasViga.reacoes`: com o apoio [s0, s1], a soma dos saltos do
    cortante dentro dele (`esforcos.reacao_dentro_do_apoio`, com o `no_eixo` dela); senão R = V(s⁺) − V(s⁻), com V = 0 FORA da viga.

    CAL.11 (11/12/2026): sem o V = 0 fora da viga, na ponta do diagrama a leitura repetia o valor da ponta dos dois
    lados e a reação da viga que TERMINA na outra dava zero: a suspensão (18.3.6) sumia em 50 das 53 vigas apoiadas da
    OBRA-3 R02 (só ficava a das vigas que atravessam a outra)."""
    from estructo.vigas.esforcos import ELU, reacao_dentro_do_apoio
    melhor = (0.0, "")
    for d in esforco.do_tipo(ELU):
        if not d.v:
            continue
        r = reacao_dentro_do_apoio(d.x, d.v, s0, s1, cargas=d.cargas, no_eixo=no_eixo) if s0 is not None and s1 is not None else None
        if r is None:
            dir_ = d.valor("v", s + eps, "dir") if s + eps <= d.x[-1] + 1e-9 else 0.0
            esq = d.valor("v", s - eps, "esq") if s - eps >= d.x[0] - 1e-9 else 0.0
            r = dir_ - esq
        if r > melhor[0]:
            melhor = (r, d.nome)
    return melhor


def ponto_do_eixo(eixo, s: float) -> tuple[float, float]:
    """O ponto em planta (m) a s metros do começo do eixo (polilinha)."""
    import math
    acumulado = 0.0
    for a, b in zip(eixo, eixo[1:]):
        comp = math.dist(a, b)
        if comp > 1e-12 and s <= acumulado + comp + 1e-9:
            t = (s - acumulado) / comp
            return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        acumulado += comp
    return tuple(eixo[-1])


def cargas_indiretas(proc: ProcessamentoGrelha) -> dict[str, list[am.CargaIndireta]]:
    """Para cada viga processada que recebe outra (apoio do tipo viga na viga apoiada), a reação de cálculo da viga
    apoiada como carga indireta, na posição do cruzamento ao longo da viga que recebe (NBR 6118, 18.3.6; D-293)."""
    por_nome = {vp.nome: vp for vp in proc.vigas.values() if vp.ok}
    saida: dict[str, list[am.CargaIndireta]] = {}
    for vp in proc.vigas.values():
        if not vp.ok:
            continue
        for ap in vp.entrada.apoios:
            recebe = por_nome.get(ap.nome) if ap.tipo == en.VIGA else None
            if recebe is None or recebe is vp:
                continue
            rd, _comb = reacao_de_calculo(vp.esforco, ap.centro, s0=ap.s0, s1=ap.s1, no_eixo=True)
            s, _ang = en.posicao_no_eixo(recebe.entrada.eixo, ponto_do_eixo(vp.entrada.eixo, ap.centro))
            saida.setdefault(recebe.viga_id, []).append(am.CargaIndireta(vp.nome, s, rd, vp.entrada.b, vp.entrada.h))
    return saida


def suspensoes(proc: ProcessamentoGrelha, projeto, edificio) -> None:
    """Passo 5b: armadura de suspensão (`armacao.suspender`) na viga que recebe outra. A viga com a armadura importada
    do TQS fica com a do desenho dele (a suspensão já está nas posições do TQS): `suspender` acrescentaria estribos e
    renumeraria as posições, trocando as marcas do TQS no detalhe (T.5N2d, V202/V204/V216/V219 da OBRA-5).

    Chamada de novo depois das protendidas (`protensao.processamento.processar_protendidas`), que entram na planta depois
    das outras: só acrescenta a suspensão das vigas apoiadas que a armação ainda não tem (`ArmacaoViga.apoiadas`)."""
    vigas = {v.id: v for p in edificio.pavimentos if p.id == proc.pavimento_id for v in p.vigas}
    for vid, cargas_ in cargas_indiretas(proc).items():
        vp = proc.vigas[vid]
        if getattr(vp.armacao, "origem", "") == "TQS":
            inicio = "suspensão: a do desenho do TQS, sem estribos acrescentados ("
            vp.avisos = [a for a in vp.avisos if not a.startswith(inicio)]
            vp.avisos.append(inicio + ", ".join(c.nome for c in cargas_) + ")")
            continue
        if vp.armacao is None:                        # viga recusada (sem armação): nunca derruba o edifício
            continue
        feitas = {(c.nome, round(c.s, 3)) for c in vp.armacao.apoiadas}
        cargas_ = [c for c in cargas_ if (c.nome, round(c.s, 3)) not in feitas]
        if not cargas_:
            continue
        antes = list(vp.armacao.avisos)
        am.suspender(vp.armacao, vp.dimensionamento, cargas_, parametros_armacao(projeto, edificio, vigas[vid]))
        novos = [a for a in vp.armacao.avisos[len(antes):] if a not in antes]
        vp.armacao.avisos[len(antes):] = novos
        vp.avisos += novos


def pilares_nascendo(edificio, pavimento_id: str, entrada) -> list[am.PilarNascendo]:
    """Pilares que nascem em viga nesta planta (`nasce_em` «Viga», primeira planta = esta) com o centro da seção
    dentro da largura da viga: nome e faces em s, pela projeção do contorno da seção no eixo (D-410). O tirante e o pilar de
    tração não contam: apoiam a viga (D-3853)."""
    from estructo.geometria import poligonos as pg
    from estructo.modelo.elementos import pendura_a_viga
    from estructo.geometria.solidos import caixa_do_pilar
    saida = []
    for pilar in edificio.pilares:
        if pilar.nasce_em != "Viga" or not pilar.lances or pilar.nasce_pavimento_id != pavimento_id or pendura_a_viga(pilar):
            continue
        lance = pilar.lances[0]                 # o primeiro lance, que sobe do nível desta planta (D-590)
        poli = caixa_do_pilar(pilar, lance)
        c = pg.centroide(list(poli))
        s, _ang = en.posicao_no_eixo(entrada.eixo, c)
        if math.dist(ponto_do_eixo(entrada.eixo, s), c) > entrada.b / 2 + 1e-3:
            continue
        ss = [en.posicao_no_eixo(entrada.eixo, q)[0] for q in poli]
        # largura transversal: afastamento de cada vértice ao eixo, com sinal, pela normal do eixo em s
        p0, p1 = ponto_do_eixo(entrada.eixo, s), ponto_do_eixo(entrada.eixo, min(s + 0.01, entrada.comprimento))
        if math.dist(p0, p1) < 1e-9:
            p0, p1 = ponto_do_eixo(entrada.eixo, s - 0.01), p0
        tx, ty = (p1[0] - p0[0]) / math.dist(p0, p1), (p1[1] - p0[1]) / math.dist(p0, p1)
        off = [(q[0] - p0[0]) * -ty + (q[1] - p0[1]) * tx for q in poli]
        saida.append(am.PilarNascendo(pilar.nome, min(ss), max(ss), max(off) - min(off)))
    return sorted(saida, key=lambda p: p.s0)


def recebe_pilar_nascendo(entrada, nascendo) -> bool:
    """D-2562: a viga é de transição para a leitura dos 13 pontos (D-2336) quando algum pilar que nasce nela não está
    sobre um apoio dela em outra viga; ali quem recebe o pilar é a outra (V6 e V8 da Transição, que terminam na V1 sob o
    P2 e o P4)."""
    apoios = [a for a in entrada.apoios if a.tipo == en.VIGA]
    return any(not any(a.s0 < p.s1 and p.s0 < a.s1 for a in apoios) for p in nascendo)


def _pilares_nascendo(proc: ProcessamentoGrelha, edificio, pavimento_id: str) -> None:
    """Passo 5c: pilar que nasce na viga, para o desenho (a carga dele já entra na grelha, K3-CARGA-PILAR)."""
    for vp in proc.vigas.values():
        if vp.ok and vp.armacao is not None:
            vp.armacao.pilares_nascendo = pilares_nascendo(edificio, pavimento_id, vp.entrada)


def _flechas(proc: ProcessamentoGrelha, projeto, edificio, vp: VigaProcessada, ocorrencia: int):
    """D-287: flecha da combinação quase permanente na grelha não linear (Branson) com a armadura real da viga."""
    from estructo.analitico import carga_concentrada_piso as ccp
    com = ccp.na_flecha(projeto, edificio, proc, [(vp.viga_id, vp.armacao, vp.dimensionamento, vp.entrada)], ocorrencia)              # D-4226
    return flechas_da_viga(com.snapshot, com.combinacoes, projeto, edificio, vp.viga_id, vp.armacao,
                           vp.dimensionamento, vp.entrada, ocorrencia)


def flechas_da_viga(snapshot, combinacoes, projeto, edificio, viga_id, armacao, dimensionamento, entrada,
                    ocorrencia: int):
    """O cálculo de `_flechas` com os dados soltos (serve ao processo de trabalho do processamento global)."""
    from estructo.analitico import els_grelha as eg
    from estructo.vigas import servico as sv
    from estructo.lajes import hiperestatico as hp   # LP.4c: flecha com as forças de alívio
    variantes = hp.variantes_de_flecha(combinacoes)                       # TR.2 (D-2742)
    if len(variantes) > 1:
        return list(hp.pior_flecha([flechas_da_viga(snapshot, v, projeto, edificio, viga_id, armacao, dimensionamento,
                                                    entrada, ocorrencia) for v in variantes]))
    qp = hp.qp_de_flecha(combinacoes, projeto, edificio)
    if qp is None:
        raise ValueError("sem combinação quase permanente")
    arm = sv.armaduras_da_grelha(snapshot, viga_id, armacao, dimensionamento, ocorrencia=ocorrencia)
    # AT.2 (D-2241): o método da flecha diferida do critério também aqui (antes, só o αf da norma); no do TQS, a grelha
    # das parcelas em ordem já dá a imediata (a última etapa)
    longo, phi = _longo_prazo(snapshot, qp, projeto, edificio, arm)
    nl = longo.final if isinstance(longo, LongoPorParcelas) else \
        eg.resolver_pelo_criterio(snapshot, qp, projeto, edificio, arm)
    # L.6d (D-822): a idade t0 da carga de longa duração pelo critério (0 = sem a idade, Δξ = 2, como a D-290)
    from estructo import criterios as cr
    t0 = float(cr.valor_efetivo("flecha_idade_t0", projeto.criterios, edificio.norma, edificio=edificio.id).valor)
    fl = sv.flechas(sv.deformada_da_viga(nl, viga_id), entrada, t0=t0 if t0 > 0 else None)
    if longo is not None:
        fl = _diferida_da_grelha(fl, sv.flechas(deformada_longa(longo, viga_id), entrada), phi)
    return _com_fator_do_modulo(fl, projeto, edificio)


def _com_fator_do_modulo(flechas, projeto, edificio) -> list:
    """D-2603: guarda em cada flecha o fator do módulo já embutido nas cargas de `qp_de_flecha` (só para a memória)."""
    import dataclasses
    from estructo.lajes.hiperestatico import fator_modulo_servico
    k = fator_modulo_servico(projeto, edificio)
    return list(flechas) if k == 1.0 else [dataclasses.replace(f, fator_modulo=k) for f in flechas]


# --- L.6g (frente «Flechas por grelha não linear», 28/11/2026, D-825): uma grelha não linear por pavimento ---------
# Como a grelha não linear do TQS: uma resolução da combinação quase permanente com o aço real de TODAS as vigas da
# planta (antes, D-287, cada viga refazia a grelha inteira com o próprio aço e a taxa mínima nas outras). Critério
# `grelha_nl_escopo`; «Uma grelha por viga (D-287)» continua como opção. Lajes com o aço real (L.6j, D-827).
POR_PAVIMENTO, POR_VIGA = "Uma grelha por pavimento", "Uma grelha por viga (D-287)"


def grelha_por_pavimento(projeto, edificio) -> bool:
    from estructo import criterios as cr
    return cr.valor_efetivo("grelha_nl_escopo", projeto.criterios, edificio.norma,
                            edificio=edificio.id).valor == POR_PAVIMENTO


SEM_FLECHAS = "Não calcular (estudo rápido)"
AVISO_SEM_FLECHAS = "flecha não calculada (grelha não linear desligada nos critérios: estudo rápido, PG.12)"


def flechas_ligadas(projeto, edificio) -> bool:
    """PG.12: o critério `grelha_nl_flechas` deixa calcular as flechas (ELS) das vigas no processamento."""
    from estructo import criterios as cr
    return cr.valor_efetivo("grelha_nl_flechas", projeto.criterios, edificio.norma,
                            edificio=edificio.id).valor != SEM_FLECHAS


def _avisar_sem_flechas(proc) -> None:
    for vp in proc.vigas.values():
        if vp.ok and vp.armacao is not None and getattr(vp, "protensao", None) is None:
            vp.avisos.append(AVISO_SEM_FLECHAS)


def _dados_das_vigas(proc) -> list:
    return [(vp.viga_id, vp.armacao, vp.dimensionamento, vp.entrada) for vp in proc.vigas.values()
            if vp.ok and vp.armacao is not None and getattr(vp, "protensao", None) is None]


def _gravar_flechas(proc, resultado: dict) -> None:
    for vp in proc.vigas.values():
        r = resultado.get(vp.viga_id)
        if r is None:
            continue
        if isinstance(r, Exception):
            vp.avisos.append(f"flecha não calculada ({r})")
        else:
            vp.flechas = r


def flechas_do_pavimento(snapshot, combinacoes, projeto, edificio, vigas: list, ocorrencia: int,
                         armaduras_extra: dict | None = None) -> dict:
    """{viga: tupla de `servico.FlechaVao` ou a exceção} das `vigas` [(id, armação, dimensionamento, entrada)] numa
    grelha não linear só (ver acima). `armaduras_extra`: barra → `ArmaduraBarra` de outros elementos (lajes, L.6a)."""
    from estructo import criterios as cr
    from estructo.analitico import els_grelha as eg
    from estructo.vigas import servico as sv
    from estructo.lajes import hiperestatico as hp   # LP.4c: flecha com as forças de alívio
    variantes = hp.variantes_de_flecha(combinacoes)                       # TR.2 (D-2742)
    if len(variantes) > 1:
        partes = [flechas_do_pavimento(snapshot, x, projeto, edificio, vigas, ocorrencia, armaduras_extra)
                  for x in variantes]
        return {v: next((p[v] for p in partes if isinstance(p[v], Exception)), None)
                or hp.pior_flecha([p[v] for p in partes]) for v in partes[0]}
    qp = hp.qp_de_flecha(combinacoes, projeto, edificio)
    if qp is None:
        return {v[0]: ValueError("sem combinação quase permanente") for v in vigas}
    arm = dict(armaduras_extra or {})
    saida: dict = {}
    for viga_id, armacao, dimensionamento, _ent in vigas:
        try:
            arm.update(sv.armaduras_da_grelha(snapshot, viga_id, armacao, dimensionamento, ocorrencia=ocorrencia))
        except (ValueError, KeyError) as erro:
            saida[viga_id] = erro
    try:
        # AT.2 (D-2241): no método do TQS, a grelha das parcelas em ordem já dá a imediata (a última etapa)
        longo, phi = _longo_prazo(snapshot, qp, projeto, edificio, arm)
        nl = longo.final if isinstance(longo, LongoPorParcelas) else \
            eg.resolver_pelo_criterio(snapshot, qp, projeto, edificio, arm)
    except (ValueError, KeyError, RuntimeError) as erro:
        return {v[0]: erro for v in vigas}
    t0 = float(cr.valor_efetivo("flecha_idade_t0", projeto.criterios, edificio.norma, edificio=edificio.id).valor)
    for viga_id, _arm, _dim, entrada in vigas:
        if viga_id in saida:
            continue
        try:
            fl = sv.flechas(sv.deformada_da_viga(nl, viga_id), entrada, t0=t0 if t0 > 0 else None)
            if longo is not None:
                fl = _diferida_da_grelha(fl, sv.flechas(deformada_longa(longo, viga_id), entrada), phi)
            saida[viga_id] = tuple(_com_fator_do_modulo(fl, projeto, edificio))
        except (ValueError, KeyError, RuntimeError) as erro:
            saida[viga_id] = erro
    return saida


def espessura_ficticia_da_barra_cm(b, secoes: dict) -> float | None:
    """2Ac/u (cm, 8.2.11) de uma barra da grelha. Laje: as duas faces expostas, 2Ac/u = h. Viga retangular:
    u = 2(b + h). Viga T ou L (mesa colaborante, `bw`, `b_esq`, `b_dir`): o contorno todo exposto,
    u = topo (bw + b_esq + b_dir) + fundo bw + 2h + baixo das abas (b_esq + b_dir) = 2(bw + h + b_esq + b_dir), com Ac
    a área da seção. None se a barra não é de viga nem de laje ou a seção não tem as medidas."""
    sec = secoes.get(b.secao_id)
    if sec is None or b.material_id == aco.MATERIAL:
        return None
    d = dict(sec.dimensoes)
    if b.tipo == "grelha_laje" and "h" in d:
        return d["h"] * 100.0
    if b.tipo != "grelha_viga" or "h" not in d:
        return None
    if "perimetro" in d:                                  # PRE.6d: a peça pré-moldada com a capa
        return 2 * sec.area / d["perimetro"] * 100.0
    if "b" in d:
        return 2 * d["b"] * d["h"] / (2 * (d["b"] + d["h"])) * 100.0
    if "bw" in d:
        u = 2 * (d["bw"] + d["h"] + d.get("b_esq", 0.0) + d.get("b_dir", 0.0) + d.get("b_esq_inf", 0.0)
                 + d.get("b_dir_inf", 0.0))
        return 2 * sec.area / u * 100.0
    return None


def espessura_ficticia_cm(snapshot) -> float:
    """2Ac/u (cm, 8.2.11) mais fina entre as barras de viga e de laje da grelha. A mais fina dá o maior φ: um φ só para
    o pavimento, a favor da segurança (D-826)."""
    secoes = {s.id: s for s in snapshot.secoes}
    valores = [e for e in (espessura_ficticia_da_barra_cm(b, secoes) for b in snapshot.barras) if e is not None]
    return min(valores) if valores else 20.0


def fluencia_por_barra(snapshot, dif) -> dict[str, float]:
    """L.6l (D-828): φ de cada barra de viga e de laje pelo 2Ac/u dela (Tabela 8.2, `Diferida.phi`); a barra sem medida
    (pilar, elo) e a mola dos vínculos (o pilar sob a grelha) ficam com o φ da peça mais fina, a favor da segurança."""
    secoes = {s.id: s for s in snapshot.secoes}
    geral = dif.phi(espessura_ficticia_cm(snapshot))
    por_esp: dict[float, float] = {}
    saida = {}
    for b in snapshot.barras:
        if b.material_id == aco.MATERIAL:                 # MET.20b2: o aço não tem fluência
            saida[b.id] = 0.0
            continue
        e = espessura_ficticia_da_barra_cm(b, secoes)
        if e is None:
            saida[b.id] = geral
            continue
        if e not in por_esp:
            por_esp[e] = dif.phi(e)
        saida[b.id] = por_esp[e]
    for v in snapshot.vinculos:                       # a mola do pilar sob a grelha: o φ da peça mais fina
        if v.mola_regra is not None:
            saida[v.id] = 0.0 if v.mola_regra.material_id == aco.MATERIAL else geral
    return saida


def _longo_prazo(snapshot, qp, projeto, edificio, arm):
    """L.6i (D-826): com o critério «Fluência na grelha», a grelha do longo prazo pelo módulo efetivo (D-823); L.6l
    (D-828): um φ por pavimento (a peça mais fina) ou um por elemento, pelo critério `fluencia_escopo`. Devolve a
    grelha e o texto do φ para o aviso."""
    from estructo import criterios as cr
    from estructo.analitico import els_grelha as eg
    from estructo.lajes import flecha_diferida as fd
    dif = fd.diferida_pelos_criterios(projeto, edificio)
    if dif.metodo == fd.ALFA_TQS:
        return _longo_por_parcelas(snapshot, qp, projeto, edificio, arm, dif)
    if dif.metodo != fd.FLUENCIA_NA_GRELHA:
        return None, ""
    if dif.escopo == fd.PHI_POR_ELEMENTO:
        phi = fluencia_por_barra(snapshot, dif)
        vals = sorted(set(phi.values()))
        texto = (f"φ por elemento de {vals[0]:.2f} a {vals[-1]:.2f}" if len(vals) > 1 else f"φ = {vals[0]:.2f}") \
            if vals else "φ = 0"
    else:
        phi = dif.phi(espessura_ficticia_cm(snapshot))
        texto = f"φ = {phi:.2f}"
        if any(m.id == aco.MATERIAL for m in snapshot.materiais):               # MET.20b2: só o concreto flui
            phi = {k: phi if v else 0.0 for k, v in fluencia_por_barra(snapshot, dif).items()}
    etapas = int(round(float(cr.valor_efetivo("grelha_nl_etapas", projeto.criterios, edificio.norma,
                                              edificio=edificio.id).valor)))
    return eg.resolver_incremental(snapshot, qp, projeto, edificio, arm, etapas=etapas, fluencia=phi), texto


@dataclass(frozen=True)
class LongoPorParcelas:
    """AT.2 (D-2241): o longo prazo como a grelha não linear do TQS (GRELHANL ILENTA = 1, «majoração direta das flechas
    imediatas pelos coeficientes α», docs.tqs.com.br, «Grelha Não-linear»): as parcelas entram em ordem (peso próprio,
    demais permanentes, variáveis) e a flecha imediata que cada uma acrescenta é multiplicada por (1 + α) dela
    (α1 = 1,5, α2 = 1,3, variável sem fluência): w∞ = w + Σ αg·(Sg − Sg−1), Sg a grelha acumulada no fim da parcela g.
    No padrão (D-2605) as parcelas são os incrementos iguais da carga toda: α1 nos primeiros, α2 nos seguintes, os últimos
    sem α. `estagios`: os resultados acumulados por parcela (None na parcela sem casos); `final` = a combinação inteira."""
    estagios: tuple
    alfas: tuple
    descricao: str

    @property
    def final(self):
        return next(e for e in reversed(self.estagios) if e is not None)

    def coeficientes(self) -> list:
        """[(coef, resultado)] da combinação linear de cima."""
        pares, anterior = [(1.0, self.final)], None
        for e, a in zip(self.estagios, self.alfas):
            if e is None:
                continue
            if a:
                pares.append((a, e))
                if anterior is not None:
                    pares.append((-a, anterior))
            anterior = e
        return pares

    @property
    def snapshot(self):
        return self.final.snapshot

    @property
    def resultado(self):
        from estructo.analitico import els_grelha as eg
        return eg.combinar_resultados([(c, e.resultado) for c, e in self.coeficientes()])


def _longo_por_parcelas(snapshot, qp, projeto, edificio, arm, dif):
    from estructo import criterios as cr
    from estructo.analitico import els_grelha as eg
    from estructo.fundacoes.blocos.processamento import tipos_dos_casos
    etapas = int(round(float(cr.valor_efetivo("grelha_nl_etapas", projeto.criterios, edificio.norma,
                                              edificio=edificio.id).valor)))
    grupos = eg.grupos_da_flecha(qp, tipos_dos_casos(snapshot))
    alfas = (dif.alfa_peso_proprio, dif.alfa_permanentes, 0.0)
    if eg.como_o_tqs(projeto, edificio):              # D-2605: incrementos iguais da carga toda, α por incremento
        i = eg.incrementos_do_criterio(projeto, edificio)
        texto = (f"αf por incremento como o TQS: {alfas[0]:.2f} em {i.imediata}, {alfas[1]:.2f} em {i.permanentes} e 0 em "
                 f"{i.total - i.imediata - i.permanentes} dos {i.total} incrementos iguais da carga (D-2605)").replace(".", ",")
        return LongoPorParcelas(eg.resolver_incrementos_tqs(snapshot, qp, projeto, edificio, arm, i, hash_=False), alfas, texto), texto
    estagios = eg.resolver_por_parcelas(snapshot, qp, projeto, edificio, arm, grupos, etapas=etapas)
    texto = (f"αf por parcela como o TQS: {alfas[0]:.2f} no peso próprio, {alfas[1]:.2f} nas demais permanentes, "
             "0 nas variáveis (D-2241)").replace(".", ",")
    return LongoPorParcelas(estagios, alfas, texto), texto


def deformada_longa(longo, viga_id: str, ocorrencia: int | None = None):
    """A deformada da viga no longo prazo: a grelha do módulo efetivo (D-823) ou, no método do TQS (AT.2), a combinação
    das deformadas de cada parcela (estação a estação: as estações são as mesmas, a grelha é a mesma)."""
    from estructo.vigas import servico as sv
    if not isinstance(longo, LongoPorParcelas):
        return sv.deformada_da_viga(longo, viga_id, ocorrencia=ocorrencia)
    w, base = None, None
    for c, e in longo.coeficientes():
        d = sv.deformada_da_viga(e, viga_id, ocorrencia=ocorrencia)
        if base is None:
            base, w = d, [c * x for x in d.w]
            continue
        if len(d.s) != len(base.s):
            raise ValueError(f"{viga_id}: estações diferentes entre as parcelas da flecha diferida")
        w = [x + c * y for x, y in zip(w, d.w)]
    import dataclasses
    return dataclasses.replace(base, w=tuple(w))


def _diferida_da_grelha(curto: list, longo: list, phi: str) -> list:
    """A flecha total de cada vão é a da grelha do longo prazo; o αf guardado é o equivalente, at/ai − 1."""
    import dataclasses
    saida = []
    for a, b in zip(curto, longo):
        af = b.ai / a.ai - 1.0 if a.ai > 0 else 0.0
        fonte = f"com {phi}" if phi.startswith("αf") else f"pela fluência na grelha (módulo efetivo, {phi}, D-823)"
        avisos = tuple(x for x in a.avisos if "t0" not in x) + (
            f"Flecha diferida {fonte}: αf equivalente {af:.2f}.",)
        saida.append(dataclasses.replace(a, alpha_f=af, avisos=avisos))
    return saida


def armaduras_das_lajes(proc, projeto, edificio, ocorrencia: int) -> dict:
    """L.6j (D-827): o aço real das lajes da planta para a grelha das flechas das vigas (`lajes.armadura_grelha`,
    D-820), pelo processamento das lajes sobre a mesma grelha resolvida. Se as lajes não processam, a grelha fica com a
    taxa mínima nelas (D-189), como antes, e o processamento das vigas segue."""
    from estructo.lajes import armadura_grelha as ag
    from estructo.lajes import processamento as lpr
    try:
        lajes = lpr.processar_pavimento(projeto, edificio, proc.pavimento_id, ocorrencia, proc=proc)
        arm, _avisos = ag.armaduras_das_lajes(lajes, proc.snapshot)
    except Exception as erro:          # noqa: BLE001 (laje que não processa não derruba a flecha das vigas)
        proc.avisos.append(f"flechas das vigas com a taxa mínima nas lajes (as lajes não processaram: {erro})")
        return {}
    return arm


MEMORIA_POR_FLECHA_MB = 3000        # PG.55: o que uma grelha não linear de pavimento grande ocupa (OBRA-7, folgado)


def _cabe_mais_uma_flecha(rodando: int, executor) -> bool:
    """PG.55: outra flecha de pavimento pode começar: há processo parado e memória livre para ela e para as que já
    rodam (as recém-começadas ainda não cresceram; sem leitura da memória, só os processos limitam)."""
    from estructo import processos_trabalho as pt
    if rodando >= max(1, int(getattr(executor, "_max_workers", 1) or 1)):
        return False
    livre = pt.memoria_livre_mb()
    return livre is None or livre >= MEMORIA_POR_FLECHA_MB * (rodando + 1)


@_pt.soltando_memorias
def _flechas_do_pavimento_no_processo(edificio_id, snapshot, combinacoes, vigas, ocorrencia, arm_lajes=None):
    projeto = _PROJETO_DO_PROCESSO
    edificio = next(e for e in projeto.edificios if e.id == edificio_id)
    return flechas_do_pavimento(snapshot, combinacoes, projeto, edificio, vigas, ocorrencia, arm_lajes)


# --- flechas em paralelo (processamento global, pedido do Eng. Rodrigo, 22/11/2026: «garantir um processamento rápido
# utilizando todos os processadores disponíveis») ------------------------------------------------------------------
# A flecha de cada viga (grelha não linear de Branson, D-287) é independente das outras: é o passo mais demorado das
# grelhas (cada viga refaz a grelha inteira várias vezes). Com um `ProcessPoolExecutor`, cada viga roda num processo,
# com a mesma chamada do serial (resultado igual). O projeto vai uma vez a cada processo (`iniciar_processo`).
_PROJETO_DO_PROCESSO = None


def iniciar_processo(projeto) -> None:
    global _PROJETO_DO_PROCESSO
    from estructo.processos_trabalho import preparar_processo_de_trabalho
    preparar_processo_de_trabalho()               # prioridade ociosa (D-980), um fio de álgebra (D-560)
    _PROJETO_DO_PROCESSO = projeto


def iniciar_processo_do_arquivo(arquivo: str) -> None:
    """GD.10b (14/12/2026): `iniciar_processo` com o projeto lido do pickle gravado uma vez por quem abre os processos
    (`projeto_em_arquivo`); com o início por «spawn» (Windows), o projeto ia em pickle uma vez por processo, na linha
    da tela (OBRA-3 depois do global: ~0,8 s cada)."""
    import pickle
    with open(arquivo, "rb") as entrada:
        projeto = pickle.load(entrada)
    iniciar_processo(projeto)


def iniciadores(projeto, pilha) -> tuple:
    """(initializer, initargs) dos processos de trabalho com o projeto: no início por «fork», o próprio projeto (o
    processo herda a memória); nos outros, um pickle num arquivo temporário feito uma vez, apagado quando a `pilha`
    (`contextlib.ExitStack`) fechar, depois dos processos (registre antes de abrir o executor nela)."""
    import multiprocessing
    if multiprocessing.get_start_method() == "fork":
        return iniciar_processo, (projeto,)
    import os
    import pickle
    import tempfile
    fd, arquivo = tempfile.mkstemp(prefix="estructo-processos-", suffix=".pickle")

    def apagar(arquivo=arquivo):
        try:
            os.remove(arquivo)
        except OSError:
            pass
    pilha.callback(apagar)
    with os.fdopen(fd, "wb") as saida:
        pickle.dump(projeto, saida, protocol=pickle.HIGHEST_PROTOCOL)
    return iniciar_processo_do_arquivo, (arquivo,)


@_pt.soltando_memorias
def _flechas_no_processo(edificio_id, snapshot, combinacoes, viga_id, armacao, dimensionamento, entrada, ocorrencia):
    projeto = _PROJETO_DO_PROCESSO
    edificio = next(e for e in projeto.edificios if e.id == edificio_id)
    try:
        return tuple(flechas_da_viga(snapshot, combinacoes, projeto, edificio, viga_id, armacao, dimensionamento,
                                     entrada, ocorrencia))
    except (ValueError, KeyError, RuntimeError) as erro:
        return erro


def flechas_em_paralelo(procs: dict, edificio, executor, andamento=None, ocorrencia: int = 1, projeto=None) -> None:
    """As flechas das vigas dimensionadas de todas as grelhas `procs` ({id do pavimento: ProcessamentoGrelha}) no
    `executor` (iniciado com `iniciar_processo`); grava `flechas` ou o aviso em cada viga, como o serial.
    `andamento(feitos, total, texto)` a cada viga pronta; a exceção dele (cancelamento) interrompe."""
    from concurrent.futures import as_completed

    from estructo.analitico import carga_concentrada_piso as ccp
    if projeto is not None and not flechas_ligadas(projeto, edificio):
        for proc in procs.values():
            _avisar_sem_flechas(proc)
        return
    if projeto is not None and grelha_por_pavimento(projeto, edificio):
        # L.6g: uma tarefa por pavimento (uma grelha não linear com o aço de todas as vigas); sem o `projeto`, o
        # caminho antigo, uma tarefa por viga
        # PG.55 (13/12/2026): um pavimento novo só entra com memória livre para ele (`MEMORIA_POR_FLECHA_MB`), senão
        # espera um terminar (OBRA-7: três grelhas não lineares juntas, ao lado do processo principal com o pórtico,
        # estouravam a memória da máquina); sempre ao menos um rodando. O resultado de cada um não muda.
        from concurrent.futures import FIRST_COMPLETED, wait
        # RR.28 (16/12/2026): a grelha maior primeiro (`processos_trabalho.maiores_primeiro`); na ordem do edifício, a
        # flecha mais longa da OBRA-7 (84 s) começava depois de outras e ficava sozinha no fim (~15 s a mais)
        fila, futp, feitos = _pt.maiores_primeiro(list(procs.values()), lambda proc: proc.snapshot), {}, 0
        try:
            while fila or futp:
                while fila and (not futp or _cabe_mais_uma_flecha(len(futp), executor)):
                    proc = fila.pop(0)
                    com = ccp.na_flecha(projeto, edificio, proc, _dados_das_vigas(proc), ocorrencia)              # D-4226
                    futp[executor.submit(_flechas_do_pavimento_no_processo, edificio.id, com.snapshot,
                                         com.combinacoes, _dados_das_vigas(proc), ocorrencia,
                                         armaduras_das_lajes(proc, projeto, edificio, ocorrencia))] = proc
                prontos, _ = wait(futp, timeout=None if not fila else 2.0, return_when=FIRST_COMPLETED)
                for f in prontos:
                    proc = futp.pop(f)
                    _gravar_flechas(proc, f.result())
                    feitos += 1
                    if andamento is not None:
                        andamento(feitos, len(procs), "flechas do pavimento")
        finally:
            for f in futp:
                f.cancel()
        return
    fut = {}
    for proc in procs.values():
        for vp in proc.vigas.values():
            # a protendida tem a flecha do VigaCalc (`protensao`), não a de Branson do concreto armado
            if vp.ok and vp.armacao is not None and vp.protensao is None:
                com = proc if projeto is None else ccp.na_flecha(projeto, edificio, proc, [(vp.viga_id, vp.armacao, vp.dimensionamento, vp.entrada)], ocorrencia)
                fut[executor.submit(_flechas_no_processo, edificio.id, com.snapshot, com.combinacoes, vp.viga_id,
                                    vp.armacao, vp.dimensionamento, vp.entrada, ocorrencia)] = vp
    try:
        for k, f in enumerate(as_completed(fut), start=1):
            vp, r = fut[f], f.result()
            if isinstance(r, Exception):
                vp.avisos.append(f"flecha não calculada ({r})")
            else:
                vp.flechas = r
            if andamento is not None:
                andamento(k, len(fut), f"{vp.nome}: flecha")
    finally:
        for f in fut:
            f.cancel()


# --- tabela de resultados (tela «Resultados das vigas»; M.3c: a mesma para a IA) --------------------------------------
COLUNAS_RESULTADOS = ("Viga", "Seção", "Md", "As calc. (cm²)", "As adot. (cm²)", "VSd", "Estribos",
                      "Flecha / limite (cm)", "Situação")


def linhas_resultados(proc: ProcessamentoGrelha, um: str = "kN·m", uf: str = "kN") -> list[tuple[str, ...]]:
    """Uma linha por seção de cálculo de cada viga (V.5): Md e VSd nas unidades `um` e `uf`, As calculada e adotada,
    estribos e a flecha do vão pela grelha (D-287) com o limite. Só lê o resultado do dimensionamento."""
    from estructo import unidades as un
    saida = []
    for viga in sorted(proc.vigas.values(), key=lambda v: v.nome):
        if not viga.calculada:
            saida.append((viga.nome, "—", "", "", "", "", "", "", f"Não dimensionada: {viga.erro or viga.erro_calculo}"))
            continue
        r = viga.dimensionamento
        fl = {f.indice: f for f in viga.flechas}
        for sf in sorted(r.flexao, key=lambda s: s.s):
            rf = sf.resultado
            tr = next((t for t in r.cortante if sf.rotulo == f"Vão {t.vao}"), None)
            vsd = f"{un.formatar_numero(un.de_interna(tr.vsd, 'forca', uf), 2)} {uf}" if tr else ""
            est = tr.estribos.texto() if tr else ""
            flecha = ""
            if tr and tr.vao in fl:
                f = fl[tr.vao]
                flecha = f"{un.formatar_numero(f.a_verif * 100, 2)} / {un.formatar_numero(f.lim * 100, 2)}"
            ok = rf.ok and (tr is None or tr.cortante.ok) and (not flecha or fl[tr.vao].ok)
            # a fissura excedida (VIG-07) também aparece aqui: a tabela dizia OK e o relatório, não
            aberta = max((f for f in (viga.fissuracao.excedidas if viga.fissuracao is not None else ())
                          if f.rotulo.split(" (")[0] == sf.rotulo), key=lambda f: f.wk, default=None)
            saida.append((viga.nome, sf.rotulo, f"{un.formatar_numero(un.de_interna(sf.md, 'momento', um), 2)} {um}",
                          un.formatar_numero(rf.as_calc, 2), un.formatar_numero(rf.as_adotada, 2), vsd, est, flecha,
                          "Verificar" if not ok else "OK" if aberta is None else
                          f"Verificar: fissura de {un.formatar_numero(aberta.wk, 3)} mm "
                          f"(limite {un.formatar_numero(aberta.resultado.wk_lim, 1)} mm)"))
    return saida

