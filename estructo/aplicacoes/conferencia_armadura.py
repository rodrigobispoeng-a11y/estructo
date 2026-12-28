"""Conferência da armadura adotada × calculada no editor de armaduras (pedido do Eng. Rodrigo, 22/11/2026). Sem Qt.

O detalhe gerado pelo processamento guarda, em `doc.aplicacao["exigido"]`, a área de aço que o dimensionamento pediu
em cada posição (a maior das combinações, com a combinação que a pediu). O engenheiro edita o detalhe (bitola,
quantidade, espaçamento) e a conferência compara, posição a posição, a área adotada com a exigida:

    As,adot = n · π · ø² / 4                       (área da barra pela bitola nominal, NBR 7480:2022, Tabela B.1)
    atende  ⇔  As,adot ≥ As,req

`As,req` é a do motor da família, sem recalcular: na sapata, o `req` do SapataCalc (a maior entre a de flexão e a
mínima da NBR 6118:2023, 17.3.5.2.1, já com os acréscimos da ancoragem e do tirante quando houver), na largura
inteira da malha ou da faixa.

Blocos (P.15d2): a exigência é por marca («N2»), de `blocos.armacao.exigencias`, e a adotada sai dos ferros do próprio
desenho, para a conferência valer também na edição gráfica (bitola, quantidade, faixa ou ferro apagado).

Formato de `exigido` (JSON, cm² e m): {chave: {"req": cm², "combinacao": nome, "descricao": texto}}; a chave é a da
malha da sapata («inferior_x»...), «faixa_<pilar>» para a faixa sob o pilar ou «N<marca>» nos blocos.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

TOLERANCIA = 1e-6          # cm²: igualdade de áreas na conferência (arredondamento do JSON)


def area_barra_cm2(phi_mm: float) -> float:
    """Área nominal da barra, cm²: π·ø²/4 com ø em cm (NBR 7480:2022, Tabela B.1: ø12,5 → 1,227 cm²)."""
    return math.pi * (phi_mm / 10.0) ** 2 / 4.0


@dataclass(frozen=True)
class LinhaConferencia:
    chave: str
    descricao: str              # «Malha inferior, barras paralelas a x», «Faixa sob P1»
    arranjo: str                # «9 ø12,5 c/14,1»
    adotada: float              # cm²
    requerida: float | None     # cm²; None = posição sem exigência guardada (não conferida)
    combinacao: str = ""

    @property
    def atende(self) -> bool | None:
        if self.requerida is None:
            return None
        return bool(self.adotada >= self.requerida - TOLERANCIA)      # numpy: `aviso` compara com `is False`

    @property
    def razao(self) -> float | None:
        """As,adot / As,req (≥ 1 atende)."""
        if not self.requerida:
            return None
        return self.adotada / self.requerida

    def aviso(self) -> str | None:
        """Texto para a Central de avisos e a confirmação ao gravar; None se atende ou não há exigência."""
        if self.atende is not False:
            return None
        return (f"{self.descricao}: adotada {_br(self.adotada)} cm² < calculada {_br(self.requerida)} cm²"
                + (f" ({self.combinacao})" if self.combinacao else ""))


def _br(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def arranjo_texto(n: int, phi: float, s_m: float | None) -> str:
    texto = f"{n} ø{phi:g}".replace(".", ",")
    if s_m:
        texto += f" c/{_br(s_m * 100, 1)}"
    return texto


# --- sapatas ----------------------------------------------------------------------------------------------------------

def exigencias_sapata(analise: dict) -> dict:
    """{chave: {"req", "combinacao", "descricao"}} da análise do motor do SapataCalc (`analysis.analisar`): em cada malha
    e em cada faixa sob pilar, a maior área requerida entre as combinações (cm², na largura toda). A faixa que é
    parcela da malha transversal única (`na_malha`) não tem exigência própria: a malha a cobre."""
    from estructo.aplicacoes import sapata as sp
    saida: dict = {}

    def guardar(chave, req, caso, descricao):
        if req is None:
            return
        req = float(req)
        if chave not in saida or req > saida[chave]["req"]:
            saida[chave] = {"req": req, "combinacao": str(caso or ""), "descricao": descricao}
    for r in analise.get("results") or []:
        det = r.get("design")
        if not det:
            continue
        caso = r.get("case")
        for chave, a in (det.get("armaduras") or {}).items():
            guardar(chave, a.get("req"), caso, sp.NOME_MALHA.get(chave, chave))
        for f in det.get("faixas") or []:
            ar = f.get("arranjo") or {}
            if ar.get("na_malha"):
                continue
            # req_m: m²/m (SapataCalc, structure.py, já com o tirante das bielas); sem ela, max(As, As,mín) em cm²
            if f.get("req_m") is not None and f.get("largura"):
                req = f["req_m"] * f["largura"] * 1e4
            else:
                req = max(f.get("As") or 0.0, f.get("As_min") or 0.0) or None
            guardar(f"faixa_{f.get('pilar')}", req, caso, f"Faixa transversal sob {f.get('pilar')}")
    return saida


def juntar(*exigidos: dict) -> dict:
    """Elementos iguais num detalhe só («S1=S2»): em cada posição, a maior exigência dos membros; na exigência por ferro
    (blocos), a maior de cada grupo de barras."""
    saida: dict = {}
    for ex in exigidos:
        for chave, v in (ex or {}).items():
            atual = saida.get(chave)
            if atual is None:
                saida[chave] = dict(v)
            elif v.get("ferros") and atual.get("ferros"):
                ferros = dict(atual["ferros"])
                for id_, r in v["ferros"].items():
                    antes = ferros.get(id_, r)["lotes"]
                    lotes = ([max(a, b) for a, b in zip(antes, r["lotes"])] if len(antes) == len(r["lotes"])
                             else max(antes, r["lotes"], key=sum))
                    ferros[id_] = dict(r, lotes=lotes)
                saida[chave] = _somada(dict(atual, ferros=ferros))
            elif v["req"] > atual["req"]:
                saida[chave] = dict(v)
    return saida


def conferir_sapata(dados, exigido: dict | None) -> list[LinhaConferencia]:
    """As linhas da conferência da sapata (`aplicacoes.sapata.SapataDados`): as malhas ativas na ordem da janela e
    as faixas sob os pilares. Exigência de malha desligada no detalhe também aparece (adotada 0: não atende)."""
    from estructo.aplicacoes import sapata as sp
    exigido = exigido or {}
    linhas = []
    chaves = [k for k in sp.ORDEM_MALHAS if k in dados.malhas or k in exigido]
    for k in chaves:
        m = dados.malhas.get(k)
        e = exigido.get(k) or {}
        adot = m.n * area_barra_cm2(m.phi) if m is not None else 0.0
        linhas.append(LinhaConferencia(k, sp.NOME_MALHA[k], arranjo_texto(m.n, m.phi, m.s) if m else "— desligada",
                                       adot, e.get("req"), e.get("combinacao", "")))
    pilares = [p[0] for p in dados.pilares]
    faixas = [p for p in pilares if p in dados.faixas] + [k[6:] for k in exigido if k.startswith("faixa_")
                                                           and k[6:] not in dados.faixas]
    for pid in faixas:
        f = dados.faixas.get(pid)
        e = exigido.get(f"faixa_{pid}") or {}
        adot = f.n * area_barra_cm2(f.phi) if f is not None else 0.0
        linhas.append(LinhaConferencia(f"faixa_{pid}", f"Faixa transversal sob {pid}",
                                       arranjo_texto(f.n, f.phi, f.s) if f else "— sem faixa", adot, e.get("req"),
                                       e.get("combinacao", "")))
    return linhas


# --- por marca, pelos ferros do desenho -----------------------------------------------------------------------------------
POR_MARCA = frozenset({"bloco"})


def _lotes(n: int, pecas: list, por_barra: float) -> tuple[list[float], str]:
    """(cm² pedidos a cada grupo de barras de um ferro de `n` barras, família): os grupos são as linhas de tirantes, o ∩ e o U
    ou os lados que ele reúne. O ferro se liga à família cujas barras somam `n`, ou à peça com `n` barras por grupo; sem
    nenhuma, a maior taxa por barra da marca."""
    por_familia: dict[str, list] = {}
    for p in pecas:
        por_familia.setdefault(p.familia, []).append(p)
    opcoes = [(fam, [p.as_req or 0.0 for p in ps for _ in range(p.grupos)]) for fam, ps in por_familia.items()
              if sum(p.quantidade * p.grupos for p in ps) == n]
    if not opcoes:
        opcoes = [(p.familia, [p.as_req or 0.0] * p.grupos) for p in pecas if p.quantidade * p.grupos == n]
    if opcoes and len({len(lotes) for _fam, lotes in opcoes}) == 1:
        return ([float(max(v)) for v in zip(*(lotes for _fam, lotes in opcoes))],
                " e ".join(dict.fromkeys(fam for fam, _l in opcoes)))
    return [float(por_barra * n)], " e ".join(por_familia)


def por_ferro(doc, exigido: dict, pecas) -> dict:
    """As exigências por marca com o que cada ferro do desenho recém-gerado tem de cobrir: "ferros" = {id do objeto:
    {"lotes": [cm² por grupo de barras], "familia"}}. A marca reúne ferros de direções e linhas diferentes, e a folga de um
    não cobre a falta de outro; pelo id, a exigência acompanha o ferro que muda de marca (renumerar, trocar a bitola)."""
    from estructo.desenho import ferro_desenho as fdz
    from estructo.desenho import relacao_ferros as rf
    saida = {chave: dict(e, ferros={}) for chave, e in exigido.items()}
    for id_, f in rf._ferros(doc):
        chave = f"N{f.marca}"
        if chave in saida:
            da_marca = [p for p in pecas if p.marca == f.marca]
            taxa = max((p.as_req or 0.0) / p.quantidade for p in da_marca if p.quantidade)
            lotes, familia = _lotes(fdz.quantidade_total(f), da_marca, taxa)
            saida[chave]["ferros"][id_] = {"lotes": lotes, "familia": familia}
    ids = [id_ for id_, _f in rf._ferros(doc)]            # todos os do cálculo, inclusive os construtivos sem exigência
    return {chave: _somada(dict(e, desenhados=ids)) for chave, e in saida.items()}


def _somada(e: dict) -> dict:
    if e.get("ferros"):
        e["req"] = sum(sum(r["lotes"]) for r in e["ferros"].values())
    return e


def _falta(f, lotes: list) -> tuple[float, float, float, int]:
    """(cm² que faltam no ferro, adotada, pedida, barras) do grupo a mostrar. O desenho só diz o total de barras; elas
    bastam se dá para repartir entre os grupos com cada um cobrindo o seu: Σ ⌈pedida/A⌉ ≤ barras."""
    from estructo.desenho import ferro_desenho as fdz
    if f is None:
        return sum(lotes), 0.0, sum(lotes), 0
    n, area = fdz.quantidade_total(f), area_barra_cm2(f.bitola)
    precisa = sum(math.ceil((req - TOLERANCIA) / area) for req in lotes if req > 0)
    if n >= precisa:
        return 0.0, n * area, sum(lotes), n
    if max(lotes) - min(lotes) <= TOLERANCIA:                    # grupos iguais: o de menos barras
        n_g = n // len(lotes)
        return (precisa - n) * area, n_g * area, lotes[0], n_g
    return (precisa - n) * area, n * area, precisa * area, n     # diferentes: as barras que o conjunto precisa


def conferir_marcas(doc, exigido: dict | None) -> list[LinhaConferencia]:
    """As linhas das marcas com exigência, na ordem delas: a adotada soma n·π·ø²/4 dos ferros no desenho (a mesma contagem
    da tabela de ferros). Ferro apagado: adotada 0, não atende. Se a soma atende e um grupo de barras não (uma linha de
    tirantes, uma direção), a linha mostra esse grupo. Ferro que o engenheiro acrescentou na mesma marca cobre a falta só
    quando a marca é só dela e tem uma direção: nas outras não há como saber a quem ele serve."""
    from estructo.desenho import relacao_ferros as rf
    exigido = exigido or {}
    por_id = dict(rf._ferros(doc))
    do_calculo = {id_ for e in exigido.values() for id_ in e.get("desenhados") or ()}
    linhas = []
    for chave, e in sorted(exigido.items(), key=lambda kv: int(kv[0][1:])):
        ferros = e.get("ferros") or {}
        presentes = [por_id[i] for i in ferros if i in por_id]
        marcas = sorted({f.marca for f in presentes}) or [int(chave[1:])]
        # o acrescentado só serve a esta exigência com um ferro dela no desenho e sem outro do cálculo na mesma marca
        de_outros = {f.marca for i, f in por_id.items() if i in do_calculo and i not in ferros}
        extras = [f for i, f in por_id.items() if presentes and i not in do_calculo and f.marca in marcas
                  and f.marca not in de_outros]
        faltas = [(_falta(por_id.get(i), r["lotes"]), por_id.get(i)) for i, r in ferros.items()]
        falta = sum(x[0] for x, _f in faltas)
        familias = {r["familia"] for r in ferros.values()}
        cobre = len(familias) == 1 and " e " not in "".join(familias)
        atende = falta <= (_area(extras) if cobre else 0.0) + TOLERANCIA
        nome = "/".join(f"N{m}" for m in marcas) + (e.get("descricao") or chave)[len(chave):]
        todos = presentes + (extras if atende or cobre else [])
        linha = LinhaConferencia(chave, nome, _arranjo(todos), _area(todos), e.get("req"), e.get("combinacao", ""))
        if not atende and linha.atende:
            (_x, adot, req, n), f = min((x for x in faltas if x[0][0] > TOLERANCIA), key=lambda x: x[0][1] / x[0][2])
            linha = LinhaConferencia(chave, f"{nome} (um grupo)", arranjo_texto(n, f.bitola, None) if f is not None
                                     else "— sem barras", adot, req, linha.combinacao)
        linhas.append(linha)
    return linhas


def _area(ferros: list) -> float:
    from estructo.desenho import ferro_desenho as fdz
    return sum(fdz.quantidade_total(f) * area_barra_cm2(f.bitola) for f in ferros)


def _arranjo(ferros: list) -> str:
    from estructo.desenho import ferro_desenho as fdz
    barras: dict[float, int] = {}
    for f in ferros:
        barras[float(f.bitola)] = barras.get(float(f.bitola), 0) + fdz.quantidade_total(f)
    return " + ".join(arranjo_texto(n, phi, None) for phi, n in sorted(barras.items())) or "— sem barras"


def conferir_documento(doc) -> list[LinhaConferencia]:
    """A conferência do detalhe do projeto pelo tipo da aplicação; vazia se ele não tem exigências guardadas (detalhe
    de partida, desenhado à mão ou de um tipo ainda sem conferência)."""
    app = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    if not app.get("exigido"):
        return []
    if app.get("tipo") == "sapata":
        from estructo.aplicacoes import sapata as sp
        return conferir_sapata(sp.de_dict(app["dados"]), app["exigido"])
    if app.get("tipo") in POR_MARCA:
        return conferir_marcas(doc, app["exigido"])
    if app.get("tipo") == "viga":
        from estructo.aplicacoes import conferencia_viga
        return conferencia_viga.conferir(doc, app["exigido"])
    if doc.tipo == "armadura_pilar":                  # no lance isolado só o 1º guarda os dados da aplicação
        from estructo.aplicacoes import conferencia_pilar
        return conferencia_pilar.conferir(doc, app["exigido"])
    return []


def avisos(linhas) -> list[str]:
    return [a for a in (ln.aviso() for ln in linhas) if a]


CODIGO = "ARM-01"


def _elemento_do_detalhe(edificio, doc) -> tuple[str | None, str | None]:
    """(id do elemento, pavimento) do detalhe pelo nome da aplicação (o primeiro de «S1=S2»), para o link da Central."""
    app = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    if app.get("viga_id"):
        pav = next((p for p in edificio.pavimentos if any(v.id == app["viga_id"] for v in p.vigas)), None)
        return (app["viga_id"], pav.id) if pav is not None else (None, doc.pavimento_id or None)
    nome = ((app.get("dados") or {}).get("nome") or doc.nome or "").split("=")[0]
    if doc.tipo == "armadura_pilar":
        nome = nome.split(" Lance")[0]
        return next((p.id for p in edificio.pilares if p.nome == nome), None), doc.pavimento_id or None
    colecao = {"bloco": "blocos", "alavanca": "vigas_alavanca"}.get(app.get("tipo"), "sapatas")
    for pav in sorted(edificio.pavimentos, key=lambda p: p.id != doc.pavimento_id):      # o do detalhe primeiro
        for e in getattr(pav, colecao, []) or []:
            if e.nome == nome:
                return e.id, pav.id
    return None, doc.pavimento_id or None


def avisos_de_detalhes(projeto, edificio) -> list:
    """Central de avisos (P.13): um erro ARM-01 por posição de detalhe do edifício com a armadura adotada abaixo da
    calculada (o detalhe editado não serve como está; o engenheiro corrige ou refaz pelo cálculo)."""
    from estructo import avisos as av
    saida = []
    for doc in getattr(edificio, "documentos", []) or []:
        try:
            linhas = conferir_documento(doc)
        except (ValueError, KeyError, TypeError):
            continue
        textos = avisos(linhas)
        if not textos:
            continue
        el, pav = _elemento_do_detalhe(edificio, doc)
        for t in textos:
            saida.append(av.Aviso(CODIGO, av.ERRO, f"{doc.nome}, {t}", el, av.DETALHES, pav))
    return saida
