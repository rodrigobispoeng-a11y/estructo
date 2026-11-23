"""Conferência da armadura adotada × calculada no editor de armaduras (pedido do Eng. Rodrigo, 22/11/2026). Sem Qt.

O detalhe gerado pelo processamento guarda, em `doc.aplicacao["exigido"]`, a área de aço que o dimensionamento pediu
em cada posição (a maior das combinações, com a combinação que a pediu). O engenheiro edita o detalhe (bitola,
quantidade, espaçamento) e a conferência compara, posição a posição, a área adotada com a exigida:

    As,adot = n · π · ø² / 4                       (área da barra pela bitola nominal, NBR 7480:2022, Tabela B.1)
    atende  ⇔  As,adot ≥ As,req

`As,req` é a do motor da família, sem recalcular: na sapata, o `req` do SapataCalc (a maior entre a de flexão e a
mínima da NBR 6118:2023, 17.3.5.2.1, já com os acréscimos da ancoragem e do tirante quando houver), na largura
inteira da malha ou da faixa. Fatia 1: sapatas (malhas e faixas sob os pilares); blocos, pilares e vigas depois.

Formato de `exigido` (JSON, cm² e m): {chave: {"req": cm², "combinacao": nome, "descricao": texto}}; a chave é a da
malha da sapata («inferior_x»...) ou «faixa_<pilar>» para a faixa sob o pilar.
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
        return self.adotada >= self.requerida - TOLERANCIA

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
    """Elementos iguais num detalhe só («S1=S2»): em cada posição, a maior exigência dos membros."""
    saida: dict = {}
    for ex in exigidos:
        for chave, v in (ex or {}).items():
            if chave not in saida or v["req"] > saida[chave]["req"]:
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


def conferir_documento(doc) -> list[LinhaConferencia]:
    """A conferência do detalhe do projeto pelo tipo da aplicação; vazia se ele não tem exigências guardadas (detalhe
    de partida, desenhado à mão ou de um tipo ainda sem conferência)."""
    app = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    if not app.get("exigido"):
        return []
    if app.get("tipo") == "sapata":
        from estructo.aplicacoes import sapata as sp
        return conferir_sapata(sp.de_dict(app["dados"]), app["exigido"])
    return []


def avisos(linhas) -> list[str]:
    return [a for a in (ln.aviso() for ln in linhas) if a]


CODIGO = "ARM-01"


def _elemento_do_detalhe(edificio, doc) -> tuple[str | None, str | None]:
    """(id do elemento, pavimento) do detalhe pelo nome da aplicação (o primeiro de «S1=S2»), para o link da Central."""
    app = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    nome = ((app.get("dados") or {}).get("nome") or doc.nome or "").split("=")[0]
    for pav in edificio.pavimentos:
        for s in getattr(pav, "sapatas", []) or []:
            if s.nome == nome:
                return s.id, pav.id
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
