"""MET.29: as ligações dimensionadas do projeto no 3D da estrutura («Importar ligações»). Sem Qt.

Cada lugar da ligação vira uma macro de `ligacoes_modelo` com as medidas que a calculadora verificou; a que já existe nas mesmas peças se refaz
com elas. O que a macro não consegue repetir igual não entra, e o motivo volta para a tela: o 3D nunca mostra outro detalhe no lugar do calculado.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.aco import ancoragem as anc
from estructo.aco import base_pilar as bp
from estructo.aco import ligacao_canto as ct
from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacao_portico as po
from estructo.aco import ligacao_reforcos as rf
from estructo.aco import ligacoes as lig
from estructo.aco.fabricacao import PARAFUSOS
from estructo.aco.ligacao_mef import LigacaoInvalida as EntradaInvalida
from estructo.aco.ligacao_mef import pontas_do_parafuso
from estructo.aplicacoes import bases_vizinhas as bv
from estructo.aplicacoes import concreto_da_base as cb
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.aplicacoes import nos_na_base as nb
from estructo.aplicacoes.ligacoes_do_portico import MESMO_ANGULO, MESMO_NIVEL, MESMO_PAINEL, NO_MESMO_PONTO, Lugar, Medida, aco_do_perfil, espelhadas, espelho_do_grupo, na_calculadora, na_ligacao, opostas, topo_da_ponta
from estructo.aplicacoes.ligacoes_do_portico import lugares as ler_lugares
from estructo.geometria import ligacoes_assento as la
from estructo.geometria import ligacoes_portico as gp
from estructo.geometria import medidas_redondas
from estructo.modelo import ligacoes_iguais as lgi
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf

MACRO = {lt.TOPO: lgm.TOPO, lt.SOLDADA: lgm.VIGA_SOLDADA, lt.CHAPA_SIMPLES: lgm.SIMPLES, lt.CANTONEIRAS: lgm.CANTONEIRAS, lt.EMENDA_TOPO: lgm.EMENDA_TOPO,
         lt.EMENDA_TALAS: lgm.TALAS, lt.BASE: lgm.BASE, lt.TRELICA: lgm.NO, lt.JOELHO: lgm.JOELHO, lt.CUMEEIRA: lgm.CUMEEIRA, lt.ASSENTO: lgm.ASSENTO,
         lt.CANTO: lgm.TOPO}             # no canto da treliça vai junto a chapa de nó (`da_chapa_de_no`)
CHUMBADOR = {anc.NBR8800: ps.COM_PLACA, anc.GANCHO: ps.GANCHO, anc.PARABOLT: ps.PARABOLT, anc.QUIMICO: ps.QUIMICO}
ACO_DO_CHUMBADOR = {"CA-50 nervurado": "CA-50"}
NOME_DO_NO = {lgp.MESA: "viga na mesa do pilar", lgp.ALMA: "viga na alma do pilar", lgp.VIGA: "viga em viga", lgp.BASE: "base de pilar", lgp.EMENDA: "emenda",
              lgp.TRELICA: "nó de treliça", lgp.CANTO: "canto de treliça", lgp.JOELHO: "joelho de pórtico", lgp.CUMEEIRA: "cumeeira"}
DAS_NERVURAS = {rf.NAS_MESAS: lgm.NAS_MESAS, rf.NA_ALMA: lgm.NA_ALMA, rf.NAS_DUAS: lgm.NAS_DUAS, rf.TRAVESSAS: lgm.TRAVESSAS}
RAIZ2 = 2 ** 0.5
FW_DO_3D = lig.ELETRODOS["E70"]
MM = 0.05                        # mm: diferença que não é diferença
MOSTRA = 6                       # nomes por extenso em cada situação do aviso da Central
MESMA_BITOLA = 0.06              # mm: 16 mm não é 5/8"
MESMA_CANTONEIRA = 0.25          # mm: a de 1/4" se calcula com 6,3 mm e a de 5/16", com 8 mm

SEM_CHAVE = "?"                  # não se sabe a chave do pórtico: a ligação com esforços lidos dele não conta como em dia

A_DIMENSIONAR, NAO_ATENDE, DESATUALIZADA, PRONTA, NO_3D = "A dimensionar", "Não atende", "Desatualizada", "Pronta para importar", "No 3D"
NAO_VERIFICADA = "Não verificada"


class NaoVaiAo3D(ValueError):
    """O que a macro não repete igual ao calculado."""


# --- da calculadora à macro ---------------------------------------------------------------------------------------------
def parametros(p: lt.Parametros) -> dict:
    """Os parâmetros da macro para o detalhe calculado; `NaoVaiAo3D` com o motivo."""
    if p.tipo not in MACRO:
        raise NaoVaiAo3D(f"«{lt.TIPOS.get(p.tipo, p.tipo)}» ainda não tem macro no 3D")
    if p.livres or p.cortes:
        raise NaoVaiAo3D("a ligação tem enrijecedores ou cortes livres, e a macro do 3D ainda não os repete")
    if p.contra is not None or p.outra is not None and p.outra.contra is not None:
        raise NaoVaiAo3D("a ligação tem chapa de contraventamento, e a macro do 3D ainda não a repete")
    if p.reforco_pilar > 0:
        raise NaoVaiAo3D("a ligação tem chapa de reforço na alma do pilar, e a macro do 3D ainda não a repete")
    if p.outra is not None and p.tipo == lt.JOELHO and p.portico.diagonal > 0:
        raise NaoVaiAo3D("com o mesmo detalhe nos dois lados do pilar, a diagonal do painel não vai ao 3D, que tem uma só: tire-a")
    if p.outra is not None and parametros(replace(p, outra=None)) != parametros(lt.da_outra(p)):
        raise NaoVaiAo3D("os detalhes dos dois lados do apoio são diferentes, e a ligação do projeto tem um só")
    if (p.tipo != lt.SOLDADA or p.enrijecedores > 0) and p.aco_chapa.nome not in lgm.ACOS:
        raise NaoVaiAo3D(f"o aço {p.aco_chapa.nome} não está entre os das chapas do 3D")
    if _por_atrito(p):
        raise NaoVaiAo3D("o parafuso por atrito, com protensão, ainda não se distingue do normal no 3D")
    if p.fw > FW_DO_3D and (p.tipo != lt.CANTONEIRAS or p.solda_na_viga or p.solda_no_apoio):         # as parafusadas não têm solda nenhuma
        raise NaoVaiAo3D("a solda do 3D é E70, e o cálculo usou eletrodo mais forte")
    if p.eletrodo:
        raise NaoVaiAo3D(f"a solda do 3D é E70, e o cálculo usou {p.eletrodo}")
    v = _nos_limites(MACRO[p.tipo], _DO_TIPO[p.tipo](p))
    if p.tipo == lt.TRELICA and p.passo_chapa:
        v["cantos"] = medidas_redondas.escrever_cantos(lt.cantos_da_chapa(p), v)
    return v


def da_chapa_de_no(p: lt.Parametros) -> dict:
    """AS.4t: os da macro da chapa de nó, a segunda do canto da treliça."""
    return _nos_limites(lgm.NO, _chapa_de_no(ct._no(p), ct.comeco_das_barras(p)))  # noqa: SLF001


def _nos_limites(tipo: str, v: dict) -> dict:
    """Os parâmetros completos; o que a macro não aceita recusa aqui, com o motivo, e não calado na importação."""
    try:
        return lgm.conferir(tipo, v)
    except lgm.LigacaoInvalida as erro:
        raise NaoVaiAo3D(f"no 3D, {erro}") from None


def _por_atrito(p: lt.Parametros) -> bool:
    cant = p.tipo == lt.CANTONEIRAS
    return p.tipo not in (lt.SOLDADA, lt.BASE) and (p.furos.atrito > 0 and not (cant and p.solda_na_viga) or
                                                    bool(p.furos_mesa.posicoes) and p.furos_mesa.atrito > 0 and not (cant and p.solda_no_apoio))


def dos_lados(x: lgp.LigacaoDeProjeto) -> tuple[dict, dict]:
    """Os parâmetros da macro de cada lado do apoio (`LugarDaLigacao.lado`); iguais quando o detalhe é um só."""
    p = gd.ler(x.entrada)
    if p.tipo == lt.CANTO:
        da_chapa_de_no(p)                            # o que não vai ao 3D também se acusa aqui
    if not x.dois_detalhes:
        v = parametros(p)
        return v, v
    return parametros(replace(p, outra=None)), parametros(lt.da_outra(p))


def _diametro(d: float) -> str:
    nome = next((n for n, (x, _f, _r) in PARAFUSOS.items() if abs(x - d) < MESMA_BITOLA), "")
    if not nome:
        texto = f"M{d:g}" if d == int(d) else f"{d:g} mm".replace(".", ",")
        raise NaoVaiAo3D(f"o diâmetro {texto} não está na série em polegadas do 3D")
    return nome


def _classe(f: lt.Furacao) -> str:
    if f.classe not in lgm.CLASSES:
        raise NaoVaiAo3D(f"o parafuso {f.classe} não está entre os do 3D")
    return f.classe


def _em_grade(posicoes, o_que: str) -> tuple[list[float], list[float]]:
    a, b = (sorted({round(q[k], 3) for q in posicoes}) for k in (0, 1))
    if len(posicoes) != len(a) * len(b):
        raise NaoVaiAo3D(f"{o_que} não formam linhas e colunas completas")
    return a, b


def _passo(v: list[float], o_que: str) -> float | None:
    """O espaçamento igual entre as linhas; None com uma só."""
    vaos = [b - a for a, b in zip(v, v[1:])]
    if vaos and max(vaos) - min(vaos) > MM:
        raise NaoVaiAo3D(f"{o_que} têm espaçamentos diferentes, e a macro só tem um")
    return round(vaos[0], 3) if vaos else None


def _vaos(z: list[float]) -> str:
    """De cima para baixo."""
    return "; ".join(f"{b - a:g}".replace(".", ",") for a, b in reversed(list(zip(z, z[1:]))))


def _perna(*gargantas: float) -> float:
    """A macro tem uma perna só: vale a maior (D-3263)."""
    return round(max(gargantas) * RAIZ2, 1)


def _mesas_do_apoio(p: lt.Parametros) -> float:
    """m, a largura da mesa mais larga."""
    return max([p.pilar.secao.b, *(m[0] for m in p.pilar.secao.mesas)])


def _enrijecer(p: lt.Parametros) -> dict:
    return {"enrijecer": p.enrijecedores > 0, "atras": p.enrijecedores > 0 and p.apoio == lt.ALMA, "t_enrijecedor": p.enrijecedores or None,
            **({"chanfro_enrijecedor": p.chanfro} if p.enrijecedores > 0 else {})}


def _na_chapa_de_topo(p: lt.Parametros) -> dict:
    s = p.viga.secao
    ys, zs = _em_grade(p.furos.posicoes, "os parafusos")
    if len(ys) != 2 or abs(ys[0] + ys[1]) > MM:
        raise NaoVaiAo3D("a chapa de topo do 3D pede duas colunas de parafusos, uma de cada lado da alma")
    # na altura variável, o topo da viga é o da seção em que ela encosta na chapa; na emenda, o da mais alta das duas
    topo = 1000 * max(q.faces(p.t_chapa / 1000)[1] for q in ((p.viga.cunha, lt.cunha_de_la(p)) if p.tipo == lt.EMENDA_TOPO else (p.viga.cunha,)))
    return {"espessura": p.t_chapa, "largura": round(1000 * lt.na_chapa(s)[1] + 2 * p.sobra_lat, 3), "sobra_cima": p.sobra_sup, "sobra_baixo": p.sobra_inf,
            "aco": p.aco_chapa.nome, "linhas": len(zs), "colunas": "2", "borda": round(topo + p.sobra_sup - zs[-1], 3), "passos": _vaos(zs),
            "gabarito": round(ys[1] - ys[0], 3), "diametro": _diametro(p.furos.d), "classe": _classe(p.furos), "lados": ps.CONTORNO,
            "perna": _perna(p.solda_mesa, p.solda_alma)}


def _topo(p: lt.Parametros) -> dict:
    if p.na_viga is not None:
        raise NaoVaiAo3D("a chapa de topo do 3D ainda não tem as chapas de compensação nem a chapa frontal com nervura")
    if p.apoio != lt.VIGA:
        return {**_na_chapa_de_topo(p), **_enrijecer(p)}
    v = {**_na_chapa_de_topo(p), **_recortes(p)}
    if p.reforco > 0:
        v.update(reforcar=True, t_reforco=p.reforco, reforco_comprimento=p.reforco_comprimento, perna_reforco=_perna(p.solda_alma))
    return {**v, "perna": _perna(p.solda_alma)} if p.recorte_cima and p.recorte_baixo else v              # sem mesas, só a alma se solda


def _soldada(p: lt.Parametros) -> dict:
    return {"lados": ps.CONTORNO, "perna": _perna(p.solda_mesa, p.solda_alma), "aco": p.aco_chapa.nome if p.aco_chapa.nome in lgm.ACOS else lgm.ACOS[0],
            **_enrijecer(p)}


def _recortes(p: lt.Parametros) -> dict:
    return {"recorte_cima": p.recorte_cima, "recorte_baixo": p.recorte_baixo, "recorte_comprimento": p.recorte_comprimento,
            "recorte_raio": p.recorte_raio} if p.apoio == lt.VIGA else {}


def _simples(p: lt.Parametros) -> dict:
    xs, zs = _em_grade(p.furos.posicoes, "os parafusos")
    passo = _passo(xs, "as colunas de parafusos")
    na_alma = p.apoio == lt.ALMA
    ate_a_viga = p.folga + (500 * (_mesas_do_apoio(p) - p.pilar.secao.tw) if rf.passa_das_mesas(p) else 0.0)          # a viga para antes das mesas do apoio
    q = rf.de(p)
    no_apoio = {"de_mesa_a_mesa": q.mesa_a_mesa, "atras": q.atras > 0, "travas": q.travas > 0, "t_reforco": q.atras or q.travas or None,
                "perna_reforco": _perna(q.solda) if q.atras > 0 or q.travas > 0 else None}
    return {**_recortes(p), **no_apoio, "dentro": na_alma and p.dentro, "espessura": p.t_chapa, "largura": p.largura_chapa, "altura": p.altura_chapa, "lado": lgm.UM_LADO, "folga": p.folga, "aco": p.aco_chapa.nome,
            "do_topo": round(500 * p.viga.secao.h - p.altura_chapa / 2 - p.chapa_z, 3), "linhas": len(zs), "colunas": len(xs), "passos": _vaos(zs),
            "passo_colunas": passo, "borda": round(p.chapa_z + p.altura_chapa / 2 - zs[-1], 3), "borda_h": round(xs[0] - ate_a_viga, 3),
            "diametro": _diametro(p.furos.d), "classe": _classe(p.furos), "lados": ps.DOIS_LADOS, "perna": _perna(p.solda_alma)}


def _cantoneiras(p: lt.Parametros) -> dict:
    """MET.28d: as abas parafusadas, com os furos na mesma altura e do mesmo parafuso. MET.28e: a soldada na viga leva o cordão em volta; a do apoio, só na ponta."""
    perfil = next((n for n in lgm.CANTONEIRAS_DO_CATALOGO if max(abs((q := pf.perfil(n)).b - p.largura_chapa), abs(q.tw - p.t_chapa)) < MESMA_CANTONEIRA), "")
    if not perfil:
        raise NaoVaiAo3D(f"a cantoneira de {p.largura_chapa:g} × {p.t_chapa:g} mm não está no catálogo".replace(".", ","))
    alto = p.chapa_z + p.altura_chapa / 2
    v = {**_recortes(p), "perfil": perfil, "altura": p.altura_chapa, "lado": lgm.DOIS_LADOS, "do_topo": round(500 * p.viga.secao.h - alto, 3), "folga": p.folga,
         "aco": p.aco_chapa.nome, "na_viga": lgm.SOLDADA if p.solda_na_viga else lgm.PARAFUSADA, "no_apoio": lgm.SOLDADA if p.solda_no_apoio else lgm.PARAFUSADA}
    if p.solda_na_viga or p.solda_no_apoio:
        v.update(perna=_perna(p.solda_alma), lados=ps.CONTORNO, lados_no_apoio=ps.UM_LADO)
    alturas = []
    if not p.solda_na_viga:
        xs, zs = _em_grade(p.furos.posicoes, "os parafusos da viga")
        alturas.append(zs)
        v["furo_na_viga"] = xs[0]
    if not p.solda_no_apoio:
        ys, zs = _em_grade(p.furos_mesa.posicoes, "os parafusos do apoio")
        alturas.append(zs)
        v["entre_colunas"] = round(ys[-1] - ys[0], 3)
    if not p.solda_na_viga and len(xs) != 1 or not p.solda_no_apoio and (len(ys) != 2 or abs(ys[0] + ys[1]) > MM):
        raise NaoVaiAo3D("as cantoneiras do 3D pedem uma coluna de parafusos na viga e uma de cada lado dela no apoio")
    if len(alturas) == 2 and (len(alturas[0]) != len(alturas[1]) or any(abs(a - b) > MM for a, b in zip(*alturas))):
        raise NaoVaiAo3D("os parafusos das duas abas estão em alturas diferentes, e a macro tem uma só")
    if len(alturas) == 2 and (p.furos.d, p.furos.classe) != (p.furos_mesa.d, p.furos_mesa.classe):
        raise NaoVaiAo3D("os parafusos da viga e do apoio são diferentes, e a macro só tem um")
    if alturas:
        f = p.furos if not p.solda_na_viga else p.furos_mesa
        v.update(linhas=len(zs), passos=_vaos(zs), borda=round(alto - zs[-1], 3), diametro=_diametro(f.d), classe=_classe(f))
    return v


def _talas(p: lt.Parametros) -> dict:
    """As talas do 3D têm um espaçamento e uma distância à borda para todos os furos."""
    if not p.furos_mesa.posicoes and not p.furos.posicoes:
        raise NaoVaiAo3D("a emenda não tem parafusos")
    v = {"folga": p.folga, "aco": p.aco_chapa.nome, "talas": lgm.MESAS_E_ALMA if p.furos_mesa.posicoes and p.furos.posicoes else
         lgm.SO_MESAS if p.furos_mesa.posicoes else lgm.SO_ALMA}
    bordas, passos, furos = [], [], []
    if p.furos_mesa.posicoes:
        xs, ys = _em_grade(p.furos_mesa.posicoes, "os parafusos das mesas")
        if len(ys) != 2 or abs(ys[0] + ys[1]) > MM:
            raise NaoVaiAo3D("as talas das mesas do 3D pedem duas colunas de parafusos, uma de cada lado da alma")
        v.update(t_mesa=p.t_tala, largura=round(1000 * p.viga.secao.b, 3), na_mesa=len(xs), gabarito=round(ys[1] - ys[0], 3), internas=False)
        bordas.append(xs[0])
        passos.append(_passo(xs, "as filas das mesas"))
        furos.append(p.furos_mesa)
    if p.furos.posicoes:
        xs, zs = _em_grade(p.furos.posicoes, "os parafusos da alma")
        if abs(zs[0] + zs[-1]) > MM:
            raise NaoVaiAo3D("os parafusos da alma não estão centrados na altura do perfil")
        v.update(t_alma=p.t_chapa, altura=p.altura_chapa, linhas=len(zs), colunas=len(xs))
        bordas.append(xs[0])
        passos += [_passo(xs, "as colunas da alma"), _passo(zs, "as linhas da alma")]
        furos.append(p.furos)
    passos = [x for x in passos if x is not None]
    if max(bordas) - min(bordas) > MM or passos and max(passos) - min(passos) > MM:
        raise NaoVaiAo3D("os parafusos das mesas e da alma têm espaçamentos ou distâncias à ponta diferentes, e a macro só tem um de cada")
    if len({(f.d, f.classe) for f in furos}) > 1:
        raise NaoVaiAo3D("os parafusos das mesas e da alma são diferentes, e a macro só tem um")
    if bordas[0] < 1.75 * furos[0].d - 1.0:          # a tala calculada vai 1,75 d além do último furo; a do 3D, a distância à ponta
        raise NaoVaiAo3D(f"no 3D a tala acaba a {bordas[0]:.0f} mm do último furo, menos que os {1.75 * furos[0].d:.0f} mm do cálculo: afaste os furos da ponta da viga")
    return {**v, "borda": bordas[0], "passo": passos[0] if passos else 75.0, "diametro": _diametro(furos[0].d), "classe": _classe(furos[0])}


def _base(p: lt.Parametros) -> dict:
    a = p.ancoragem
    tipo = a.tipo if a is not None else anc.NBR8800
    xs, ys = _em_grade(p.furos.posicoes, "os chumbadores")
    if abs(xs[0] + xs[-1]) > MM or abs(ys[0] + ys[-1]) > MM:
        raise NaoVaiAo3D("os chumbadores não estão centrados no pilar")
    if len(xs) > 2 and len(ys) > 2:
        raise NaoVaiAo3D("o 3D só põe chumbadores no contorno da placa, e esta base tem um no meio")
    passo_x, passo_y = _passo(ys, "as filas de chumbadores na direção das mesas"), _passo(xs, "as filas de chumbadores na direção da alma")
    aco = a.aco.nome if a is not None else p.furos.classe
    classe = lgm.DO_CATALOGO if tipo == anc.PARABOLT and aco not in lgm.CLASSES_DE_CHUMBADOR else ACO_DO_CHUMBADOR.get(aco, aco)
    if classe not in lgm.CLASSES_DE_CHUMBADOR:
        raise NaoVaiAo3D(f"o chumbador de aço {aco} não está entre os do 3D")
    return {"espessura": p.t_chapa, "largura": p.placa_y, "comprimento": p.placa_x, "aco": p.aco_chapa.nome, "chumbador": CHUMBADOR[tipo],
            "diametro": _diametro(p.furos.d), "classe": classe, "embutimento": p.embutimento, "na_largura": len(ys), "no_comprimento": len(xs),
            "borda": round(min(p.placa_x / 2 - xs[-1], p.placa_y / 2 - ys[-1]), 3), "passo_x": passo_x, "passo_y": passo_y, "graute": p.argamassa,
            "perna": _perna(p.solda_mesa, p.solda_alma), "lados": ps.CONTORNO, **_na_placa(p)}


def _na_placa(p: lt.Parametros) -> dict:
    """MET.38e: as nervuras ou travessas e a barra de cisalhamento, com as medidas da conta."""
    q, v = rf.de(p), {}
    if q.nervuras:
        v.update(nervuras=DAS_NERVURAS[q.nervuras], h_nervura=q.h_nervura, t_nervura=q.t_nervura, perna_reforco=_perna(q.solda))
    if p.cortante == bp.CHAVE:
        v.update(barra=lgm.EM_CRUZ if p.chave_cruz else lgm.EM_CHAPA, b_barra=p.chave_largura, h_barra=p.chave_altura, t_barra=p.chave_t)
    return v


def _trelica(p: lt.Parametros) -> dict:
    """A chapa vai até a borda das barras e se solda no comprimento calculado; cada barra começa onde a conta a pôs (MET.29h)."""
    if abs(p.no_x - (500 * p.pilar.secao.h if lt.banzo_parafusado(p) else 1000 * lt._face(p))) > 1000 * NO_MESMO_PONTO:
        raise NaoVaiAo3D("no 3D as linhas das barras se encontram no eixo do apoio, e o cálculo pôs o nó fora dele")
    return _chapa_de_no(p, lt.comeco_das_barras(p))


def _chapa_de_no(p: lt.Parametros, recuos) -> dict:
    banzo = lt.banzo_parafusado(p)
    outra = lt.a_outra_metade(p)
    if any(d.n > 30 for d in p.diagonais) or banzo and p.n_banzo > 30:
        raise NaoVaiAo3D("o 3D vai até 30 parafusos por fila")

    def furos(s, gabarito) -> float:
        if gabarito is not None:
            return gabarito
        x = lt.filas_da_barra(s, None)
        return 1000 * (s.yg - x[0] if s.forma == "L" else x[-1] - x[0])
    uma = lambda v: "; ".join(f"{round(x, 3):g}".replace(".", ",") for x in v)  # noqa: E731
    comum = {"espessura": p.t_chapa, "forma": lgm.ENVOLVE, "pe": p.altura_chapa, "folga": p.folga, "aco": p.aco_chapa.nome, "eixo": lgm.PELO_CG,
             "recuos": uma(recuos), "lados": ps.DOIS_LADOS, "perna": _perna(p.solda_alma), "medidas": p.passo_chapa or None}
    if lt.com_tubos(p):
        com_furos = any(d.barra.secao.forma not in lt.TUBOS for d in p.diagonais)
        comum.update(prender=lgm.NO_BANZO_DUPLO if banzo or com_furos else lgm.SOLDADA, cobre=p.cobre)
        if not banzo and not com_furos:
            return comum
    if not lt.com_tubos(p) or outra is not None or not banzo:             # com a alma em tubo, os números só valem para o banzo que chega como barra
        comum.setdefault("prender", lgm.PARAFUSADA)
        comum.update(quantidade=min(12, *(d.n for d in p.diagonais)), quantidades=uma(d.n for d in p.diagonais),
                     gabaritos=uma(furos(d.barra.secao, d.gabarito) for d in p.diagonais))
    return {**comum, "passo": p.entre_furos, "borda": p.ponta, "diametro": _diametro(p.furos.d), "classe": _classe(p.furos),
            **({"n_banzo": p.n_banzo, "gabarito_banzo": furos(p.pilar.secao, p.gabarito_banzo)} if banzo else {})}


def _canto(p: lt.Parametros) -> dict:
    """A chapa de topo do canto: as sobras se medem das faces do banzo, que chegam inclinadas a ela."""
    zs = [z for _y, z in p.furos.posicoes]
    cima = 1000 * po.limites_da_chapa(p, po.barra_na_chapa(p))[1]
    return {**_na_chapa_de_topo(p), "borda": round(cima - max(zs), 3), **_enrijecer(p)}


def _portico(p: lt.Parametros) -> dict:
    """O joelho e a cumeeira (AS.4i). Os ângulos, as alturas e os cones são os do modelo: quem os compara é `No.confere`."""
    q, joelho = p.portico, p.tipo == lt.JOELHO
    if q.misula == po.CORTADA:
        raise NaoVaiAo3D("a mísula do 3D é de chapas soldadas, e a calculada é cortada de um perfil")
    chapas = {po.VERTICAL: lgm.EM_PE, po.HORIZONTAL: lgm.DEITADA, po.DIAGONAL: lgm.NO_CANTO} if joelho else {po.VERTICAL: lgm.A_PRUMO, po.DIAGONAL: lgm.NA_BISSETRIZ}
    v = {"posicao_chapa": chapas[q.chapa], "uniao": lgm.PARAFUSADA if q.parafusada else lgm.SOLDADA, "espessura": p.t_chapa, "sobra_lado": p.sobra_lat,
         "aco": p.aco_chapa.nome, "misula": lgm.SEM_MISULA, "perna_mesa": _perna(p.solda_mesa), "perna": _perna(p.solda_alma)}
    if q.misula == po.SOLDADA:
        v.update(misula={x: k for k, x in gp.LADOS.items()}[q.misula_lado], misula_h=q.misula_h, misula_l=q.misula_l, misula_b=q.misula_b, misula_tf=q.misula_tf,
                 misula_tw=q.misula_tw, enrijecer_viga=q.enrijecedor_viga > 0, t_enrijecer_viga=q.enrijecedor_viga or None)
    if q.parafusada:
        ys, zs = _em_grade(p.furos.posicoes, "os parafusos")
        if len(ys) != 2 or abs(ys[0] + ys[1]) > MM:
            raise NaoVaiAo3D("a chapa do 3D pede duas colunas de parafusos, uma de cada lado da alma")
        cima = 1000 * po.limites_da_chapa(p, *gp.chegam(p))[1]
        v.update(sobra_cima=p.sobra_sup, sobra_baixo=p.sobra_inf, nervura=q.nervura > 0, t_nervura=q.nervura or None, linhas=len(zs), borda=round(cima - zs[-1], 3),
                 passos=_vaos(zs), gabarito=round(ys[1] - ys[0], 3), diametro=_diametro(p.furos.d), classe=_classe(p.furos))
    if joelho and q.chapa != po.DIAGONAL:
        if q.diagonal > 0 and not p.enrijecedores:
            raise NaoVaiAo3D("a diagonal do 3D apoia-se nos enrijecedores, e o cálculo está sem eles")
        v.update(fim={x: k for k, x in gp.FINS.items()}[q.fim], sobra_pilar=q.sobra_pilar if q.fim == po.RETO else None, tampa=q.tampa > 0, t_tampa=q.tampa or None,
                 enrijecer=p.enrijecedores > 0, t_enrijecedor=p.enrijecedores or None, diagonal=q.diagonal > 0, t_diagonal=q.diagonal or None)
    return v


def _assento(p: lt.Parametros) -> dict:
    """MET.14k3: as medidas saem pela tabela da macro, e no fim se monta a ligação dos dois jeitos para ver se é a mesma."""
    q = p.assento
    xs, ys = _em_grade(p.furos.posicoes, "os parafusos da viga no assento")
    if len(ys) != 2 or abs(ys[0] + ys[1]) > MM:
        raise NaoVaiAo3D("o assento do 3D pede duas colunas de parafusos, uma de cada lado da alma")
    para_fora = lambda z: "; ".join(f"{b - a:g}".replace(".", ",") for a, b in zip(z, z[1:]))  # noqa: E731
    v = {**lgm.padroes(lgm.ASSENTO), "como": _da_calculadora(la.COMO, q.como), "prender": lgm.SOLDADA if q.soldada else lgm.PARAFUSADA, "nervuras": str(q.nervuras),
         "mesa_baixo": q.mesa_baixo > 0, "nas_mesas": q.nas_mesas and p.apoio == lt.ALMA, "aco": p.aco_chapa.nome, "trava": _da_calculadora(la.TRAVAS, q.trava),
         "enrijecer_viga": q.enrijecedor > 0, "enrijecer": p.enrijecedores > 0, "linhas": len(xs), "borda": xs[0], "passos": para_fora(xs), "gabarito": round(ys[1] - ys[0], 3),
         "diametro": _diametro(p.furos.d), "classe": _classe(p.furos), "perna_mesa": _perna(p.solda_mesa), "perna": _perna(p.solda_alma)}
    if p.furos_mesa.posicoes and "linhas_no_pilar" in lgm.valendo(lgm.ASSENTO, v):
        ys, zs = _em_grade(p.furos_mesa.posicoes, "os parafusos no pilar")
        v.update(linhas_no_pilar=len(zs), furo_no_pilar=zs[0], passos_no_pilar=para_fora(zs), gabarito_no_pilar=round(ys[-1] - ys[0], 3))
    vale = lgm.valendo(lgm.ASSENTO, v)
    v.update({chave: round(getattr(p if dono == "p" else q, campo), 3) for chave, dono, campo in la.MEDIDAS[lgm.ASSENTO] if chave in vale})
    if difere := la.difere(p, v, la.Encontro(p.viga.secao.nome, p.pilar.secao.nome, p.apoio, q.inclinacao)):
        raise NaoVaiAo3D(difere)
    return v


def _da_calculadora(tabela: dict, valor):
    return next(k for k, x in tabela.items() if x == valor)


_DO_TIPO = {lt.JOELHO: _portico, lt.CUMEEIRA: _portico, lt.TOPO: _topo, lt.SOLDADA: _soldada, lt.CHAPA_SIMPLES: _simples, lt.CANTONEIRAS: _cantoneiras,
            lt.EMENDA_TOPO: _na_chapa_de_topo, lt.EMENDA_TALAS: _talas, lt.BASE: _base, lt.TRELICA: _trelica, lt.ASSENTO: _assento, lt.CANTO: _canto}


# --- a situação ---------------------------------------------------------------------------------------------------------
@dataclass
class Situacao:
    nome: str
    motivo: str = ""                                 # o que falta, quando não está pronta nem no 3D
    no_3d: int = 0                                   # quantos lugares já estão no 3D como calculados
    diferentes: int = 0                              # em quantos o 3D tem a ligação com outro detalhe (MET.36)


def mudou_no_lugar(x: lgp.LigacaoDeProjeto, agora: Lugar | None) -> str:
    """O que mudou no lugar desde o cálculo; vazio quando o encontro e os perfis são os da entrada. `agora`: o lugar lido do modelo."""
    if agora is None:
        return "o nó não existe mais: uma das peças foi apagada ou mudou de lugar, ou o apoio passou a acabar perto dele. Apague a ligação e crie outra"
    if agora.no != x.no:
        return agora.motivo or f"o nó mudou de tipo: agora é {NOME_DO_NO[agora.no]}"
    dela = next((q for q in x.lugares if tuple(q.pecas) == agora.pecas), None)
    lado, agora = dela.lado if dela is not None else 0, na_ligacao({agora.pecas: agora}, dela) if dela is not None else agora
    e = x.entrada["outra"] if lado else x.entrada
    if x.no == lgp.VIGA and abs(e.get("desnivel", 0.0) - agora.desnivel) > 1000 * MESMO_NIVEL:
        return f"o topo da viga de apoio está a {agora.desnivel:.0f} mm do desta, e o cálculo usou {e.get('desnivel', 0.0):.0f} mm"
    if x.no == lgp.CANTO and e["viga"]["perfil"] != agora.perfis[0]:
        return f"o perfil do banzo é {agora.perfis[0]}, e o cálculo usou {e['viga']['perfil']}"
    if x.no == lgp.CANTO and abs(e["portico"]["angulo"] - agora.angulo) > MESMO_ANGULO + 0.05:
        return f"a inclinação do banzo no nó é {agora.angulo:.1f}°, e o cálculo usou {e['portico']['angulo']:.1f}°".replace(".", ",")
    if x.no in lgp.COM_BARRAS:
        return _mudou_a_trelica(e, agora)
    usou = x.entrada.get("fim_do_pilar")
    if usou is not None and lado:                    # a entrada conta do topo da primeira viga
        usou += e.get("desnivel", 0.0) - x.entrada.get("desnivel", 0.0)
    if agora.fim_do_pilar is not None and (usou is None or agora.fim_do_pilar < usou - 2.5):
        return f"o pilar acaba {agora.fim_do_pilar:.0f} mm acima do topo da viga, e o cálculo usou {'o pilar que segue' if usou is None else f'{usou:.0f} mm'}"
    for c, perfil in zip(("viga", "pilar"), agora.perfis):
        q = e.get(c)
        if q and perfil and q["perfil"] != perfil:
            return f"o perfil no nó é {perfil}, e o cálculo usou {q['perfil']}"
    if agora.baixos and ("outra" not in x.entrada or x.dois_detalhes):
        return "a viga chega às duas mesas do pilar, e o cálculo tem uma"
    if agora.baixos and agora.virada != next((q.virada for q in x.lugares if tuple(q.pecas) == agora.pecas), False):
        return "o pilar girou, e cada lado da viga chega à outra mesa, que é diferente"
    embaixo = x.entrada.get("mesa_de_baixo", False)
    if lado and agora.no in (lgp.MESA, lgp.JOELHO):  # a mesa da outra viga é a que sobra
        embaixo = bool(pf.perfil(agora.perfis[1]).mesas) and not embaixo
    if not agora.baixos and agora.mesa_de_baixo != embaixo:
        return "a viga chega à outra mesa do pilar, que é diferente"
    if (agora.medidas or (e.get("viga") or {}).get("sobe") and x.no in lgp.NO_APOIO) and (difere := agora.difere(_como_no_calculo(e, agora))):
        return difere
    if agora.quadro is not None:
        p = gd.ler(x.entrada)
        p = lt.da_outra(p) if lado else p
        return agora.quadro.medidas(p.portico.chapa).difere(gp.Medidas.de(p))
    return cb.mudou(e, agora.concreto) if agora.concreto is not None else ""


def _mudou_a_trelica(e: dict, agora: Lugar) -> str:
    if e["pilar"]["perfil"] != na_calculadora(agora.perfis[1])[0]:
        return f"o perfil que recebe a chapa é {agora.perfis[1]}, e o cálculo usou {e['pilar']['perfil']}"
    if e.get("banzo_acaba", False) != agora.banzo_acaba:
        return "o banzo passou a acabar no nó" if agora.banzo_acaba else "o banzo passou a seguir além do nó"
    if e["apoio"] != agora.apoio or len(e["diagonais"]) != len(agora.barras):
        return "o nó tem outras barras ou passou a outra face do apoio"
    usou = e.get("fim_do_pilar")
    if agora.fim_do_pilar is not None and (usou is None or (sobra := agora.sobra(lt.cantos_da_chapa(gd.ler(e)))) < usou - 2.5):
        return f"o apoio acaba {agora.fim_do_pilar if usou is None else sobra:.0f} mm acima da chapa de nó, e o cálculo usou {'o que segue' if usou is None else f'{usou:.0f} mm'}"
    for d, b in zip(e["diagonais"], agora.barras):
        if (d["perfil"], d["pecas"]) != (b.peca, b.pecas):
            return f"o perfil no nó é {b.perfil}, e o cálculo usou {d['pecas'] if d['pecas'] > 1 else ''}{d['perfil']}"
        if abs(d["angulo"] - b.angulo) > MESMO_ANGULO + 0.05:
            return f"o ângulo de {b.perfil} no nó é {b.angulo:.1f}°, e o cálculo usou {d['angulo']:.1f}°".replace(".", ",")
        if (d["vira"], d["atras"]) != (b.vira, b.atras):
            return f"{b.perfil} foi girada no nó"
    return ""


def _como_no_calculo(e: dict, agora: Lugar) -> Lugar:
    """O lugar com as barras da entrada."""
    return replace(agora, medidas=tuple(Medida.guardada(e[c]) if e.get(c) else agora.medida(k) for k, c in enumerate(("viga", "pilar"))), cone_outro=e.get("cone_outro"))


def _mudou_o_par(x: lgp.LigacaoDeProjeto, lugares: dict[tuple, Lugar]) -> str:
    """Das vigas opostas: se o par ainda é o da conta."""
    if "outra" in x.entrada:
        try:
            espelho = espelho_do_grupo([lugares[tuple(q.pecas)] for q in x.lugares])
        except EntradaInvalida as erro:
            return str(erro)
        if espelho != x.entrada.get("outra_espelhada", False):
            return "uma das vigas U foi virada: as costas das duas mudaram de lado uma em relação à outra"
    if not x.dois_detalhes:
        return ""
    dif, outra = lj.lados_do_modelo(x, [lugares[tuple(q.pecas)] for q in x.lugares]), x.entrada["outra"]
    if dif is None or dif.perfis != (x.entrada["viga"]["perfil"], outra["viga"]["perfil"]) or \
            any(abs(a - e.get("desnivel", 0.0)) > 1000 * MESMO_NIVEL for a, e in zip(dif.desniveis, (x.entrada, outra))):
        return "as vigas opostas mudaram de lugar ou de nível"
    return ""


def _atras_da_alma(x: lgp.LigacaoDeProjeto, lugares: dict[tuple, Lugar]) -> str:
    """Os enrijecedores por trás da alma do pilar pedem o lugar livre, também de peça que a calculadora não trata."""
    if x.no != lgp.ALMA or not x.entrada.get("enrijecedores"):
        return ""
    for q in x.lugares:
        meu = lugares[tuple(q.pecas)]
        for y in lugares.values():
            if len(y.pecas) == 2 and y.pecas[1] == meu.pecas[1] and any(
                    sum(a * b for a, b in zip(p.X, r.X)) < -0.5 and abs(p.o[2] - r.o[2]) < MESMO_PAINEL for p in meu.pontas for r in y.pontas):
                return "os enrijecedores atrás da alma do pilar batem na peça que chega do outro lado: tire-os"
    return ""


def _bate_na_oposta(edificio, x: lgp.LigacaoDeProjeto, lugares: dict[tuple, Lugar]) -> str:
    """As chapas de topo de duas ligações separadas, uma de cada lado da alma do pilar: o parafuso de uma não pode sair na chapa da outra sem furo (D-4376)."""
    if x.no != lgp.ALMA or x.entrada["tipo"] != lt.TOPO or x.dois_detalhes:
        return ""
    meus = {tuple(q.pecas) for q in x.lugares}
    apoios = {q[1] for q in meus}
    outras = {tuple(q.pecas): y for y in edificio.ligacoes_projeto if y.id != x.id and y.no == lgp.ALMA and y.entrada["tipo"] == lt.TOPO and not y.dois_detalhes
              for q in y.lugares if q.pecas[1] in apoios and tuple(q.pecas) in lugares}
    if not outras:
        return ""
    for a, b in opostas([lugares[q] for q in (*meus, *outras)], MESMO_PAINEL):
        a, b = (a, b) if a[0].pecas in meus else (b, a)
        if a[0].pecas not in meus or b[0].pecas not in outras:
            continue
        y = outras[b[0].pecas]
        p, o = (replace(gd.ler(q.entrada), outra=None, enrijecedores=0.0) for q in (x, y))
        p = replace(p, casos={"": (0.0,) * 6}, desnivel=0.0, outra=replace(o, casos={}, desnivel=float(round(topo_da_ponta(a) - topo_da_ponta(b)))), outra_espelhada=espelhadas(a, b))
        try:
            g = lt.montar(p)
            for q in g.parafusos:
                pontas_do_parafuso(g, q)
        except EntradaInvalida as erro:
            return f"não cabe com {y.nome}, do outro lado da alma do pilar. Junte as duas numa ligação só ou acerte os furos: {erro}"
    return ""


def _nao_cabe_entre_as_duas(x: lgp.LigacaoDeProjeto, lugares: dict[tuple, Lugar]) -> str:
    """A chapa de nó tem a espessura do afastamento dos perfis duplos lançados (D-3268)."""
    da_chapa = x.entrada["t_tala" if x.no == lgp.CANTO else "t_chapa"]
    for q in x.lugares:
        if (t := lugares[tuple(q.pecas)].entre_as_duas) and abs(da_chapa - t) > 0.05:
            return f"os perfis duplos estão afastados {t:g} mm, e a chapa calculada tem {da_chapa:g}: troque o perfil das barras pelo da outra chapa".replace(".", ",")
    return ""


def _outra_chapa_de_no(edificio, x: lgp.LigacaoDeProjeto) -> str:
    """Uma chapa de nó posta com outras peças no mesmo lugar ficaria por baixo desta."""
    if x.no not in lgp.COM_BARRAS:
        return ""
    for q in x.lugares:
        barras = set(q.pecas[2 if x.no == lgp.CANTO else 1:])
        for m in edificio.ligacoes_metalicas:
            if m.tipo == lgm.NO and q.pecas[0] in m.pecas and barras & set(m.pecas) and set(m.pecas) != set(q.pecas):
                return f"{m.nome} já prende barras deste nó com outras peças: apague-a para trocar pela calculada"
    return ""


def _sairia_outro(edificio, x: lgp.LigacaoDeProjeto, lugares: dict[tuple, Lugar], v: tuple[dict, dict]) -> str:
    """No joelho, na cumeeira (AS.4i) e no assento (MET.14k3), o que a macro montaria diferente do calculado em algum dos nós."""
    if x.entrada["tipo"] == lt.ASSENTO:
        p = gd.ler(x.entrada)
        encontros = {e for q in x.lugares for e in la.encontros(edificio, q.pecas)}
        return next((d for e in sorted(encontros, key=lambda e: e.inclinacao) if (d := la.difere(p, v[0], e))), "")
    if x.no not in lgp.DE_PORTICO:
        return ""
    p = gd.ler(x.entrada)
    dos = replace(p, outra=None), lt.da_outra(p) if x.dois_detalhes else None
    return next((d for q in x.lugares if (d := lugares[tuple(q.pecas)].quadro.confere(dos[q.lado], v[q.lado]))), "")


def lugares_por_pecas(edificio) -> dict[tuple, Lugar]:
    return {x.pecas: x for x in ler_lugares(edificio)}


def _as_macros(x: lgp.LigacaoDeProjeto, lugar: lgp.LugarDaLigacao, v: tuple[dict, dict] | None = None) -> list[tuple]:
    """[(o campo do lugar que guarda a macro, o tipo dela, as peças, os parâmetros)]: uma ou, no canto da treliça, a chapa de topo e a de nó. `v`: os `dos_lados` de `x`."""
    meus = (dos_lados(x) if v is None else v)[lugar.lado]
    if x.no != lgp.CANTO:
        return [("macro", MACRO[x.entrada["tipo"]], list(lugar.pecas), meus)]
    apoio, banzo, *_barras = lugar.pecas
    return [("macro", lgm.TOPO, [banzo, apoio], meus), ("macro_no", lgm.NO, list(lugar.pecas), da_chapa_de_no(gd.ler(x.entrada)))]


def no_3d(edificio, x: lgp.LigacaoDeProjeto, lugar: lgp.LugarDaLigacao, v: tuple[dict, dict] | None = None, mexidas: set | None = None) -> bool:
    """Se o detalhe da ligação está no 3D neste lugar, como foi calculado. `v`: os `dos_lados` dela, quando já se têm. `mexidas`: as macros com peças
    alteradas à mão (`lgm.mexidas`), quando já se têm."""
    ids = set(lugar.macros)
    postas = {m.id: m for m in edificio.ligacoes_metalicas if m.id in ids and not m.problema}
    if not postas or ids & (lgm.mexidas(edificio, ids) if mexidas is None else mexidas):
        return False
    try:
        # a macro gravada antes de um parâmetro novo vale com o padrão dele
        return all((m := postas.get(getattr(lugar, campo))) is not None and m.tipo == tipo and lgm.completos(m) == w for campo, tipo, _pecas, w in _as_macros(x, lugar, v))
    except (NaoVaiAo3D, EntradaInvalida):
        return False


def nao_verificada(edificio, x: lgp.LigacaoDeProjeto) -> str:
    """Por que a conta da base não vale: a chapa de nó no mesmo pé rasga a travessa ou tira uma nervura (D-4500), e a conta não as tem como ficam no 3D."""
    if x.no != lgp.BASE or not (x.entrada.get("reforcos") or {}).get("nervuras"):
        return ""
    das_barras = [m for m in edificio.ligacoes_metalicas if m.tipo == lgm.NO]
    com_no = {i for m in das_barras for i in m.pecas}
    onde = [q for q in x.lugares if q.pecas[0] in com_no or x.entrada.get("nos")]
    if not onde:
        return ""
    recusa, na_conta = "", None
    try:
        na_conta = [_area(q) for q in lt.montar(gd.ler(x.entrada)).pecas if q.nome.startswith((rf.NERVURA, rf.TRAVESSA))]
    except EntradaInvalida as erro:
        recusa = str(erro)
    onde = [q for q in onde if (no_modelo := _reforcos_no_3d(edificio, x, q)) and (no_modelo[1] if na_conta is None else not _mesmas(na_conta, no_modelo[0]))]
    if not onde:
        return ""
    em = f" em {_nomes(edificio, [q.pecas[0] for q in onde]).replace(' com ', ', ')}" if len(onde) < len(x.lugares) else ""
    if recusa:
        return recusa
    faz = "rasga a travessa da placa de base" if x.entrada["reforcos"]["nervuras"] == rf.TRAVESSAS else "tira uma nervura da placa de base"
    pilares = {q.pecas[0] for q in onde}
    if solta := next((m.nome for m in das_barras if pilares & set(m.pecas) and not lgm.solda_na_base(lgm.completos(m))), ""):
        return f"a chapa de nó {solta} {faz}{em}, mas não se solda nela e fica fora da conta: use o contorno «{lgm.JUSTA}» ou «{lgm.RETANGULAR}» e marque «Soldar na placa de base»"
    if fora := next((m.nome for m in das_barras if pilares & set(m.pecas) and any(b.tipo == lgm.BASE and b.pecas[0] in m.pecas for b in edificio.ligacoes_metalicas)
                     and not any(k[:2] == "SP" for k in m.criadas)), ""):
        return f"a chapa de nó {fora} {faz}{em}, mas não chega a se soldar nela e fica fora da conta: aumente a placa de base ou mude as nervuras"
    if not pilares & com_no:
        return f"a conta tem a chapa de nó do contraventamento{em}, que ainda não está no modelo: lance-a, para a placa de base ficar como na conta"
    return f"a chapa de nó {faz}{em}, e a conta não a tem assim: atualize os esforços"


MESMA_AREA = 2e-4                # m²: menos que o menor rasgo e mais que os 5 mm em que a chapa de nó ainda é a mesma


def _area(q) -> float:
    a, *resto = q.poligonos[0]
    return float(np.linalg.norm(sum(np.cross(b - a, c - a) for b, c in zip(resto, resto[1:]))) / 2)


def _mesmas(umas: list[float], outras: list[float]) -> bool:
    return len(umas) == len(outras) and all(abs(a - b) < MESMA_AREA for a, b in zip(sorted(umas), sorted(outras)))


def _reforcos_no_3d(edificio, x: lgp.LigacaoDeProjeto, q: lgp.LugarDaLigacao) -> tuple[list[float], bool] | None:
    """(m² de cada nervura ou parte de travessa que a placa de base tem neste lugar com os dados de agora, se alguma deu lugar à chapa de nó), esteja ela já no 3D
    ou não. None quando ela não vai para o 3D."""
    from shapely.geometry import Polygon

    from estructo.modelo import comandos as cm
    m, chapas = _nas_pecas(edificio, lgp.BASE, q.pecas), {c.id: c for c in edificio.chapas_metalicas}
    try:
        v = dos_lados(x)[q.lado]
        if m is None or lgm.completos(m) != v:
            nova = lgm.LigacaoMetalica(m.nome if m else lgm.proximo_nome(edificio, lgm.BASE), lgm.BASE, list(q.pecas), dict(v))
            if m is not None:
                nova.id, nova.revisao, nova.criadas = m.id, m.revisao, dict(m.criadas)
            dif = lgm.lancar(edificio, nova)
            novas = {e.id: e.objeto or e.depois for e in (*dif.criados, *dif.alterados)}
            m, chapas = novas.get(nova.id, m), chapas | novas
    except (NaoVaiAo3D, EntradaInvalida, cm.ComandoRecusado):
        pass                                                 # vale a que está no modelo
    if m is None:
        return None
    return [Polygon(chapas[i].contorno).area for k, i in m.criadas.items() if k[:2] in ("NV", "TV") and i in chapas], lgm.deu_lugar(m)


def situacao(edificio, x: lgp.LigacaoDeProjeto, modelo: str = "", projeto=None, lugares: dict[tuple, Lugar] | None = None,
             mexidas: set | None = None) -> Situacao:
    """Onde a ligação está, do dimensionamento ao 3D. `modelo`: a chave do pórtico de agora, para saber se os esforços lidos ainda valem.
    `projeto`: para conferir o aço dos perfis, que é critério. `lugares`: os do modelo de agora, pelas peças; sem eles, são lidos aqui. `mexidas`: como em `no_3d`."""
    if x.origem == lgp.DE_EXEMPLO:
        return Situacao(A_DIMENSIONAR, "faltam os esforços: os da calculadora são de exemplo")
    if motivo := nao_verificada(edificio, x):
        return Situacao(NAO_VERIFICADA, motivo)
    if not x.resultado or x.resultado.get("assinatura") != lgp.assinatura(x.entrada):
        return Situacao(A_DIMENSIONAR, "falta calcular com os dados de agora")
    lugares = lugares_por_pecas(edificio) if lugares is None else lugares
    for q in x.lugares:
        if mudou := mudou_no_lugar(x, lugares.get(tuple(q.pecas))):
            return Situacao(DESATUALIZADA, mudou)
    if mudou := _mudou_o_par(x, lugares) or bv.mudou(edificio, x, lugares):
        return Situacao(DESATUALIZADA, mudou)
    if projeto is not None and (mudou := nb.mudou(projeto, edificio, x, lugares)):
        return Situacao(DESATUALIZADA, mudou)
    for q in (x.entrada.get("viga"), x.entrada.get("pilar"), (x.entrada.get("outra") or {}).get("viga"), *x.entrada.get("diagonais", ())) if projeto is not None else ():
        if q and (aco := aco_do_perfil(projeto, edificio, q["perfil"])) != q["aco"]:
            return Situacao(DESATUALIZADA, f"o aço de {q['perfil']} agora é {aco}")
    if modelo and x.origem == lgp.DO_PORTICO and x.modelo != modelo:
        return Situacao(DESATUALIZADA, "o modelo mudou depois da leitura dos esforços")
    if not x.resultado.get("ok"):
        uso, governa = x.resultado.get("aproveitamento"), str(x.resultado.get("governa", "")).lower()
        return Situacao(NAO_ATENDE, f"{governa} com {100 * uso:.0f} %" if governa and uso and uso > 1 else "mude o detalhe e calcule de novo")
    try:
        v = dos_lados(x)
    except (NaoVaiAo3D, EntradaInvalida) as erro:
        return Situacao(PRONTA, str(erro))
    if batem := _atras_da_alma(x, lugares) or _bate_na_oposta(edificio, x, lugares) or _nao_cabe_entre_as_duas(x, lugares) or _sairia_outro(edificio, x, lugares, v) or _outra_chapa_de_no(edificio, x):
        return Situacao(PRONTA, batem)
    mexidas = lgm.mexidas(edificio, {i for q in x.lugares for i in q.macros}) if mexidas is None else mexidas
    feitas, macros = sum(no_3d(edificio, x, q, v, mexidas) for q in x.lugares), {m.id for m in edificio.ligacoes_metalicas}
    return Situacao(NO_3D if feitas == len(x.lugares) else PRONTA, no_3d=feitas, diferentes=sum(not macros.isdisjoint(q.macros) for q in x.lugares) - feitas)


# --- o comando ----------------------------------------------------------------------------------------------------------
@dataclass
class Importacao:
    diferenca: object = None                         # None: não há o que mudar no 3D
    ligacoes: list[str] = field(default_factory=list)            # as que entraram, pelo nome
    lugares: int = 0
    fora: list[tuple[str, str]] = field(default_factory=list)    # (ligação ou lugar, por que não entrou)
    em_dia: list[str] = field(default_factory=list)
    antigas: list[str] = field(default_factory=list)             # as que estão no 3D e o cálculo de agora não confirma
    de_que: str = ""                                 # dos suportes: " de terça", " de longarina"


def importar(edificio, ids=None, modelo: str = "", projeto=None, lugares: dict[tuple, Lugar] | None = None) -> Importacao:
    """A diferença, desfeita de uma vez, que põe no 3D as ligações que atendem (todas ou só as de `ids`) e anota nelas a macro de cada lugar."""
    from estructo.modelo import comandos as cm
    r, novas, dono = Importacao(), [], {}
    existentes = {m.id: m for m in edificio.ligacoes_metalicas}
    nomes: list[str] = []
    quais = [x for x in edificio.ligacoes_projeto if ids is None or x.id in set(ids)]
    lugares = lugares_por_pecas(edificio) if lugares is None else lugares
    for x in quais:
        s = situacao(edificio, x, modelo, projeto, lugares)
        if s.nome == NO_3D:
            r.em_dia.append(x.nome)
            continue
        if s.nome != PRONTA or s.motivo:
            r.fora.append((x.nome, s.motivo))
            continue
        dos_dois = dos_lados(x)
        mexidas = lgm.mexidas(edificio, {i for q in x.lugares for i in q.macros})
        for k, q in enumerate(x.lugares):
            for campo, tipo, pecas, v in _as_macros(x, q, dos_dois):
                guardada = getattr(q, campo)
                m = existentes.get(guardada) or _nas_pecas(edificio, x.no if campo == "macro" else lgp.TRELICA, pecas)
                if m is not None and m.tipo == tipo and lgm.completos(m) == v and not m.problema and guardada == m.id and m.id not in mexidas:
                    continue
                if m is None or m.tipo != tipo:
                    nomes.append(lgm.proximo_nome(edificio, tipo, nomes))
                novas.append(lgm.LigacaoMetalica(m.nome if m is not None and m.tipo == tipo else nomes[-1], tipo, pecas, dict(v)))
                if m is not None:
                    novas[-1].id, novas[-1].revisao, novas[-1].criadas = m.id, m.revisao, dict(m.criadas)
                    if guardada == m.id:             # o detalhe refeito vale no lugar espelhado como valia (D-4245)
                        lgm.com_o_espelho_de(novas[-1], m)
                dono[novas[-1].id] = (x, k, campo)
    if not novas:
        return r
    motivos: dict[str, str] = {}
    ficam: set[str] = set()                          # as do canto que não coube: seguem com o detalhe que têm
    dif = cm.Diferenca("", edificio.id)

    def do_lugar(i: str) -> tuple[str, int]:
        x, k, _campo = dono[i]
        return x.id, k

    while novas:
        puladas: list[lgm.Pulada] = []
        try:
            dif = lgm.lancar(edificio, novas, puladas=puladas, ficam=ficam)
        except cm.ComandoRecusado:                   # nenhuma coube
            dif = cm.Diferenca("", edificio.id)
        motivos |= {q.id: str(q) for q in puladas}
        # as duas chapas do canto entram juntas ou não entram
        sem_par = {do_lugar(i): motivo for i, motivo in motivos.items()}
        sozinhas = {m.id: sem_par[do_lugar(m.id)] for m in novas if m.id not in motivos and do_lugar(m.id) in sem_par}
        motivos |= sozinhas
        do_canto = {i for i in motivos if dono[i][0].no == lgp.CANTO}
        if do_canto <= ficam:
            break
        ficam = do_canto
        novas = [m for m in novas if m.id not in motivos]
        dif = cm.Diferenca("", edificio.id)
    guardadas: dict[str, lgp.LigacaoDeProjeto] = {}
    por_id = {x.id: x for x in quais}
    for x_id, k in dict.fromkeys(map(do_lugar, motivos)):
        r.fora.append((f"{por_id[x_id].nome}, {_nomes(edificio, por_id[x_id].lugares[k].pecas)}", next(t for i, t in motivos.items() if do_lugar(i) == (x_id, k))))
    feitos = set()
    for m in novas:
        if m.id in motivos:
            continue
        x, k, campo = dono[m.id]
        feitos.add((x.id, k))
        setattr(guardadas.setdefault(x.id, copy.deepcopy(x)).lugares[k], campo, m.id)
    r.lugares = len(feitos)
    r.ligacoes = [x.nome for x in quais if x.id in guardadas]
    alteradas = [cm.Entrada(i, "LigacaoDeProjeto", "", antes=copy.deepcopy(next(x for x in quais if x.id == i)), depois=x) for i, x in guardadas.items()]
    if dif.vazia and not alteradas:
        return r
    texto = f"Importar {', '.join(r.ligacoes) if len(r.ligacoes) <= 3 else f'{len(r.ligacoes)} ligações'}"
    r.diferenca = cm.Diferenca(texto, edificio.id, dif.criados, (*dif.alterados, *alteradas), dif.apagados)
    return r


def _nas_pecas(edificio, no: str, pecas) -> lgm.LigacaoMetalica | None:
    """A macro que já faz a ligação destas peças: a importação a refaz em vez de pôr outra em cima."""
    tipos = {lgp.BASE: (lgm.BASE,), lgp.EMENDA: lgm.DE_EMENDA, lgp.TRELICA: (lgm.NO,), lgp.JOELHO: (lgm.JOELHO,), lgp.CUMEEIRA: (lgm.CUMEEIRA,)}.get(no, lgm.DE_PONTA)
    return next((m for m in edificio.ligacoes_metalicas if m.tipo in tipos and (set(m.pecas) == set(pecas) if no in (lgp.EMENDA, lgp.TRELICA, *lgp.DE_PORTICO) else
                                                                               m.pecas[:len(pecas)] == list(pecas))), None)


def _nomes(edificio, pecas) -> str:
    todas = ps.pecas(edificio)
    return " com ".join(todas[i][1].nome for i in pecas if i in todas)


BITOLAS = tuple(d for d in lig.DIAMETROS if any(abs(x - d) < MESMA_BITOLA for x, _f, _r in PARAFUSOS.values()))          # mm, as que o 3D conhece


# --- na Central (AS.4i) ---------------------------------------------------------------------------------------------------
SEM_CALCULO = {A_DIMENSIONAR: "a calcular", NAO_ATENDE: "não atende", DESATUALIZADA: "desatualizada", PRONTA: "diferente do calculado"}


def cantos_aceitos(projeto, edificio, modelo: str | None = None) -> set[str]:
    """AS.4t: as macros que são o detalhe calculado da ponta de um perfil I curvo (`lgi.cantos_sem_calculo`), em dia, que atende e está no 3D como a conta o tem. `modelo`: a chave
    do pórtico de agora, quando já se tem; sem `projeto` ela não se lê, e a ligação com esforços do pórtico não conta."""
    a_ver = {m.id for c in lgi.cantos_sem_calculo(edificio) for m in c.macros}
    quais = [x for x in edificio.ligacoes_projeto if any(a_ver.intersection(q.macros) for q in x.lugares)] if a_ver else []
    if not quais:
        return set()
    if modelo is None:
        from estructo.execucao_global import chave_do_portico
        modelo = projeto is not None and chave_do_portico(projeto, edificio) or SEM_CHAVE
    lugares, mexidas = lugares_por_pecas(edificio), lgm.mexidas(edificio, {i for x in quais for q in x.lugares for i in q.macros})
    aceitas: set[str] = set()
    for x in quais:
        s = situacao(edificio, x, modelo, projeto, lugares, mexidas)
        if s.no_3d and not s.motivo:
            aceitas |= {i for q in x.lugares if no_3d(edificio, x, q, mexidas=mexidas) for i in q.macros}
    return aceitas


def avisos_da_central(projeto, edificio) -> list:
    """As ligações do 3D sem cálculo aceito."""
    from estructo.avisos import AVISO, ESTRUTURA_METALICA, Aviso
    sem = lgi.texto_sem_calculo(edificio, cantos_aceitos(projeto, edificio))
    return _dos_porticos(projeto, edificio) + ([Aviso("ACO-08", AVISO, sem, None, ESTRUTURA_METALICA)] if sem else [])


def _dos_porticos(projeto, edificio) -> list:
    """Os joelhos e as cumeeiras do 3D que não são um detalhe calculado, em dia e que atende: as medidas de partida da macro são só as usuais."""
    from estructo.avisos import AVISO, ESTRUTURA_METALICA, Aviso
    macros = [m for m in edificio.ligacoes_metalicas if m.tipo in lgm.DE_PORTICO]
    if not macros:
        return []
    from estructo.execucao_global import chave_do_portico
    dela = {q.macro: x for x in edificio.ligacoes_projeto for q in x.lugares if q.macro and x.no in lgp.DE_PORTICO}
    lugares = lugares_por_pecas(edificio) if dela else {}
    mexidas = lgm.mexidas(edificio, {m.id for m in macros})
    modelo = chave_do_portico(projeto, edificio) or "" if dela else ""
    situacoes = {x.id: situacao(edificio, x, modelo, projeto, lugares, mexidas) for x in dela.values()}
    faltam: dict[str, list[str]] = {}
    for m in macros:
        x = dela.get(m.id)
        s = situacoes[x.id].nome if x is not None else ""
        if s in (NO_3D, PRONTA) and not situacoes[x.id].motivo and no_3d(edificio, x, next(q for q in x.lugares if q.macro == m.id), mexidas=mexidas):
            continue
        faltam.setdefault(SEM_CALCULO.get(s, "sem cálculo"), []).append(m.nome)
    if not faltam:
        return []
    mostra = lambda nomes: ", ".join(nomes[:MOSTRA]) + (f" e mais {len(nomes) - MOSTRA}" if len(nomes) > MOSTRA else "")  # noqa: E731
    return [Aviso("ACO-04", AVISO, "joelhos e cumeeiras no 3D sem cálculo aceito: " + "; ".join(f"{mostra(q)} ({s})" for s, q in faltam.items()) +
                  ". Dimensione em «Ligações do projeto» e importe para o 3D.", None, ESTRUTURA_METALICA)]
