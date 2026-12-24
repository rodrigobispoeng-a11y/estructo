"""Propriedades do solo por camada a partir do tipo de solo e do NSPT, para fundações diretas.

Correlações semiempíricas brasileiras usuais (não normativas; estimativas de anteprojeto a
conferir com ensaios e com o laudo):
  - γ e γsat pelo estado (compacidade ou consistência) do NSPT: Godoy (1972), tabela de Cintra,
    Aoki & Albiero (2011). Areias: γ úmido acima do N.A. e γ saturado abaixo; argilas: um só
    valor na tabela, adotado para γ e γsat;
  - comportamento granular (areias e siltes arenosos): análise drenada, c′ = 0 e
    φ′ = √(20·N) + 15° (Teixeira, 1996), limitado a 40°. A expressão de Godoy (1983),
    φ′ = 28° + 0,4·N, é sempre maior ou igual na faixa de N usada e fica só como referência;
  - comportamento coesivo (argilas, silte e siltes argilosos): análise não drenada, φ = 0;
    c = Su = 10·N kPa (Teixeira & Godoy, 1996) só nas ARGILAS, para as quais a correlação foi
    proposta. Nos siltes coesivos (silte, silte argiloso, silte argiloarenoso) Su não é estimado
    (None, com aviso): a extrapolação seria possivelmente otimista (auditoria S-05). Faixa
    alternativa para conferência: Stroud (1974), Su ≈ 4–6·N₆₀ (≈ 5,5–8·N do SPT brasileiro);
  - módulo E = α·K·N (MPa), α = 3 (areia), 5 (silte), 7 (argila) pela fração principal e K pelo
    tipo (Teixeira & Godoy, 1996); tipo sem linha própria na tabela de K: a linha da fração
    principal com a secundária mais próxima, ou a de menor K;
  - ν = 0,35 nos granulares e 0,30 nos coesivos (mesmos valores do FundaCalc).

Decisões: tipos de Aoki-Velloso (15) pela fração principal; siltes pela primeira fração
secundária (arenoso → granular; puro ou argiloso → coesivo, a favor da segurança). NSPT de cada
metro limitado a 40 antes da média (faixa usual das correlações), média ponderada pela parcela de
cada metro dentro do trecho; o N a z metros representa o metro ABAIXO do rótulo, [z, z + 1): pela
NBR 6484:2020 o amostrador é cravado de z a z + 0,45 m (auditoria S-02/G11; a convenção (z − 1, z]
de Aoki-Velloso fica só para estacas, no FundaCalc); estado pelo N médio arredondado. Sem N.A.
identificado e sem furo declarado seco, o N.A. é adotado na superfície (a favor da segurança, mesmo
critério do FundaCalc; auditoria S-01). Aterro, turfa, pedregulho, rocha e tipo não reconhecido: nenhuma propriedade
estimada (None) e aviso para o usuário informar. Nada é preenchido com valor padrão.

Unidades: m, kN/m³, kPa, graus; E em MPa (como em settlement.layers).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .sondagem import ROCHAS, SOLOS

NC = "(não consultada nesta etapa)"
FONTES = {
    'godoy_1972': 'Godoy, N. S. (1972), Fundações: notas de aula, EESC-USP; tabela de γ por '
                  'compacidade/consistência apud Cintra, J. C. A.; Aoki, N.; Albiero, J. H. (2011), '
                  'Fundações diretas: projeto geotécnico, Oficina de Textos ' + NC,
    'teixeira_1996': 'Teixeira, A. H. (1996), Projeto e execução de fundações, 3º SEFE, São Paulo: '
                     'φ′ = √(20·N) + 15° (areias), apud Cintra, Aoki & Albiero (2011) ' + NC,
    'godoy_1983': 'Godoy, N. S. (1983): φ′ = 28° + 0,4·N (areias), apud Cintra, Aoki & Albiero '
                  '(2011); só como referência ' + NC,
    'teixeira_godoy_su': 'Teixeira, A. H.; Godoy, N. S. (1996), Análise, projeto e execução de '
                         'fundações rasas, em Hachich et al. (ed.), Fundações: teoria e prática, '
                         'ABMS/ABEF, PINI: c = Su = 10·N kPa (argilas) ' + NC,
    'teixeira_godoy_e': 'Teixeira & Godoy (1996), mesma obra: E = α·K·N, α = 3/5/7 '
                        '(areia/silte/argila) e K por tipo de solo ' + NC,
    'nu': 'ν: valores usuais de 0,30 (argilosos) e 0,35 (arenosos), os mesmos do FundaCalc; '
          'faixas típicas em Bowles (1996), Foundation analysis and design, Tabela 2-7 ' + NC,
    'estados': 'Estados pelo NSPT: ABNT NBR 6484:2020, Tabela A.1 (compacidade das areias; '
               'consistência das argilas: ≤ 2 muito mole, 3–5 mole, 6–10 média, 11–19 rija, '
               '20–30 muito rija, > 30 dura); γ pela tabela de Godoy (1972) ' + NC,
    'stroud': 'Stroud, M. A. (1974), The standard penetration test in insensitive clays and soft '
              'rocks, ESOPT, Estocolmo: Su ≈ 4–6·N₆₀ — faixa alternativa, só para conferência ' + NC,
    'nspt': 'NSPT a z m representa o trecho [z, z + 1): ensaio de z a z + 0,45 m, ABNT NBR '
            '6484:2020 ' + NC,
    'zona': 'Zona de influência para os parâmetros de apoio: de Df a Df + 2B (B = menor lado), '
            'critério usual do bulbo de tensões (decisão do programa, não normativa). O FundaCalc '
            'usa Df + B para a capacidade (cunha de ruptura ≈ B a 1,5B, Vesic); 2B foi mantido '
            'por cobrir a cunha e parte do bulbo de recalque: em perfil crescente o N médio de 2B '
            'pode superar o de B — confira (auditoria S-03)',
}

N_MAX_CORRELACAO = 40.0       # NSPT máximo por metro nas correlações
PHI_MAX = 40.0                # graus: limite do φ′ correlacionado
GRANULAR, COESIVO = "granular", "coesivo"

# Godoy (1972): (N máximo do estado, estado, γ úmido, γ saturado), kN/m³
GAMA_AREIA = ((4, "fofa", 18., 19.), (8, "pouco compacta", 18., 19.),
              (18, "medianamente compacta", 19., 20.), (40, "compacta", 20., 21.),
              (math.inf, "muito compacta", 20., 21.))
GAMA_ARGILA = ((2, "muito mole", 13.), (5, "mole", 15.), (10, "média", 17.), (19, "rija", 19.),
               (30, "muito rija", 21.), (math.inf, "dura", 21.))   # nomes: NBR 6484:2020, A.1

# Teixeira & Godoy (1996): K (MPa) da tabela e linha adotada para cada tipo de Aoki-Velloso
K_TABELA = {"Areia com pedregulhos": 1.10, "Areia": 0.90, "Areia siltosa": 0.70,
            "Areia argilosa": 0.55, "Silte arenoso": 0.45, "Silte": 0.35, "Argila arenosa": 0.30,
            "Silte argiloso": 0.25, "Argila siltosa": 0.20}
LINHA_K = {
    "Areia": "Areia", "Areia siltosa": "Areia siltosa", "Areia siltoargilosa": "Areia siltosa",
    "Areia argilosa": "Areia argilosa", "Areia argilossiltosa": "Areia argilosa",
    "Silte": "Silte", "Silte arenoso": "Silte arenoso", "Silte arenoargiloso": "Silte arenoso",
    "Silte argiloso": "Silte argiloso", "Silte argiloarenoso": "Silte argiloso",
    "Argila": "Argila siltosa",                  # sem linha própria: a de menor K
    "Argila arenosa": "Argila arenosa", "Argila arenossiltosa": "Argila arenosa",
    "Argila siltosa": "Argila siltosa", "Argila siltoarenosa": "Argila siltosa",
}
ALFA_E = {"Areia": 3.0, "Silte": 5.0, "Argila": 7.0}
NU = {GRANULAR: 0.35, COESIVO: 0.30}
SILTES_GRANULARES = ("Silte arenoso", "Silte arenoargiloso")


def _f(v: float, casas: int = 2) -> str:
    if v is None:
        return "—"
    texto = f"{v:.{casas}f}"
    return texto.rstrip("0").rstrip(".").replace(".", ",") if casas else texto


def classe(tipo: str | None) -> str | None:
    """Comportamento do tipo de Aoki-Velloso: granular (drenado) ou coesivo (não drenado)."""
    if tipo not in SOLOS:
        return None
    if tipo.startswith("Areia") or tipo in SILTES_GRANULARES:
        return GRANULAR
    return COESIVO


def fracao_principal(tipo: str) -> str:
    return tipo.split()[0]


@dataclass
class Propriedades:
    """Propriedades estimadas de uma camada; None = não estimável (ver avisos)."""
    tipo: str | None
    n: float | None              # N usado nas correlações (limitado a 40)
    classe: str | None
    estado: str | None
    drenado: bool | None
    gamma: float | None          # kN/m³ acima do N.A.
    gamma_sat: float | None      # kN/m³
    phi: float | None            # graus
    c: float | None              # kPa
    E: float | None              # MPa
    nu: float | None
    fonte: str = ""
    avisos: list[str] = field(default_factory=list)


def propriedades(tipo: str | None, N: float | None) -> Propriedades:
    """Propriedades da camada de tipo de Aoki-Velloso `tipo` com NSPT médio N."""
    vazio = Propriedades(tipo, None, None, None, None, None, None, None, None, None, None)
    if tipo in ROCHAS:
        vazio.avisos.append(f"{tipo}: propriedades da rocha não são estimadas pelo SPT — "
                            "informe-as pelo laudo ou por ensaios.")
        return vazio
    cl = classe(tipo)
    if cl is None:
        vazio.avisos.append("Tipo de solo não definido (aterro, turfa, pedregulho ou descrição "
                            "não reconhecida): propriedades não estimadas — informe-as.")
        return vazio
    p = Propriedades(tipo, None, cl, None, cl == GRANULAR, None, None, None, None, None, NU[cl])
    fontes = ["ν: " + FONTES['nu']]
    if N is None or isinstance(N, bool) or not math.isfinite(N) or N < 0:
        p.avisos.append(f"{tipo}: sem NSPT válido — γ, φ, c e E não estimados; informe-os.")
        p.fonte = "; ".join(fontes)
        return p
    if N > N_MAX_CORRELACAO:
        p.avisos.append(f"{tipo}: N = {_f(N, 1)} limitado a {_f(N_MAX_CORRELACAO)} nas "
                        "correlações.")
    n = p.n = min(float(N), N_MAX_CORRELACAO)
    ne = math.floor(N + 0.5)                     # estado pelo N arredondado
    if cl == GRANULAR:
        p.estado, p.gamma, p.gamma_sat = next((e, g, gs) for lim, e, g, gs in GAMA_AREIA
                                              if ne <= lim)
    else:
        p.estado, p.gamma = next((e, g) for lim, e, g in GAMA_ARGILA if ne <= lim)
        p.gamma_sat = p.gamma
    fontes.insert(0, f"γ ({p.estado}): " + FONTES['godoy_1972'])
    if n <= 0:
        p.avisos.append(f"{tipo}: N = 0 — resistência e módulo não estimáveis pelo SPT; "
                        "informe-os por ensaios.")
        p.fonte = "; ".join(fontes)
        return p
    if cl == GRANULAR:
        p.c = 0.0
        phi = math.sqrt(20.0 * n) + 15.0
        if phi > PHI_MAX:
            p.avisos.append(f"{tipo}: φ′ = {_f(phi, 1)}° limitado a {_f(PHI_MAX)}°.")
        p.phi = min(phi, PHI_MAX)
        if ne <= 4:
            p.avisos.append(f"{tipo}: areia fofa (N ≤ 4) — φ′ correlacionado pouco confiável.")
        fontes.insert(1, f"φ′ = √(20·N) + 15° (Godoy, 1983, daria {_f(28 + 0.4 * n, 1)}°): "
                      + FONTES['teixeira_1996'])
    elif fracao_principal(tipo) == "Argila":
        p.c, p.phi = 10.0 * n, 0.0
        fontes.insert(1, f"c = Su = 10·N, φ = 0 (Stroud, 1974, daria {_f(4 * 1.37 * n, 0)}–"
                      f"{_f(6 * 1.37 * n, 0)} kPa): " + FONTES['teixeira_godoy_su'])
    else:
        p.avisos.append(f"{tipo}: Su = 10·N (Teixeira & Godoy, 1996) foi calibrado em argilas e "
                        "não se aplica a siltes — c e φ não estimados; informe Su de ensaio "
                        "(palheta, triaxial) ou parâmetros drenados do laudo.")
    alfa, k = ALFA_E[fracao_principal(tipo)], K_TABELA[LINHA_K[tipo]]
    p.E = alfa * k * n
    fontes.insert(2, f"E = α·K·N (α = {_f(alfa)}, K = {_f(k)} MPa, linha «{LINHA_K[tipo]}»): "
                  + FONTES['teixeira_godoy_e'])
    p.fonte = "; ".join(fontes)
    return p


# ---------------------------------------------------------------- NSPT e trechos do furo


def n_medio(nspt: list, z0: float, z1: float) -> tuple[float | None, list[str]]:
    """NSPT médio entre z0 e z1 (m): cada leitura [z, N] vale para o metro [z, z + 1) (NBR
    6484:2020: o amostrador é cravado de z a z + 0,45 m), com peso igual à parcela desse metro
    dentro do trecho e N limitado a 40. Metros sem N e trechos sem ensaio ficam fora da média,
    com aviso."""
    soma = peso = coberto = 0.0
    faltam, avisos = [], []
    for z, n in nspt:
        sobre = min(z + 1.0, z1) - max(z, z0)
        if sobre <= 1e-9:
            continue
        coberto += sobre
        if n is None:
            faltam.append(z)
            continue
        soma += min(float(n), N_MAX_CORRELACAO) * sobre
        peso += sobre
    if faltam:
        avisos.append(f"Sem NSPT em {', '.join(_f(z) + ' m' for z in faltam)} (trecho "
                      f"{_f(z0)}–{_f(z1)} m): fora da média.")
    if z1 - z0 - coberto > 0.01:
        avisos.append(f"Trecho {_f(z0)}–{_f(z1)} m só parcialmente coberto pelo SPT "
                      f"({_f(coberto)} m de {_f(z1 - z0)} m).")
    return (soma / peso if peso > 0 else None), avisos


@dataclass
class Trecho:
    topo: float
    base: float
    tipo: str | None
    descricao: str
    n: float | None
    props: Propriedades
    avisos: list[str]


def trechos(furo: dict, Df: float | None = None) -> tuple[list[Trecho], list[str]]:
    """Camadas do furo (bloco 'boring'), com a que contém Df dividida na cota de apoio, cada
    uma com o N médio e as propriedades estimadas. Avisos gerais na segunda posição."""
    from .sondagem import validar_sondagem
    validar_sondagem(furo)
    avisos: list[str] = []
    camadas = furo["layers"]
    if not camadas:
        return [], ["A sondagem não tem camadas: informe-as para estimar as propriedades."]
    if camadas[0]["top"] > 1e-9:
        avisos.append(f"A primeira camada começa a {_f(camadas[0]['top'])} m, abaixo da "
                      "superfície: complete o perfil.")
    if furo["nspt"] and furo["nspt"][-1][0] >= camadas[-1]["bottom"] - 1e-9:
        avisos.append("Há NSPT abaixo da última camada descrita: esse trecho não foi usado.")
    lista = []
    for c in camadas:
        cortes = [c["top"], c["bottom"]]
        if Df is not None and c["top"] + 1e-6 < Df < c["bottom"] - 1e-6:
            cortes.insert(1, float(Df))
        for a, b in zip(cortes, cortes[1:]):
            n, av = n_medio(furo["nspt"], a, b)
            p = propriedades(c["type"], n)
            local = f"Camada {_f(a)}–{_f(b)} m"
            av = [f"{local}: {x}" for x in av + p.avisos]
            if c["type"] is None and c["description"]:
                av.insert(0, f"{local}: «{c['description'][:60]}» sem tipo de solo — "
                             "propriedades a informar.")
            if any(t in c["description"].lower() for t in ("orgânic", "organic", "turfa")):
                av.append(f"{local}: solo orgânico — as correlações com o SPT não se aplicam; "
                          "confirme por ensaios.")
            lista.append(Trecho(a, b, c["type"], c["description"], n, p, av))
    return lista, avisos


# ---------------------------------------------------------------- blocos do projeto


def parametros_apoio(furo: dict, Df: float, B: float, L: float, com_n: bool = False) -> tuple[dict, list[str]]:
    """Bloco 'bearing' (mesmas chaves de project.new_bearing) pela camada governante da zona de
    Df a Df + 2·mín(B, L): N médio ponderado da zona, propriedades do tipo de maior espessura
    dentro dela (empate: a de cima). Granular → drenado (c′ = 0, φ′); coesivo → não drenado
    (c = Su, φ = 0). γ e γsat da camada governante; N.A. do furo; fatores de profundidade
    desligados. O que não se estima fica None, com aviso (o bloco então não valida). Sem N.A.
    identificado e sem furo declarado seco: N.A. na superfície (water_depth = 0), com aviso."""
    if not (Df >= 0 and B > 0 and L > 0):
        raise ValueError("Exige-se Df ≥ 0, B > 0 e L > 0.")
    lista, avisos = trechos(furo, Df)
    b = min(B, L)
    z0, z1 = float(Df), float(Df) + 2.0 * b
    na_adotado = furo["water_depth"] is None and not furo["dry"]
    bloco = dict(c=None, phi=None, gamma=None, gamma_sat=None,
                 water_depth=0.0 if na_adotado else furo["water_depth"],
                 depth_factors=False, source="")
    if na_adotado:
        avisos.append("Nível d'água não identificado na sondagem e furo não declarado seco: "
                      "adotado o N.A. na superfície (a favor da segurança, como no FundaCalc) — "
                      "informe o N.A. medido ou marque o furo como seco.")
    zona = [(min(t.base, z1) - max(t.topo, z0), t) for t in lista
            if min(t.base, z1) - max(t.topo, z0) > 1e-9]
    if not zona:
        avisos.append(f"A sondagem não alcança a zona de apoio ({_f(z0)}–{_f(z1)} m): "
                      "parâmetros não estimados.")
        bloco["source"] = f"Sondagem {furo['name']}: não alcança a zona de apoio."
        return bloco, avisos
    if lista[-1].base < z1 - 1e-9:
        avisos.append(f"A sondagem termina a {_f(lista[-1].base)} m, acima do fim da zona de "
                      f"apoio ({_f(z1)} m).")
    gov = max(zona, key=lambda par: par[0] - 1e-9 * par[1].topo)[1]
    n, av = n_medio(furo["nspt"], z0, min(z1, lista[-1].base))
    avisos += [f"Zona de apoio: {x}" for x in av]
    p = propriedades(gov.tipo, n)
    avisos += [f"Camada governante: {x}" for x in p.avisos]
    outros = {t.tipo for _, t in zona if t is not gov and (t.tipo != gov.tipo)}
    if outros:
        nomes = ", ".join(sorted(t or "sem tipo" for t in outros))
        mudam = {classe(t) for t in outros} - {p.classe}
        avisos.append(f"Zona de apoio com camadas de outro tipo ({nomes})"
                      + (" e outro comportamento (drenado × não drenado)" if mudam else "")
                      + ": a equação geral supõe solo homogêneo — confira os parâmetros "
                        "adotados.")
    for t in lista:
        if t.base <= z0 + 1e-9 and p.gamma is not None and (
                t.props.gamma is None or abs(t.props.gamma - p.gamma) > 1.0):
            avisos.append(f"Solo acima da base ({_f(t.topo)}–{_f(t.base)} m) com γ "
                          f"{_f(t.props.gamma, 1) if t.props.gamma else 'não estimado'}, "
                          f"diferente do γ adotado ({_f(p.gamma, 1)} kN/m³), usado também na "
                          "sobrecarga q = γ·Df.")
    if bloco["water_depth"] is not None and p.gamma_sat is None:
        avisos.append("Com nível d'água, informe γsat da camada de apoio.")
    c_ad, phi_ad, ruptura = _ruptura_local(p, n)
    if ruptura:
        avisos.append(ruptura)
    bloco.update(c=c_ad, phi=phi_ad, gamma=p.gamma, gamma_sat=p.gamma_sat)
    if com_n:      # N médio da zona de apoio, para a comparação semiempírica (admissivel)
        bloco["n_medio"] = n
    analise = ("drenada (c′ = 0, φ′ = √(20·N) + 15°, Teixeira, 1996)" if p.drenado else
               "não drenada (c = Su = 10·N, φ = 0, Teixeira & Godoy, 1996)"
               if p.drenado is False and p.c is not None else "não estimada")
    na = ("N.A. a " + _f(furo["water_depth"]) + " m" if furo["water_depth"] is not None
          else "furo seco" if furo["dry"] else
          "N.A. não identificado: adotado na superfície, a favor da segurança")
    texto = (f"Sondagem {furo['name']} ({furo['source'][:200]}); zona de apoio de Df = "
             f"{_f(z0)} m a Df + 2B = {_f(z1)} m; N médio ponderado = {_f(n, 1)} (NSPT ≤ 40 por "
             f"metro, cada N no trecho [z, z + 1), NBR 6484:2020); camada governante: {gov.tipo or 'sem tipo'} ({_f(gov.topo)}–"
             f"{_f(gov.base)} m), análise {analise}; γ e γsat por Godoy (1972)"
             + (f", {p.estado}" if p.estado else "") + f"; {na}; fatores de profundidade não "
             "considerados. Correlações semiempíricas, não normativas: conferir com ensaios."
             + (f" {ruptura}" if ruptura else ""))
    bloco["source"] = texto[:1000]
    return bloco, avisos


N_RUPTURA_LOCAL = 8.      # areia fofa a pouco compacta (N ≤ 8) e argila mole (N ≤ 5): ruptura local plena
N_RUPTURA_GERAL = 18.     # areia medianamente compacta acima de 18: ruptura generalizada


def _ruptura_local(p, n):
    """(c, φ, aviso) do solo de apoio com a ruptura local de Terzaghi (1943), tg φ* = (2/3)·tg φ e
    c* = (2/3)·c, nos solos fofos e moles (auditoria GEO-03: a equação geral com ruptura
    generalizada dava σadm 1,6 a 2,8 vezes os valores semiempíricos em areia fofa; a NBR 6122:2022,
    7.3.2, só admite métodos analíticos no seu domínio de validade). Areia: plena até N = 8 e
    interpolada (fator de 2/3 a 1 em tg φ) até N = 18 (Vesic, 1975, transição pela compacidade;
    Cintra, Aoki e Albiero, 2011). Argila: c* = (2/3)·c até N = 5 (mole). Decisão de projeto
    registrada no dossiê de auditoria da 0.7.19."""
    if n is None or p.phi is None or p.c is None:
        return p.c, p.phi, ""
    if p.drenado:
        if n >= N_RUPTURA_GERAL:
            return p.c, p.phi, ""
        k = 2/3 if n <= N_RUPTURA_LOCAL else 2/3+(1-2/3)*(n-N_RUPTURA_LOCAL)/(N_RUPTURA_GERAL-N_RUPTURA_LOCAL)
        phi = math.degrees(math.atan(k*math.tan(math.radians(p.phi))))
        return p.c, phi, (f"Ruptura {'local' if k <= 2/3+1e-9 else 'de transição local/generalizada'} na areia "
                          f"(N = {_f(n, 1)} < {_f(N_RUPTURA_GERAL)}): tg φ* = {_f(k, 3)}·tg φ, φ* = {_f(phi, 1)}° em vez "
                          f"de {_f(p.phi, 1)}° (Terzaghi, 1943; Vesic, 1975).")
    if p.c > 0 and n <= 5:
        c = 2/3*p.c
        return c, p.phi, (f"Ruptura local na argila mole (N = {_f(n, 1)} ≤ 5): c* = (2/3)·Su = {_f(c, 1)} kPa "
                          "(Terzaghi, 1943).")
    return p.c, p.phi, ""


def camadas_recalque(furo: dict, Df: float) -> tuple[list[dict], list[str]]:
    """Camadas de settlement.layers (chaves de project.new_layer: top, bottom, E em MPa, nu,
    description), contíguas desde a superfície até o fim do furo, divididas onde o furo divide
    e na cota de apoio Df. E e ν não estimáveis ficam None, com aviso."""
    lista, avisos = trechos(furo, Df)
    camadas = []
    for t in lista:
        avisos += t.avisos
        if t.base <= Df + 1e-9 and t.props.E is None:
            avisos.append(f"Camada {_f(t.topo)}–{_f(t.base)} m acima da base: não entra no "
                          "recalque, mas o perfil exige E e ν — informe-os.")
        desc = (f"{t.descricao or 'sem descrição'} [{t.tipo or 'sem tipo'}; N médio "
                f"{_f(t.n, 1)}; E = α·K·N, Teixeira & Godoy, 1996]")
        camadas.append(dict(top=t.topo, bottom=t.base, E=t.props.E, nu=t.props.nu,
                            description=desc[:1000]))
    return camadas, avisos


COLUNAS_TABELA = ("Topo (m)", "Base (m)", "Tipo", "N médio", "γ (kN/m³)", "γsat (kN/m³)",
                  "φ (°)", "c (kPa)", "E (MPa)", "ν", "Observações")


def _r(v, casas):
    return None if v is None else round(v, casas)


def tabela_camadas(furo: dict, Df: float | None = None) -> list[dict]:
    """Linhas para a tela (colunas COLUNAS_TABELA): uma por trecho de trechos(furo, Df)."""
    lista, _ = trechos(furo, Df)
    return [dict(zip(COLUNAS_TABELA, (
        t.topo, t.base, t.tipo, _r(t.n, 1), t.props.gamma, t.props.gamma_sat,
        _r(t.props.phi, 1), _r(t.props.c, 1), _r(t.props.E, 1), t.props.nu,
        "; ".join(x.split(": ", 1)[-1] for x in t.avisos)
        + ("" if t.avisos else (t.props.estado or ""))))) for t in lista]
