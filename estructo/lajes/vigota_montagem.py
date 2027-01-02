"""PRE.8e: a vigota treliçada antes de a capa endurecer: distância entre linhas de escoras, içamento, peso. Sem Qt; kN, m.

Enquanto o concreto está fresco a vigota é uma treliça de aço: o banzo de cima comprimido entre os nós, os fios de baixo tracionados dentro
da sapata e as diagonais comprimidas no cortante (D-3311). Fora daqui: a solda dos nós, que o fabricante da treliça ensaia (NBR 14862).

- Barra comprimida: NBR 8800:2008, 5.3.3 (χ = 0,658^λ0² até λ0 = 1,5; 0,877/λ0² acima) e γa1 = 1,10 (4.9.2); E = 210 GPa.
- Banzo de cima: comprimento de 20 cm entre nós, K = 1,0. Diagonal: da face da sapata ao banzo, K = 0,80 (presa na sapata e soldada em cima).
- Cargas: peso da laje com a capa e a sobrecarga de construção, no mínimo o total dos critérios (NBR 15696:2009), com o γf da peça sozinha na montagem.
- Esforços: M = q·l²/8 e V = 0,625·q·l (o maior do apoio interno de vigota contínua), os dois contra a segurança de nenhum arranjo de escoras.
- Flecha em serviço: 5·q·l⁴/(384·EI) ≤ 1 mm + l/500, com EI só dos fios.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.lajes import trelicada as tl
from estructo.unidades import KN_POR_TF

E_ACO = 210e3                       # MPa (NBR 6118:2023, 8.3.5)
GAMA_A1 = 1.10
K_BANZO, K_DIAGONAL = 1.0, 0.80
COEF_CORTANTE, COEF_ESCORA = 0.625, 1.25       # dois vãos iguais: cortante e reação do apoio interno
FLECHA_FIXA, FLECHA_VAO = 0.001, 500.0
PASSO_DA_DISTANCIA = 0.05           # m: a distância entre escoras sai de 5 em 5 cm, para baixo
LIMITE_PELAS_PONTAS, LIMITE_DOIS_PONTOS = 2.0, 4.0           # m: comprimento da vigota levantada pelas pontas e por dois pontos
BANZO, DIAGONAL, FLECHA, TETO = "banzo de cima", "diagonais", "flecha", "distância máxima dos critérios"


@dataclass(frozen=True)
class Resistencias:
    m_rd: float             # kN·m por vigota
    v_rd: float             # kN por vigota
    ei: float               # kN·m²


@dataclass
class MontagemDoTipo:
    """Um tipo de vigota (VT1A…): a peça e a escora dela."""
    linhas: int
    distancia: float        # m, entre linhas de escoras (e das escoras às vigas)
    carga_da_linha: float   # kN por metro de linha, em serviço
    volume: float           # m³ de concreto da sapata
    peso: float             # kN, com a treliça e a adicional
    pontos: int             # de içamento
    balanco: float          # m, da ponta ao primeiro ponto
    entre_pontos: float     # m
    icamento: float         # esforço / resistência no içamento


@dataclass
class MontagemVigotas:
    """A montagem das vigotas de uma laje."""
    peso_laje: float        # kN/m², com a capa e o enchimento
    carga: float            # kN/m², de construção
    total: float            # kN/m², da conta: laje + construção, com o mínimo dos critérios
    distancia: float        # m, a maior entre linhas de escoras
    governa: str
    resistencias: Resistencias
    fck_saque: float
    fck_capa: float
    capa: float             # m
    tipos: dict = field(default_factory=dict)       # nome do tipo → MontagemDoTipo
    avisos: list = field(default_factory=list)


def _forca(phi: float, comprimento: float, k: float) -> float:
    """kN: compressão resistente de um fio de CA-60 de φ e comprimento em mm."""
    lam0 = k * comprimento / (phi / 4.0) / math.pi * math.sqrt(tl.FYK_BANZO / E_ACO)
    chi = 0.658 ** (lam0 * lam0) if lam0 <= 1.5 else 0.877 / (lam0 * lam0)
    return chi * math.pi * phi * phi / 4.0 * tl.FYK_BANZO / GAMA_A1 / 1000.0


def resistencias(tr: tl.Trelica, altura_sapata: float, cobrimento: float) -> Resistencias:
    passo, lado = tl.PASSO_DIAGONAL * 1000.0, tl.LARGURA_BANZOS * 1000.0 / 2.0
    z = tr.altura * 1000.0 - (tr.phi_superior + tr.phi_inferior) / 2.0
    m_banzo = _forca(tr.phi_superior, passo, K_BANZO) * z / 1000.0
    a_sup, a_inf = math.pi * tr.phi_superior ** 2 / 4.0, 2 * math.pi * tr.phi_inferior ** 2 / 4.0
    m_tracao = a_inf * tl.FYK_BANZO / 1.15 / 1000.0 * z / 1000.0
    inteira = math.sqrt((passo / 2.0) ** 2 + lado ** 2 + z * z)
    dentro = min(max(altura_sapata * 1000.0 - cobrimento * 1000.0 - tr.phi_inferior / 2.0, 0.0), z)
    n = _forca(tr.phi_diagonal, inteira * (1.0 - dentro / z), K_DIAGONAL) if dentro < z else math.inf
    inercia = a_sup * a_inf / (a_sup + a_inf) * z * z
    return Resistencias(min(m_banzo, m_tracao), 2.0 * n * z / inteira, E_ACO * inercia * 1e-9)


def distancia_maxima(r: Resistencias, peso: float, intereixo: float, carga: float, gama: float, teto: float) -> tuple[float, str]:
    """(m, o que governa): a maior distância entre linhas de escoras para a laje de `peso` e a `carga` de construção (kN/m²)."""
    q = (peso + carga) * intereixo
    qd = gama * q
    opcoes = [(teto, TETO), (math.sqrt(8.0 * r.m_rd / qd), BANZO), (r.v_rd / (COEF_CORTANTE * qd), DIAGONAL)]
    limite = min(opcoes)
    if _flecha(q, limite[0], r.ei) > FLECHA_FIXA + limite[0] / FLECHA_VAO:
        a, b = 0.0, limite[0]
        while b - a > 1e-5:                       # a flecha cresce com l⁴ e o limite com l: um cruzamento só
            meio = (a + b) / 2.0
            a, b = (meio, b) if _flecha(q, meio, r.ei) <= FLECHA_FIXA + meio / FLECHA_VAO else (a, meio)
        limite = (a, FLECHA)
    return limite


def _flecha(q: float, vao: float, ei: float) -> float:
    return 5.0 * q * vao ** 4 / (384.0 * ei)


def linhas_de_escora(vao: float, distancia: float) -> int:
    """Quantas linhas intermediárias cabem à `distancia` no vão livre (0: a vigota vence o vão sozinha)."""
    return max(math.ceil(vao / distancia - 1e-6) - 1, 0)


def pontos_de_icamento(comprimento: float, balanco: float, entre: float) -> tuple[int, float, float]:
    """(pontos, balanço, distância entre eles) com os limites dados, na mesma proporção; a vigota de até 2 m vai pelas pontas."""
    if comprimento <= LIMITE_PELAS_PONTAS + 1e-9:
        return 2, 0.0, comprimento
    razao = balanco / entre
    n = max(math.ceil(comprimento / entre - 2.0 * razao - 1e-9) + 1, 2 if comprimento <= LIMITE_DOIS_PONTOS + 1e-9 else 3)
    passo = comprimento / (n - 1 + 2.0 * razao)
    return n, razao * passo, passo


def peso_da_laje(sec, nervura, gama: float) -> float:
    """kN/m²: o concreto da vigota, da nervura e da capa (`gama`) e o enchimento; com blocos de calha, a nervura entre eles é maciça."""
    forma = nervura.forma
    vazio = sec.h - sec.area_por_metro
    comprimento, calha = getattr(forma, "comprimento", 0.0), getattr(forma, "calha", 0.0)
    if comprimento > 0 and calha > 0:
        vazio *= comprimento / (comprimento + 2.0 * calha)
    return gama * (sec.h - vazio) + float(getattr(nervura, "peso_enchimento", 0.0) or 0.0) * vazio


def verificar(projeto, edificio, pavimento, lp, nervura) -> MontagemVigotas:
    """A montagem das vigotas da laje já dimensionada `lp`."""
    from estructo.cargas import somatorios as som
    from estructo.criterios import valor_efetivo
    from estructo.modelo import enchimentos as en
    from estructo.modelo import pre_moldado as pm
    criterios = projeto.criterios or ()

    def crit(chave: str) -> float:
        return float(valor_efetivo(chave, criterios, edificio.norma, edificio=edificio.id, pavimento=pavimento.id).valor)
    dim = lp.trelicada
    sec, par, gama = dim.secao, lp.dimensionamento.parametros, som.peso_especifico(projeto, edificio)
    hs, base, cob = crit("lajes_enchimento_altura_vigota"), en.base_da_vigota(nervura.forma), par.cobrimento_da_vigota
    r = resistencias(dim.trelica, hs, cob)
    peso, carga = peso_da_laje(sec, nervura, gama), crit("pre_moldados_vigota_carga_construcao")
    total = max(peso + carga, crit("pre_moldados_vigota_carga_total"))
    exata, governa = distancia_maxima(r, peso, sec.intereixo, total - peso, crit("pre_moldados_gama_f_montagem"),
                                      crit("pre_moldados_vigota_distancia_escoras"))
    distancia = max(math.floor(exata / PASSO_DA_DISTANCIA + 1e-6) * PASSO_DA_DISTANCIA, PASSO_DA_DISTANCIA)
    m = MontagemVigotas(peso, carga, total, distancia, governa, r, pm.fck_da_fase(edificio, "laje", pm.SAQUE, criterios),
                        float(edificio.fck_do_pavimento(pavimento)), sec.hf)
    limites = crit("pre_moldados_vigota_balanco"), crit("pre_moldados_vigota_entre_pontos")
    majoracao = crit("pre_moldados_dinamico") * crit("pre_moldados_gama_f")
    for t in dim.tipos:
        m.tipos[t.nome] = _do_tipo(t, m, base * hs, gama, limites, majoracao)
    pior = max(m.tipos.values(), key=lambda x: x.icamento, default=None)
    if pior is not None and pior.icamento > 1.0 + 1e-6:
        m.avisos.append(f"içamento: a treliça {dim.trelica.nome} não resiste ao peso da vigota com os pontos adotados "
                        f"({_br(pior.icamento)} da resistência): use mais pontos ou treliça mais forte")
    if cob + dim.trelica.phi_inferior / 1000.0 > hs + 1e-9:
        m.avisos.append(f"cobrimento da vigota de {_br(cob * 100, 1)} cm: o fio de baixo da treliça não cabe na sapata de {_br(hs * 100, 1)} cm; "
                        "aumente a altura da sapata ou reveja o cobrimento")
    return m


def _do_tipo(t, m: MontagemVigotas, area: float, gama: float, limites: tuple, majoracao: float) -> MontagemDoTipo:
    from estructo.desenho.ferros import massa_linear
    kg = KN_POR_TF / 1000.0
    comprimento, vao = t.ltot / 100.0, t.liv / 100.0
    n_ad, phi = t.adicional
    volume = area * comprimento
    peso = gama * volume + kg * tl.massa_trelica(t.trelica) * comprimento
    if n_ad:
        peso += kg * n_ad * massa_linear(phi) * t.adicional_unit / 100.0
    linhas = linhas_de_escora(vao, m.distancia)
    distancia = vao / (linhas + 1)
    pontos, balanco, entre = pontos_de_icamento(comprimento, *limites)
    q = majoracao * peso / comprimento
    momento, cortante = max(q * balanco ** 2 / 2.0, q * entre ** 2 / 8.0), max(q * balanco, COEF_CORTANTE * q * entre)
    return MontagemDoTipo(linhas, distancia, COEF_ESCORA * m.total * distancia if linhas else 0.0, volume, peso, pontos, balanco,
                          entre, max(momento / m.resistencias.m_rd, cortante / m.resistencias.v_rd))


# --- na planta ------------------------------------------------------------------------------------------------------------
@dataclass
class LinhaDeEscora:
    """Um trecho reto, perpendicular às vigotas: `u` ao longo delas, de `t0` a `t1` na transversal (m)."""
    u: float
    t0: float
    t1: float
    ponta: bool = False     # embaixo da nervura transversal em que a vigota cortada por abertura apoia


def linhas_na_planta(lp) -> list[LinhaDeEscora]:
    """As linhas de escoras da laje; as das vigotas vizinhas na mesma posição viram uma só."""
    dim = lp.trelicada
    f0, f1 = lp.painel.faces(dim.direcao)
    limite = lp.painel.faces("y" if dim.direcao == "x" else "x")
    k = 0 if dim.direcao == "x" else 1
    vazios = [(min(q[k] for q in v), max(q[k] for q in v), min(q[1 - k] for q in v), max(q[1 - k] for q in v))
              for v in getattr(lp, "vazios_laje", ()) or ()]
    nervuras = [(min(q[k] for q in v), max(q[k] for q in v), min(q[1 - k] for q in v), max(q[1 - k] for q in v))
                for v in getattr(lp, "nervuras_aberturas", ()) or ()]
    marcas = []                                      # (u, coordenada da vigota, ponta)
    for v in dim.vigotas:
        u0, u1, e, d = v.trecho if v.trecho is not None else (f0, f1, 0, 0)
        n = linhas_de_escora(round(u1 - u0, 2), dim.montagem.distancia)
        marcas += [(u0 + (u1 - u0) * i / (n + 1), v.coord, False) for i in range(1, n + 1)]
        for u, lap, sentido in ((u0, e, -1), (u1, d, 1)):
            fim = u + sentido * (2 * lap / 100.0 + 0.02)              # até a face da abertura: a nervura tem o dobro do apoio
            if any(min(u, fim) <= b and max(u, fim) >= a and t0 - 1e-6 <= v.coord <= t1 + 1e-6 for a, b, t0, t1 in vazios):
                marcas.append((u + sentido * lap / 100.0, v.coord, True))
    saida: list[LinhaDeEscora] = []
    meio, ultima = dim.secao.intereixo / 2.0, None
    for u, c, ponta in sorted(marcas, key=lambda x: (x[2], round(x[0], 3), x[1])):
        t0, t1 = max(c - meio, limite[0]), min(c + meio, limite[1])
        if ponta:                                    # embaixo da nervura inteira
            t0, t1 = next(((n[2], n[3]) for n in nervuras if n[0] - 1e-3 <= u <= n[1] + 1e-3 and n[2] <= c <= n[3]), (t0, t1))
        if ultima is not None and ultima[0] == (ponta, round(u, 3)) and c - ultima[1] <= 2.1 * meio:
            saida[-1].t1 = max(saida[-1].t1, t1)
        else:
            saida.append(LinhaDeEscora(u, t0, t1, ponta))
        ultima = ((ponta, round(u, 3)), c)
    return saida


# --- nas peças pré-moldadas ----------------------------------------------------------------------------------------------
@dataclass
class PecaVigota:
    """Um tipo de vigota de um pavimento, para o relatório das peças."""
    nome: str
    pavimento: str
    laje: str
    quantidade: int         # em todas as repetições do pavimento
    trelica: str
    adicional: tuple
    comprimento: float      # m
    volume: float           # m³
    peso: float             # kN
    pavimento_id: str = ""
    laje_id: str = ""


def pecas(edificio, lajes: dict) -> list[PecaVigota]:
    """As vigotas das lajes processadas `lajes` ({id do pavimento: ProcessamentoLajes}), na ordem dos pavimentos."""
    saida = []
    for pav in edificio.pavimentos:
        res = (lajes or {}).get(pav.id)
        vezes = max(len(edificio.instancias_de(pav.id)), 1)
        for laje_id, lp in sorted(res.lajes.items(), key=lambda i: i[1].nome) if res is not None else ():
            m = getattr(getattr(lp, "trelicada", None), "montagem", None)
            if m is None or lp.erro:
                continue
            for t in lp.trelicada.tipos:
                x = m.tipos[t.nome]
                saida.append(PecaVigota(t.nome, pav.nome, lp.nome, t.quantidade * vezes, t.trelica, t.adicional, t.ltot / 100.0, x.volume, x.peso,
                                        pav.id, laje_id))
    return saida


# --- memória ---------------------------------------------------------------------------------------------------------------
def _br(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def _kgf(v: float) -> str:
    return f"{v / KN_POR_TF * 1000:.0f}"


def texto_das_escoras(x: MontagemDoTipo) -> str:
    if not x.linhas:
        return "sem escora no vão"
    return f"{x.linhas} linha{'s' if x.linhas > 1 else ''} de escoras a cada {_br(x.distancia)} m"


def texto_do_icamento(x: MontagemDoTipo) -> str:
    if x.balanco <= 0.0:
        return "pelas pontas"
    return f"{x.pontos} pontos: {_br(x.balanco)} m das pontas e {_br(x.entre_pontos)} m entre eles"


def memoria(lp) -> tuple[list[str], bool]:
    """(linhas, atende) da montagem para a memória de cálculo da laje."""
    m, tr = lp.trelicada.montagem, lp.trelicada.trelica
    r = m.resistencias
    linhas = [
        f"treliça {tr.nome} sozinha, com o concreto fresco (D-3311): MRd = {_br(r.m_rd, 3)} kN·m (flambagem do banzo de cima entre nós, NBR 8800:2008 "
        f"5.3.3), VRd = {_br(r.v_rd, 2)} kN (diagonais), EI = {_br(r.ei, 1)} kN·m² só dos fios",
        f"cargas: laje {_kgf(m.peso_laje)} kgf/m² + construção {_kgf(m.carga)} kgf/m²"
        + (f"; mínimo de {_kgf(m.total)} kgf/m² ao todo (NBR 15696:2009)" if m.total > m.peso_laje + m.carga + 1e-9 else ""),
        f"distância máxima entre linhas de escoras = {_br(m.distancia)} m (governa: {m.governa}; flecha até 1 mm + l/500)"]
    for nome, x in m.tipos.items():
        linhas.append(f"{nome}: {_kgf(x.peso)} kgf; {texto_das_escoras(x)}"
                      + (f", {_kgf(x.carga_da_linha)} kgf por metro de linha" if x.linhas else "")
                      + f"; içamento {texto_do_icamento(x)} ({_br(100 * x.icamento, 0)} % da resistência)")
    linhas.append(f"fck mínimo do concreto da vigota no saque e no transporte = {_br(m.fck_saque, 0)} MPa; solda dos nós da treliça não verificada (NBR 14862)")
    return linhas + [f"aviso: {a}" for a in m.avisos], not m.avisos
