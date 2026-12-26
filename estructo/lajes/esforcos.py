"""Momentos fletores por metro da laje maciça pela grelha do pavimento (fatia 1 de lajes; D-131: a grelha é a fonte,
tabelas de placa só como oráculo). Sem Qt; kN·m/m.

A grelha (K.3) põe barras de laje nas linhas da malha, com a largura tributária de cada uma (`largura_tributaria`).
O momento por metro numa estação é m = M/b (M da barra, b a largura tributária), M > 0 tracionando embaixo
(na grelha, eixo local z = global z: M = −My, como em `vigas.leitura`).

Faixas (fatia 4, 22/11/2026, `lajes.faixas`): cada alinhamento da malha é uma faixa com o pico dela e a origem; os
positivos de cada direção são agrupados pelos critérios %M1 e %M2 do TQS (D-444). O Md da camada continua o pico.

Regra da região (hipótese conservadora da D-440):
- positivo de cada direção: o MAIOR m positivo entre as barras da malha nessa direção, em todas as combinações de ELU;
- negativo de cada borda: o MAIOR |m| negativo entre as estações das barras perpendiculares à borda que ficam a até
  meia largura da viga + uma malha do eixo dela (o trecho sobre a viga é plastificado pelo G11/G12 e fica quase nulo
  na laje simplesmente apoiada).
"""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field

from estructo.analitico import combinacoes as cm
from estructo.fundacoes.blocos import cargas as cb
from estructo.geometria import nucleo
from estructo.lajes import faixas as fx

_PICOS_RS = getattr(nucleo.modulo(), "laje_picos", None)       # PG.78: a leitura de `_ler_em_python` no núcleo em Rust


@dataclass
class MomentosLaje:
    """kN·m/m, de cálculo (ELU), em módulo. `origem`: combinação que deu cada valor."""
    positivo: dict = field(default_factory=dict)      # direção ("x"/"y") → m
    negativo: dict = field(default_factory=dict)      # lado → m (≥ 0)
    origem: dict = field(default_factory=dict)        # "x", "y", "y0"... → nome da combinação
    barras: int = 0
    faixas: dict = field(default_factory=dict)        # "x"/"y" (positivos) e lado (negativos) → [fx.Faixa]
    agrupamentos: dict = field(default_factory=dict)  # direção → fx.Agrupamento dos positivos
    alcance_negativo: dict = field(default_factory=dict)  # lado → m do eixo até a última estação com m < 0
    # L.7c6 (D-1142): direção → (pico de antes, [(furo, lado, fx.Faixa)]) quando o pico junto do furo sai da camada
    # (`lajes.furos.tirar_pico_do_furo`) e vai para o reforço
    pico_do_furo: dict = field(default_factory=dict)
    # D-1390 (08/12/2026): o negativo na FACE do apoio (do eixo + b/2 até uma malha além), lado → m e lado → [Faixa]
    # por alinhamento. A treliçada dimensiona o negativo da capa e confere a nervura comprimida com ele, como o TQS
    # (OBRA-3 L103: na face 4,55 kN·m por vigota → φ6,3 c/15, o da entrega; no eixo 6,46 → φ8)
    negativo_face: dict = field(default_factory=dict)
    faixas_face: dict = field(default_factory=dict)
    tiras: list = field(default_factory=list)       # CT.9: (t0, t1) das tiras maciças ao lado dos shafts, que juntam linhas
    # D-2468: lado → faixas_apoio.ApoioAgrupado do negativo de continuidade entre maciças, em faixas como o TQS
    apoios: dict = field(default_factory=dict)


def _direcao(b) -> str | None:
    m = b.origem[0].motivo
    if m.startswith("malha_x"):
        return "x"
    if m.startswith("malha_y"):
        return "y"
    return None


def larguras_das_secoes(snap) -> dict:
    """barra → b (m) da seção das barras de laje maciça (retângulo b × h). O TQS divide o momento da barra por ele, que é
    o espaçamento da malha, também junto do pilar e das vigas, onde a faixa tributária é outra (D-2467)."""
    secoes = {s.id: dict(s.dimensoes) for s in snap.secoes if s.forma == "Retangular"}
    return {b.id: float(secoes[b.secao_id]["b"]) for b in snap.barras
            if b.tipo == "grelha_laje" and secoes.get(b.secao_id, {}).get("b", 0) > 0}


class SemBarras(ValueError):
    """A laje não tem barra na grelha do pavimento; o porquê é de quem processa (`processamento._porque_sem_barras`)."""


def momentos(proc, painel, malha: float, pm1: float = 0.90, pm2: float = 0.05,
             regra_demais: str = fx.DEMAIS_MEDIA, torcao=None, bases: dict | None = None,
             bases_em_cima: bool = True) -> MomentosLaje:
    """Envoltória de ELU dos momentos por metro do `painel` na grelha resolvida `proc`
    (`vigas.processamento.ProcessamentoGrelha`). `malha`: espaçamento da malha (critério da grelha), m. `torcao`:
    `wood_armer.TorcaoDaGrelha`, soma o |Mxy| da grelha ao momento das duas faces (D-2466; None: só a flexão).
    `bases` (`larguras_das_secoes`): o b que divide o momento de cada barra, no lugar da largura tributária (D-2467);
    com `bases_em_cima` falso, só o dos positivos (as vigotas, D-2545: a capa em cima segue a tributária)."""
    snap = proc.snapshot
    barras = [b for b in snap.barras if b.tipo == "grelha_laje" and b.origem[0].elemento_id == painel.laje_id
              and _direcao(b) is not None and (b.largura_tributaria or 0) > 0]
    if not barras:
        raise SemBarras(f"{painel.nome}: nenhuma barra da laje na grelha")
    elu = [c for c in proc.combinacoes if c.finalidade == cb.ELU]
    if not elu:
        raise ValueError("sem combinação de ELU no projeto")
    res = MomentosLaje(positivo={"x": 0.0, "y": 0.0}, negativo={lado: 0.0 for lado in painel.apoios},
                       barras=len(barras))
    for c in elu:
        cm.conferir(proc.resultados, c)                # as mesmas recusas da superposição (PG.2: sem somar)
    picos: dict = {}                                   # (chave, alinhamento) → Faixa
    compr: dict = {}                                   # (direção, alinhamento) → m de barras (D-2465)
    da_linha: dict = {}                                # (direção, alinhamento) → maior M+ de barra, kN·m (D-2644)
    na_face: dict = {}                                 # (lado, alinhamento) → maior M− de barra na face (CT.9)
    em_cima: dict = {}                                 # (lado, alinhamento) → {distância ao eixo: maior m em cima}
    lidas = []
    for b in barras:
        d = _direcao(b)
        transversal = _alinhamento(snap, b, d, painel)
        lim = (painel.y0, painel.y1) if d == "x" else (painel.x0, painel.x1)
        if not lim[0] - 1e-3 <= transversal <= lim[1] + 1e-3:
            continue          # TR.2 (D-1392): o painel de um trecho da treliçada recortada só lê as linhas dele
        e0, e1 = painel.eixos(d)
        if not e0 - 1e-3 <= (getattr(snap.no(b.no_i), d) + getattr(snap.no(b.no_j), d)) / 2 <= e1 + 1e-3:
            continue          # a outra perna da laje em U, na mesma linha
        lidas.append((b, d, transversal, cm.estacoes(snap, b.id)))
    # PG.73: ΣMy de cada combinação (superposição) em todas as estações das barras, em bloco (mesmo valor bit a bit)
    mys = cm.esforco_nas_combinacoes(snap, proc.resultados, elu, [(b.id, ests) for b, _d, _t, ests in lidas], 4) \
        if lidas else []
    itens = []
    for b, d, transversal, ests in lidas:
        largura = float(b.largura_tributaria)
        base = (bases or {}).get(b.id, largura)
        pontos = cm.pontos_da_barra(snap, b.id, ests)
        pa, pb = pontos[0], pontos[-1]
        compr[(d, transversal)] = compr.get((d, transversal), 0.0) + abs(pb[0] - pa[0] if d == "x" else pb[1] - pa[1])
        mxy = [torcao.nas_estacoes(b.id, c, ests) for c in elu] if torcao is not None else None
        itens.append((b.id, d, transversal, largura, base, base if bases_em_cima else largura, pontos, mxy))
    if not _ler_no_nucleo(res, painel, malha, elu, itens, mys, picos, da_linha, na_face, em_cima):
        _ler_em_python(res, painel, malha, elu, itens, mys, picos, da_linha, na_face, em_cima)
    for (chave, _t), f in sorted(picos.items(), key=lambda kv: (str(kv[0][0]), kv[0][1])):
        if isinstance(chave, tuple):              # ("face", lado): D-1390
            res.faixas_face.setdefault(chave[1], []).append(dataclasses.replace(f, m_barra_max=na_face[(chave[1], _t)]))
            continue
        if chave in ("x", "y"):
            f = dataclasses.replace(f, comprimento=compr[(chave, _t)], m_linha=da_linha[(chave, _t)])
        else:
            f = dataclasses.replace(f, comprimento=_trecho_negativo(em_cima.get((chave, _t), {})))
        res.faixas.setdefault(chave, []).append(f)
    for d in ("x", "y"):
        res.agrupamentos[d] = fx.agrupar([f for f in res.faixas.get(d, []) if f.m > 0], pm1, pm2, regra_demais)
    return res


def negativos_nos_pontos(proc, laje_id: str, torcao=None, bases: dict | None = None) -> dict:
    """D-2914: a envoltória de ELU dos negativos da laje inteira, ponto a ponto, com os mesmos esforços de `momentos` (My, mais o
    |Mxy| de `torcao`, por `bases` ou largura tributária): {(direção, linha): [(u, m kN·m/m, largura)]}, com u ao longo da barra."""
    snap = proc.snapshot
    elu = [c for c in proc.combinacoes if c.finalidade == cb.ELU]
    lidas = [(b, d, cm.estacoes(snap, b.id)) for b in snap.barras if b.tipo == "grelha_laje" and b.origem[0].elemento_id == laje_id
             and (b.largura_tributaria or 0) > 0 and (d := _direcao(b)) is not None]
    mys = cm.esforco_nas_combinacoes(snap, proc.resultados, elu, [(b.id, ests) for b, _d, ests in lidas], 4) if lidas else []
    linhas: dict = {}
    i = 0
    for b, d, ests in lidas:
        largura = float(b.largura_tributaria)
        base = (bases or {}).get(b.id, largura)
        torc = [torcao.nas_estacoes(b.id, c, ests) for c in elu] if torcao is not None else None
        for k, p in enumerate(cm.pontos_da_barra(snap, b.id, ests)):
            m = max(float(mys[c][i + k]) + (float(torc[c][k]) if torc is not None else 0.0) for c in range(len(elu)))
            u, t = (p[0], p[1]) if d == "x" else (p[1], p[0])
            linhas.setdefault((d, round(t, 4)), []).append((u, max(m, 0.0) / base, largura))
        i += len(ests)
    return {k: sorted(v) for k, v in linhas.items()}


def _ler_em_python(res, painel, malha, elu, itens, mys, picos, da_linha, na_face, em_cima) -> None:
    """A leitura de todas as estações e combinações das barras `itens` [(barra, direção, alinhamento, largura, base, base
    em cima, pontos, |Mxy| por combinação ou None)], com `mys` por combinação, em fila. Enche `res` e os dicionários do
    `momentos`. É a referência do núcleo em Rust (`_ler_no_nucleo`)."""
    inicio = 0
    for barra_id, d, transversal, largura, base, em_cima_b, pontos, mxy in itens:
        meus = [my[inicio:inicio + len(pontos)] for my in mys]
        inicio += len(pontos)
        for k_e, p in enumerate(pontos):
            for k_c, c in enumerate(elu):
                mb = -meus[k_c][k_e]
                m = mb / base
                t = mxy[k_c][k_e] if mxy is not None else 0.0
                pos, neg = (mb + t) / base, (t - mb) / em_cima_b      # face de baixo e de cima (D-2466)
                _pico(picos, d, d, transversal, largura, pos, c.nome, barra_id, p, mb, t, base)
                da_linha[(d, transversal)] = max(da_linha.get((d, transversal), 0.0), mb + t)
                if pos > res.positivo[d]:
                    res.positivo[d] = pos
                    res.origem[d] = c.nome
                if m < 0:                     # só flexão: a torção não leva a barra de cima até o meio do vão
                    # alcance do negativo (o TQS cota a faixa negativa até onde o momento troca de sinal)
                    l0, l1 = painel.lados_da_direcao(d)
                    e0, e1 = painel.eixos(d)
                    coord_d = p[0] if d == "x" else p[1]
                    perto, dist = (l0, coord_d - e0) if coord_d - e0 <= e1 - coord_d else (l1, e1 - coord_d)
                    if dist > res.alcance_negativo.get(perto, 0.0):
                        res.alcance_negativo[perto] = dist
                if k_e in (0, len(pontos) - 1):          # D-2468: só as pontas das barras, as estações do TQS
                    e0, e1 = painel.eixos(d)
                    coord = p[0] if d == "x" else p[1]
                    perto = painel.lados_da_direcao(d)[0 if coord - e0 <= e1 - coord else 1]
                    dist = round(min(coord - e0, e1 - coord), 4)
                    linha = em_cima.setdefault((perto, transversal), {})
                    linha[dist] = max(linha.get(dist, neg), neg)
                if neg > 0:
                    for lado in painel.lados_da_direcao(d):
                        ap = painel.apoios[lado]
                        eixo = {"x0": painel.x0, "x1": painel.x1, "y0": painel.y0, "y1": painel.y1}[lado]
                        coord = p[0] if d == "x" else p[1]
                        dist_eixo = abs(coord - eixo)
                        if ap.b / 2 - 1e-6 <= dist_eixo <= ap.b / 2 + malha + 1e-6:      # na face (D-1390)
                            _pico(picos, ("face", lado), d, transversal, largura, neg, c.nome, barra_id, p, mb, t, em_cima_b)
                            na_face[(lado, transversal)] = max(na_face.get((lado, transversal), 0.0), t - mb)
                            if neg > res.negativo_face.get(lado, 0.0):
                                res.negativo_face[lado] = neg
                        if dist_eixo <= ap.b / 2 + malha + 1e-6:
                            _pico(picos, lado, d, transversal, largura, neg, c.nome, barra_id, p, mb, t, em_cima_b)
                            if neg > res.negativo[lado]:
                                res.negativo[lado] = neg
                                res.origem[lado] = c.nome


_LADOS = ("x0", "x1", "y0", "y1")


def _ler_no_nucleo(res, painel, malha, elu, itens, mys, picos, da_linha, na_face, em_cima) -> bool:
    """PG.78: `_ler_em_python` no núcleo em Rust, com os mesmos números bit a bit. Falso (sem mexer em nada) quando não há
    núcleo ou algum número não é float do Python: a referência faz a leitura."""
    if _PICOS_RS is None or not itens or any(lado not in painel.apoios for lado in _LADOS):
        return False
    linhas: dict = {}                                  # (direção, alinhamento) → número da linha
    barras = [(linhas.setdefault((d, transversal), len(linhas)), 0 if d == "x" else 1, base, em_cima_b)
              for _id, d, transversal, _l, base, em_cima_b, _p, _m in itens]
    meias = [painel.apoios[lado].b / 2 for lado in _LADOS]
    r = _PICOS_RS(len(linhas), barras, [[p[0] if it[1] == "x" else p[1] for p in it[6]] for it in itens], mys,
                  [it[7] for it in itens] if itens[0][7] is not None else None,
                  [painel.x0, painel.x1, painel.y0, painel.y1], [(b - 1e-6, b + malha + 1e-6) for b in meias])
    if r is None:
        return False
    positivo, origem, alcance, negativo, face, lidas = r

    def guardar(chave, pico, de_cima):
        ib, k_e, k_c, m, mb, t = pico
        barra_id, d, transversal, largura, base, em_cima_b, pontos, _mxy = itens[ib]
        _pico(picos, chave, d, transversal, largura, m, elu[k_c].nome, barra_id, pontos[k_e], mb, t,
              em_cima_b if de_cima else base)

    res.positivo.update(zip("xy", positivo))
    for codigo, k_c in origem:
        res.origem[("x", "y", *_LADOS)[codigo]] = elu[k_c].nome
    for destino, valores in ((res.alcance_negativo, alcance), (res.negativo, negativo), (res.negativo_face, face)):
        destino.update((_LADOS[codigo], v) for codigo, v in valores)
    for (d, transversal), (pos, m_linha, *lados) in zip(linhas, lidas):
        if pos is not None:
            guardar(d, pos, False)
            da_linha[(d, transversal)] = m_linha
        for lado, (neg, na_face_, pontas) in zip(painel.lados_da_direcao(d), lados):
            if na_face_ is not None:
                guardar(("face", lado), na_face_[0], True)
                na_face[(lado, transversal)] = na_face_[1]
            if neg is not None:
                guardar(lado, neg, True)
            if pontas:
                em_cima[(lado, transversal)] = dict(pontas)
    return True


def _trecho_negativo(pontos: dict) -> float:
    """Do eixo do apoio até onde a linha deixa de ter tração em cima (D-2468). `pontos`: distância ao eixo → maior momento
    de cima (com a torção) nas pontas das barras, kN·m/m. O trecho acaba na barra com as duas pontas sem tração: um nó só
    sem ela, no canto da laje entre a face da viga e a primeira linha, não o interrompe (nas linhas dos cantos o TQS
    grava o negativo inteiro). O fim é o zero em linha reta depois do último nó tracionado."""
    ps = sorted(pontos.items())
    ultimo = None
    for i, (_dist, m) in enumerate(ps):
        if m > 0:
            ultimo = i
        elif ultimo is not None and i - ultimo >= 2:
            break
    if ultimo is None:
        return 0.0
    d0, m0 = ps[ultimo]
    if ultimo + 1 == len(ps):
        return max(d0, 0.0)
    d1, m1 = ps[ultimo + 1]
    return max(d0 + (d1 - d0) * m0 / (m0 - m1), 0.0)


def _alinhamento(snap, b, d: str, painel) -> float:
    """A coordenada transversal do alinhamento da barra (y das barras em x). A barra inclinada do canto (a malha liga
    o canto do eixo das vigas ao primeiro nó interno) entra no alinhamento do nó interno."""
    k = 1 if d == "x" else 0
    lim = (painel.y0, painel.y1) if d == "x" else (painel.x0, painel.x1)
    cs = [(n.x, n.y)[k] for n in (snap.no(b.no_i), snap.no(b.no_j))]
    dentro = [c for c in cs if lim[0] + 1e-3 < c < lim[1] - 1e-3]
    return round((dentro or cs)[0], 4)


def _pico(picos, chave, d, transversal, largura, m, comb, barra_id, p, mb, torcao=0.0, base=0.0) -> None:
    """Guarda o maior `m` do alinhamento `transversal` da `chave` (direção dos positivos ou lado dos negativos)."""
    atual = picos.get((chave, transversal))
    if atual is None or m > atual.m:
        picos[(chave, transversal)] = fx.Faixa(d, transversal, largura, m, comb, barra_id, (p[0], p[1]), mb, torcao=torcao,
                                               base=0.0 if base == largura else base)
