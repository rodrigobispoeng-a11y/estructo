"""Detalhar todas as RPUs e relatório geral (LP.3c2, frente «Lajes protendidas», 06/12/2026). Sem Qt.

O «Detalhar todas» do grupo Detalhamento do editor de lajes protendidas do TQS (EAGLPRO, capturas 16–18 do
levantamento de 05/12/2026, parafraseadas) tem três opções:

1. **Todas, para todas as opções**: detalha e calcula todas as RPUs, mesmo as já detalhadas; (re)inicializa o projeto
   (traçado do perfil, esforços, pré-dimensionamento e verificações) com os critérios ATUAIS. Aqui: apaga o perfil
   editado, o número de cabos dado e as edições dos diagramas de cada RPU.
2. **Apenas as alteradas, algumas opções** (padrão): inicializa as RPUs ainda não detalhadas e recalcula as alteradas
   desde o último detalhamento (forças, tensões, fissuração e passiva), preservando o traçado do perfil e o número de
   cabos; as RPUs já detalhadas MANTÊM os critérios do seu projeto (os da Central não são aplicados a elas).
3. **Todas, algumas opções + critérios**: calcula todas preservando perfil e número de cabos e adota os critérios
   ATUAIS; obrigatória depois de mudar os critérios, e o hiperestático precisa ser recalculado.

«Gravar relatório geral» grava o DETTOD.TXT: para cada RPU, os trechos (x) em que os limites de tensão da combinação
são excedidos. Aqui o relatório sai em texto (`relatorio`), mostrado e gravado pela tela.

Estado do detalhamento na RPU (`RegiaoProtensaoUniforme.detalhe`): {"assinatura", "criterios", "n", "perfil",
"data"}. A assinatura resume os dados da RPU que mudam o cálculo (geometria, cabos, perfil editado, alturas, edições
dos diagramas): RPU «alterada» = assinatura diferente da gravada.
"""
from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import asdict, dataclass, field

from estructo.lajes import esforcos_rpu as er
from estructo.lajes import perfil_cabo as pc

OPCOES = ("TODAS, para todas as opções", "Apenas as alteradas, algumas opções", "TODAS, algumas opções + critérios")
TEXTOS_OPCOES = (
    "Detalha e calcula todas as RPUs, mesmo as já detalhadas: (re)inicializa o projeto.\n\nRealiza:\n"
    "- traçado do perfil;\n- forças ao longo dos cabos;\n- pré-dimensionamento (número de cabos);\n"
    "- tensões, fissuração e armadura passiva.\n\nAdota os critérios de projeto ATUAIS. Útil para o "
    "pré-dimensionamento e para os valores iniciais de cabos e perfis (apaga perfis editados, número de cabos dado e "
    "edições dos diagramas).",
    "Inicializa as RPUs não detalhadas e recalcula as que foram alteradas.\n\nRealiza:\n"
    "- forças ao longo dos cabos;\n- tensões, fissuração e armadura passiva.\n\nPreserva:\n- traçado do perfil;\n"
    "- pré-dimensionamento (número de cabos).\n\nMantém os critérios de projeto das RPUs já detalhadas (os critérios "
    "NÃO são atualizados).",
    "Calcula todas as RPUs.\n\nRealiza:\n- forças ao longo dos cabos;\n- tensões, fissuração e armadura passiva.\n\n"
    "Preserva:\n- traçado do perfil;\n- pré-dimensionamento (número de cabos).\n\nAdota os critérios de projeto "
    "ATUAIS: havendo alteração deles, esta opção é obrigatória. É preciso recalcular o hiperestático.",
)
PADRAO = 1
FORA_DA_ASSINATURA = {"id", "nome", "descricao", "revisao", "detalhe", "hiperestatico_calculado",
                      "hiperestatico", "editada", "forca_tqs"}
VIGA_ATRAVESSADA = 1.0     # m: a viga só apoia o perfil se o eixo da RPU a atravessa em até 1 m (não corre ao longo)


# --- critérios ---------------------------------------------------------------------------------------
def criterios_detalhamento(c: dict) -> pc.CriteriosDetalhamento:
    """Os critérios de Detalhamento («lajes_prot_*»; cm → m)."""
    return pc.CriteriosDetalhamento(
        apoios=str(c["apoios"]), reto_ativa=float(c["reto_ativa"]) / 100.0,
        reto_passiva=float(c["reto_passiva"]) / 100.0, reto_vao=float(c["reto_vao"]),
        semi_extremo=float(c["semi_extremo"]), semi_apoio=float(c["inflexao"]),
        inflexao_momento_nulo=str(c["inflexao_momento_nulo"]) == "Sim",
        curvatura_minima=float(c["curvatura_minima"]) / 100.0, m_positivo=float(c["m_positivo"]),
        baixo_no_pico=str(c.get("baixo_no_pico", "Sim")) == "Sim",
        conferir_apoios=str(c.get("conferir_apoios", "Sim")) == "Sim")


def criterios_da_rpu(rpu, central: dict) -> dict:
    """Critérios de projeto da RPU: os gravados no último «Detalhar todas» (opções 1 e 2 não os atualizam, como o
    TQS) por cima dos da Central; RPU não detalhada usa os da Central."""
    gravados = dict((getattr(rpu, "detalhe", None) or {}).get("criterios") or {})
    return {**central, **{k: v for k, v in gravados.items() if k in central}}


def assinatura(rpu) -> str:
    """Resumo dos dados da RPU que mudam o cálculo (16 hex)."""
    dados = {k: v for k, v in asdict(rpu).items() if k not in FORA_DA_ASSINATURA}
    return hashlib.sha256(json.dumps(dados, sort_keys=True, default=str).encode()).hexdigest()[:16]


def detalhada(rpu) -> bool:
    return bool((getattr(rpu, "detalhe", None) or {}).get("assinatura"))


def alterada(rpu) -> bool:
    """Detalhada e com dados diferentes dos do último detalhamento."""
    return detalhada(rpu) and rpu.detalhe["assinatura"] != assinatura(rpu)


# --- apoios -----------------------------------------------------------------------------------------
def apoios_do_perfil(edificio, pavimento, rpu, det: pc.CriteriosDetalhamento, s0: float = 0.0) -> list[float] | None:
    """Apoios internos do perfil (m, na abscissa da envoltória): os pilares pela projeção na RPU (ou só no eixo), mais
    as vigas que o eixo atravessa (apoio real da laje; hipótese D-1157), fora das pontas. Na opção «Diagrama de
    momentos», None (os apoios saem da envoltória)."""
    from estructo.lajes import elevacao_rpu as el
    from estructo.modelo import protensao_lajes as pl
    if det.apoios == pc.APOIOS[2]:
        return None
    L = pl.comprimento(rpu)
    pil = pc.pilares_na_rpu(edificio, pavimento, rpu, det.apoios)
    if det.apoios == pc.APOIOS[0]:
        # «Projeção dos pilares»: também as vigas que cruzam a FAIXA, mesmo sem atravessar o eixo (a viga que morre
        # dentro da largura da RPU); medido pelas tensões QP da OBRA-4 (D-1518)
        vigas = pc.pilares_na_rpu(edificio, pavimento, rpu, det.apoios, tipo="Viga", extensao_max=VIGA_ATRAVESSADA)
    else:
        vigas = [((a + b) / 2.0, nome) for a, b, nome, tipo in el.apoios_na_rpu(edificio, pavimento, rpu)
                 if tipo == "Viga" and b - a <= VIGA_ATRAVESSADA]      # viga paralela ao eixo não é apoio
    juntos: list[float] = []
    for s, _n in sorted(pil + vigas):
        if juntos and s - juntos[-1] < pc.JUNTAR_PILARES:
            continue
        juntos.append(s)
    return [s0 + x for x in pc.apoios_internos([(s, "") for s in juntos], L)]


def faces_dos_apoios(edificio, pavimento, rpu, s0: float = 0.0) -> list[tuple[float, float]]:
    """(face inicial, face final) de cada apoio atravessado pelo eixo (pilares e vigas atravessadas), na abscissa da
    envoltória: os trechos da «Redução de momentos negativos»."""
    from estructo.lajes import elevacao_rpu as el
    return [(s0 + a, s0 + b) for a, b, _n, tipo in el.apoios_na_rpu(edificio, pavimento, rpu)
            if tipo == "Pilar" or b - a <= VIGA_ATRAVESSADA]


# --- elevação completa de uma RPU ---------------------------------------------------------------------
def elevacao_completa(grelha, edificio, pavimento, rpu, central: dict, especiais: bool = True):
    """(envoltória com todas as combinações e as edições dos diagramas, elevação, critérios usados) da RPU, com os
    critérios de projeto dela (`criterios_da_rpu`), as alturas por faixa e o perfil e número de cabos preservados.
    `especiais` (LP.4b): a envoltória leva também HIPER, ATOPRO e ALÍVIO (`hiperestatico.combinacoes_especiais`), só
    para a lista do modo Elevação: o perfil e o número de cabos saem só das combinações da grelha."""
    from estructo.lajes import diagramas_rpu as dr
    from estructo.lajes import elevacao_rpu as el
    from estructo.lajes import esforcos_rpu as er
    from estructo.lajes import hiperestatico as hp
    from estructo.vigas.processamento import grelha_das_rpus
    grelha = grelha_das_rpus(grelha)                  # D-3010: no Modelo VI, a inércia da análise global
    extras = hp.combinacoes_especiais(grelha.resultados, *hp.gamas_ato(central)) if especiais else []
    env = er.envoltoria_da_rpu(grelha, pavimento, rpu, finalidade=None, extras=extras)
    if getattr(rpu, "edicoes_diagrama", None):
        env = dr.aplicar_edicoes(env, rpu.edicoes_diagrama, faces_dos_apoios(edificio, pavimento, rpu, env.s[0]),
                                 env.s[0])
    qp = [c.nome for c in grelha.combinacoes if c.finalidade == "quase permanente"]
    env_qp = env.subconjunto(qp) if qp else env
    c = criterios_da_rpu(rpu, central)
    det = criterios_detalhamento(c)
    apoios = apoios_do_perfil(edificio, pavimento, rpu, det, env.s[0])
    env_grelha = env.subconjunto([k.nome for k in grelha.combinacoes]) if extras else env
    ev = el.da_envoltoria(rpu, pavimento, env_qp, env_grelha, inflexao=float(c["inflexao"]),
                          positivo=c["momento_positivo"], negativo=c["momento_negativo"],
                          espacamento_max_h=float(c["espacamento_max_h"]),
                          espacamento_min=float(c["espacamento_min"]) / 100.0, detalhamento=det, apoios=apoios,
                          p_cordoalha=float(c.get("p0_cordoalha", el.P0_CORDOALHA_KN)),
                          perdas=(float(c.get("mu", el.MU_ENGRAXADA)), float(c.get("k", el.K_ENGRAXADA)),
                                  float(c.get("acomodacao", el.ACOMODACAO_MM)), float(c.get("ep", el.EP_MPA))))
    ev.apoios = el.apoios_na_rpu(edificio, pavimento, rpu)
    _gama_n_do_balanco(ev, env, edificio, pavimento, rpu, central)
    if getattr(rpu, "edicoes_diagrama", None):
        ev.avisos.append(f"Diagramas editados ({len(rpu.edicoes_diagrama)} edição(ões)); «Restaurar diagramas» "
                         "volta aos da grelha")
    if getattr(rpu, "alturas", None):
        ev.avisos.append("Altura da laje alterada na RPU em "
                         + "; ".join(f"{a:.2f}–{b:.2f} m (h = {100 * h:.0f} cm)" for a, b, h in rpu.alturas)
                         .replace(".", ","))
    if detalhada(rpu):
        ev.avisos.append("Critérios de projeto da RPU gravados no «Detalhar todas» de " + str(rpu.detalhe.get(
            "data", "")) + " (a opção «TODAS, algumas opções + critérios» adota os atuais)")
    return env, ev, c


def _gama_n_do_balanco(ev, env, edificio, pavimento, rpu, central: dict) -> None:
    """D-4173: o γn das estações sobre a laje em balanço com menos de 19 cm (NBR 6118:2023, 13.2.4.1), na passiva de ELU e no cortante. O
    critério (`balanco.CRITERIO`) vale sempre o da Central, também na RPU já detalhada: é regra da norma, não do projeto dela."""
    from estructo.criterios import POR_CHAVE
    from estructo.geometria import poligonos as pg
    from estructo.lajes import balanco as bl
    fracao = float(central.get(bl.CRITERIO, POR_CHAVE[bl.CRITERIO].padrao))
    regioes = [g[0] for g in er.regioes_da_rpu(pavimento, rpu)]
    perto = [q for q in pavimento.lajes if len(q.contorno) >= 3 and bl.e_macica(q) and any(pg.se_sobrepoem(g, q.contorno) for g in regioes)]
    gamas = bl.gamas_do_pavimento(edificio, pavimento, fracao, perto)
    por_estacao = bl.gamas_da_rpu(pavimento, rpu, env, gamas)
    if max(por_estacao, default=1.0) <= 1.0:
        return
    ev.gama_n = por_estacao
    trechos: list[list[float]] = []                              # [início, fim, γn]
    for i, (s, g) in enumerate(zip(env.s, por_estacao)):
        if g <= 1.0:
            continue
        if i and trechos and por_estacao[i - 1] == g:
            trechos[-1][1] = s - env.s[0]
        else:
            trechos.append([s - env.s[0]] * 2 + [g])
    onde = "; ".join(f"{_fmt(a)} a {_fmt(b)} m, γn = {_fmt(g)}" for a, b, g in trechos)
    ev.avisos.append(f"Laje em balanço com menos de 19 cm ({onde}): esforços de cálculo × γn na passiva e na força cortante "
                     "(NBR 6118, 13.2.4.1)")


def finalidades_da_elevacao(grelha, env, central: dict | None = None) -> list[str]:
    """A finalidade de cada combinação da envoltória da elevação: as da grelha e as especiais (LP.4b)."""
    from estructo.lajes import hiperestatico as hp
    fin = {k.nome: k.finalidade for k in grelha.combinacoes}
    fin.update({k.nome: k.finalidade for k in hp.combinacoes_especiais(grelha.resultados,
                                                                        *hp.gamas_ato(central or {}))})
    return [fin.get(n, "") for n in env.combinacoes]


def forca_da_combinacao(ev, rpu, finalidade: str, c: dict) -> float | None:
    """Força de protensão por metro das tensões da combinação (kN/m): no ato, γp·P(t = 0) (17.2.4.3.2; LP.4b); nas
    demais, None (= a P∞ adotada)."""
    from estructo.lajes import elevacao_rpu as el
    if (finalidade or "").lower() != el.FINALIDADE_ATO:
        return None
    return float(c.get("gama_p_ato", 1.1)) * el.forca_no_ato(ev, rpu, c)


def forcas_da_combinacao(ev, rpu, finalidade: str, c: dict) -> list[float]:
    """Força de protensão por metro (kN/m) em cada estação da elevação (`ev.estacoes`) para as tensões da combinação:
    a força do cabo NO PONTO, depois do atrito e da acomodação (`elevacao_rpu.perdas_da_rpu`, critérios μ, k,
    acomodação e Ep da Central): γp·P(t = 0)(x) no ato (17.2.4.3.2) e P∞(x) = (1 − perda)·P(t = 0)(x) nas demais.
    Como o TQS: nas tensões do EAGLPRO a força normal é a do ponto (conferido na OBRA-4, 1 986 pontos de seção
    retangular, 95 % a menos de 0,5 % de P(x) e 8 % da maior força; D-1510, que revê o item 3 da D-1271 nas tensões)."""
    from estructo.lajes import elevacao_rpu as el
    pr = el.perdas_da_rpu(ev, rpu, float(c.get("mu", el.MU_ENGRAXADA)), float(c.get("k", el.K_ENGRAXADA)),
                          float(c.get("acomodacao", el.ACOMODACAO_MM)), float(c.get("ep", el.EP_MPA)))
    if (finalidade or "").lower() == el.FINALIDADE_ATO:
        g = float(c.get("gama_p_ato", 1.1))
        return [g * p / ev.largura for p in pr.p_t0]
    return [p / ev.largura for p in pr.p_inf]


def forca_no_ponto(ev, forcas: list[float] | None, x: float) -> float | None:
    """A força por metro de `forcas_da_combinacao` na abscissa x (m), por interpolação linear entre as estações."""
    if not forcas:
        return None
    import numpy as np
    return float(np.interp(x, ev.estacoes, forcas))


# --- tensões excedidas (relatório) ---------------------------------------------------------------------
@dataclass
class Excesso:
    combinacao: str
    finalidade: str
    s0: float                 # m, do início da RPU
    s1: float
    fibra: str                # "superior" ou "inferior"
    tensao: float             # MPa, tração positiva: o pior valor no trecho
    limite: float             # MPa, com sinal (tração +, compressão −)


def tensoes_excedidas(ev, env, finalidades: list[str], fck: float, c: dict, rpu=None) -> list[Excesso]:
    """Trechos contínuos de estações em que σ passa do limite da combinação (modo Tensões: com a `rpu` dada, a força
    do cabo no ponto, P∞(x) ou γp·P(t = 0)(x) no ato, D-1510; sem ela, a Pinf da elevação; e o momento de projeto de
    cada combinação; limites de `elevacao_rpu.limites_pelos_criterios`)."""
    from estructo.lajes import elevacao_rpu as el
    saida: list[Excesso] = []
    s0 = env.s[0]
    for k, nome in enumerate(env.combinacoes):
        fin = finalidades[k] if k < len(finalidades) else ""
        lc, lt = el.limites_pelos_criterios(fin, fck, c)
        if lc is None or (fin.lower() == el.FINALIDADE_ATO and rpu is None):
            continue
        forcas = forcas_da_combinacao(ev, rpu, fin, c) if rpu is not None else None
        mp = el.momentos_de_projeto(env.por_metro(k), [v[k] for v in env.pico_max], [v[k] for v in env.pico_min],
                                    *el.criterios_de_momento(fin, c))
        sig = [ev.tensoes(x, m, forca_no_ponto(ev, forcas, x)) for x, m in zip(env.s, mp)]
        for f, fibra in ((0, "superior"), (1, "inferior")):
            for tipo, limite in (("tração", lt), ("compressão", -lc)):
                aberto = None
                for i, x in enumerate(env.s):
                    v = sig[i][f]
                    fora = v > limite + 1e-6 if tipo == "tração" else v < limite - 1e-6
                    if fora:
                        if aberto is None:
                            aberto = Excesso(nome, fin, x - s0, x - s0, fibra, v, limite)
                        else:
                            aberto.s1 = x - s0
                            if (v > aberto.tensao) if tipo == "tração" else (v < aberto.tensao):
                                aberto.tensao = v
                    elif aberto is not None:
                        saida.append(aberto)
                        aberto = None
                if aberto is not None:
                    saida.append(aberto)
    return saida


# --- detalhar todas -----------------------------------------------------------------------------------
@dataclass
class RpuDetalhada:
    rpu_id: str
    nome: str
    direcao: str
    situacao: str                             # "inicializada", "recalculada", "sem alteração"
    campos: dict                              # para comandos.alterar (vazio = nada muda)
    comprimento: float = 0.0
    n_cabos: int = 0
    cordoalhas: int = 0
    bitola: float = 0.0
    excessos: list[Excesso] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    cortante: object | None = None            # LP.7b: lajes.cortante_rpu.CortanteRpu (19.4.1, D-1237)


@dataclass
class ResultadoDetalhar:
    opcao: int
    rpus: list[RpuDetalhada]
    avisos: list[str] = field(default_factory=list)

    @property
    def alteracoes(self) -> list[tuple[str, dict]]:
        return [(r.rpu_id, r.campos) for r in self.rpus if r.campos]


def _situacao(rpu, opcao: int) -> str:
    if opcao == 0:
        return "inicializada"
    if not detalhada(rpu):
        return "inicializada"
    if opcao == 2 or alterada(rpu):
        return "recalculada"
    return "sem alteração"


@er.campos_guardados()          # RR.19: as RPUs da mesma grelha reaproveitam os campos de momento
def detalhar_todas(grelha, edificio, pavimento, opcao: int, central: dict, data: str = "") -> ResultadoDetalhar:
    """Detalha as RPUs do pavimento (as duas direções) pela opção (0, 1, 2 = `OPCOES`). Não muda o modelo: devolve
    os campos de cada RPU para o comando de domínio (`comandos.alterar`, com desfazer) e o que vai no relatório."""
    from estructo.lajes import perfil_cabo as _pc
    from estructo.modelo import ERRO
    from estructo.modelo import protensao_lajes as pl
    # TQS («RPU e RTE», docs id 3228): nenhuma RPU se detalha com dado inconsistente (LP.10: RPU fora da direção das
    # nervuras da laje nervurada, entre outros erros da consistência)
    erros = [m for g, _i, m in pl.consistencia(pavimento, edificio) if g == ERRO]
    if erros:
        return ResultadoDetalhar(opcao, [], ["Nenhuma RPU detalhada: corrija a consistência (" + "; ".join(erros) + ")"])
    fck = float(edificio.fck_do_pavimento(pavimento))
    saida: list[RpuDetalhada] = []
    for rpu in list(getattr(pavimento, "rpus", []) or []):
        if len(rpu.pontos) < 2:
            continue
        situacao = _situacao(rpu, opcao)
        trabalho = copy.deepcopy(rpu)
        campos: dict = {}
        if opcao == 0:                                   # reinicializa: perfil, número de cabos, edições, critérios
            campos.update(perfil=[], numero_cabos=0, edicoes_diagrama=[])
            trabalho.perfil, trabalho.numero_cabos, trabalho.edicoes_diagrama, trabalho.detalhe = [], 0, [], {}
        elif situacao == "inicializada":
            trabalho.detalhe = {}
        elif opcao == 2:                                 # critérios atuais, perfil e número de cabos preservados
            trabalho.detalhe = {**trabalho.detalhe, "criterios": {}}
        r = RpuDetalhada(rpu.id, rpu.nome, rpu.direcao, situacao, {})
        try:
            env, ev, c = elevacao_completa(grelha, edificio, pavimento, trabalho, central)
        except Exception as erro:                         # noqa: BLE001 — RPU que não calcula vai para o relatório
            r.avisos.append(f"Não calculada: {str(erro)[:160]}")
            saida.append(r)
            continue
        r.comprimento, r.n_cabos = ev.comprimento, ev.n_adotado
        r.cordoalhas, r.bitola = int(rpu.cordoalhas_por_cabo), float(rpu.bitola)
        r.excessos = tensoes_excedidas(ev, env, finalidades_da_elevacao(grelha, env, c), fck, c, trabalho)
        r.cortante = cortante_da_rpu(grelha, ev, env, fck, c)
        if situacao != "sem alteração":
            trabalho.detalhe = {}
            for nome, valor in campos.items():
                setattr(trabalho, nome, valor)
            novo = {"criterios": {k: c[k] for k in central}, "n": int(ev.n_adotado),
                    "perfil": _pc.para_gravar(ev.cabo.elevacao), "data": data}
            novo["assinatura"] = assinatura(trabalho)
            campos.update(detalhe=novo, hiperestatico_calculado=False)
            r.campos = campos
        saida.append(r)
    res = ResultadoDetalhar(opcao, saida)
    if opcao == 2 and saida:
        res.avisos.append("Critérios atuais adotados em todas as RPUs: recalcule o hiperestático (LP.4).")
    return res


def cortante_da_rpu(grelha, ev, env, fck: float, c: dict):
    """LP.7b: a cortante da RPU nas combinações de ELU da grelha (`lajes.cortante_rpu`, D-1237)."""
    from estructo.lajes import cortante_rpu as cr
    elu = [k.nome for k in grelha.combinacoes if k.finalidade == "ELU"]
    com = str(c.get("cortante_com_protensao", "Não")).strip().lower() in ("sim", "true", "1", "1.0")
    return cr.verificar(ev, env, elu, fck, float(c.get("c_passiva_sup", 3.5)), float(c.get("c_passiva_inf", 3.5)),
                        com_protensao=com)


def _fmt(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def relatorio(res: ResultadoDetalhar, edificio_nome: str, pavimento_nome: str, data: str = "") -> str:
    """Relatório geral (o DETTOD.TXT do TQS): cabeçalho, uma seção por RPU com a situação, os cabos e os trechos com
    limite de tensão excedido por combinação, e o resumo."""
    linhas = ["ESTRUCTO • Detalhar todas as RPUs (relatório geral)",
              f"Edifício: {edificio_nome}    Pavimento: {pavimento_nome}",
              f"Opção: {OPCOES[res.opcao]}"]
    if data:
        linhas.append(f"Data: {data}")
    linhas.append("Tensões em MPa (tração +, compressão −); x em m a partir do início da RPU.")
    linhas.append("")
    com_excesso = com_cortante = 0
    for r in res.rpus:
        linhas.append(f"{r.nome} ({r.direcao})  L = {_fmt(r.comprimento)} m  cabos = {r.n_cabos} × "
                      f"{r.cordoalhas} Ø{_fmt(r.bitola, 1)}  [{r.situacao}]")
        for a in r.avisos:
            linhas.append(f"  *** {a}")
        if r.excessos:
            com_excesso += 1
            linhas.append("  Limite(s) de tensão excedido(s):")
            for e in r.excessos:
                linhas.append(f"    {e.combinacao:<10} ({e.finalidade})  x = {_fmt(e.s0)} a {_fmt(e.s1)}  "
                              f"fibra {e.fibra:<8}  σ = {e.tensao:+.2f}  limite {e.limite:+.2f}".replace(".", ","))
        elif not r.avisos:
            linhas.append("  Nenhum limite de tensão excedido.")
        ct = r.cortante
        if ct is not None:
            g = ct.governante()
            if g is not None:
                if not ct.ok:
                    com_cortante += 1
                linhas.append(f"  Cortante (19.4.1, por metro): VSd = {_fmt(g.vsd)} kN/m "
                              f"{'≤' if g.ok else '>'} VRd1 = {_fmt(g.vrd1)} kN/m em x = {_fmt(g.s)} ({g.combinacao}; "
                              f"σcp = {_fmt(g.sigma_cp)} MPa, Vp = {_fmt(g.vp)} kN/m"
                              + (f", γn = {_fmt(g.gama_n)}" if g.gama_n > 1.0 else "") + ")"
                              + ("" if ct.ok else "  NÃO ATENDE: armadura transversal ou mais altura"))
            for a in ct.avisos if ct.ok else []:
                linhas.append(f"  *** {a}")
        linhas.append("")
    for a in res.avisos:
        linhas.append(f"*** {a}")
    linhas.append(f"Resumo: {len(res.rpus)} RPU(s); {com_excesso} com limite de tensão excedido; "
                  f"{com_cortante} sem atender à cortante (19.4.1); "
                  f"{sum(1 for r in res.rpus if r.situacao != 'sem alteração')} detalhada(s) nesta execução.")
    return "\n".join(linhas) + "\n"
