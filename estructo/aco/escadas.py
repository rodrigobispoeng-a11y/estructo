"""AS.5: o degrau da escada metálica e o guarda-corpo, que não são barras do pórtico (D-3632, D-3633 e D-3635).

O degrau vai de longarina a longarina, simplesmente apoiado, com a carga distribuída da macro ou com a força concentrada de 2,5 kN no meio do
vão (NBR 6120:2019, Tabela 10, nota t), as duas sem se somar. O montante é um balanço a partir do apoio e o corrimão vence o vão entre montantes,
os dois com a força horizontal da NBR 6120, Tabela 12. Os coeficientes e a flecha são os dos critérios das
metálicas."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np

from estructo.aco import barras as ba
from estructo.aco import contencao_degraus as cg
from estructo.aco import degraus_da_escada as dc
from estructo.aco import ligacoes_escada as le
from estructo.aco import pe_topo_escada as pt
from estructo.aco.barra_carregada import Verificacao
from estructo.aco.ligacoes import classe
from estructo.aco.materiais import E, GAMA_A1, PESO_ESPECIFICO, Aco
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.secoes import secao
from estructo.cargas import forca_no_corrimao as fc
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import degraus_da_escada as dg
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.guarda_corpo_na_central import escada_de
from estructo.modelo.macros_escada import ACIMA_DO_PISO, FOLGA, _espessura_do_piso, _frente, _piso_do_degrau, escadas_retas, peso
from estructo.modelo.macros_escada_giro import vigas_do_patamar

CONCENTRADA = 2.5                        # kN
CRITERIOS = {"gama_peso_proprio": 1.25, "gama_permanente": 1.50, "gama_variavel": 1.50, "flecha_viga": 350.0}        # os valores de partida
DA_FRENTE = 0.125                        # m: a faixa de grade, da borda para trás, que ajuda a frente com a força concentrada (D-3632)
NA_ESCADA = "passagem da força no corrimão pela escada: flexão de lado e torção das longarinas, degraus e travessas (D-3639)"
DEGRAU, GUARDA_CORPO, PE_E_TOPO = "Degrau de escada", "Guarda-corpo", "Pé e topo de escada"
TRAVAMENTO = "Degraus que travam a longarina"
CORRIMAO = "Escada com a força no corrimão"


def degrau_de_chapa(largura: float, t: float, frente: float, aco: Aco) -> tuple[float, float, list[ba.Passo]]:
    """(I em m⁴, W em m³) do U emborcado, com a largura efetiva do piso comprimido (NBR 8800:2024, 5.3.4, parede apoiada nas duas bordas), em m."""
    livre = largura - 2 * t
    b = ba.Elemento("piso", livre, t, 1, 1.49 * math.sqrt(E / aco.fy), *ba._AA).largura_efetiva(1.0, aco.fy)  # noqa: SLF001
    mesa, alma = (b + 2 * t) * t, 2 * t * (frente - t)
    y = (mesa * t / 2 + alma * (t + frente) / 2) / (mesa + alma)                 # da face de cima
    i = (b + 2 * t) * t ** 3 / 12 + mesa * (y - t / 2) ** 2 + 2 * t * (frente - t) ** 3 / 12 + alma * ((t + frente) / 2 - y) ** 2
    w = i / max(y, frente - y)
    return i, w, [ba.Passo("bef do piso", 1000 * b, "mm", "5.3.4.2"), ba.Passo("I", i * 1e8, "cm⁴"), ba.Passo("W", w * 1e6, "cm³")]


def degrau_de_grade(largura: float, t: float, frente: float, grade: str) -> tuple[float, float, list[ba.Passo]]:
    """As duas frentes e as barras portantes de uma `largura` de grade, que descem juntas: cada uma leva a parte da sua rigidez."""
    h, tb, passo, _ligacao = ps.medidas_da_grade(grade)
    chapas = 2 if largura > DA_FRENTE + 1e-9 else 1                              # com a força na borda, só a da frente
    n = math.floor(largura * 1000 / passo + 1e-6)
    i = chapas * t * frente ** 3 / 12 + n * (tb / 1000) * (h / 1000) ** 3 / 12
    w = i / (max(frente, h / 1000) / 2)
    return i, w, [ba.Passo("barras portantes", n), ba.Passo("I", i * 1e8, "cm⁴"), ba.Passo("W", w * 1e6, "cm³")]


def _secao(v: dict, largura: float, frente: float, espelho: float, aco: Aco, faixa: float | None = None) -> tuple[float, float, list[ba.Passo]]:
    """(I, W, passos) do degrau de aço; `faixa`: na grade, a que leva a força concentrada; `espelho`: m do piso ao alto dele. O degrau dobrado conta com a menor entre
    a seção em Z e a do último, que é de três chapas."""
    t = v["espessura"] / 1000
    if v["degrau"] == cj.DE_GRADE:
        return degrau_de_grade(largura if faixa is None else faixa, t, frente, v["grade"])
    if v["degrau"] == cj.BANDEJA:
        return dc.bandeja(largura, t, v["concreto"] / 1000, aco)
    chapas = degrau_de_chapa(largura, t, frente, aco)
    if v["degrau"] not in (cj.DOBRADO, cj.DOBRADO_EM_Z):
        return chapas
    i, w, passos = dc.degrau_dobrado(largura, t, frente, espelho, aco)
    return (min(i, chapas[0]), w, passos) if w < chapas[1] else (min(i, chapas[0]), *chapas[1:])


def _espelho_da(piso, v: dict) -> float:
    """m, do piso ao alto do espelho do degrau dobrado."""
    return max(y for _x, y in piso.contorno) - max(q[1] for q in piso.dobras) - _meia_dobra(v) + v["espessura"] / 1000 if piso.dobras else 0.0


def _meia_dobra(v: dict) -> float:
    return 1.5 * v["espessura"] / 1000 * math.pi / 4


def _material_do_piso(piso, aco) -> str:
    return piso.aco if piso.madeira else aco.nome


def _descricao(piso) -> str:
    if piso.madeira:                                         # a classe vai na coluna do aço
        return f"Prancha {piso.descricao.partition(', ')[2]}"
    return piso.descricao if piso.grade else f"Chapa {piso.descricao.replace('Xadrez', 'xadrez')}"


def _conferidas(lista, combinacao: str) -> list[Verificacao]:
    return [Verificacao(x.titulo, x.sd, x.rd, x.unidade, x.aproveitamento, combinacao, "", None, x.item, x.passos) for x in lista]


def _altura(chapa) -> float:
    ys = [q[1] for q in chapa.contorno]
    return max(ys) - min(ys)


def _atras(piso) -> tuple[float, float]:
    """m, da borda da frente do piso à de trás, à direita e à esquerda de quem sobe: iguais, menos no degrau que acompanha a viga de viés."""
    q = [y for _x, y in piso.contorno]
    if piso.dobras:                                          # AS.11c: entre as faces de fora da frente e do espelho; de cada lado, a dobra e a chapa
        (a, b), t = sorted(x[1] for x in piso.dobras), piso.espessura / 1000
        return (b - a - 1.5 * t * math.pi / 2 + 4 * t,) * 2
    lados = (q[5], q[4]) if len(q) == 8 else (q[3], q[2]) if len(q) == 4 else (max(q), max(q))
    return lados[::-1] if piso.xadrez else lados             # a de relevo corre da esquerda para a direita


def _de_vies(piso) -> bool:
    a, b = _atras(piso)
    return abs(a - b) > 1e-4


def _degrau_comum(c, chapas, grade: bool) -> tuple[str, float] | None:
    """(chave, m de altura da frente) do degrau que se verifica: o segundo, que não tem o canto recortado, ou o primeiro, se a placa do pé encurtou a frente dele
    (D-3729) ou se o segundo é o da chegada de viés."""
    def frente(chave):
        chapa, piso = chapas.get(c.criadas.get(chave + "F")), chapas.get(c.criadas.get(chave))
        if piso is not None and piso.dobras:                 # pelas faces de fora da aba
            t = piso.espessura / 1000
            return -min(y for _x, y in piso.contorno) - 1.5 * t * math.pi / 2 + 2 * t
        return _altura(chapa) + (0.0 if grade else chapas[c.criadas[chave]].espessura / 1000) if chapa is not None else math.inf
    tem = [k for k in ("DG2", "DG1") if c.criadas.get(k) in chapas]
    if not tem:
        return None
    if len(tem) == 2 and _de_vies(chapas[c.criadas["DG2"]]):
        tem = ["DG1"]
    chave = "DG1" if len(tem) == 2 and frente("DG1") < frente("DG2") - 1e-4 else tem[0]
    pedida = _frente(cj.conferir(cj.ESCADA, c.parametros)) / 1000
    return chave, frente(chave) if frente(chave) < pedida - 1e-4 else pedida


def _ponta_do_degrau(c, v, v_, chapas, grupos, barras, chave, piso, largura, vao, permanente, aco_do_perfil, faltas, lado: str = "E", carga: float = 0.0,
                     antes: float = 0.0) -> list[Verificacao]:
    """A ligação numa ponta: a força concentrada junto da longarina, na borda da frente do piso, ou a carga distribuída, em `carga` m quando o degrau é mais largo que
    a ligação. `antes`: m da borda da frente do piso ao começo da ligação."""
    longarina = next((barras[i] for k, i in c.barras.items() if k[0] == "L" and i in barras), None)
    if longarina is None:
        faltas.setdefault(("Escada metálica", "ligação do degrau; a longarina não está no modelo"), []).append(c.nome)
        return []
    s, aco, casos = secao(longarina.perfil), buscar_aco(v["aco"]), []
    if dg.tem_cantoneiras(v):
        d, faixa, furos = _na_cantoneira(c, v, chapas, grupos, chave, piso, largura + antes, lado) or (None, 0.0, [])
        if d is None:
            faltas.setdefault(("Escada metálica", "ligação do degrau; a cantoneira, os parafusos ou a solda dela não estão no modelo"), []).append(c.nome)
            return []
        for nome, forca, q in (("Concentrada de 2,5 kN", v_["gama_variavel"] * CONCENTRADA, 0.0), ("Distribuída", 0.0, v["variavel"] * (carga or largura))):
            do_aco = aco_do_perfil(longarina.perfil)
            casos += _conferidas(dc.na_ponta(d, forca, permanente + v_["gama_variavel"] * q * vao / 2, furos, 1000 * antes, (1000 * s.tw, do_aco.fu), do_aco.fy, aco), nome)
        return casos
    lateral, grupo = chapas.get(c.criadas.get(chave + lado)), grupos.get(c.criadas.get(f"P{lado}{chave[2:]}"))
    furos, borda = None, 0.0
    if v["prender"] == cj.PARAFUSADO and (lateral is None or grupo is None):
        faltas.setdefault(("Escada metálica", "ligação do degrau; a chapa lateral ou os parafusos não estão no modelo"), []).append(c.nome)
        return []
    if v["degrau"] == cj.DE_GRADE:                               # as frentes levam a carga: sem a solda delas a ligação não se verifica (a traseira do último pode ficar solta)
        frentes = [c.criadas.get(chave + x) for x in ("R" if antes else "F", *("T" if f"DG{int(chave[2:]) + 1}" in c.criadas else ""))]
        for lado in "ED":
            prende = [grupos[i] for k, i in c.criadas.items() if i in grupos and k.startswith((f"SL{chave[2:]}{lado}", f"SD{lado}"))]
            if any(all(f not in x.secundarias for x in prende) for f in frentes):
                faltas.setdefault(("Escada metálica", "ligação do degrau; a solda das frentes da grade não está no modelo: aplique a macro de novo"), []).append(c.nome)
                return []
    if lateral is not None and grupo is not None:
        def na_chapa(p):
            return [1000 * sum((a - b) * e for a, b, e in zip(p, lateral.origem, eixo)) for eixo in (lateral.u, lateral.v)]
        xs, ys = ([1000 * x for x in lado] for lado in zip(*lateral.contorno))
        locais = [na_chapa(p) for p in grupo.lugares]
        furos = [x - min(xs) + 1000 * antes for x, _y in locais]
        borda = min(min(x - min(xs), max(xs) - x, y - min(ys), max(ys) - y) for x, y in locais)
    for nome, forca, q in (("Concentrada de 2,5 kN", v_["gama_variavel"] * CONCENTRADA, 0.0), ("Distribuída", 0.0, v["variavel"] * (carga or largura))):
        resto = permanente + v_["gama_variavel"] * q * vao / 2
        casos += _conferidas(le.do_degrau(v, forca, resto, 1000 * largura, piso.espessura, furos, borda, (1000 * s.tw, aco_do_perfil(longarina.perfil).fu), aco, 1000 * antes), nome)
    return casos


def _na_cantoneira(c, v, chapas, grupos, chave, piso, largura, lado) -> tuple | None:
    """(`Degrau`, largura, mm da borda da frente aos parafusos da alma) da cantoneira de um lado do degrau, com todas as peças dela no modelo; `largura` em m."""
    k, grade = chave[2:], v["degrau"] == cj.DE_GRADE
    angulo, alma = chapas.get(c.criadas.get(chave + lado)), grupos.get(c.criadas.get(f"P{lado}{k}"))
    no_piso = grupos.get(c.criadas.get(f"S{chave}" if grade else f"PI{k}{lado}"))
    if angulo is None or alma is None or no_piso is None or len(alma.lugares) != 2 or grade and angulo.id not in no_piso.secundarias or not grade and len(no_piso.lugares) != 2:
        return None
    if grade:                                                # as duas chapas em pé, soldadas nas pontas dela
        presas = grupos.get(c.criadas.get(f"SL{k}{lado}"))
        if presas is None or len([i for i in presas.secundarias if i in chapas]) != 2:
            return None
    antes = v["espessura"] / 1000 * (1 if grade else 2 if piso.dobras else 0)
    furos = sorted(1000 * (sum((a - b) * e for a, b, e in zip(p, piso.origem, piso.v)) + antes) for p in alma.lugares)
    pernas = [grupos[y].perna for x, y in c.criadas.items() if y in grupos and x.startswith("SDG")]
    return _com_cantoneira(v, v["largura"], 1000 * largura, furos[1] - furos[0], min(pernas, default=0.0)), 1000 * largura, furos


def _com_cantoneira(v: dict, vao: float, largura: float, entre: float, perna: float, frente: float | None = None, inercia: float = 0.0) -> cg.Degrau:
    from estructo.aco.fabricacao import PARAFUSOS
    q, g = dg.cantoneira(v)
    (d, furo, _porca), aco, relativa, no_piso = PARAFUSOS[v["diametro"]], buscar_aco(v["aco"]), 1.0, ("", 0.0)
    fmd = pino = 0.0
    if v["degrau"] == cj.DE_MADEIRA:
        m = dc.Madeira(v["madeira"], v["umidade"])
        fmd, relativa, no_piso = m.fmd(), m.e_ef / E, (dg.classe_do_parafuso(v), dc.no_piso_de_madeira(m, d, furo))
        pino = dc.pino(v["madeira"], v["umidade"], v["prancha"], d, classe(no_piso[0]).fub, g - 1000 * FOLGA)
    elif v["degrau"] != cj.DE_GRADE:
        no_piso = dg.classe_do_parafuso(v), dc.no_piso_de_chapa(v["espessura"], d, aco)
    return cg.Degrau(vao, largura, _espessura_do_piso(v), v["frente"] if frente is None else frente, v["espessura"], inercia, q.tw, entre, d, v["grade"] if v["degrau"] == cj.DE_GRADE else "",
                     False, perna, g, q.b, no_piso, fmd, pino, relativa)


def _do_degrau(c, chapas, grupos, barras, v_, aco_do_perfil, faltas) -> tuple | None:
    """O degrau comum da escada e, na chegada de viés, também o último, que é mais largo."""
    v = cj.conferir(cj.ESCADA, c.parametros)
    achou = _degrau_comum(c, chapas, v["degrau"] == cj.DE_GRADE)
    if achou is None:
        return None
    chave, frente = achou
    v["frente"] = 1000 * frente
    pecas = [chapas[i] for k, i in c.criadas.items() if i in chapas and (k == chave or k[:-1] == chave and k[-1] in dg.SUFIXOS)]
    piso = chapas[c.criadas[chave]]
    t = v["espessura"] / 1000
    grade = v["degrau"] == cj.DE_GRADE
    fundo, das_frentes = max(_atras(piso)) if piso.dobras else max(y for _x, y in piso.contorno), 2 * t if grade else 0.0
    largura, vao = (min(_atras(piso)) if _de_vies(piso) else fundo) + das_frentes, v["largura"]
    aco = buscar_aco(v["aco"])
    proprio, fixa = peso(pecas) / vao, v["permanente"] * largura                # kN/m
    casos, espelho, madeira = [], _espelho_da(piso, v), v["degrau"] == cj.DE_MADEIRA
    for nome, q, p in (("Distribuída", v["variavel"] * largura, 0.0), ("Concentrada de 2,5 kN", 0.0, CONCENTRADA)):
        if madeira:
            casos += _conferidas(dc.prancha(dc.Madeira(v["madeira"], v["umidade"]), 1000 * largura, v["prancha"], 1000 * vao, dg.cantoneira(v)[0].b, proprio, fixa, q, p, v_), nome)
            continue
        i, w, passos = _secao(v, largura, frente, espelho, aco, min(DA_FRENTE, largura) if p else None)
        md = (v_["gama_peso_proprio"] * proprio + v_["gama_permanente"] * fixa) * vao ** 2 / 8 + v_["gama_variavel"] * (q * vao ** 2 / 8 + p * vao / 4)
        rd = w * aco.fy * 1000 / GAMA_A1
        ei = E * 1000 * i
        flecha = 1000 * (5 * (proprio + fixa + q) * vao ** 4 / 384 + p * vao ** 3 / 48) / ei
        casos.append(Verificacao("Flexão do degrau", md, rd, "kN·m", md / rd, nome, "", vao / 2, "5.4.2", (*passos, ba.Passo("fy", aco.fy, "MPa"))))
        casos.append(Verificacao("Flecha do degrau", flecha, 1000 * vao / v_["flecha_viga"], "mm", flecha * v_["flecha_viga"] / (1000 * vao), nome, "", vao / 2, "Tabela B.1"))
    da_ponta = (v_["gama_peso_proprio"] * proprio + v_["gama_permanente"] * fixa) * vao / 2
    casos += _ponta_do_degrau(c, v, v_, chapas, grupos, barras, chave, piso, largura, vao, da_ponta, aco_do_perfil, faltas)
    s = getattr(c, "resolvida", None)
    if s is not None and s.partida is not None and c.criadas.get("DG0") in chapas:           # AS.11: a ligação do que sai da viga começa depois da frente dele
        g = s.degraus[0]
        antes = s.inicio(g) - (g.x - s.bocel)
        casos += [replace(x, combinacao=f"Degrau da partida, {x.combinacao[0].lower()}{x.combinacao[1:]}") for x in _ponta_do_degrau(
            c, v, v_, chapas, grupos, barras, "DG0", chapas[c.criadas["DG0"]], largura - antes, vao, da_ponta, aco_do_perfil, faltas, "E", largura, antes)]
    return piso, chave, vao, aco, casos + _ultimo_degrau(c, v, v_, chapas, grupos, barras, largura, vao, aco, aco_do_perfil, faltas)


def _ultimo_degrau(c, v, v_, chapas, grupos, barras, largura, vao, aco, aco_do_perfil, faltas) -> list[Verificacao]:
    """O degrau que acompanha a viga de viés (D-3727): a carga da ponta mais larga no degrau todo, contra a seção do comum, e a ligação de cada lado."""
    fim = f"DG{max(int(k[2:]) for k, i in c.criadas.items() if k[:2] == 'DG' and k[2:].isdigit() and i in chapas)}"
    piso, t, grade, frente = chapas[c.criadas[fim]], v["espessura"] / 1000, v["degrau"] == cj.DE_GRADE, v["frente"] / 1000
    if not _de_vies(piso):
        return []
    maior, nome, casos = max(_atras(piso)) + (2 * t if grade else 0.0), "Último degrau", []
    proprio = peso([chapas[i] for k, i in c.criadas.items() if i in chapas and (k == fim or k[:-1] == fim and k[-1] in dg.SUFIXOS)]) / vao
    fixo = v_["gama_peso_proprio"] * proprio + v_["gama_permanente"] * v["permanente"] * maior
    md = (fixo + v_["gama_variavel"] * v["variavel"] * maior) * vao ** 2 / 8
    i, w, passos = degrau_de_grade(largura, t, frente, v["grade"]) if grade else dc.bandeja(largura, t, v["concreto"] / 1000, aco) if v["degrau"] == cj.BANDEJA else degrau_de_chapa(largura, t, frente, aco)
    flecha, rd = 5000 * (proprio + (v["permanente"] + v["variavel"]) * maior) * vao ** 4 / 384 / (E * 1000 * i), w * aco.fy * 1000 / GAMA_A1
    if v["degrau"] == cj.DE_MADEIRA:
        m = dc.Madeira(v["madeira"], v["umidade"])
        casos += _conferidas(dc.prancha(m, 1000 * largura, v["prancha"], 1000 * vao, dg.cantoneira(v)[0].b, proprio, v["permanente"] * maior, v["variavel"] * maior, 0.0, v_), nome)
    else:
        casos.append(Verificacao("Flexão do degrau", md, rd, "kN·m", md / rd, nome, "", vao / 2, "5.4.2", (*passos, ba.Passo("largura da carga", maior, "m"))))
        casos.append(Verificacao("Flecha do degrau", flecha, 1000 * vao / v_["flecha_viga"], "mm", flecha * v_["flecha_viga"] / (1000 * vao), nome, "", vao / 2, "Tabela B.1"))
    for lado in "ED":
        lateral = chapas.get(c.criadas.get(fim + lado))
        presa = min(largura, max(x for x, _y in lateral.contorno)) if lateral is not None and not lateral.perfil else largura
        casos += [replace(x, combinacao=nome) for x in _ponta_do_degrau(c, v, v_, chapas, grupos, barras, fim, piso, presa, vao, fixo * vao / 2, aco_do_perfil, faltas, lado, maior)]
    return casos


def _ligacao_do_degrau(edificio, c, v, v_, chapas, grupos, falta) -> tuple | None:
    """(escada resolvida, piso, aço, `Degrau`, reação permanente e variável, kN) do degrau comum, com todas as peças da ligação no modelo."""
    from estructo.aco.fabricacao import PARAFUSOS
    from estructo.modelo.macros_escada import resolver
    try:
        s = resolver(c, v, edificio)
    except cj.ConjuntoInvalido:
        return falta("aplique a macro de novo")
    achou = _degrau_comum(c, chapas, v["degrau"] == cj.DE_GRADE)
    if achou is None:
        return falta("um degrau ou uma longarina não está no modelo; aplique a macro de novo")
    chave = achou[0]
    lisos, parafusado, cantoneiras = [g.k for g in s.degraus if not g.patamar], v["prender"] == cj.PARAFUSADO, dg.tem_cantoneiras(v)
    grade, madeira = v["degrau"] == cj.DE_GRADE, v["degrau"] == cj.DE_MADEIRA
    precisa = {f"DG{g.k}{x}" for g in s.degraus if not g.patamar for x in dg.chapas_do(s, v, g)} | {f"SDG{g.k}" for g in s.degraus if not g.patamar and (parafusado or "F" in dg.chapas_do(s, v, g))}
    if cantoneiras and not grade:
        precisa |= {f"PI{k}{x}" for k in lisos for x in "ED"}
    if cantoneiras and grade:
        precisa |= {f"SL{k}{x}" for k in lisos for x in "ED"}
    if v["degrau"] == cj.DOBRADO:
        precisa |= {f"SR{g.k}" for g in s.degraus[:-1]}
    precisa |= {f"P{x}{k}" for k in lisos for x in "ED"} if parafusado or cantoneiras else {"SDE1", "SDD1", *(k for k in c.criadas if k[:3] in ("SDE", "SDD"))}
    # no degrau de uma ponta a chapa que não chega às laterais dá lugar à R: a traseira no último e a da frente no que sai de uma viga
    trocadas = {f"DG{k}{x}": f"DG{k}R" for k, x in ((lisos[-1], "T"), (0, "F")) if f"DG{k}R" in c.criadas or not parafusado}
    soldados = [{i for k, x in c.criadas.items() if k[:3] == lado and x in grupos for i in grupos[x].secundarias} for lado in ("SDE", "SDD")]
    if any(c.criadas.get(k) not in grupos for k in precisa) or v["prender"] == cj.SOLDADO and any(c.criadas[f"DG{k}"] not in x for k in lisos for x in soldados):
        return falta("há degrau, chapa, parafuso ou solda dele fora do modelo")
    # --- o degrau
    pecas = [chapas[i] for k, i in c.criadas.items() if i in chapas and (k == chave or k[:-1] == chave and k[-1] in dg.SUFIXOS)]
    piso, aco, preso = chapas[c.criadas[chave]], buscar_aco(v["aco"]), parafusado
    t, frente = v["espessura"], 1000 * achou[1]
    largura = 1000 * (min(_atras(piso)) if _de_vies(piso) or piso.dobras else max(y for _x, y in piso.contorno)) + (2 * t if grade else 0.0)
    if madeira:
        i = dc.inercia_da_prancha(largura / 1000, v["prancha"] / 1000) * dc.Madeira(v["madeira"], v["umidade"]).e_ef / E
    else:
        i = cg.inercia_da_grade(largura, v["grade"]) if grade else _secao(v, largura / 1000, frente / 1000, _espelho_da(piso, v), aco)[0]
    # as frentes soldadas nas pontas: escada de chapa lançada antes da AS.5i não tem
    presas = [{x for k, y in c.criadas.items() if y in grupos and k.startswith("SL" if parafusado else "SD") and k[-1 if parafusado else 2] == lado for x in grupos[y].secundarias}
              for lado in "ED"]
    precisa = {f"DG{g.k}{x}" for g in s.degraus if not g.patamar for x in dg.chapas_do(s, v, g) if x and x in "FT"} - set(trocadas) | (set(trocadas.values()) & set(c.criadas))
    fechado = all(c.criadas[k] in y for k in precisa for y in presas)
    if parafusado and (inteiros := [g.k for g in s.degraus if not g.patamar and dg.dobrado(s, v, g)]):
        # no U a lateral se solda nas duas abas, com o piso; no Z ela fica sem a de trás e trabalha em balanço (D-4441)
        fechado = fechado and v["degrau"] == cj.DOBRADO_EM_U and all(c.criadas.get(f"DG{k}{x}") in grupos[c.criadas[f"SDG{k}"]].secundarias for k in inteiros for x in "ED")
    pernas = {grupos[y].perna for k, y in c.criadas.items() if y in grupos and k.startswith(("SDG", "SL") if parafusado else ("SDE", "SDD"))}
    if cantoneiras:
        feito = _na_cantoneira(c, v, chapas, grupos, chave, piso, largura / 1000, "E")
        if feito is None:
            return falta("há parafuso ou solda da cantoneira fora do modelo")
        d = replace(feito[0], frente=frente, inercia=i)
    else:
        d = cg.Degrau(v["largura"], largura, _espessura_do_piso(v), frente, t, i, *(
        (v["t_lateral"], largura - 2 * cg.DA_BORDA, PARAFUSOS[v["diametro"]][0]) if preso else (0.0, 0.0, 0.0)), v["grade"] if grade else "", fechado, min(pernas, default=0.0))
    vao, b = d.vao, largura / 1000 + s.largura * abs(s.tan)                    # de viés, a carga do último na ponta mais larga (D-3727)
    permanente = v_["gama_peso_proprio"] * peso(pecas) * 1000 * b / largura + v_["gama_permanente"] * v["permanente"] * b * vao
    return s, piso, aco, d, (permanente / 2, v_["gama_variavel"] * max(v["variavel"] * b * vao / 2, CONCENTRADA))


def _pecas_das_longarinas(c, s, portico) -> list[list[int]] | None:
    """As peças do pórtico de cada longarina; nada, se falta alguma."""
    lados = [[k for n in range(1, len(s.trechos) + 1) for k in portico.da_peca(c.barras.get(f"L{letra}{n}", ""))] for letra in "ED"]
    return lados if all(len(ks) >= len(s.trechos) for ks in lados) else None


def _nas_mesmas(valores: list[np.ndarray]) -> list[np.ndarray]:
    """Um valor por combinação de cada peça, com o mesmo número em todas: a que não leva a força no corrimão repete as dela, na ordem de `_nomes_da`."""
    n = max(len(x) for x in valores)
    return [np.tile(x, n // len(x)) if n % len(x) == 0 else np.full(n, x.max()) for x in valores]


def _travamento(edificio, c, chapas, grupos, barras, v_, portico, faltas) -> tuple | None:
    """(piso, vão, aço, verificações) do degrau comum como contenção lateral das duas longarinas (4.12; D-3721)."""
    v = cj.conferir(cj.ESCADA, c.parametros)
    if not v["travam"]:
        return None

    def falta(texto):
        faltas.setdefault(("Escada metálica", f"contenção lateral que os degraus dão às longarinas; {texto}"), []).append(c.nome)
    feito = _ligacao_do_degrau(edificio, c, v, v_, chapas, grupos, falta)
    if feito is None:
        return None
    s, piso, aco, d, reacao = feito
    d = replace(d, fechado=False)                            # a contenção não conta com as frentes (D-3722)
    lados = _pecas_das_longarinas(c, s, portico)
    if lados is None:
        return falta("um degrau ou uma longarina não está no modelo; aplique a macro de novo")
    if len({portico.pecas[k].perfil for ks in lados for k in ks}) > 1:
        return falta("as longarinas têm perfis diferentes")
    # --- as longarinas
    comprimento, passo = sum(math.dist(p, q) for p, q in zip(s.nos, s.nos[1:])), math.hypot(s.p, s.e)
    todas = [k for ks in lados for k in ks]
    esforcos = [esf for _nomes, esf in portico.alinhados(todas)]                 # a carga concentrada do piso, na mesma posição nas duas
    de_cada = _nas_mesmas([np.abs(esf[..., 4]).max(axis=1) for esf in esforcos])
    momentos = [np.max(x, axis=0) for x in (de_cada[:len(lados[0])], de_cada[len(lados[0]):])]
    n = max(0.0, *(float(-esf[..., 0].min()) for esf in esforcos))
    try:
        from estructo.aco.verificacao_edificio import MX
        aco_dela, esmaga = portico.sem_flambar(todas[0])
        basta = portico.destravada_ate(todas, comprimento, passo)
        flexao = max((x.aproveitamento for k in todas for x in portico.peca(k).verificacoes if x.nome == MX), default=0.0)
    except ba.NaoPrevisto as erro:
        return falta(str(erro))
    sec = secao(portico.pecas[todas[0]].perfil)
    par = cg.Par(sec, aco_dela.fy, comprimento, _entre_longarinas(c, barras), passo, sum(not g.patamar for g in s.degraus), float(max(m.max() for m in momentos)),
                 float((momentos[0] + momentos[1]).max()), n, esmaga, flexao, basta)
    return piso, d.vao, aco, _conferidas(cg.conferir(par, d, sum(reacao), aco), "Envoltória")


def _corrimao_na_escada(edificio, c, q: float, postes: list, chapas, grupos, barras, v_, portico, aco_do_perfil, falta) -> tuple | None:
    """(piso, vão, aço, verificações) da força `q` (kN/m, de cálculo) no corrimão por dentro da escada (D-3723). `postes`: [(montante, m de corrimão, altura)]."""
    from estructo.aco import corrimao_na_escada as cr
    from estructo.aco.verificacao_edificio import MX
    v = cj.conferir(cj.ESCADA, c.parametros)
    feito = _ligacao_do_degrau(edificio, c, v, v_, chapas, grupos, falta)
    if feito is None:
        return None
    s, piso, aco, d, reacao = feito
    lados = _pecas_das_longarinas(c, s, portico)
    if lados is None:
        return falta("um degrau ou uma longarina não está no modelo; aplique a macro de novo")
    todas = [k for ks in lados for k in ks]
    if len({portico.pecas[k].perfil for k in todas}) > 1:
        return falta("as longarinas têm perfis diferentes")
    sec, dela = secao(portico.pecas[todas[0]].perfil), barras[c.barras["LE1"]]
    if sec.forma not in ("I", "U", "Ue") or sec.mesas:
        return falta(f"a longarina é um {sec.nome}")
    montantes = []
    for b, leva, braco in postes:
        onde = np.asarray(b.inicio, float) - s.O
        y = float(onde @ s.w) - s.y0
        montantes.append(cr.Montante(math.copysign(1.0, y), float(onde @ s.d), y, leva, float(b.fim[2] - s.O[2])))
    travessas, do_piso = {}, 0.0
    for k, i in c.barras.items():
        if k[0] == "T":
            if i not in barras or not portico.da_peca(i):
                return falta("uma travessa do patamar não está no modelo")
            t = secao(barras[i].perfil)
            x = float((np.asarray(barras[i].inicio, float) - s.O) @ s.d)
            g = next(g for g in s.degraus if g.patamar and g.k == int(k[1:].partition(".")[0]))
            travessas[x] = (t, g.z - chapas[c.criadas[f"PT{g.k}"]].espessura / 1000 - t.h / 2)
            do_piso = max(do_piso, *(float(np.abs(portico._esforcos(n)[..., 4]).max()) for n in portico.da_peca(i)))  # noqa: SLF001
    def sem(peca: str, cada: tuple | str = ("",)) -> bool:   # a placa ou as cantoneiras do pé ou a chapa do topo: sem ela nada prende o giro da ponta
        return any(c.criadas.get(peca + lado + x) not in chapas for lado in "ED" for x in cada)
    def do_ultimo(lado: int) -> cg.Degrau:
        b = min(d.largura, 1000 * (s.fundo(s.degraus[-1], lado) - s.degraus[-1].x + s.bocel))
        if d.gabarito:
            x0, x1 = (x for x, _z in dg.na_longarina(s, v, s.degraus[-1], lado, _piso_do_degrau(v)))
            return replace(d, largura=b, entre=1000 * (x1 - x0))
        return replace(d, largura=b, entre=b - 2 * cg.DA_BORDA if d.lateral else 0.0)
    ultimo = tuple(do_ultimo(lado) for lado in (-1, 1))
    no_meio = (d.piso + d.gabarito if d.gabarito else (d.piso + 1000 * s.alt) / 2 if d.lateral else d.piso / 2) / 1000 + (_piso_do_degrau(v) - d.piso) / 1000          # na bandeja, também o concreto
    # a folga e o aperto dos parafusos da cantoneira mudam a rigidez dela (D-4343)
    quadros = [cr.esforcos(s, sec, replace(d, aperto=k), no_meio, travessas, montantes, q, (sem("CV") if s.partida is not None else sem("CP", "FD") if v["pe"] == cj.COM_CANTONEIRAS else sem("PB"), sem("CT")),
                                     tuple(replace(x, aperto=k) for x in ultimo)) for k in (cr.APERTOS if d.gabarito else (1.0,))]
    flexao = max((x.aproveitamento for k in todas for x in portico.peca(k).verificacoes if x.nome == MX), default=0.0)
    g, p = v_["gama_permanente"] * dela.carga_permanente + v_["gama_peso_proprio"] * sec.area * PESO_ESPECIFICO, v_["gama_variavel"] * dela.carga_variavel
    largura, grade = d.largura / 1000, v["degrau"] == cj.DE_GRADE
    frente = d.frente / 1000
    madeira, espelho = v["degrau"] == cj.DE_MADEIRA, _espelho_da(piso, v)
    # o W de aço que dá o momento resistente da prancha
    w = dc.w_equivalente(dc.Madeira(v["madeira"], v["umidade"]), d.largura, v["prancha"], aco) if madeira else _secao(v, largura, frente, espelho, aco)[1]
    na_ponta = cg.inercia_da_grade(d.largura, v["grade"]) / (d.piso / 2000) if grade else w
    # no vão: a distribuída inteira, sem ψ0, e a força no corrimão inteira; ou a concentrada na borda da frente
    fixa = 2 * reacao[0] * d.vao / 8
    md = fixa + v_["gama_variavel"] * v["variavel"] * (largura + s.largura * abs(s.tan)) * d.vao ** 2 / 8
    na_frente = degrau_de_grade(min(DA_FRENTE, largura), d.t / 1000, frente, v["grade"])[1] if grade else w / 2 if madeira else w
    concentrada = (fixa, v_["gama_variavel"] * CONCENTRADA * d.vao / 4, na_frente)
    aco_da_longarina = aco_do_perfil(sec.nome)
    travessa = (next(iter(travessas.values()))[0], aco_do_perfil(next(iter(travessas.values()))[0].nome).fy, do_piso) if travessas else None
    casos = cr.do_melhor_quadro([cr.conferir(esf, sec, aco_da_longarina.fy, flexao, p / (g + p) if g + p > 0.0 else 0.0, d, w, na_ponta, md, concentrada, reacao, travessa, aco, ultimo)
                                 for esf in quadros])
    return piso, d.vao, aco, _conferidas(casos, "Força no corrimão")


def _piores(casos: list[Verificacao]) -> tuple[Verificacao, ...]:
    """O pior caso de cada verificação, da mais à menos solicitada."""
    por: dict[str, Verificacao] = {}
    for v in casos:
        if v.nome not in por or v.aproveitamento > por[v.nome].aproveitamento:
            por[v.nome] = v
    return tuple(sorted(por.values(), key=lambda v: -v.aproveitamento))


def _do_guarda_corpo(edificio, c, barras, pecas, cortes, aco_do_perfil, gama: float, faltas: dict, portico=None, nas_escadas: dict | None = None) -> list[tuple]:
    """[(barra, verificações, motivo)] do pior montante, com a base dele, e do corrimão. `nas_escadas` recebe os montantes de cada escada."""
    from estructo.modelo.macros_guarda_corpo import e_corrimao
    v = cj.conferir(cj.GUARDA_CORPO, c.parametros)
    x = fc.montantes(edificio, c, barras, cortes)
    minhas = {k: barras[i] for k, i in c.barras.items() if i in barras}
    h, vao, balanco, no_suporte = v["horizontal"], x.vao, x.balanco, x.no_suporte
    for _pano in x.presos_num_so:
        faltas.setdefault(("Guarda-corpo", "flexão do corrimão mais baixo, preso num montante só"), []).append(c.nome)
    escadas = escadas_retas(edificio)
    por_apoio, por_viga = {}, {}                             # a base se confere em cada tipo de apoio; no concreto, onde a borda muda, em todos
    for m in x.lista:
        if m.apoio is None:
            continue
        a = m.apoio
        tipo = (a.perfil, bool(a.lado)) if a.perfil else m.barra.id
        for onde, chave in ((por_apoio, tipo), (por_viga, a.id)):
            if chave not in onde or m.momento > onde[chave].momento:
                onde[chave] = m
        dona = next((q.id for q in escadas if a.id in q.barras.values()), None)
        if dona is not None and nas_escadas is not None and h > 0.0:
            nas_escadas.setdefault((dona, c.nome), (gama * h, []))[1].append((m.barra, m.leva, m.braco))
    pior = max(x.lista, key=lambda m: m.momento, default=None)
    saida = []
    if pior is not None and h > 0.0:
        b, leva, braco = pior.barra, pior.leva, pior.braco
        saida.append((b, braco, *_flexao(b.perfil, aco_do_perfil(b.perfil), gama * h * leva * braco, braco, "Flexão no pé do montante", 0.0, (
            ba.Passo("força no corrimão", h, "kN/m", "NBR 6120, Tabela 12"), ba.Passo("comprimento que o montante leva", leva, "m"), ba.Passo("altura da força", braco, "m")))))
        bases = []
        for m in por_apoio.values():
            leva, braco = m.leva, m.braco
            if m.apoio.na_ponta is not None:                 # AS.11f
                from estructo.aco import guarda_corpo_na_central as gc
                feitas, falta = gc.do_montante(edificio, c, v, m.chave, m.apoio, gama * h * leva * braco, gama * h * max(leva, no_suporte), pecas, m.barra)
                feitas += le.do_suporte_do_corrimao(c, v, m.chave, m.barra, m.apoio, leva, pecas, gama, no_suporte, falta)
                bases += _conferidas(feitas, "Força horizontal")
                for texto in falta:
                    faltas.setdefault(("Guarda-corpo", f"base do montante; {texto}"), []).append(c.nome)
                continue
            feitas, falta = le.do_montante(edificio, c, v, m.chave, m.barra, m.apoio, gama * h * leva * braco, gama * h * max(leva, no_suporte), leva, pecas, aco_do_perfil, gama, no_suporte)
            bases += _conferidas(feitas, "Força horizontal")
            for texto in falta:
                faltas.setdefault(("Guarda-corpo", f"base do montante; {texto}"), []).append(c.nome)
        # a alma do apoio confere-se em cada viga
        for m in por_viga.values() if portico is not None else ():
            if m.apoio.na_ponta is not None:                 # o tubo está nas contas da escada (`escada_central`)
                faltas.setdefault(("Guarda-corpo", "flecha do corrimão, com o giro da longarina central"), []).append(c.nome)
                continue
            feitas, falta = _no_apoio(edificio, c, v, m.chave, m.barra, m.apoio, m.leva, gama * h * m.momento, pecas, aco_do_perfil, portico)
            bases += feitas
            for texto in falta:
                faltas.setdefault(("Guarda-corpo", texto), []).append(c.nome)
        *antes, casos, motivo = saida[-1]
        saida[-1] = (*antes, _piores([*casos, *bases]), motivo)
    corrimao = next((b for k, b in minhas.items() if e_corrimao(k) and k.rpartition("CM")[0] == x.pano_do_vao), None)
    if corrimao is not None and vao > 0.0 and h > 0.0:
        saida.append((corrimao, vao, *_flexao(corrimao.perfil, aco_do_perfil(corrimao.perfil), gama * h * max(vao ** 2 / 8, balanco ** 2 / 2), vao, "Flexão do corrimão", vao / 2, (
            ba.Passo("força no corrimão", h, "kN/m", "NBR 6120, Tabela 12"), ba.Passo("vão entre montantes", vao, "m"), *((ba.Passo("balanço do mais baixo", balanco, "m"),) if balanco else ())))))
    return saida


def _na_chapa(chapa, pontos) -> list[tuple[float, float]]:
    """mm, em u e v, a partir do centro do contorno da chapa."""
    o, u, w = (np.asarray(x, float) for x in (chapa.origem, chapa.u, chapa.v))
    xs, ys = zip(*chapa.contorno)
    meio = np.array([(max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2])
    return [tuple(1000 * (np.array([(np.asarray(p, float) - o) @ u, (np.asarray(p, float) - o) @ w]) - meio)) for p in pontos]


def _lados(chapa) -> tuple[float, float]:
    xs, ys = zip(*chapa.contorno)
    return 1000 * (max(xs) - min(xs)), 1000 * (max(ys) - min(ys))


def _solda(edificio, pecas, ident) -> tuple[float, float] | None:
    from estructo.aco.conjuntos_soldados import perna_minima
    x = pecas.get(ident)
    return (x.perna or perna_minima(edificio, x.principal, x.secundarias), le.eletrodo(x.eletrodo)) if x is not None else None


def _extremas(nomes, forcas: np.ndarray, eixos: np.ndarray, do_corrimao: tuple[float, float], traves=(0.0, 1.0)):
    """As combinações com a maior e a menor força em cada um dos `eixos` e a maior resultante, sem e com a força no corrimão: (de través, o
    vertical), nos dois sentidos. `traves`: a direção de través, nos dois primeiros eixos."""
    f = forcas @ eixos.T
    quais = {int(k) for k in (*f.argmax(axis=0), *f.argmin(axis=0), np.linalg.norm(f, axis=1).argmax(), np.linalg.norm(f[:, :2], axis=1).argmax())}
    saida = [(nomes[k], f[k]) for k in sorted(quais)]
    if any(do_corrimao):
        saida += [(f"{nomes[k]} e corrimão", f[k] + (a * do_corrimao[0] * traves[0], a * do_corrimao[0] * traves[1], b * do_corrimao[1])) for k in sorted(quais) for a in (1.0, -1.0) for b in (1.0, -1.0)]
    return saida


def _corrimao_nas_longarinas(tubos: list, postes: list, longarinas: list) -> float:
    """m do corrimão mais baixo de um pano que os montantes das longarinas levam: até a ponta dele ou, se o guarda-corpo segue por uma viga na
    mesma reta, até o meio do vão para o primeiro montante dela."""
    a, b = (np.asarray(longarinas[k][:2], float) for k in (0, -1))
    rumo = (b - a) / np.linalg.norm(b - a)

    def em(p):
        return float((np.asarray(p[:2], float) - a) @ rumo)
    da_ponta = [em(p) for p in longarinas]
    onde = sorted(em(q.inicio) for q in postes)
    dela = [x for x in onde if min(da_ponta) - 1e-6 <= x <= max(da_ponta) + 1e-6]
    if not dela:
        return 0.0
    antes, depois = [x for x in onde if x < dela[0]], [x for x in onde if x > dela[-1]]
    de, ate = (antes[-1] + dela[0]) / 2 if antes else -math.inf, (depois[0] + dela[-1]) / 2 if depois else math.inf
    total = 0.0
    for t in tubos:
        x0, x1 = sorted((em(t.inicio), em(t.fim)))
        if x1 > x0:
            total += t.comprimento * max(0.0, min(x1, ate) - max(x0, de)) / (x1 - x0)
    return total


def _corrimao_da_escada(edificio, c, s, barras, gama: float) -> tuple[float, float]:
    """kN em cada ponta de uma longarina: a força no corrimão de um lado vai de través às duas, e o tombamento dela, pelos degraus, vira um
    binário vertical entre elas (D-3639)."""
    from estructo.modelo.macros_guarda_corpo import e_montante
    comp = sum(math.dist(a, b) for a, b in zip(s.nos, s.nos[1:]))
    minhas, pior = {i for k, i in c.barras.items() if k[0] == "L"}, (0.0, 0.0)
    entre = _entre_longarinas(c, barras)
    for g in edificio.conjuntos_metalicos:
        if g.tipo != cj.GUARDA_CORPO or not minhas.intersection(g.base):
            continue
        q = gama * cj.conferir(cj.GUARDA_CORPO, g.parametros)["horizontal"]
        braco = max((barras[i].fim[2] - barras[i].inicio[2] for k, i in g.barras.items() if e_montante(k) and i in barras), default=0.0)
        v = cj.conferir(cj.GUARDA_CORPO, g.parametros)
        dele = {k: barras[i] for k, i in g.barras.items() if i in barras}
        pontas = [p for k in sorted(c.barras) if k.startswith("LE") and c.barras[k] in barras for p in (barras[c.barras[k]].inicio, barras[c.barras[k]].fim)]
        baixo = max((_corrimao_nas_longarinas(t, [b for k, b in dele.items() if e_montante(k) and k.rpartition("M")[0] == pano], pontas)
                     for pano, dois in fc.corrimaos_baixos(dele).items() for t in dois), default=0.0) if pontas else 0.0
        # o mais baixo passa das pontas da escada: a sobra inteira vai para o par de longarinas de uma ponta só, a favor da segurança
        for total, z in ((comp, braco), (baixo, braco - v["altura"] + v["altura_baixo"])):
            if total > 0.0:
                meio = comp / 2 + max(0.0, total - comp)
                pior = (max(pior[0], q * meio / 2), max(pior[1], q * z / entre * meio))
    return pior


def _entre_longarinas(c, barras) -> float:
    e, d = (barras.get(c.barras.get(k)) for k in ("LE1", "LD1"))
    return math.dist(e.inicio, d.inicio) if e is not None and d is not None else cj.conferir(cj.ESCADA, c.parametros)["largura"]


def _pe_e_topo(edificio, c, pecas, barras, portico, aco_do_perfil, gama: float, faltas) -> list[tuple]:
    """[(chapa, nome, verificações)] do pé e do topo: a pior das duas longarinas em cada verificação."""
    from estructo.modelo.macros_escada import resolver
    v = cj.conferir(cj.ESCADA, c.parametros)
    try:
        s = resolver(c, v, edificio)
    except cj.ConjuntoInvalido:                              # a viga do topo mudou e a escada ainda não
        faltas.setdefault(("Escada metálica", "placa do pé e da ligação do topo; aplique a macro de novo"), []).append(c.nome)
        return []
    aco, eixos = buscar_aco(v["aco"]), np.array([s.d, s.w, (0.0, 0.0, 1.0)])
    d = pt.CHUMBADORES[v["chumbador"]]
    saida, do_corrimao = {}, _corrimao_da_escada(edificio, c, s, barras, gama)

    def falta(texto):
        faltas.setdefault(("Escada metálica", texto), []).append(c.nome)

    def do_pe(letra, barra):
        chapa, grupo, solda = pecas.get(c.criadas.get(f"PB{letra}")), pecas.get(c.criadas.get(f"CB{letra}")), _solda(edificio, pecas, c.criadas.get(f"SB{letra}"))
        p = secao(barra.perfil)
        rumo = (np.asarray(barra.fim, float) - np.asarray(barra.inicio, float)) / barra.comprimento
        if v["pe"] == cj.SEM_CHAPA:
            falta("ligação do pé, que está sem chapa")
        elif v["pe"] == cj.COM_CANTONEIRAS:
            _pe_com_cantoneiras(letra, barra, grupo)
        elif chapa is None or grupo is None or solda is None:
            falta("placa do pé; a chapa, os chumbadores ou a solda não estão no modelo")
        elif d is None:
            falta(f"placa do pé; não há dado de catálogo para chumbadores de {v['chumbador']}")
        else:
            pav = min(edificio.pavimentos, key=lambda q: abs(q.cota - float(s.O[2])))
            for nome, f in _extremas(*portico.no_apoio(barra.id, False), eixos, do_corrimao):
                saida.setdefault("pé", (chapa, []))[1].extend(_conferidas(pt.placa_do_pe(
                    f, _na_chapa(chapa, grupo.lugares), _lados(chapa), chapa.espessura, (1000 * p.h / float(rumo[2]), 1000 * p.b), 1000 * p.tw, *solda, d,
                    grupo.embutimento, grupo.graute, edificio.fck_do_pavimento(pav), aco), nome))

    def _pe_com_cantoneiras(letra, barra, grupo):
        """AS.11d: a cantoneira de cada lado da alma."""
        fora, dentro, alma = (pecas.get(c.criadas.get(k)) for k in (f"CP{letra}F", f"CP{letra}D", f"PP{letra}"))
        if None in (fora, dentro, alma, grupo) or len(grupo.lugares) != 4 or len(alma.lugares) != 2:
            falta("ligação do pé; uma cantoneira, os parafusos ou os chumbadores não estão no modelo")
            return
        if d is None:
            falta(f"ligação do pé; não há dado de catálogo para chumbadores de {v['chumbador']}")
            return
        q, g = dg.cantoneira_do_pe(v)
        p, meio = secao(barra.perfil), np.mean(grupo.lugares, axis=0)
        furos = [(1000 * float((np.asarray(x) - meio) @ s.d), 1000 * float((np.asarray(x) - meio) @ s.w)) for x in grupo.lugares]
        pav = min(edificio.pavimentos, key=lambda x: abs(x.cota - float(s.O[2])))
        corte = 1000 * (min(x[2] for x in alma.lugares) - float(s.O[2]) - ACIMA_DO_PISO)
        for nome, f in _extremas(*portico.no_apoio(barra.id, False), eixos, do_corrimao):
            saida.setdefault("pé", (fora, []))[1].extend(_conferidas(pt.pe_com_cantoneiras(
                f, furos, 1000 * math.dist(*alma.lugares), fora.espessura, secao(v["cantoneira_pe"]), g, alma.diametro, (1000 * p.tw, aco_do_perfil(barra.perfil).fu, corte), d,
                grupo.embutimento, edificio.fck_do_pavimento(pav), aco), nome))

    def na_viga(letra, barra, viga, ponta):
        """O topo da escada (`ponta` 1) ou a partida do lance que sai de uma viga (−1)."""
        qual, nome_dela, onde = ("T", "topo", "do topo") if ponta > 0 else ("V", "partida", "da partida do lance")
        chapa, solda = pecas.get(c.criadas.get(f"C{qual}{letra}")), _solda(edificio, pecas, c.criadas.get(f"S{'C' if ponta > 0 else qual}{letra}"))
        grupo = pecas.get(c.criadas.get(f"P{qual}{letra}" if viga is not None and viga.aco else f"{'C' if ponta > 0 else qual}C{letra}"))
        p = secao(barra.perfil)
        rumo = (np.asarray(barra.fim, float) - np.asarray(barra.inicio, float)) / barra.comprimento
        if viga is None or chapa is None or grupo is None or solda is None:
            falta(f"ligação {onde}, que não está no modelo")
            return
        vies = math.atan(viga.tan)
        # na chapa da viga de concreto, as forças vão para a normal da face e ao longo dela
        cos, seno = (1.0, 0.0) if viga.aco else (math.cos(vies), math.sin(vies))
        da_face = np.array([cos * s.d - seno * s.w, seno * s.d + cos * s.w, (0.0, 0.0, 1.0)])
        forcas, (lx, ly) = _extremas(*portico.no_apoio(barra.id, ponta > 0), da_face, do_corrimao, (-seno, cos)), _lados(chapa)
        if viga.aco:
            perfil_da_viga = next((x.perfil for q in edificio.pavimentos for x in q.vigas if x.id == viga.id), "") or getattr(barras.get(viga.id), "perfil", "")
            sv, furos = secao(perfil_da_viga), _na_chapa(chapa, grupo.lugares)
            do_furo = lx / 2 - furos[0][0]
            for nome, f in forcas:
                saida.setdefault(nome_dela, (chapa, []))[1].extend(_conferidas(pt.topo_no_aco(
                    f, [y + ly / 2 for _x, y in furos], ly, lx - do_furo, do_furo, do_furo + 1000 * abs(viga.eixo - viga.alma), chapa.espessura, grupo.diametro, *solda,
                    (1000 * p.tw, aco_do_perfil(barra.perfil).fu), (1000 * sv.tw, aco_do_perfil(perfil_da_viga).fy), aco, vies), nome))
        elif d is None:
            falta(f"ligação {onde}; não há dado de catálogo para chumbadores de {v['chumbador']}")
        else:
            furos = [(y, x) for x, y in _na_chapa(chapa, grupo.lugares)]
            pav, x = next((q, x) for q in edificio.pavimentos for x in q.vigas if x.id == viga.id)
            fck = edificio.fck_protendido(pav) if x.protensao != "Não" else edificio.fck_do_pavimento(pav)
            centro = np.asarray(chapa.origem, float) + ly / 2000 * np.asarray(chapa.v, float)
            sobra = min(viga.topo - centro[2], centro[2] - viga.fundo)
            pontas = min(math.dist(centro[:2], q[:2]) for q in (x.pontos[0], x.pontos[-1]))
            bloco = (2000 * float(sobra), 2000 * pontas, 2000 * (viga.eixo - viga.face) * cos)
            for nome, f in forcas:
                saida.setdefault(nome_dela, (chapa, []))[1].extend(_conferidas(pt.topo_no_concreto(
                    f, furos, (ly, lx), chapa.espessura, 1000 * p.b / cos, 1000 * p.h / math.hypot(rumo[0], rumo[1]), 1000 * (viga.eixo - viga.face) * cos, *solda, d,
                    grupo.embutimento, bloco, fck, aco, vies), nome))

    for letra in "ED":
        barra = [barras.get(c.barras.get(f"L{letra}{k}")) for k in (1, len(s.trechos))]
        if None in barra or any(portico.no_apoio(b.id, False) is None for b in barra):
            falta("placa do pé e da ligação do topo; a longarina não está no pórtico")
            continue
        if s.partida is None:
            do_pe(letra, barra[0])
        else:
            na_viga(letra, barra[0], s.partida, -1)
        na_viga(letra, barra[1], s.apoio, 1)
    return [(chapa, nome, casos) for nome, (chapa, casos) in saida.items()]


def _no_apoio(edificio, c, v, chave: str, montante, apoio, leva: float, m: float, pecas, aco_do_perfil, portico) -> tuple[list[Verificacao], list[str]]:
    """O que o momento `m` (kN·m) da base do montante faz na alma do apoio. A torção da viga de aço está na verificação dela (D-3724), e
    a da viga de concreto, no dimensionamento (D-3725)."""
    if not apoio.perfil:
        return [], _no_concreto(edificio, apoio.id, v)
    s, aco = secao(apoio.perfil), aco_do_perfil(apoio.perfil)
    if s.forma not in ("I", "U", "Ue") or s.mesas or apoio.costas:      # na alma do U, a flexão dela está na ligação (D-3728)
        return [], _na_viga(portico, apoio, v)
    antes, _m, k = chave.rpartition("M")
    placa = pecas.get(c.criadas.get(f"{antes}PL{k}"))
    poste = secao(montante.perfil)
    # a largura em que o momento chega à alma: a parede do montante, com 45° na placa, espalhada até a raiz da mesa
    raiz = (s.b - s.tw) / 2 if s.forma == "I" else s.b / 2 + poste.h / 2 - s.tw
    larg = 1000 * poste.b + (2 * placa.espessura if placa is not None else 0.0) + (3500 * min(raiz, poste.h / 2) if s.forma == "I" else 3500 * raiz)
    feitas = _conferidas([pt.alma_sob_a_mesa(m, larg, 1000 * leva, s, aco)], "Força horizontal")
    escada = next((x for x in escadas_retas(edificio) if apoio.id in x.barras.values()), None)
    if escada is not None:
        return feitas, []
    return feitas, _na_viga(portico, apoio, v, apoio.id in vigas_do_patamar(edificio)[0])


def _no_concreto(edificio, ident: str, v: dict) -> list[str]:
    """O que fica sem conta na viga de concreto que recebe o guarda-corpo."""
    from estructo.modelo.elementos import viga_protendida_no_detalhe
    viga = next((x for p in edificio.pavimentos for x in p.vigas if x.id == ident), None)
    if v["piso_segura"] or viga is None:
        return []
    return ["torção que ele causa na viga de concreto protendida"] if viga_protendida_no_detalhe(viga) else []


def _na_viga(portico, apoio, v: dict, do_patamar: bool = False) -> list[str]:
    """O que fica sem conta na viga ou barra de aço que recebe o guarda-corpo. `do_patamar`: da escada em L ou em U, com as ligações das pontas em
    `patamar_da_escada` e a marca do piso sem efeito (D-4342)."""
    if v["piso_segura"] and not do_patamar:
        return []
    do_corrimao, nome = portico.corrimao, next((p.elemento.nome for p in portico.pecas if p.elemento.id == apoio.id), "")
    if apoio.id not in do_corrimao.somados:
        return [f"flexão de lado e torção que ele causa no {apoio.perfil}, que não está no pórtico"]
    falta = [f"rotação de {nome} em serviço, com a força no corrimão"]
    if nome in do_corrimao.sem_torcao:
        falta.append(f"torção que ele causa em {nome}, de até {do_corrimao.sem_torcao[nome]:.2f} kN·m".replace(".", ","))
    if nome in do_corrimao.nas_pontas and not do_patamar:
        falta.append(f"ligação rotulada ou sem conta das pontas de {nome} com a torção que chega lá, de até {do_corrimao.nas_pontas[nome]:.2f} kN·m".replace(".", ","))
    return falta


def _do_piso(edificio, c, barras, cortes, portico) -> list[str]:
    """A sugestão de dizer que o piso segura a viga de aço, quando há laje ou piso junto dela. A marca fica com quem projeta."""
    if portico is None or cj.conferir(cj.GUARDA_CORPO, c.parametros)["piso_segura"]:
        return []
    apoios = {m.apoio.id: m.apoio for m in fc.montantes(edificio, c, barras, cortes).lista if m.apoio is not None and m.apoio.perfil and m.apoio.id in portico.corrimao.quem}
    nomes = {p.elemento.id: p.elemento.nome for p in portico.pecas}
    return [fc.sugestao(piso, nomes[i]) for i, a in apoios.items() if (piso := fc.piso_junto(edificio, a))]


def _flexao(perfil: str, aco: Aco, md: float, lb: float, nome: str, x: float, passos) -> tuple[Aco, tuple[Verificacao, ...], str]:
    from estructo.modelo import perfis_metalicos as pf
    from estructo.aco import dobrados as do
    s = secao(perfil)
    try:
        r = do.flexao_x(s, aco, lb, 1.0) if pf.perfil(perfil).familia in (pf.U_DOBRADO, pf.UE_DOBRADO) else ba.flexao_x(s, aco, lb)
    except ba.NaoPrevisto as erro:
        return aco, (), str(erro)
    return aco, (Verificacao(nome, md, r.rd, "kN·m", md / r.rd, "Força horizontal", r.modo, x, "5.4.2", (*passos, *r.passos)),), ""


def verificar(edificio, aco_do_perfil, criterios: dict | None = None, avisos: list[str] | None = None, portico=None) -> list:
    """`PerfilVerificado` do degrau de cada escada e do pior montante e do corrimão de cada guarda-corpo, com as ligações deles, e da peça mais
    solicitada de cada piso. `avisos` recebe o que fica sem conferir, para a Central. `portico`: o `Verificador`, de onde saem as forças do pé e do topo e a flexão das vigas de apoio (AS.5c)."""
    from estructo.aco.verificacao_edificio import PerfilVerificado
    from estructo.modelo.ligacoes_modelo import dos_perfis
    from estructo.aco import pisos
    v_ = {**CRITERIOS, **(criterios or {})}
    saida = pisos.verificar(edificio, v_, aco_do_perfil)                                                   # AS.6
    macros = [x for c in edificio.conjuntos_metalicos if c.tipo in (cj.ESCADA, cj.GUARDA_CORPO, cj.MARINHEIRO, cj.HELICOIDAL, cj.ESCADA_LU, cj.ESCADA_CENTRAL)
              for x in ((*escadas_retas(edificio, [c]), c) if c.tipo == cj.ESCADA_LU else (c,))]
    if not macros:
        return saida
    chapas, barras = {c.id: c for c in edificio.chapas_metalicas}, {b.id: b for b in edificio.barras_metalicas}
    pecas = {x.id: x for x in (*edificio.chapas_metalicas, *edificio.parafusos_metalicos, *edificio.soldas_metalicas)}
    cortes, faltas, nas_escadas = dos_perfis(edificio), {}, {}
    for c in macros:
        if c.tipo == cj.MARINHEIRO:                          # AS.10
            from estructo.aco import marinheiro
            saida += marinheiro.verificar(edificio, c, aco_do_perfil, v_, faltas, portico)
            continue
        if c.tipo == cj.HELICOIDAL:                          # AS.10b
            from estructo.aco import helicoidal
            saida += helicoidal.verificar(c, chapas, barras, aco_do_perfil, v_, faltas, edificio)
            continue
        if c.tipo == cj.ESCADA_LU:                           # AS.11: os lances já entraram como escadas retas; aqui, o patamar
            from estructo.aco import patamar_da_escada
            saida += patamar_da_escada.verificar(edificio, c, pecas, barras, aco_do_perfil, v_, faltas, portico)
            continue
        if c.tipo == cj.ESCADA_CENTRAL:                      # AS.11d
            from estructo.aco import escada_central
            saida += escada_central.verificar(edificio, c, pecas, barras, aco_do_perfil, v_, faltas, portico)
            continue
        if c.tipo == cj.ESCADA:
            feito = _do_degrau(c, chapas, pecas, barras, v_, aco_do_perfil, faltas)
            if feito is not None:
                piso, chave, vao, aco, casos = feito
                saida.append(PerfilVerificado(piso.id, f"{c.nome}-{chave}", DEGRAU, _descricao(piso), _material_do_piso(piso, aco), vao, (0.0, 0.0), 0.0, (), verificacoes=_piores(casos)))
            if portico is not None:
                if (feito := _travamento(edificio, c, chapas, pecas, barras, v_, portico, faltas)) is not None:
                    piso, vao, aco, casos = feito
                    saida.append(PerfilVerificado(piso.id, f"{c.nome}-travamento", TRAVAMENTO, _descricao(piso), _material_do_piso(piso, aco), vao,
                                                  (0.0, 0.0), 0.0, (), verificacoes=_piores(casos)))
                for chapa, nome, casos in _pe_e_topo(edificio, c, pecas, barras, portico, aco_do_perfil, v_["gama_variavel"], faltas):
                    saida.append(PerfilVerificado(chapa.id, f"{c.nome}-{nome}", PE_E_TOPO, f"Chapa {chapa.descricao}", chapa.aco, 0.0, (0.0, 0.0), 0.0, (), verificacoes=_piores(casos)))
            continue
        from estructo.modelo.macros_guarda_corpo import e_montante
        dicas, postes = _do_piso(edificio, c, barras, cortes, portico), {i for k, i in c.barras.items() if e_montante(k)}
        if avisos is not None:
            avisos += [f"Guarda-corpo ({c.nome}): {x[0].lower()}{x[1:]}" for x in dicas]
        for b, comp, aco, casos, motivo in _do_guarda_corpo(edificio, c, barras, pecas, cortes, aco_do_perfil, v_["gama_variavel"], faltas, portico, nas_escadas):
            notas = [f"Sem verificação da {falta}." for (quem, falta), nomes in faltas.items() if quem == "Guarda-corpo" and c.nome in nomes]
            if cj.conferir(cj.GUARDA_CORPO, c.parametros)["piso_segura"] and not vigas_do_patamar(edificio)[0].issuperset(c.base) and escada_de(c.base, edificio.conjuntos_metalicos) is None:
                notas.append("Torção da viga de apoio sem conta: o guarda-corpo diz que o piso a segura.")
            if b.id in postes:
                notas += dicas
            saida.append(PerfilVerificado(b.id, b.nome, GUARDA_CORPO, b.perfil, aco.nome, comp, (comp, comp), comp, (), verificacoes=casos, motivo=motivo, avisos=tuple(notas)))
    if portico is not None:
        saida += _forca_nas_escadas(edificio, nas_escadas, chapas, pecas, barras, v_, portico, aco_do_perfil, faltas)
    if avisos is not None:
        avisos += _sem_conferir(faltas)
    return saida


def _forca_nas_escadas(edificio, nas_escadas: dict, chapas, pecas, barras, v_, portico, aco_do_perfil, faltas) -> list:
    """Uma linha por escada, com o pior dos guarda-corpos dela."""
    from estructo.aco.verificacao_edificio import PerfilVerificado
    por_escada: dict[str, list] = {}
    for (dona, nome), (q, postes) in nas_escadas.items():
        def falta(texto, nome=nome):
            faltas.setdefault(("Guarda-corpo", f"{NA_ESCADA}; {texto}"), []).append(nome)
        c = next(x for x in escadas_retas(edificio) if x.id == dona)
        if (feito := _corrimao_na_escada(edificio, c, q, postes, chapas, pecas, barras, v_, portico, aco_do_perfil, falta)) is not None:
            por_escada.setdefault(dona, []).append((c, feito))
    saida = []
    for feitos in por_escada.values():
        c, (piso, vao, aco, _casos) = feitos[0]
        saida.append(PerfilVerificado(piso.id, f"{c.nome}-corrimão", CORRIMAO, _descricao(piso), _material_do_piso(piso, aco), vao, (0.0, 0.0), 0.0, (),
                                      verificacoes=_piores([x for _c, f in feitos for x in f[3]])))
    return saida


def _sem_conferir(faltas: dict[tuple[str, str], list[str]]) -> list[str]:
    def nomes(lista):
        return ", ".join(sorted(dict.fromkeys(lista)))
    return [f"{peca} ({nomes(quem)}): sem verificação da {falta}." for (peca, falta), quem in faltas.items()]
