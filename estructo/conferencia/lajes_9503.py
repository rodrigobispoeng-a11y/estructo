"""FR.5a: conferência das regras de detalhamento de lajes (procedimento França 9503 e item da casa de máquinas do
checklist 9501, D-1168). Sem Qt.

Material com direitos autorais (França & Associados): nada copiado; as regras estão escritas com as nossas palavras e
os números são critérios editáveis (`lajes_conferencia_*`). São referência e não padrão do escritório (D-1060): o
alerta pede atenção e não muda o detalhe. O dimensionamento continua pelos critérios do escritório (série de
espaçamentos da prancha 016, D-960; negativo submúltiplo de 12 m, D-441); pela D-1062 o comprimento mínimo do negativo
do 9503 só avisa.

Lê as plantas de armadura das lajes já geradas e o papel de cada barra que a planta grava
(`doc.aplicacao["papeis"]`: objeto → [laje, papel, lado], `aplicacoes.laje_desenho.documento`). Barra sem papel (planta
anterior à FR.5a, barra desenhada à mão no editor ou armação importada do TQS) fica fora. Só laje maciça: nervurada e
treliçada têm regras próprias. Itens:

- FR-LAJ-12 positivo com espaçamento de 16 a 20 cm;
- FR-LAJ-13 ferro complementar (outra armadura do positivo na mesma laje e direção, além da básica, a de faixa mais
  larga) no máximo uma bitola acima da básica (série da NBR 7480) e com 200 cm ou mais;
- FR-LAJ-14 faixa de distribuição com 200 cm ou mais, salvo quando cobre o vão livre inteiro (laje com furo ou abertura
  fica de fora: as faixas cortadas pelo furo são impostas pela geometria);
- FR-LAJ-15 negativo sobre viga de bw ≤ 30 cm com 200 cm (embasamento) ou 150 cm (torre) ou mais, só aviso (D-1062);
  embasamento = pavimentos largos do corte (Subsolo, Garagem, Térreo, Sobressolo; `modelo.TIPOS_LARGOS`, hipótese da
  D-1168);
- FR-LAJ-16 negativo sobre pilar (laje lisa) com ø8 ou mais;
- FR-LAJ-17 positivo em área de circulação de veículos com ø6,3 ou mais; área de veículos = pavimento Garagem ou
  Subsolo, ou o edifício inteiro com uso «Garagem e estacionamento» (hipótese da D-1168);
- FR-LAJ-09 (checklist 9501) casa de máquinas com malha em cima e embaixo, cada face e direção com ø12,5 c/10
  (12,27 cm²/m) ou mais; o poço do elevador não é elemento do modelo e continua à mão.
"""
from __future__ import annotations

import math
from collections import defaultdict

from estructo.conferencia import NAO_VERIFICAVEL, ItemConferencia, Ocorrencia, item

# NBR 7480: diâmetros nominais das barras (tabela B.1) e o fio de 5 mm (tabela B.2), em mm; «uma bitola acima» é a
# seguinte desta série
SERIE_NBR_7480 = (5.0, 6.3, 8.0, 10.0, 12.5, 16.0, 20.0, 22.0, 25.0, 32.0, 40.0)
TOL = 1e-3                                         # m
SEM_PAPEIS = "plantas de lajes geradas antes desta conferência (sem o papel das barras); gere as plantas de novo"
GARAGEM = ("Garagem", "Subsolo")
CASA_DE_MAQUINAS = "Casa de Máquinas"
USO_GARAGEM = "Garagem e estacionamento"


def _criterio(projeto, edificio, pav, chave: str) -> float:
    from estructo import criterios as cr
    return float(cr.valor_efetivo(chave, projeto.criterios if projeto else [], edificio.norma, edificio=edificio.id,
                                  pavimento=pav.id).valor)


def _papeis():
    from estructo.lajes import dimensionamento as dm
    positivos = (dm.PRINCIPAL, dm.SECUNDARIA, dm.POSITIVA_2D)
    sobre_viga = (dm.NEGATIVA_BORDA, dm.NEGATIVA_CONTINUIDADE)
    return positivos, sobre_viga, dm.NEGATIVA_PILAR


def area_por_metro(f) -> float | None:
    """cm²/m da barra com faixa: grupos·π·φ²/4 / s (geometria). None sem faixa ou sem espaçamento."""
    if not f.faixa or len(f.faixa) < 3 or not f.faixa[2]:
        return None
    grupos = max(1, int(getattr(f, "grupos", 1) or 1))
    return grupos * math.pi * (float(f.bitola) / 10.0) ** 2 / 4.0 / float(f.faixa[2])


def largura_da_faixa(f) -> float | None:
    """m: n·s, a largura que as n barras da faixa cobrem com meio espaçamento de cada lado (regra da faixa, D-141).
    Sem a quantidade, a linha da faixa mais um espaçamento. None sem faixa."""
    if not f.faixa or len(f.faixa) < 3 or not f.faixa[2]:
        return None
    s = float(f.faixa[2])
    if len(f.faixa) >= 4 and f.faixa[3]:
        return int(f.faixa[3]) * s
    (x0, y0), (x1, y1) = f.faixa[0], f.faixa[1]
    return math.hypot(float(x1) - float(x0), float(y1) - float(y0)) + s


def bitola_acima(b: float, base: float) -> int:
    """Quantas bitolas da série da NBR 7480 `b` fica acima de `base` (0 = a mesma; negativo = abaixo)."""
    def _i(v):
        return min(range(len(SERIE_NBR_7480)), key=lambda k: abs(SERIE_NBR_7480[k] - v))
    return _i(b) - _i(base)


def _texto_bitola(b: float) -> str:
    return f"ø{b:g}".replace(".", ",")


def _texto_s(f) -> str:
    return f"c/{float(f.faixa[2]) * 100:.0f}" if f.faixa and len(f.faixa) >= 3 and f.faixa[2] else ""


def _barras(edificio, plantas, detalhados):
    """[(pav, face, doc, ferro, laje (dict de `lajes_3d`), papel, lado)] das barras com papel, só lajes maciças; e os
    pavimentos com alguma planta sem o registro dos papéis (gerada antes da FR.5a ou preservada pelo detalhar)."""
    from estructo.conferencia.lajes import _lajes_do_doc
    from estructo.desenho import ferro_desenho as fd
    saida, sem_papeis = [], []
    for pav in detalhados:
        for face, doc in sorted(plantas[pav.id].items()):
            papeis = (doc.aplicacao or {}).get("papeis")
            if papeis is None:
                if pav not in sem_papeis:
                    sem_papeis.append(pav)
                continue
            lajes = _lajes_do_doc(doc)
            for o in doc.objetos:
                f = getattr(o, "ferro", None)
                if f is None or fd.e_estribo(f) or o.id not in papeis:
                    continue
                laje_id, papel, lado = (list(papeis[o.id]) + ["", "", ""])[:3]
                laje = lajes.get(str(laje_id))
                if laje is None or laje.get("tipo") != "maciça":
                    continue
                saida.append((pav, face, doc, f, laje, papel, _lado_do_negativo(f, laje, lado)))
    return saida, sem_papeis


def _lado_do_negativo(f, laje: dict, lado: str) -> str:
    """O lado da laje (x0, x1, y0, y1) da viga que a barra atravessa: o gravado (negativo de borda) ou, no negativo de
    continuidade (gravado sem lado), o lado mais perto do meio do trecho reto da barra, na direção dela."""
    if lado:
        return lado
    from estructo.conferencia.lajes import _direcao
    m = _ponto(f)
    d = _direcao(f)
    if m is None or d is None:
        return ""
    k = 0 if d == "x" else 1
    a, b = (laje["x0"], laje["x1"]) if d == "x" else (laje["y0"], laje["y1"])
    return f"{d}0" if abs(m[k] - a) <= abs(m[k] - b) else f"{d}1"


def _ponto(f):
    from estructo.conferencia.lajes import _trecho_maior
    t = _trecho_maior(f)
    return ((t[0][0] + t[1][0]) / 2, (t[0][1] + t[1][1]) / 2) if t else None


def _nomes(lajes) -> str:
    return ", ".join(sorted(set(lajes)))


def _com_furo(pav, laje: dict) -> bool:
    """A laje tem furo ou uma abertura (shaft) do pavimento dentro do retângulo dela."""
    modelo = next((la for la in pav.lajes if la.id == laje["id"]), None)
    if modelo is not None and any(len(f) >= 3 for f in modelo.furos):
        return True
    for a in getattr(pav, "aberturas", ()) or ():
        if len(a.contorno) < 3:
            continue
        xs, ys = [q[0] for q in a.contorno], [q[1] for q in a.contorno]
        if min(xs) < laje["x1"] - TOL and max(xs) > laje["x0"] + TOL and min(ys) < laje["y1"] - TOL \
                and max(ys) > laje["y0"] + TOL:
            return True
    return False


def _vazios(pav) -> list[tuple[float, float, float, float]]:
    """Retângulos (x0, y0, x1, y1) dos furos das lajes e das aberturas (shafts) do pavimento."""
    polis = [f for la in pav.lajes for f in la.furos if len(f) >= 3]
    polis += [a.contorno for a in getattr(pav, "aberturas", ()) or () if len(a.contorno) >= 3]
    return [(min(q[0] for q in v), min(q[1] for q in v), max(q[0] for q in v), max(q[1] for q in v)) for v in polis]


def _cortada_por_vazio(f, vazios, folga: float = 0.10) -> bool:
    """A faixa é imposta por um furo ou abertura, não pelo agrupamento: algum vazio cruza a extensão das barras e
    encosta (até `folga` m além de meio espaçamento) num lado da faixa, ou as barras param nele (a ponta a até
    `folga` + 20 cm da borda do vazio)."""
    from estructo.conferencia.lajes import _trecho_maior
    t = _trecho_maior(f)
    if t is None or not vazios or not f.faixa or len(f.faixa) < 3:
        return False
    k = 0 if abs(t[1][0] - t[0][0]) >= abs(t[1][1] - t[0][1]) else 1      # eixo das barras
    j = 1 - k                                                             # eixo da distribuição
    a0, a1 = sorted((t[0][k], t[1][k]))
    s = float(f.faixa[2] or 0.0)
    larg = largura_da_faixa(f) or 0.0
    meio = (float(f.faixa[0][j]) + float(f.faixa[1][j])) / 2
    d0, d1 = meio - larg / 2, meio + larg / 2
    for v in vazios:
        v0, v1 = (v[0], v[2]) if k == 0 else (v[1], v[3])
        w0, w1 = (v[1], v[3]) if k == 0 else (v[0], v[2])
        cruza_barras = v1 > a0 + TOL and v0 < a1 - TOL
        na_faixa = w0 < d1 + folga and w1 > d0 - folga
        if cruza_barras and (abs(w0 - d1) <= s / 2 + folga or abs(w1 - d0) <= s / 2 + folga or na_faixa):
            return True       # o vazio limita a faixa de lado
        if na_faixa and (abs(v0 - a1) <= folga + 0.20 or abs(v1 - a0) <= folga + 0.20):
            return True       # as barras param no vazio (até a borda do furo mais o cobrimento e a ancoragem)
    return False


def _vao_livre(laje: dict, direcao_barra: str) -> float:
    """m: vão livre transversal às barras (entre as faces das vigas da outra direção)."""
    v = laje.get("vigas") or {}
    if direcao_barra == "x":
        return (laje["y1"] - laje["y0"]) - float(v.get("y0", 0.0)) / 2 - float(v.get("y1", 0.0)) / 2
    return (laje["x1"] - laje["x0"]) - float(v.get("x0", 0.0)) / 2 - float(v.get("x1", 0.0)) / 2


def conferir(projeto, edificio, plantas, detalhados) -> dict[str, ItemConferencia]:
    """Os itens FR-LAJ-09 e FR-LAJ-12 a FR-LAJ-17, por código."""
    from estructo.conferencia.lajes import SEM_PLANTA, _direcao
    from estructo.desenho import ferro_desenho as fd
    from estructo.modelo import TIPOS_LARGOS
    positivos, sobre_viga, sobre_pilar = _papeis()
    d = {
        "FR-LAJ-09": "Poço do elevador e casa de máquinas com malha superior e inferior",
        "FR-LAJ-12": "Positivo com espaçamento de 16 a 20 cm",
        "FR-LAJ-13": "Ferro complementar no máximo uma bitola acima da básica e com 200 cm ou mais",
        "FR-LAJ-14": "Faixas de distribuição com 200 cm ou mais (ou o vão livre inteiro)",
        "FR-LAJ-15": "Negativo sobre viga estreita com o comprimento mínimo (200 cm embasamento, 150 cm torre)",
        "FR-LAJ-16": "Negativo sobre pilar com ø8 ou mais",
        "FR-LAJ-17": "Positivo em área de circulação de veículos com ø6,3 ou mais",
    }
    if not detalhados:
        return {c: ItemConferencia(c, t, NAO_VERIFICAVEL, SEM_PLANTA) for c, t in d.items()}
    barras, sem_papeis = _barras(edificio, plantas, detalhados)
    if len(sem_papeis) == len(detalhados):
        return {c: ItemConferencia(c, t, NAO_VERIFICAVEL, SEM_PAPEIS) for c, t in d.items()}
    itens: dict[str, ItemConferencia] = {}

    def _ocorrencia(pav, doc, f, lajes, mensagem):
        return Ocorrencia(None, f"N{f.marca} ({doc.nome}; {_nomes(lajes)})", mensagem, pav.id, _ponto(f))

    def _por_marca(filtro):
        """{(pav, doc, marca): (ferro, [lajes])} das barras que passam no filtro (uma ocorrência por posição)."""
        grupos: dict = {}
        for pav, face, doc, f, laje, papel, lado in barras:
            if filtro(pav, face, doc, f, laje, papel, lado):
                g = grupos.setdefault((pav.id, doc.nome, f.marca), (pav, doc, f, []))
                g[3].append(laje["nome"])
        return grupos.values()

    # FR-LAJ-12 positivo s 16 a 20 cm -------------------------------------------------------------------------------
    oc, n = [], 0
    for pav, doc, f, lajes in _por_marca(lambda pav, face, doc, f, laje, papel, lado: papel in positivos
                                         and f.faixa and len(f.faixa) >= 3 and f.faixa[2]):
        n += 1
        s_min, s_max = (_criterio(projeto, edificio, pav, k)
                        for k in ("lajes_conferencia_positivo_s_min", "lajes_conferencia_positivo_s_max"))
        s = float(f.faixa[2])
        if s < s_min - TOL or s > s_max + TOL:
            oc.append(_ocorrencia(pav, doc, f, lajes, f"positivo {_texto_bitola(f.bitola)} {_texto_s(f)}, fora de "
                                                      f"{s_min * 100:.0f} a {s_max * 100:.0f} cm"))
    itens["FR-LAJ-12"] = item("FR-LAJ-12", d["FR-LAJ-12"], oc,
                              f"{n} posições de positivo" if n else "nenhum positivo de laje maciça nas plantas")

    # FR-LAJ-13 ferro complementar ------------------------------------------------------------------------------------
    oc, n, lajes_furo = [], 0, set()
    por_laje: dict = defaultdict(list)            # (pav, laje, direção) → barras do positivo
    for pav, face, doc, f, laje, papel, lado in barras:
        if papel in positivos and _com_furo(pav, laje):
            lajes_furo.add((pav.id, laje["id"]))  # as faixas cortadas pelo furo não são complementares
        elif papel in positivos:
            por_laje[(pav.id, laje["id"], _direcao(f))].append((pav, doc, f, laje))
    for lista in por_laje.values():
        armaduras: dict = defaultdict(float)      # (bitola, s, grupos) → largura total das faixas
        for _pav, _doc, f, _laje in lista:
            armaduras[(float(f.bitola), float(f.faixa[2]) if f.faixa and len(f.faixa) >= 3 else 0.0,
                       int(getattr(f, "grupos", 1) or 1))] += largura_da_faixa(f) or 0.0
        if len(armaduras) < 2:
            continue
        basica = max(armaduras, key=lambda k: (armaduras[k], -k[0]))
        for pav, doc, f, laje in lista:
            chave = (float(f.bitola), float(f.faixa[2]) if f.faixa and len(f.faixa) >= 3 else 0.0,
                     int(getattr(f, "grupos", 1) or 1))
            if chave == basica:
                continue
            n += 1
            minimo = _criterio(projeto, edificio, pav, "lajes_conferencia_faixa_minima")
            c = fd.comprimento_cm(f)
            problemas = []
            if bitola_acima(f.bitola, basica[0]) > 1:
                problemas.append(f"{_texto_bitola(f.bitola)} mais de uma bitola acima da básica "
                                 f"{_texto_bitola(basica[0])}")
            if c < minimo * 100 - 1e-6:
                problemas.append(f"{c} cm, abaixo de {minimo * 100:.0f} cm")
            if problemas:
                oc.append(_ocorrencia(pav, doc, f, [laje["nome"]], "complementar do positivo: " + "; ".join(problemas)))
    itens["FR-LAJ-13"] = item("FR-LAJ-13", d["FR-LAJ-13"], oc,
                              f"{n} faixas de complementar" if n else "nenhuma laje maciça com ferro complementar")
    if lajes_furo:
        _nota(itens["FR-LAJ-13"], f"{len(lajes_furo)} lajes com furo ou abertura conferidas à mão")

    # FR-LAJ-14 faixas de 200 cm ou mais ------------------------------------------------------------------------------
    oc, n, cortadas = [], 0, 0
    vazios = {pav.id: _vazios(pav) for pav in detalhados}
    for pav, face, doc, f, laje, papel, lado in barras:
        if papel not in positivos + sobre_viga:
            continue
        w = largura_da_faixa(f)
        if w is None:
            continue
        if _cortada_por_vazio(f, vazios[pav.id]):
            cortadas += 1
            continue
        n += 1
        minimo = _criterio(projeto, edificio, pav, "lajes_conferencia_faixa_minima")
        # positivo e negativo sobre viga: a faixa corre transversal às barras (no negativo, ao longo da viga)
        livre = _vao_livre(laje, _direcao(f) or "x")
        if w < minimo - TOL and w < livre - float(f.faixa[2]) - TOL:
            oc.append(_ocorrencia(pav, doc, f, [laje["nome"]],
                                  f"faixa de {w * 100:.0f} cm, abaixo de {minimo * 100:.0f} cm: juntar com a vizinha"))
    itens["FR-LAJ-14"] = item("FR-LAJ-14", d["FR-LAJ-14"], oc, f"{n} faixas" if n else "nenhuma faixa conferida")
    if cortadas:
        _nota(itens["FR-LAJ-14"], f"{cortadas} faixas junto de furo ou abertura conferidas à mão")

    # FR-LAJ-15 comprimento mínimo do negativo (só aviso, D-1062) -----------------------------------------------------
    oc, n = [], 0
    for pav, doc, f, lajes in _por_marca(
            lambda pav, face, doc, f, laje, papel, lado: papel in sobre_viga and lado
            and 0.0 < float((laje.get("vigas") or {}).get(lado, 0.0))
            <= _criterio(projeto, edificio, pav, "lajes_conferencia_negativo_bw_max") + TOL):
        n += 1
        base = pav.tipo in TIPOS_LARGOS
        minimo = _criterio(projeto, edificio, pav, "lajes_conferencia_negativo_embasamento" if base
                           else "lajes_conferencia_negativo_torre")
        c = fd.comprimento_cm(f)
        if c < minimo * 100 - 1e-6:
            oc.append(_ocorrencia(pav, doc, f, lajes, f"negativo de {c} cm, abaixo de {minimo * 100:.0f} cm "
                                                      f"({'embasamento' if base else 'torre'}); só aviso (D-1062)"))
    itens["FR-LAJ-15"] = item("FR-LAJ-15", d["FR-LAJ-15"], oc,
                              f"{n} posições de negativo sobre viga estreita" if n
                              else "nenhum negativo sobre viga estreita")

    # FR-LAJ-16 negativo sobre pilar com ø8 ou mais -------------------------------------------------------------------
    oc, n = [], 0
    for pav, doc, f, lajes in _por_marca(lambda pav, face, doc, f, laje, papel, lado: papel == sobre_pilar):
        n += 1
        minimo = _criterio(projeto, edificio, pav, "lajes_conferencia_pilar_bitola_minima")
        if float(f.bitola) < minimo - 1e-9:
            oc.append(_ocorrencia(pav, doc, f, lajes, f"negativo sobre pilar de {_texto_bitola(f.bitola)}, abaixo de "
                                                      f"{_texto_bitola(minimo)}"))
    itens["FR-LAJ-16"] = item("FR-LAJ-16", d["FR-LAJ-16"], oc,
                              f"{n} posições de negativo sobre pilar" if n else "nenhum negativo sobre pilar")

    # FR-LAJ-17 garagem com ø6,3 ou mais ------------------------------------------------------------------------------
    def _garagem(pav) -> bool:
        return pav.tipo in GARAGEM or getattr(edificio, "uso", "") == USO_GARAGEM

    oc, n = [], 0
    for pav, doc, f, lajes in _por_marca(lambda pav, face, doc, f, laje, papel, lado: papel in positivos
                                         and _garagem(pav)):
        n += 1
        minimo = _criterio(projeto, edificio, pav, "lajes_conferencia_garagem_bitola_minima")
        if float(f.bitola) < minimo - 1e-9:
            oc.append(_ocorrencia(pav, doc, f, lajes, f"positivo de {_texto_bitola(f.bitola)} em área de veículos, "
                                                      f"abaixo de {_texto_bitola(minimo)}"))
    itens["FR-LAJ-17"] = item("FR-LAJ-17", d["FR-LAJ-17"], oc,
                              f"{n} posições de positivo em garagem" if n
                              else "nenhuma laje maciça de garagem detalhada")

    # FR-LAJ-09 casa de máquinas com malha dupla ----------------------------------------------------------------------
    maquinas = [p for p in detalhados if p.tipo == CASA_DE_MAQUINAS and p not in sem_papeis]
    poco = "o poço do elevador não é elemento do modelo: conferir à mão"
    if not maquinas:
        itens["FR-LAJ-09"] = ItemConferencia("FR-LAJ-09", d["FR-LAJ-09"], NAO_VERIFICAVEL,
                                             f"nenhuma casa de máquinas detalhada; {poco}")
    else:
        from estructo.conferencia.lajes import INFERIOR, SUPERIOR, _lajes_do_doc
        oc, n = [], 0
        for pav in maquinas:
            minimo = _criterio(projeto, edificio, pav, "lajes_conferencia_casa_maquinas_as")
            lajes = {}
            for doc in plantas[pav.id].values():
                lajes.update({k: v for k, v in _lajes_do_doc(doc).items() if v.get("tipo") == "maciça"})
            for lid, laje in lajes.items():
                n += 1
                faltas = []
                for face, nome_face in ((INFERIOR, "embaixo"), (SUPERIOR, "em cima")):
                    for direcao in ("x", "y"):
                        vao = (laje["x1"] - laje["x0"]) if direcao == "x" else (laje["y1"] - laje["y0"])
                        # barras corridas de face a face com a área mínima, somando a largura das faixas: têm de
                        # cobrir 80 % do vão livre transversal (uma faixa estreita não arma a laje inteira)
                        largura = sum(largura_da_faixa(f) or 0.0 for (p_, fc, _d, f, la, _pa, _l) in barras
                                      if p_.id == pav.id and fc == face and la["id"] == lid
                                      and _direcao(f) == direcao and _cobre(f, direcao, vao)
                                      and (area_por_metro(f) or 0.0) >= minimo - 1e-6)
                        if largura < 0.8 * _vao_livre(laje, direcao) - TOL:
                            faltas.append(f"{nome_face} em {direcao}")
                if faltas:
                    modelo = next((la for la in pav.lajes if la.id == lid), None)
                    xs = (laje["x0"] + laje["x1"]) / 2
                    ys = (laje["y0"] + laje["y1"]) / 2
                    oc.append(Ocorrencia(modelo.id if modelo else None, f"{laje['nome']} ({pav.nome})",
                                         f"casa de máquinas sem malha de {minimo:.2f} cm²/m ".replace(".", ",")
                                         + "de face a face: " + ", ".join(faltas), pav.id, (xs, ys)))
        resumo = f"{n} laje{'s' if n > 1 else ''} de casa de máquinas com malha dupla; {poco}"
        itens["FR-LAJ-09"] = item("FR-LAJ-09", d["FR-LAJ-09"], oc, resumo)
    if sem_papeis:
        nomes = ", ".join(p.nome for p in sem_papeis)
        for it in itens.values():
            if it.situacao != NAO_VERIFICAVEL or it.codigo == "FR-LAJ-09":
                _nota(it, f"pavimentos com planta sem o papel das barras, não conferidos (gerar de novo): {nomes}")
    return itens


def _nota(it: ItemConferencia, texto: str) -> None:
    """Acrescenta `texto` à observação do item (no ALERTA a observação começa vazia)."""
    it.observacao = f"{it.observacao}; {texto}" if it.observacao else texto


def _cobre(f, direcao: str, vao: float) -> bool:
    """A barra atravessa a laje na `direcao` (o trecho reto mais longo cobre ao menos 80 % do vão entre eixos):
    malha corrida de face a face, não negativo de borda."""
    from estructo.conferencia.lajes import _trecho_maior
    t = _trecho_maior(f)
    if t is None:
        return False
    k = 0 if direcao == "x" else 1
    return abs(t[1][k] - t[0][k]) >= 0.8 * vao
