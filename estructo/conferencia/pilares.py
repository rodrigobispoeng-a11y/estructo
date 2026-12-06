"""FR.1a: conferência dos pilares (checklist de desenho de pilares, procedimento França 9301, D-1060). Sem Qt.

Lê o modelo (fôrma) e os detalhes de pilar já gerados (documentos de aplicação «pilar», `aplicacoes.pilar_desenho`).
Nenhum cálculo novo: os limites vêm da norma pelos módulos de sempre (cobrimento: `normas.durabilidade_6118`) e das
regras já aprovadas (D-228). Itens:

- FR-PIL-01 todo pilar da fôrma tem detalhe de armadura, inclusive pilaretes e pilares de transição;
- FR-PIL-02 os lances e a seção b × h do detalhe são os da fôrma, piso a piso (com as exceções do pavimento tipo);
- FR-PIL-03 o lance de cima não tem mais barras nem bitola maior que o de baixo (critério K39 do TQS, D-228);
- FR-PIL-04 pilar de seção quadrada com o mesmo número de barras nas duas direções;
- FR-PIL-05 pilar sobre bloco ou sapata lançados com arranque e gancho no pé;
- FR-PIL-06 pilar que atravessa o reservatório com o cobrimento das superfícies em contato com a água (NBR 6118:2023,
  tabela 7.2, nota c: o da CAA IV; HIPÓTESE CONSERVADORA D-1068 sobre o trecho em contato com a água);
- FR-PIL-07 acréscimo nas barras do 1º lance sobre sapata (FR.2a; desligado por padrão, D-1063: NÃO VERIFICÁVEL, a
  cota das sapatas tem de estar confirmada);
- FR-PIL-08 pilar que morre no fundo do reservatório com as barras 100 cm acima do nível (FR.2a; HIPÓTESE D-1069: a
  planta do tipo Reservatório é o fundo da caixa);
- FR-PIL-09 emendas de 2·ℓb no pilar em balanço/travado numa só direção (β ≥ 2), tracionado ou de compatibilização
  (FR.2c1, D-1161; o travamento pelas vigas não é lido);
- FR-PIL-10 pilar que morre em bloco de transição (o modelo não tem esse bloco: NÃO VERIFICÁVEL).
"""
from __future__ import annotations

import re
from itertools import pairwise

from estructo.conferencia import NAO_VERIFICAVEL, ItemConferencia, Ocorrencia, item

_FR2 = "regra ainda não conferida pelo programa; conferir à mão"     # entra como critério na FR.2
TOL = 5e-4                                   # m: medidas iguais até meio milímetro
RESERVATORIO = "Reservatório"                                    # `modelo.TIPOS_PAVIMENTO`
TRASPASSE_RESERVATORIO_CM = 100              # procedimento França 9300: barras 100 cm acima do fundo da caixa


def _cm(v_m: float) -> str:
    t = f"{v_m * 100.0:.1f}".replace(".", ",")
    return t.removesuffix(",0")


def _mm(v: float) -> str:
    t = f"{v:.1f}".replace(".", ",")
    return t.removesuffix(",0")


def detalhes_de_pilares(edificio) -> dict[str, dict]:
    """{nome do pilar: dados do detalhe}; o detalhe de pilares igualados («P1=P4=P9») vale para cada um deles.
    Documento de outro tipo ou sem dados legíveis fica de fora."""
    saida: dict[str, dict] = {}
    for doc in edificio.documentos:
        app = doc.aplicacao or {}
        if app.get("tipo") != "pilar" or not isinstance(app.get("dados"), dict):
            continue
        dados = app["dados"]
        if not isinstance(dados.get("lances"), list):
            continue
        nome = str(dados.get("nome") or doc.nome)
        for n in re.split(r"\s*[=,;]\s*", nome):
            if n:
                saida.setdefault(n, dados)
    return saida


def _forma_esperada(edificio, pilar) -> list[tuple[str, str, float, float]]:
    """(nome da ocorrência, id da planta, b, h) de cada lance do pilar na fôrma, de baixo para cima, pelos mesmos
    trechos do gerador do detalhe (`elementos.trechos_do_pilar`, da planta em que nasce até a em que morre, D-590): o
    lance é o da planta do topo, com a exceção da ocorrência do topo (pavimento tipo); o nível do detalhe é o topo."""
    from estructo.modelo import pavimento_tipo as pt
    from estructo.modelo.elementos import trechos_do_pilar
    saida = []
    for t in trechos_do_pilar(edificio, pilar):
        topo = t.topo
        if pilar.lance(topo.pavimento_id) is None:
            continue                         # lance que falta é da consistência (C-05)
        lance = pt.ler(pilar, topo.pavimento_id, topo.indice).lance(topo.pavimento_id)
        b = float(lance.b)
        h = b if pilar.forma == "Circular" else float(lance.h)      # circular: D = b (K.2e1)
        saida.append((topo.nome, topo.pavimento_id, b, h))
    return saida


def _ponto(pilar) -> tuple[float, float]:
    return float(pilar.x), float(pilar.y)


def _primeira_planta(pilar) -> str | None:
    return pilar.lances[0].pavimento_id if pilar.lances else None


def _oc(pilar, mensagem: str, pavimento_id: str | None = None) -> Ocorrencia:
    return Ocorrencia(pilar.id, pilar.nome, mensagem, pavimento_id or _primeira_planta(pilar), _ponto(pilar))


def _bitola_max(la: dict) -> float:
    canto = la.get("bitola_canto_mm")
    return max(float(la["bitola_mm"]), float(canto)) if canto is not None else float(la["bitola_mm"])


def _cobrimento_da_agua_mm(edificio) -> float:
    """Tabela 7.2, nota c (NBR 6118:2014 e 2023): superfícies em contato com a água do reservatório com o cobrimento
    da CAA IV; o do usuário no edifício, quando informado (`Edificio.cobrimentos_usuario`, mm)."""
    from estructo.normas import durabilidade_6118 as du
    usuario = getattr(edificio, "cobrimentos_usuario", {}).get(du.ELEMENTO_AGUA)
    if usuario is not None:
        return float(usuario)
    return du.cobrimento_nominal(edificio.caa_projeto, du.ELEMENTO_AGUA, edificio.norma,
                                 controle_rigoroso=edificio.controle_rigoroso).valor


def conferir(projeto, edificio) -> list[ItemConferencia]:
    del projeto                      # os itens desta fatia só leem o edifício
    pilares = list(edificio.pilares)
    detalhes = detalhes_de_pilares(edificio)
    pavs = {p.id: p for p in edificio.pavimentos}
    itens: list[ItemConferencia] = []
    sem_detalhe = "nenhum detalhe de pilar gerado; detalhe os pilares e confira de novo"

    # FR-PIL-01 ------------------------------------------------------------------------------------------------------
    d01 = "Todo pilar da fôrma com detalhe de armadura (pilaretes e transições inclusive)"
    if not pilares:
        itens.append(ItemConferencia("FR-PIL-01", d01, NAO_VERIFICAVEL, "edifício sem pilares"))
    elif not detalhes:
        itens.append(ItemConferencia("FR-PIL-01", d01, NAO_VERIFICAVEL, sem_detalhe))
    else:
        oc = []
        for p in pilares:
            if p.nome in detalhes or getattr(p, "desenho_tqs", None):     # T.8: desenho do DXF do TQS na folha
                continue
            oc.append(_oc(p, "pilar marcado para não detalhar; confirme que outro desenho o cobre" if not p.detalhar
                          else "pilar sem detalhe de armadura"))
        itens.append(item("FR-PIL-01", d01, oc, f"{len(pilares)} pilares com detalhe"))

    com_detalhe = [(p, detalhes[p.nome]) for p in pilares if p.nome in detalhes and not getattr(p, "armadura_tqs", None)]

    # FR-PIL-02 ------------------------------------------------------------------------------------------------------
    d02 = "Lances e seção do detalhe iguais aos da fôrma, piso a piso"
    if not com_detalhe:
        itens.append(ItemConferencia("FR-PIL-02", d02, NAO_VERIFICAVEL, sem_detalhe))
    else:
        oc = []
        for p, dados in com_detalhe:
            esperado = _forma_esperada(edificio, p)
            lances = dados["lances"]
            niveis_forma = [n for n, *_ in esperado]
            niveis_det = [str(la.get("nivel")) for la in lances]
            if niveis_forma != niveis_det:
                oc.append(_oc(p, f"lances do detalhe ({', '.join(niveis_det)}) diferentes dos da fôrma "
                                 f"({', '.join(niveis_forma)})"))
                continue
            for (nivel, pav_id, b, h), la in zip(esperado, lances):
                bd, hd = float(la["b"]), float(la["h"])
                if abs(bd - b) > TOL or abs(hd - h) > TOL:
                    oc.append(_oc(p, f"lance {nivel}: detalhe {_cm(bd)} × {_cm(hd)} cm, fôrma {_cm(b)} × {_cm(h)} cm",
                                  pav_id))
        itens.append(item("FR-PIL-02", d02, oc, f"{len(com_detalhe)} pilares conferidos"))

    # FR-PIL-03 ------------------------------------------------------------------------------------------------------
    d03 = "Lance de cima sem mais barras nem bitola maior que o de baixo"
    if not com_detalhe:
        itens.append(ItemConferencia("FR-PIL-03", d03, NAO_VERIFICAVEL, sem_detalhe))
    else:
        oc = []
        for p, dados in com_detalhe:
            lances = dados["lances"]
            for baixo, cima in pairwise(lances):
                nb, nc = int(baixo["n_barras"]), int(cima["n_barras"])
                fb, fc = _bitola_max(baixo), _bitola_max(cima)
                if nc > nb or fc > fb + 1e-9:
                    oc.append(_oc(p, f"lance {cima['nivel']} com {nc} ø {_mm(fc)} sobre {baixo['nivel']} com "
                                     f"{nb} ø {_mm(fb)}"))
        itens.append(item("FR-PIL-03", d03, oc, "armadura não cresce para cima em nenhum pilar"))

    # FR-PIL-04 ------------------------------------------------------------------------------------------------------
    d04 = "Pilar de seção quadrada com o mesmo número de barras nas duas direções"
    if not com_detalhe:
        itens.append(ItemConferencia("FR-PIL-04", d04, NAO_VERIFICAVEL, sem_detalhe))
    else:
        oc, quadrados = [], 0
        for p, dados in com_detalhe:
            for la in dados["lances"]:
                arr = la.get("arranjo")
                if la.get("forma", "retangular") != "retangular" or la.get("caixas") or not arr:
                    continue
                if abs(float(la["b"]) - float(la["h"])) > TOL:
                    continue
                quadrados += 1
                if int(arr[0]) != int(arr[1]):
                    oc.append(_oc(p, f"lance {la['nivel']} de {_cm(float(la['b']))} × {_cm(float(la['h']))} cm com "
                                     f"{arr[0]} barras numa face e {arr[1]} na outra"))
        itens.append(item("FR-PIL-04", d04, oc, f"{quadrados} lances quadrados, todos simétricos" if quadrados
                          else "nenhum lance de seção quadrada"))

    # FR-PIL-05 ------------------------------------------------------------------------------------------------------
    # Só o pilar com bloco ou sapata lançados embaixo (`pilares_do_modelo.fundacao_do_pilar`): sem eles (transição,
    # pilar sobre pilar ou cortina, fundação não lançada) o arranque é reto e sem gancho de propósito (D-581)
    d05 = "Pilar sobre bloco ou sapata com arranque e gancho no pé"
    if not com_detalhe:
        itens.append(ItemConferencia("FR-PIL-05", d05, NAO_VERIFICAVEL, sem_detalhe))
    else:
        from estructo.aplicacoes.pilares_do_modelo import fundacao_do_pilar
        oc, n = [], 0
        for p, dados in com_detalhe:
            if fundacao_do_pilar(edificio, p) is None:
                continue
            n += 1
            arm = dados.get("armacao") or {}
            if arm.get("tirante"):
                continue
            if dados.get("embutimento_arranque") is None:
                oc.append(_oc(p, "pilar sobre bloco ou sapata sem arranque no detalhe"))
            elif not int(arm.get("gancho_arranque_cm") or 0):
                oc.append(_oc(p, "arranque sem gancho no pé"))
        itens.append(item("FR-PIL-05", d05, oc, f"{n} pilares sobre bloco ou sapata com arranque e gancho" if n
                          else "nenhum pilar sobre bloco ou sapata lançados"))

    # FR-PIL-06 ------------------------------------------------------------------------------------------------------
    d06 = "Pilar no reservatório com o cobrimento das superfícies em contato com a água (tabela 7.2, nota c)"
    # HIPÓTESE CONSERVADORA (D-1068): o modelo não diz se a planta do tipo Reservatório é o fundo ou a tampa da caixa;
    # conta todo pilar com lance que chega a ela ou sai dela, e o cobrimento do detalhe é um só no pilar todo
    def _toca_reservatorio(p) -> bool:
        from estructo.modelo.elementos import trechos_do_pilar
        return any(getattr(pavs.get(i.pavimento_id), "tipo", "") == RESERVATORIO
                   for t in trechos_do_pilar(edificio, p) for i in (t.base, t.topo))
    no_reservatorio = [p for p in pilares if _toca_reservatorio(p)]
    if not no_reservatorio:
        itens.append(item("FR-PIL-06", d06, [], "nenhum pilar atravessa pavimento do tipo Reservatório"))
    else:
        from estructo.pilares.dimensionamento import cobrimento_do_pilar
        exigido = _cobrimento_da_agua_mm(edificio)
        oc = []
        for p in no_reservatorio:
            dados = detalhes.get(p.nome)
            c = float(dados["cobrimento"]) if dados and dados.get("cobrimento") is not None \
                else cobrimento_do_pilar(edificio, p)
            if c * 1000.0 < exigido - 1e-6:
                pav = next((pv.id for pv in edificio.pavimentos if pv.tipo == RESERVATORIO), None)
                oc.append(_oc(p, f"cobrimento {_mm(c * 1000.0)} mm no trecho do reservatório; a nota c da tabela 7.2 "
                                 f"pede {_mm(exigido)} mm", pav))
        itens.append(item("FR-PIL-06", d06, oc, f"{len(no_reservatorio)} pilares com cobrimento ≥ {_mm(exigido)} mm"))

    # FR-PIL-07 (FR.2a): acréscimo nas barras do 1º lance sobre sapata (critério `pilares_acrescimo_sapata`, D-1063) --
    d07 = "Acréscimo nas barras e no ℓe do 1º lance sobre sapata"
    from estructo.aplicacoes.pilares_do_modelo import (
        fundacao_do_pilar,
        morre_no_reservatorio,
    )
    from estructo.modelo.elementos import Sapata
    sobre_sapata = [(p, d) for p, d in com_detalhe if isinstance(fundacao_do_pilar(edificio, p), Sapata)]
    if not com_detalhe:
        itens.append(ItemConferencia("FR-PIL-07", d07, NAO_VERIFICAVEL, sem_detalhe))
    elif not sobre_sapata:
        itens.append(item("FR-PIL-07", d07, [], "nenhum pilar sobre sapata lançada"))
    else:
        sem = [p for p, d in sobre_sapata if not int((d.get("armacao") or {}).get("acrescimo_sapata_cm") or 0)]
        if sem:
            # padrão desligado por decisão do Eng. Rodrigo (D-1063): não é alerta, mas a cota tem de estar confirmada
            itens.append(ItemConferencia(
                "FR-PIL-07", d07, NAO_VERIFICAVEL,
                f"acréscimo desligado nos critérios em {len(sem)} pilares sobre sapata; confirmar a cota das sapatas"))
        else:
            itens.append(item("FR-PIL-07", d07, [], f"{len(sobre_sapata)} pilares sobre sapata com o acréscimo"))

    # FR-PIL-08 (FR.2a): pilar que morre no fundo do reservatório (critério `pilares_traspasse_reservatorio`, D-1069) --
    d08 = "Pilar que morre no fundo do reservatório com as barras subindo nas paredes e estribos até o nível"
    no_fundo = [(p, d) for p, d in com_detalhe if morre_no_reservatorio(edificio, p)]
    if not com_detalhe:
        itens.append(ItemConferencia("FR-PIL-08", d08, NAO_VERIFICAVEL, sem_detalhe))
    else:
        oc = []
        for p, d in no_fundo:
            v = int((d.get("armacao") or {}).get("topo_reservatorio_cm") or 0)
            if v < TRASPASSE_RESERVATORIO_CM:
                pav = p.morre_pavimento_id
                oc.append(_oc(p, (f"barras sobem só {v} cm acima do fundo do reservatório" if v else
                                  "barras terminam no fundo do reservatório")
                              + f"; o procedimento pede {TRASPASSE_RESERVATORIO_CM} cm", pav))
        itens.append(item("FR-PIL-08", d08, oc, f"{len(no_fundo)} pilares com as barras {TRASPASSE_RESERVATORIO_CM} cm "
                                                "acima do fundo" if no_fundo else "nenhum pilar morre no reservatório"))

    # FR-PIL-09 (FR.2c1): emendas de 2·ℓb no pilar em balanço, travado numa só direção (β ≥ 2 em alguma direção),
    # de tração e compressão ou de compatibilização (critério `pilares_traspasse_balanco`, D-1161) -----------------
    d09 = "Emendas de 2·ℓb em pilar em balanço, tracionado ou travado numa só direção"
    from estructo.aplicacoes.pilares_do_modelo import FLAMBAGEM_BALANCO, TRABALHO_2LB

    def _pede_2lb(p) -> bool:
        beta = max(float(getattr(p, "flambagem_x", 1.0) or 1.0), float(getattr(p, "flambagem_y", 1.0) or 1.0))
        return beta >= FLAMBAGEM_BALANCO - 1e-9 or getattr(p, "trabalho", "") in TRABALHO_2LB \
            or getattr(p, "trabalho", "") == "Só tração (tirante)"
    pedem = [(p, d) for p, d in com_detalhe if _pede_2lb(p)]
    if not com_detalhe:
        itens.append(ItemConferencia("FR-PIL-09", d09, NAO_VERIFICAVEL, sem_detalhe))
    else:
        from estructo.aplicacoes.pilares_do_modelo import _fck
        from estructo.pilares.armacao import traspasse_tracao_cm
        oc = []
        for p, d in pedem:
            fck = _fck(edificio, p)
            curtas = [(e, traspasse_tracao_cm(fck, float(e["bitola_mm"]))) for e in
                      (d.get("armacao") or {}).get("emendas") or ()]
            curtas = [(e, t) for e, t in curtas if int(e.get("comprimento_cm") or 0) < t]
            if curtas:
                e, t = curtas[0]
                oc.append(_oc(p, f"{len(curtas)} emendas mais curtas que 2·ℓb ({e['comprimento_cm']} cm < {t} cm, "
                                 f"φ{float(e['bitola_mm']):g}, 9.5.2.2); o procedimento pede 2·ℓb no pilar em balanço, "
                                 "tracionado ou de compatibilização", None))
        itens.append(item("FR-PIL-09", d09, oc,
                          f"{len(pedem)} pilares em balanço ou tracionados com emendas de 2·ℓb (o travamento pelas "
                          "vigas não é lido: marcar β = 2 no pilar travado numa só direção)" if pedem else
                          "nenhum pilar marcado em balanço (β ≥ 2), tracionado ou de compatibilização; o travamento "
                          "pelas vigas não é lido"))

    # FR-PIL-10: o modelo não tem bloco de transição ---------------------------------------------------------------
    itens.append(ItemConferencia("FR-PIL-10", "Barras do pilar de transição 10 cm abaixo do topo do bloco",
                                 NAO_VERIFICAVEL, "o modelo não tem bloco de transição; conferir à mão"))
    return itens
