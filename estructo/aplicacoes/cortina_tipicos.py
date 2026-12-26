"""P.6h3b: detalhes típicos e método executivo da cortina de estacas, «exatamente como no modelo» do escritório (pedido do
Eng. Rodrigo de 27/11/2026, com as pranchas 0018-SCO-PB-002/003 de cortina). Sem Qt.

O desenho é o do escritório, na biblioteca de detalhes típicos dele (`detalhes_tipicos.biblioteca_do_escritorio`), como
detalhe típico paramétrico (`desenho.tipico_parametrico`; cadastrado pelo `tools/tipico_de_dxf.py`): a ligação das vigas
com a contenção, o corte AA na etapa final de escavação, o corte genérico das estacas, o método executivo com a tabela
dos trechos, a sequência de escavação e o arrasamento. Aqui só os valores do projeto:

- TIPOLOGIA: «ESPAÇADAS» ou «JUSTAPOSTAS» (o título do método executivo e o item 2);
- ESTACAS: «E1 ATÉ En», n = as estacas de todos os trechos;
- ESCAVACAO e FICHA: as do trecho de maior escavação («solução para o trecho» do corte genérico);
- NIVEL_TOPO e COTA_PONTA: o topo da viga de coroamento e o pé mais fundo, em cota absoluta; NIVEL_TOPO_NOME, o nome
  do pavimento da cortina («NÍVEL TÉRREO» no modelo); NIVEL_TERRENO, o nível do terreno na obra («VAR» no modelo) =
  o topo (o solo contido chega ao topo da viga, como no corte típico);
- o item 5 (preenchimento do vão entre as estacas, com os croquis) só na espaçada (pedido do Eng. Rodrigo, 27/11/2026:
  «isso varia se é estaca espaçada, justaposta ou secante»): região condicional do modelo;
- NIVEL_1/NIVEL_2 (e os nomes): o do meio (subsolo 1 no modelo) é o pavimento intermediário acima do fundo, em
  branco sem pavimento; o de baixo, o fundo da escavação (pedido do Eng. Rodrigo, 27/11/2026); COTA_VIGAS_k: o nível menos a maior altura das vigas dele (a cota
  de escavação para executar a linha de vigas; no modelo, −3,06 − 0,80 = −3,86);
- tabela «trechos»: por trecho, a viga de coroamento (escavação = topo − h, execução = topo) e, por pavimento
  intermediário, a linha de vigas dele (escavação = nível − h das vigas, execução = nível).
"""
from __future__ import annotations

import math

from estructo.aplicacoes import cortina_desenho as cd
from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import tipico_parametrico as tp

NOME_MODELO = "Cortina de estacas - detalhes típicos e método executivo"
CATEGORIA = "Contenções"
TIPOLOGIA = {"Justaposta": "JUSTAPOSTAS", "Espaçada": "ESPAÇADAS", "Secante": "SECANTES"}
FOLGA = 0.01                    # m, pavimento «entre» o topo e o pé


def _m(v: float) -> str:
    return f"{cd._cota_abs(v)}m"


def _niveis(edificio, topo: float, pe: float) -> list[tuple[str, float, float]]:
    """(nome, nível, cota de escavação da linha de vigas) dos pavimentos entre o topo e o pé, de cima para baixo."""
    saida = []
    for pav in sorted(edificio.pavimentos, key=lambda p: -p.cota):
        if pe + FOLGA < pav.cota < topo - FOLGA:
            h = max((float(getattr(v, "h", 0.0) or 0.0) for v in getattr(pav, "vigas", None) or []), default=0.0)
            saida.append((f"NÍVEL {pav.nome.upper()}", float(pav.cota), float(pav.cota) - h))
    return saida


def _nome_do_topo(edificio, cota_planta: float) -> str:
    """«NÍVEL <pavimento>» do pavimento da cortina (no modelo, «NÍVEL TÉRREO»)."""
    pav = min(edificio.pavimentos, key=lambda p: abs(p.cota - cota_planta), default=None)
    return f"NÍVEL {pav.nome.upper()}" if pav is not None else "NÍVEL DO TOPO"


def valores(edificio, cortina, resultado, cota_planta: float) -> tuple[dict, dict]:
    """(campos, tabelas) do modelo para a cortina dimensionada."""
    segs = resultado.projeto_app["segments"]
    n = len(resultado.trechos)
    dados = [cd.dados_do_trecho(cortina, t, s, cota_planta) for t, s in zip(resultado.trechos, segs)]
    topo = max(d["topo"] for d in dados)
    pe = min(d["pe"] for d in dados)
    rege = max(dados, key=lambda d: d["H"])
    niveis = _niveis(edificio, topo, pe)
    # Pedido do Eng. Rodrigo (27/11/2026): o nível de BAIXO dos cortes (o 2º, «subsolo 02» no modelo) é o fundo da
    # escavação; o do meio, o pavimento intermediário acima dele (em branco sem pavimento, cortina em balanço; D-601)
    fundo = rege["fundo"]
    acima = [nv for nv in niveis if nv[1] > fundo + FOLGA]
    no_fundo = [nv for nv in niveis if abs(nv[1] - fundo) <= FOLGA]
    n2 = no_fundo[0] if no_fundo else ("FUNDO DA\nESCAVAÇÃO", fundo, fundo)   # em duas linhas (Eng. Rodrigo, 27/11)
    n1 = acima[-1] if acima else ("", None, None)
    total = sum(cd._proprias(d) for d in dados)
    campos = {
        "TIPOLOGIA": TIPOLOGIA.get(cortina.tipologia, cortina.tipologia.upper()),
        "ESTACAS": f"E1 ATÉ E{total}",
        "ESCAVACAO": f"{rege['H']:.2f}m".replace(".", ","),
        "FICHA": f"{rege['ficha']:.2f} m".replace(".", ","),
        "NIVEL_TOPO": _m(topo), "COTA_PONTA": _m(pe), "NIVEL_TERRENO": _m(topo),
        "NIVEL_TOPO_NOME": _nome_do_topo(edificio, cota_planta),
        "NIVEL_1_NOME": n1[0], "NIVEL_1": _m(n1[1]) if n1[1] is not None else "",
        "COTA_VIGAS_1": _m(n1[2]) if n1[2] is not None else "",
        "NIVEL_2_NOME": n2[0], "NIVEL_2": _m(n2[1]) if n2[1] is not None else "",
        "COTA_VIGAS_2": _m(n2[2]) if n2[2] is not None else "",
    }
    linhas, inicio = [], 1
    for k, d in enumerate(dados):
        faixa = f"E{inicio} À E{inicio + cd._proprias(d) - 1}"
        inicio += cd._proprias(d)
        nome = cd.nome_trecho(cortina, k, n)
        linhas.append([nome, faixa, cd._cota_abs(d["arrasamento"]), f"{cd._cota_abs(d['topo'])} m"])
        for _nome, nivel, escav in niveis:
            if d["pe"] < nivel < d["topo"]:
                linhas.append([nome, faixa, cd._cota_abs(escav), f"{cd._cota_abs(nivel)} m"])
    return campos, {"trechos": linhas}


def documento(edificio, cortina, resultado, cota_planta: float, biblioteca=None):
    """O documento dos detalhes típicos da cortina, ou None quando o modelo não está na biblioteca do escritório."""
    modelo = dt.procurar(biblioteca if biblioteca is not None else dt.biblioteca_do_escritorio(), NOME_MODELO,
                         CATEGORIA)
    if modelo is None:
        return None
    campos, tabelas = valores(edificio, cortina, resultado, cota_planta)
    doc = tp.preencher(modelo, campos, tabelas, nome=f"{cortina.nome} DETALHES TÍPICOS")
    doc.aplicacao = {"tipo": "cortina", "parte": "tipicos", "modelo": modelo.id, "campos": campos,
                     "tabelas": tabelas, "objetos": [o.id for o in doc.objetos]}
    return doc



# ------------------------------------------------------------------------------------------------- atirantada (P.6h8d)
# Pedido do Eng. Rodrigo (28/11/2026), com o DET-TIRANTES: «o exemplo na verdade são das notas gerais, iguais ao da
# cortina em balanço». O modelo do escritório tem três partes (o desenho inteiro não cabe numa folha A0 a 1:75):
PARTES_ATIRANTADA = ("Cortina atirantada - cortes e vigas de ancoragem", "Cortina atirantada - método executivo",
                     "Cortina atirantada - ligações, tubos de injeção e notas")
ITEM_INICIAL_SEQUENCIA = 8      # os itens 1 a 7 do modelo (limpeza … preenchimento entre as estacas) são fixos
KN_POR_TF = 9.80665
CARATER = {"provisoria": "TIRANTE PROVISÓRIO", "permanente": "TIRANTE PERMANENTE"}


def _tf(kn: float) -> str:
    """Carga em tf como no modelo («58 tf»): inteira a partir de 10 tf, senão com uma casa."""
    v = kn / KN_POR_TF
    return f"{v:.0f} tf" if v >= 10.0 - 0.05 else f"{v:.1f} tf".replace(".", ",")


def _metros(v: float) -> str:
    return f"{v:.2f}".replace(".", ",")


def _cota(v: float) -> str:
    """Cota como no modelo da atirantada («+0,00», «-11,96»), sem a unidade."""
    return cd._cota_abs(v)


def _tir(a: int, b: int, ate: str) -> str:
    return f"TIR-{a:02d} {ate} TIR-{b:02d}" if b > a else f"TIR-{a:02d}"


def _numeracao(resultado, cortina) -> list[dict]:
    """Os tirantes numerados TIR-01, TIR-02… por trecho e, dentro dele, por linha (no modelo, um trecho: a 1ª linha
    TIR-01 a 54, a 2ª TIR-55 a 108). [{trecho, k, linhas: [{linha, n, de, ate}], de, ate}]."""
    from estructo.fundacoes.cortinas import longarina as lg
    n_tr = len(resultado.trechos)
    saida, prox = [], 1
    for k, (t, seg) in enumerate(zip(resultado.trechos, resultado.projeto_app["segments"])):
        linhas = []
        inicio = prox
        for q in lg.quantitativo_tirantes(t, seg):
            linhas.append({"linha": q.linha, "n": q.n, "de": prox, "ate": prox + q.n - 1})
            prox += q.n
        saida.append({"trecho": cd.nome_trecho(cortina, k, n_tr), "k": k, "linhas": linhas, "de": inicio,
                      "ate": prox - 1})
    return saida


def _carga_de_trabalho(trecho, linha: int) -> float | None:
    """kN por tirante: a maior força axial característica da linha nas fases do motor (T = Rk/m·s_t/cos α)."""
    ts = [float(r["T"]) for f in trecho.analise["resumo"].get("reacoes_fases") or () for r in f.get("reacoes") or ()
          if r.get("linha") == linha and r.get("T") is not None]
    return max(ts) if ts else None


def _monobarra(A_s_mm2: float, f_yk: float) -> str:
    phi = math.sqrt(4.0 * A_s_mm2 / math.pi)
    return f"Ø {phi:.0f} mm (A = {A_s_mm2:.0f} mm², fyk = {f_yk:.0f} MPa)"


def _solucao(d: dict, seg: dict, trecho) -> str:
    """A «solução para o trecho» do corte genérico, linha a linha (o texto do modelo, com os valores do trecho)."""
    linhas = seg["cortina"].get("linhas_tirante") or ()
    def por_linha(f):
        return [f"\t{j + 1}ª linha: {f(j, l)}" for j, l in enumerate(linhas)]
    def carga(j, _l):
        T = _carga_de_trabalho(trecho, j + 1)
        return _tf(T) if T is not None else "—"
    blocos = [
        ["SOLUÇÃO PARA O TRECHO:", f"a. Ficha adotada: {_metros(d['ficha'])} metros"],
        ["b. profundidade das linhas de tirantes:",
         *por_linha(lambda j, l: f"{_metros(float(l['z']))} m (cota {_cota(d['topo'] - float(l['z']))}m)")],
        ["c. espaçamento entre os tirantes na", "horizontal:",
         *por_linha(lambda j, l: f"a cada {_metros(float(l['s_t']))} metros")],
        ["d. carga de incorporação das linhas de", "tirantes:",
         *por_linha(lambda j, l: _tf(float(l["P0"])))],
        ["e. carga de trabalho das linhas de", "tirantes:", *por_linha(carga)],
        ["f. armadura dos tirantes em", "monobarra:",
         *por_linha(lambda j, l: _monobarra(float(l["A_s"]), float(l["f_yk"])))],
        ["g. comprimentos dos trechos livres (L.L.) e ancorado", "\t(L.A.) dos tirantes:",
         *por_linha(lambda j, l: f"L.L. = {_metros(float(l['L_l']))} m e L.A. = {_metros(float(l['L_b']))} m")],
    ]
    return "\n\n".join("\n".join(b) for b in blocos)


def _pavimentos_entre(edificio, fundo: float, topo: float) -> list:
    """Os pavimentos entre o fundo da escavação e o topo (exclusive), de baixo para cima (as lajes que travam)."""
    return sorted((p for p in edificio.pavimentos if fundo + FOLGA < p.cota < topo - FOLGA), key=lambda p: p.cota)


def _nome_do_pavimento(edificio, cota: float) -> str:
    pav = min(edificio.pavimentos, key=lambda p: abs(p.cota - cota), default=None)
    return pav.nome.upper() if pav is not None else "TOPO"


def _nivel_intermediario(edificio, d: dict) -> float | None:
    """A cota do pavimento do meio dos cortes (o NIVEL_1 de `valores`): o mais baixo acima do fundo da escavação."""
    acima = [nv for nv in _niveis(edificio, d["topo"], d["pe"]) if nv[1] > d["fundo"] + FOLGA]
    return acima[-1][1] if acima else None


def valores_atirantada(edificio, cortina, resultado, cota_planta: float) -> tuple[dict, dict]:
    """(campos, tabelas) das três partes do modelo da cortina atirantada (P.6h8d). O corte AA, a «solução para o
    trecho» e a sequência de escavação são os do trecho de maior escavação (como os cortes do modelo em balanço);
    a tabela do item 4 tem todos os trechos. Hipóteses (D-781): o nível de escavação para executar a linha de
    tirantes é o da fase do cálculo que a instala (cota da linha − a folga do critério «cortinas_folga_fase_tirante»);
    o nível de execução é a cota da linha; a carga de trabalho é a maior força característica do tirante nas fases."""
    segs = resultado.projeto_app["segments"]
    dados = [cd.dados_do_trecho(cortina, t, s, cota_planta) for t, s in zip(resultado.trechos, segs)]
    campos, _tab = valores(edificio, cortina, resultado, cota_planta)
    k_rege = max(range(len(dados)), key=lambda k: dados[k]["H"])
    d, seg, t = dados[k_rege], segs[k_rege], resultado.trechos[k_rege]
    topo = max(x["topo"] for x in dados)
    pe = min(x["pe"] for x in dados)
    for campo in ("NIVEL_TOPO", "COTA_PONTA", "NIVEL_TERRENO", "NIVEL_1", "NIVEL_2"):   # «+0,00», sem o «m»
        campos[campo] = campos[campo][:-1] if campos[campo].endswith("m") else campos[campo]
    campos["NIVEL_TOPO"], campos["NIVEL_TERRENO"], campos["COTA_PONTA"] = _cota(topo), _cota(topo), _cota(pe)
    numeracao = _numeracao(resultado, cortina)
    linhas_rege = seg["cortina"].get("linhas_tirante") or ()
    folga = float(seg["criteria"]["cortina"]["tirantes"]["folga_fase"])
    for j in (1, 2):                                       # o corte AA do modelo tem duas linhas de tirantes
        nl = next((x for x in numeracao[k_rege]["linhas"] if x["linha"] == j), None)
        lin = linhas_rege[j - 1] if j <= len(linhas_rege) else None
        T = _carga_de_trabalho(t, j) if lin is not None else None
        campos[f"TIR_{j}"] = _tir(nl["de"], nl["ate"], "À") if nl else ""
        campos[f"CARATER_{j}"] = CARATER.get(str(lin.get("carater")), "TIRANTE") if lin is not None else ""
        campos[f"CARGA_{j}"] = f"CARGA DE TRABALHO= {_tf(T)}" if T is not None else ""
    # as cotas do corte AA (no modelo medem o desenho do exemplo; aqui os valores do projeto, em cm como as cotas do
    # Estructo): profundidade das linhas, a cadeia linha 1 → pavimento intermediário → linha 2 → fundo (só quando
    # o pavimento fica entre as linhas, como no modelo; senão em branco), a ficha e o diâmetro da estaca
    def cm(v):
        return f"{v * 100.0:.0f}"
    zs = [float(l["z"]) for l in linhas_rege[:2]]
    for j in (1, 2):
        lin = linhas_rege[j - 1] if j <= len(linhas_rege) else None
        campos[f"LL_{j}"] = _metros(float(lin["L_l"])) if lin is not None else ""
        campos[f"LA_{j}"] = _metros(float(lin["L_b"])) if lin is not None else ""
    branco = " "                                           # cota sem texto (a medida viva mediria o modelo)
    campos["COTA_Z1"] = cm(zs[0]) if zs else branco
    campos["COTA_Z2"] = cm(zs[1]) if len(zs) > 1 else branco
    # o pavimento do meio do corte AA fica, no modelo, entre a 1ª e a 2ª linha (o Subsolo 01 a −3,60 entre −1,80 e
    # −5,40): na atirantada, o pavimento entre as duas linhas; sem ele, o do modelo em balanço (`valores`)
    entre = [p for p in _pavimentos_entre(edificio, d["fundo"], d["topo"])
             if len(zs) > 1 and d["topo"] - zs[1] + FOLGA < p.cota < d["topo"] - zs[0] - FOLGA]
    if entre:
        campos["NIVEL_1_NOME"], campos["NIVEL_1"] = f"NÍVEL {entre[-1].nome.upper()}", _cota(entre[-1].cota)
    _n1_cota = entre[-1].cota if entre else _nivel_intermediario(edificio, d)
    n1 = d["topo"] - float(_n1_cota) if _n1_cota is not None else None
    fundo = d["topo"] - d["fundo"]
    if len(zs) > 1 and n1 is not None and zs[0] < n1 < zs[1] < fundo:
        campos["COTA_Z1_N1"], campos["COTA_N1_Z2"] = cm(n1 - zs[0]), cm(zs[1] - n1)
    else:
        campos["COTA_Z1_N1"] = campos["COTA_N1_Z2"] = branco
    campos["COTA_Z2_FUNDO"] = cm(fundo - zs[1]) if len(zs) > 1 and fundo > zs[1] else branco
    campos["COTA_FICHA"] = cm(d["ficha"])
    campos["COTA_D"] = cm(d["D"])
    # croquis em planta do item 7 (pedido de 28/11/2026): as estacas no passo do projeto, entre eixos / diâmetro
    # (justaposta 1: encostadas, a manta do modelo cai nas juntas)
    campos[tp.CAMPO_PASSO_ESTACAS] = d["s"] / d["D"]
    campos["SOLUCAO"] = _solucao(d, seg, t)
    # sequência de escavação: por linha, a escavação até a cota de execução, a viga de ancoragem (a linha na altura
    # da viga de coroamento não tem: a própria viga a carrega) e a linha; depois as fundações e as lajes de baixo
    # para cima, travando as estacas; a laje do topo e o desligamento dos provisórios são itens fixos do modelo
    from estructo.fundacoes.cortinas.motor.cortina import viga_coroamento as VG
    z_arr = VG.z_arrasamento(seg)
    seq, item = [], ITEM_INICIAL_SEQUENCIA
    for j, lin in enumerate(linhas_rege, start=1):
        exec_ = d["topo"] - float(lin["z"])
        seq.append(f"{item} - ESCAVAÇÃO DO TERRENO ATÉ A COTA DE EXECUÇÃO DA {j}ª LINHA DE TIRANTES "
                   f"({_cota(exec_ - folga)}m).")
        if float(lin["z"]) > z_arr + 1e-3:
            seq.append(f"\t{item}.1 EXECUÇÃO DA VIGA DE ANCORAGEM DA {j}ª LINHA DE TIRANTES")
        seq += ["", f"{item + 1} - EXECUÇÃO DA {j}ª LINHA DE TIRANTES", ""]
        item += 2
    seq += [f"{item} - EXECUÇÃO DAS FUNDAÇÕES.", ""]
    item += 1
    for pav in _pavimentos_entre(edificio, d["fundo"], d["topo"]):
        seq += [f"{item} - EXECUÇÃO DE PILARES, VIGAS E DA LAJE DO {pav.nome.upper()} TRAVANDO AS ESTACAS DE "
                "CONTENÇÃO.", ""]
        item += 1
    campos["SEQUENCIA"] = "\n".join(seq[:-1])
    campos["ITEM_TOPO"] = str(item)
    campos["PAV_TOPO"] = _nome_do_pavimento(edificio, cota_planta)
    item += 1
    provisorios = any(str(l.get("carater")) == "provisoria" for s_ in segs
                      for l in s_["cortina"].get("linhas_tirante") or ())
    if provisorios:
        campos["ITEM_DESLIGAMENTO"] = f"{item} - DESLIGAMENTO DOS TIRANTES PROVISÓRIOS."
        item += 1
    else:
        campos["ITEM_DESLIGAMENTO"] = ""
    campos["ITEM_FINAL"] = str(item)
    campos["N_TIRANTES"] = str(numeracao[-1]["ate"] if numeracao and numeracao[-1]["ate"] >= 1 else 0)
    # item 4: por trecho, uma linha por linha de tirantes (a 1ª coluna mesclada: o trecho e os tirantes dele)
    linhas_tab = []
    for x, dd, s_ in zip(numeracao, dados, segs):
        cab = f"{x['trecho']}\n{_tir(x['de'], x['ate'], 'ATÉ')}"
        f_ = float(s_["criteria"]["cortina"]["tirantes"]["folga_fase"])
        for nl, lin in zip(x["linhas"], s_["cortina"].get("linhas_tirante") or ()):
            ex = dd["topo"] - float(lin["z"])
            linhas_tab.append([cab, _tir(nl["de"], nl["ate"], "ATÉ"), _cota(ex - f_), _cota(ex)])
    return campos, {"tirantes": linhas_tab}


def documentos(edificio, cortina, resultado, cota_planta: float, biblioteca=None) -> list | None:
    """Os documentos dos detalhes típicos da cortina: o do modelo em balanço (um) ou, com linhas de tirantes, as
    partes do modelo da atirantada que estão na biblioteca. None quando nenhum modelo está lá."""
    bib = biblioteca if biblioteca is not None else dt.biblioteca_do_escritorio()
    if not getattr(cortina, "linhas_tirante", None):
        doc = documento(edificio, cortina, resultado, cota_planta, bib)
        return None if doc is None else [doc]
    modelos = [m for m in (dt.procurar(bib, nome, CATEGORIA) for nome in PARTES_ATIRANTADA) if m is not None]
    if not modelos:
        return None
    campos, tabelas = valores_atirantada(edificio, cortina, resultado, cota_planta)
    saida = []
    for m in modelos:
        parte = m.nome.split(" - ", 1)[1].upper()
        doc = tp.preencher(m, campos, tabelas, nome=f"{cortina.nome} {parte}")
        doc.aplicacao = {"tipo": "cortina", "parte": "tipicos", "modelo": m.id, "campos": campos,
                         "tabelas": tabelas, "objetos": [o.id for o in doc.objetos]}
        saida.append(doc)
    return saida


AVISO_SEM_MODELO = (f"os detalhes típicos e o método executivo não foram gerados: o modelo «{NOME_MODELO}» não está "
                    f"na biblioteca de detalhes típicos do escritório (categoria {CATEGORIA})")
AVISO_SEM_MODELO_ATIRANTADA = ("os detalhes típicos e o método executivo da cortina atirantada não foram gerados: "
                               f"nenhuma parte do modelo ({'; '.join(PARTES_ATIRANTADA)}) está na biblioteca de "
                               f"detalhes típicos do escritório (categoria {CATEGORIA})")

__all__ = ["documento", "documentos", "valores", "valores_atirantada", "NOME_MODELO", "CATEGORIA", "AVISO_SEM_MODELO",
           "AVISO_SEM_MODELO_ATIRANTADA", "PARTES_ATIRANTADA"]
