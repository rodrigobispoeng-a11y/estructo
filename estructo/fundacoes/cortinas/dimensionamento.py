"""P.6h2: dimensionamento da cortina de estacas lançada no modelo, pelo motor do MuroCalc (`motor/`, cópia fiel do app).
Sem Qt; kN, m, kPa, MPa.

Fluxo (D-270, como o muro: a armadura e a ficha saem do dimensionamento, não do modelador):
1. `projeto_da_cortina` leva a cortina e o empuxo efetivo (`modelo.cortinas.empuxo_efetivo`) ao projeto do app: a
   linha da cortina é o alinhamento e cada trecho dela é um trecho CORTINA do app, com os mesmos dados (o s real de cada
   trecho sai do comprimento dele, D-82 do app);
2. a armadura automática do app (`cortina.armadura_auto.aplicar_automatica`, item 8.44 dele: a menor armadura da lista
   que passa na verificação completa) escolhe as longitudinais e a espiral de cada trecho;
3. `cortina.verificacao.analisar_cortina` dá a ficha adotada (método completo, Das cap. 9 / Bowles cap. 13, com o FS no
   passivo ou o γ na ficha dos critérios), os esforços, as verificações da estaca (flexão composta da seção circular,
   cortante, fissuração) e da viga de coroamento; `cortina.detalhamento.detalhar_trecho` dá as posições (N1… no padrão
   de detalhe do FundaCalc, D-124 do app) e `cortina.quantitativo` os volumes.

Convenções do app usadas aqui (`motor/project.py`): `base_level` = cota do fundo da escavação; `H` = altura de escavação
(topo do terreno contido ao fundo); topo do terreno contido = topo da viga de coroamento = cota da planta − `dfs`
(`modelo.cortinas`); NA dos dois lados em cota absoluta (D-83 do app); arrasamento automático (topo − h da viga).

Hipóteses desta fatia (D-600, as mais conservadoras onde havia escolha, marcadas no resultado):
- cortina em balanço, espaçada ou justaposta; a secante recusa (próxima fatia);
- cortina integrada ao pórtico calculada isolada, em balanço, com aviso (a integração é outra fatia);
- solo: as camadas da sondagem do modelo (P.6h6, `cortinas.sondagem`, D-683), com as correlações do NSPT do app; sem
  sondagem no modelo, o solo homogêneo do empuxo efetivo;
- «Escavada» = escavada sem fluido (γc = 3,1 da NBR 6122:2022, Tabela 4, o maior entre as escavadas);
- critérios da cortina: os do app (D-138 e D-155 dele, aprovados pelo Eng. Rodrigo no MuroCalc), com os principais na
  Central de critérios (categoria Muros, grupo «Cortinas de estacas»);
- cobrimento da estaca: o da cortina, senão o maior entre o do edifício em contato com o solo (NBR 6118, Tabela 7.2) e
  45 mm (o padrão do app, item 8.37e, D-155); fyk 500 MPa (CA-50, como o app).
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field, replace

from estructo.fundacoes.cortinas.motor import project as mp
from estructo.fundacoes.cortinas.motor.cortina import armadura_auto as maa
from estructo.fundacoes.cortinas.motor.cortina import detalhamento as mdc
from estructo.fundacoes.cortinas.motor.cortina import tirantes as mti
from estructo.fundacoes.cortinas.motor.cortina import verificacao as mvc

ATENDE, NAO_ATENDE, NAO_VERIFICADO = "Atende", "Não atende", "Não verificado"
FYK_PADRAO = 500.0                       # MPa, CA-50 (o app fixa o CA-50)
COBRIMENTO_MINIMO = 0.045                # m, o padrão do app (item 8.37e, D-155)
TIPOLOGIA_APP = {"Espaçada": "ESPACADA", "Justaposta": "JUSTAPOSTA", "Secante": "SECANTE"}
PROCESSO_APP = {"Hélice contínua": "helice_continua", "Escavada": "escavada_sem_fluido", "Raiz": "raiz"}
LADO_APP = {"Esquerdo": "left", "Direito": "right"}
HIPOTESES = (
    "cortina em balanço (sem tirantes nem estroncas), calculada isolada",
    "solo homogêneo, o do empuxo efetivo da cortina (sem as camadas da sondagem)",
    "critérios da cortina do MuroCalc (D-138 e D-155 do app), os principais pela Central de critérios",
)
TRAVADA = ("cortina integrada travada pelas lajes dos subsolos (P.6h7, D-684): escavação em balanço até o fundo e "
           "depois as lajes como apoios rígidos, empuxo em repouso na fase final; as reações das lajes vão ao pórtico "
           "como carga horizontal no caso Empuxo (P.6h7b, D-685)")
INTEGRADA = ("cortina marcada como integrada ao pórtico calculada isolada, em balanço (a integração ao pórtico é a "
             "próxima fatia; D-600)")
ESCAVADA = "estaca «Escavada» calculada como escavada sem fluido (γc = 3,1, NBR 6122:2022, Tabela 4; D-600)"

# critério do Estructo → chave de `criteria.cortina` do app (os demais ficam nos padrões do app)
CRITERIOS = {"cortinas_metodo_ficha": "metodo_ficha", "cortinas_seguranca": "seguranca", "cortinas_fp": "Fp",
             "cortinas_gama_ficha": "gamma_ficha", "cortinas_provisoria": None, "cortinas_desloc_limite": "desloc_limite",
             "cortinas_ei_fator": "EI_fator"}
METODO_FICHA = {"Completo": "completo", "Maior entre completo e Blum": "maior", "Blum": "blum"}
SEGURANCA = {"FS no passivo (Kp/Fp)": "Fp", "γ na ficha": "gamma_ficha"}


@dataclass(frozen=True)
class TrechoDimensionado:
    """Um trecho da linha da cortina: o resultado do app (`analise`) e o detalhamento (`detalhe`)."""
    nome: str
    comprimento: float                    # m, ao longo da linha
    s_real: float                         # m, eixo a eixo
    n_estacas: int
    ficha: float | None                   # m, adotada
    comprimento_estaca: float | None      # m, do arrasamento ao pé
    cota_pe: float | None                 # m
    armadura: dict                        # {n, diameter (mm), espiral {diameter, passo}, cobrimento}
    Md: float | None                      # kN·m por estaca
    Vd: float | None                      # kN por estaca
    estado: str
    falhas: tuple[str, ...] = ()
    avisos: tuple[str, ...] = ()
    analise: dict = field(repr=False, compare=False, default_factory=dict)
    detalhe: dict = field(repr=False, compare=False, default_factory=dict)
    cantos_em: tuple[str, ...] = ()       # trechos vizinhos que contam uma estaca de canto deste (`_cantos`)

    @property
    def n_proprias(self) -> int:
        """Estacas que a prancha e o relatório contam neste trecho: a do canto é uma só, num dos dois (D-456)."""
        return self.n_estacas - len(self.cantos_em)


@dataclass(frozen=True)
class ResultadoCortina:
    trechos: tuple[TrechoDimensionado, ...] = ()
    projeto_app: dict = field(repr=False, compare=False, default_factory=dict)
    avisos: tuple[str, ...] = ()
    erro: str | None = None
    hipoteses: tuple[str, ...] = HIPOTESES

    @property
    def estado(self) -> str:
        if self.erro is not None or not self.trechos:
            return NAO_VERIFICADO
        estados = [t.estado for t in self.trechos]
        return NAO_ATENDE if NAO_ATENDE in estados else NAO_VERIFICADO if NAO_VERIFICADO in estados else ATENDE


# ------------------------------------------------------------------------------------------------- entrada


def _pavimento(edificio, cortina):
    for pav in edificio.pavimentos:
        if any(c is cortina or c.id == cortina.id for c in getattr(pav, "cortinas", ())):
            return pav
    raise ValueError(f"{cortina.nome}: cortina fora dos pavimentos do edifício")


def _criterio(projeto, edificio, cortina, chave: str):
    from estructo.criterios import valor_efetivo
    crit = getattr(projeto, "criterios", None) or []
    return valor_efetivo(chave, crit, edificio.norma, edificio=edificio.id, elemento=cortina.id).valor


def _cobrimento(edificio, cortina) -> float:
    if cortina.cobrimento is not None:
        return float(cortina.cobrimento)
    from estructo.modelo.blocos import cobrimento_do_bloco
    return max(cobrimento_do_bloco(edificio, cortina), COBRIMENTO_MINIMO)


def _cobrimento_livre(edificio) -> float:
    """m: face livre da cortina (viga de coroamento, face escavada) = linha viga/pilar da NBR 6118 Tab. 7.2 pela CAA de
    projeto, como a face livre do muro (`muros.dimensionamento._materiais`). O piso é o mínimo que o motor aceita
    (`COVER_MIN_FREE`, Tab. 7.2 sem o Δc do controle rigoroso): com o Δc o motor recusaria a cortina; fica o maior, a
    favor da segurança."""
    from estructo.normas.durabilidade_6118 import cobrimento_nominal
    nominal = cobrimento_nominal(edificio.caa_projeto, "viga/pilar", edificio.norma,
                                 controle_rigoroso=edificio.controle_rigoroso).valor / 1000.0
    return max(nominal, mp.COVER_MIN_FREE[edificio.caa_projeto])


def projeto_da_cortina(edificio, cortina, projeto=None) -> dict:
    """O projeto do MuroCalc da `cortina` (validado pelo `project.validate` do app). ValueError fora do escopo da fatia
    ou com dado fora das regras do app."""
    from estructo.modelo import cortinas as mc
    nome = cortina.nome or "Cortina"
    if cortina.tipologia not in TIPOLOGIA_APP:
        raise ValueError(f"{nome}: cortina {cortina.tipologia.lower()} ainda não é dimensionada (só espaçada e "
                         "justaposta nesta versão)")
    trechos = mc._trechos([(float(x), float(y)) for x, y in cortina.pontos])
    if len(trechos) < 1:
        raise ValueError(f"{nome}: a linha da cortina precisa de dois pontos distintos ou mais")
    # os vértices dos trechos (sem ponto repetido); na linha fechada o último é o primeiro e não entra de novo
    fechada = mc.fechada(cortina.pontos)
    pts = [a for a, _b in trechos] + ([] if fechada else [trechos[-1][1]])
    pav = _pavimento(edificio, cortina)
    ef = mc.empuxo_efetivo(edificio, cortina, projeto)
    H = float(cortina.altura_escavacao)
    topo = mc.cota_do_topo(cortina, pav.cota)
    fundo = topo - H
    solo = solo_da_cortina(edificio, cortina, projeto)
    lajes = lajes_da_cortina(edificio, cortina)
    tirantes = [mc.linha_para_app(l) for l in cortina.linhas_tirante]
    if tirantes and lajes:                   # P.6h8b: tirante e laje na mesma profundidade não cabem nas fases do app
        for l in tirantes:
            for pav_nome, z in lajes:
                if abs(float(l["z"]) - z) < 0.05:
                    raise ValueError(f"{nome}: a linha de tirantes a {float(l['z']):.2f} m coincide com a laje do "
                                     f"{pav_nome}; afaste a linha ou retire-a")
    na_contido = (None if ef.nivel_agua is None else float(ef.nivel_agua)) if solo is None else solo.na_contido
    crit_app = mp.new_criteria_cortina()
    for chave, app in CRITERIOS.items():
        if app is None:
            continue
        v = _criterio(projeto, edificio, cortina, chave)
        crit_app[app] = (METODO_FICHA[v] if chave == "cortinas_metodo_ficha" else
                         SEGURANCA[v] if chave == "cortinas_seguranca" else float(v))
    delta = _delta_das_camadas(ef, solo)
    segmentos = []
    for i, _ in enumerate(trechos):
        s = mp.new_segment(f"T{i + 1}", wall_height=H, base_level=fundo)
        s["typology"] = "CORTINA"
        s["fill_side"] = LADO_APP[cortina.lado_contido]
        s["soil"].update(h_soil=H, gamma=float(ef.gama), gamma_sat=float(ef.gama_sat), phi=math.degrees(ef.phi),
                         c=float(ef.coesao), delta=delta, beta=0.0,
                         q=max(0.0, float(ef.sobrecarga or 0.0)), water_level=None, layers=[])
        # PB.8b (D-1176, achado da rodada EST-PB7B): os cobrimentos da CAA do edifício, como no muro
        # (`muros.dimensionamento._materiais`); sem eles o motor ficava com os padrões dele (solo 45 mm, face livre
        # 30 mm) e recusava a CAA III (face livre < 40 mm, NBR 6118 Tab. 7.2)
        s["materials"].update(fck=float(cortina.fck if cortina.fck is not None else edificio.fck_fundacoes),
                              fyk=FYK_PADRAO, exposure_class=edificio.caa_projeto,
                              cover_soil=_cobrimento(edificio, cortina), cover_free=_cobrimento_livre(edificio),
                              gamma_c=float(_criterio(projeto, edificio, cortina, "gama_c")),
                              gamma_s=float(_criterio(projeto, edificio, cortina, "gama_s")),
                              concrete_weight=float(_criterio(projeto, edificio, cortina,
                                                              "peso_especifico_concreto_armado")))
        s["criteria"]["method"] = ef.metodo
        s["criteria"]["cortina"] = copy.deepcopy(crit_app)
        c = s["cortina"]
        c.update(tipo=TIPOLOGIA_APP[cortina.tipologia], processo=PROCESSO_APP[cortina.tipo_estaca],
                 D=float(cortina.diametro),
                 D_primaria=(None if cortina.tipologia != "Secante" or cortina.diametro_primaria is None
                             else float(cortina.diametro_primaria)), s=float(cortina.espacamento), H=H,
                 na_contido=na_contido,
                 na_escavado=None if cortina.nivel_agua_escavado is None else float(cortina.nivel_agua_escavado),
                 provisoria=bool(_criterio(projeto, edificio, cortina, "cortinas_provisoria")))
        if solo is not None:                 # P.6h6: o perfil do furo (item 8.53d do app; `_aplicar_solos_perfil`)
            c["solos"], c["perfil"] = copy.deepcopy(solo.solos), copy.deepcopy(solo.perfil)
        if lajes:                            # P.6h7 (D-684): fases da cortina travada pelas lajes dos subsolos
            c["fases"] = fases_travadas(lajes)
        if tirantes:                         # P.6h8 (D-686): linhas do app e fases pelo gerador dele (item 8.47)
            c["linhas_tirante"] = copy.deepcopy(tirantes)
            s["criteria"]["cortina"]["tirantes"]["folga_fase"] = float(
                _criterio(projeto, edificio, cortina, "cortinas_folga_fase_tirante"))
            c["fases"] = mti.gerar_fases(s)
            if lajes:                        # P.6h8b (D-688): a escavação com os tirantes e a final com as lajes
                c["fases"] = fases_atirantadas_travadas(c["fases"], H, lajes, tirantes)
        c["viga"].update(b=float(cortina.largura_viga), h=float(cortina.altura_viga))
        c["armadura"].update(cobrimento=_cobrimento(edificio, cortina), automatica=True)
        segmentos.append(s)
    p = dict(schema_version=mp.SCHEMA_VERSION, format=mp.FORMAT, name=nome, author="",
             alignment=dict(vertices=[dict(x=x, y=y) for x, y in pts], closed=fechada), segments=segmentos)
    return mp.validate(p)


def _delta_das_camadas(ef, solo) -> float:
    """Graus: o δ do empuxo limitado ao menor φ' das camadas do furo. O motor recusa δ > φ' em qualquer camada, e a areia
    fofa da correlação tem φ' baixo (N = 3: 22,7°); δ menor dá Ka maior no Coulomb e, no
    passivo, que usa mín(δ, φ'/3), nunca aumenta o Kp."""
    delta = math.degrees(ef.delta)
    return delta if solo is None else min([delta] + [float(k["phi"]) for k in solo.solos])


def solo_da_cortina(edificio, cortina, projeto=None):
    """P.6h6: as camadas do furo da cortina (`cortinas.sondagem.SoloDaSondagem`) ou None sem sondagem no modelo."""
    from estructo.fundacoes.cortinas.sondagem import solo_da_sondagem
    from estructo.modelo import cortinas as mc
    ef = mc.empuxo_efetivo(edificio, cortina, projeto)
    return solo_da_sondagem(edificio, cortina, ef, mc.cota_do_topo(cortina, _pavimento(edificio, cortina).cota))


TOL_COTA = 1e-6


def lajes_da_cortina(edificio, cortina) -> list[tuple[str, float]]:
    """P.6h7 (D-684): (pavimento, profundidade z do topo do terreno contido, m) das lajes que travam a cortina
    integrada: os pavimentos do edifício (menos os de fundação) com a cota entre o topo do terreno contido (inclusive) e
    o fundo da escavação (exclusive: o piso no fundo não trava, D-684 c). Cortina não integrada: [] (balanço isolada)."""
    from estructo.modelo import cortinas as mc
    if not cortina.integrado:
        return []
    topo = mc.cota_do_topo(cortina, _pavimento(edificio, cortina).cota)
    fundo = topo - float(cortina.altura_escavacao)
    saida = []
    for pav in edificio.pavimentos:
        if getattr(pav, "tipo", "") == "Fundação":
            continue
        cota = float(pav.cota)
        if fundo + TOL_COTA < cota <= topo + TOL_COTA:
            saida.append((pav.nome, round(max(0.0, topo - cota), 9)))
    return sorted(saida, key=lambda x: x[1])


def fases_travadas(lajes) -> list[dict]:
    """As fases do app (item 8.37a/b, `cortina.fases`) da cortina travada (D-684), na sequência das notas do método
    executivo (escavação até o fundo, fundações, depois as lajes de baixo para cima): 1) escavação completa em balanço,
    empuxo ativo, γf 1,3 de construção (padrão do app); 2) final, as lajes como apoios rígidos (tipo «laje», rigidez
    None) instalados na deformada da fase 1 (análise incremental, item 8.37c do app), empuxo em repouso K0 = 1 − sen φ'
    (D-198 do muro com topo travado)."""
    return [dict(nome="Escavação em balanço", final=False, apoios=[], tipo_empuxo="ativo"),
            dict(nome="Travada pelas lajes", final=True, tipo_empuxo="repouso",
                 apoios=[dict(cota=z, tipo="laje") for _n, z in lajes])]


def fases_atirantadas_travadas(fases_tirantes, H, lajes, tirantes) -> list[dict]:
    """P.6h8b (D-688): cortina atirantada e travada pelas lajes. A escavação segue as fases do gerador de tirantes do
    app (item 8.47, escava até a folga abaixo de cada linha, instala e desce; NBR 11682:2009, 8.3 g); a fase «Final» do
    gerador vira a escavação até o fundo com todas as linhas; depois a estrutura sobe e as lajes travam: na final ficam
    as lajes (tipo «laje», rígidas) e só as linhas PERMANENTES; as provisórias (NBR 5629:2018, B.2.3) são desativadas,
    as lajes levam a carga. Empuxo em repouso na final, como na travada (D-684)."""
    fases = [dict(f) for f in fases_tirantes if not f.get("final")]
    todas = [dict(tipo="tirante", linha=k + 1) for k in range(len(tirantes))]
    if not fases or fases[-1].get("cota_escavacao") is None or float(fases[-1]["cota_escavacao"]) < H - 1e-9 \
            or len(fases[-1].get("apoios") or []) < len(tirantes):
        fases.append(dict(nome=f"{len(fases) + 1}: escavação até {H:.2f} m".replace(".", ","), final=False,
                          cota_escavacao=H, apoios=todas))
    permanentes = [dict(tipo="tirante", linha=k + 1) for k, l in enumerate(tirantes) if l["carater"] == "permanente"]
    fases.append(dict(nome="Travada pelas lajes", final=True, tipo_empuxo="repouso",
                      apoios=[dict(cota=z, tipo="laje") for _n, z in lajes] + permanentes))
    return fases


def fases_previstas(edificio, cortina, projeto, linhas=None) -> list[str]:
    """Prévia das fases que o cálculo vai gerar para a cortina atirantada (janela de tirantes, decisão do Eng. Rodrigo
    de 28/11/2026): o mesmo gerador do app (`tirantes.gerar_fases`, folga do critério) e, com lajes travando, a final
    da D-688. `linhas` (LinhaTirante) no lugar das da cortina, para a prévia acompanhar a tabela antes do OK. Uma
    linha de texto por fase: «nome — apoios». Sem linhas: []. Linhas inválidas: ValueError."""
    from estructo.modelo import cortinas as mc
    linhas = list(cortina.linhas_tirante if linhas is None else linhas)
    if not linhas:
        return []
    tirantes = [mc.linha_para_app(l) for l in linhas]
    H = float(cortina.altura_escavacao)
    try:
        lajes = lajes_da_cortina(edificio, cortina) if edificio is not None else []
    except ValueError:
        lajes = []
    folga = float(_criterio(projeto, edificio, cortina, "cortinas_folga_fase_tirante")) if edificio is not None \
        else 0.5
    seg = dict(cortina=dict(H=H, linhas_tirante=tirantes),
               criteria=dict(cortina=dict(tirantes=dict(folga_fase=folga))))
    fases = mti.gerar_fases(seg, folga)
    if lajes:
        fases = fases_atirantadas_travadas(fases, H, lajes, tirantes)
    def apoio(a):
        if a.get("linha"):
            return f"T{a['linha']}"                  # a linha da tabela, como o «Tirante k» do gerador
        return f"laje a {a['cota']:.2f} m".replace(".", ",")
    saida = []
    for f in fases:
        aps = ", ".join(apoio(a) for a in f.get("apoios") or ()) or "em balanço"
        saida.append(f"{f['nome']} — {aps}")
    return saida


def hipoteses_da_cortina(solo) -> tuple[str, ...]:
    if solo is None:
        return HIPOTESES
    return (HIPOTESES[0], f"camadas do solo pelo furo {solo.furo}: γ por Godoy (1972), φ' = √(20·N) + 15° por Teixeira "
                          "(1996) nas camadas drenadas; as demais com o solo do empuxo da cortina (D-683)",
            HIPOTESES[2])


# ------------------------------------------------------------------------------------------------- cálculo


def _estado(r: dict) -> str:
    """O pior estado dos grupos do app (`resumo.status`: geotecnia, ELU, ELS, deslocamento); «Aviso» e «Não aplicável»
    contam como atende (o aviso vai para a lista do trecho)."""
    st = (r.get("resumo") or {}).get("status") or {}
    estados = [g.get("estado") for g in st.values() if isinstance(g, dict)]
    if not estados:
        return NAO_VERIFICADO
    return NAO_ATENDE if NAO_ATENDE in estados else NAO_VERIFICADO if NAO_VERIFICADO in estados else ATENDE


def _avisos_do_app(r: dict) -> list[str]:
    st = (r.get("resumo") or {}).get("status") or {}
    return [a for g in st.values() if isinstance(g, dict) for a in g.get("avisos") or ()]


def _cantos(trechos, fechada: bool) -> tuple[TrechoDimensionado, ...]:
    """Cada estaca de canto num trecho só: o de pé mais fundo e, no mesmo pé, o de Md maior; iguais, o que chega ao
    canto. A estaca comum tem de servir aos dois trechos (D-120 do MuroCalc)."""
    def exigencia(t):
        return (-round(t.cota_pe, 6) if t.cota_pe is not None else -math.inf, round(t.Md or 0.0, 6))
    n = len(trechos)
    fora = [[] for _ in trechos]
    for i in range(n if fechada else n - 1):
        j = (i + 1) % n
        dono, outro = (j, i) if exigencia(trechos[j]) > exigencia(trechos[i]) else (i, j)
        if trechos[outro].n_estacas - len(fora[outro]) < 2:      # trecho curto: fica com ao menos uma estaca
            dono, outro = outro, dono
        fora[outro].append(trechos[dono].nome)
    return tuple(replace(t, cantos_em=tuple(f)) for t, f in zip(trechos, fora))


def dimensionar_cortina(edificio, cortina, projeto=None) -> ResultadoCortina:
    """A ficha, a armadura e o detalhamento de cada trecho da `cortina`; erro no resultado em vez de exceção quando o
    dado não serve (a Central de avisos mostra)."""
    avisos: list[str] = []
    if cortina.integrado:
        try:
            travada = bool(lajes_da_cortina(edificio, cortina))
        except ValueError:
            travada = False
        avisos.append(TRAVADA if travada else INTEGRADA)
    if cortina.tipo_estaca == "Escavada":
        avisos.append(ESCAVADA)
    try:
        solo = solo_da_cortina(edificio, cortina, projeto)
        p = projeto_da_cortina(edificio, cortina, projeto)
        p = maa.aplicar_automatica(p)
    except (ValueError, KeyError, ZeroDivisionError) as erro:
        return ResultadoCortina(avisos=tuple(avisos), erro=str(erro))
    if solo is not None:
        avisos.extend(solo.avisos)
        from estructo.modelo.cortinas import empuxo_efetivo
        delta = p["segments"][0]["soil"]["delta"]
        if delta < math.degrees(empuxo_efetivo(edificio, cortina, projeto).delta) - 1e-9:
            avisos.append(f"{cortina.nome or 'Cortina'}: δ reduzido a {delta:.1f}°".replace(".", ",")
                          + ", o menor φ' das camadas do furo, a favor da segurança.")
    hip = hipoteses_da_cortina(solo)
    if lajes_da_cortina(edificio, cortina) and cortina.linhas_tirante:
        hip = (f"cortina atirantada ({len(cortina.linhas_tirante)} linha(s) de tirantes) e travada pelas lajes dos "
               "subsolos, calculada isolada: escavação pelas fases de tirantes do app; na final as lajes e só os "
               "tirantes permanentes (provisórios desativados; D-688)",) + hip[1:]
    elif lajes_da_cortina(edificio, cortina):
        hip = ("cortina travada pelas lajes dos subsolos, calculada isolada (fases do app, item 8.37; D-684)",) + hip[1:]
    elif cortina.linhas_tirante:
        hip = (f"cortina atirantada ({len(cortina.linhas_tirante)} linha(s) de tirantes), calculada isolada; fases da "
               "escavação pelo gerador do app (item 8.47; D-686)",) + hip[1:]
    trechos = []
    vert = p["alignment"]["vertices"]
    for i, seg in enumerate(p["segments"]):
        try:
            r = mvc.analisar_cortina(p, i)
            det = mdc.detalhar_trecho(p, i)
        except (ValueError, KeyError, ZeroDivisionError) as erro:
            return ResultadoCortina(projeto_app=p, avisos=tuple(avisos), erro=f"{seg['name']}: {erro}", hipoteses=hip)
        res = r["resumo"]
        a = seg["cortina"]["armadura"]
        falhas = tuple(mvc.falhas_armadura(r))
        cota_pe = None if res.get("z_pe") is None else mp.cota_topo_cortina(seg) - float(res["z_pe"])
        v0, v1 = vert[i], vert[(i + 1) % len(vert)]
        trechos.append(TrechoDimensionado(
            nome=seg["name"], comprimento=math.hypot(v1["x"] - v0["x"], v1["y"] - v0["y"]), s_real=float(res["s"]),
            n_estacas=int(res["n_estacas"]), ficha=res.get("ficha"), comprimento_estaca=res.get("comprimento"),
            cota_pe=cota_pe, armadura=dict(n=a["n"], diameter=a["diameter"], espiral=dict(a["espiral"]),
                                           cobrimento=a["cobrimento"]),
            Md=res.get("Md"), Vd=res.get("Vd"), estado=_estado(r), falhas=falhas,
            avisos=tuple(_avisos_do_app(r)) + tuple(det.get("avisos") or ()), analise=r, detalhe=det))
    return ResultadoCortina(_cantos(trechos, p["alignment"]["closed"]), projeto_app=p, avisos=tuple(avisos), hipoteses=hip)
