"""Detalhe 3D na prancha da emissão (estilo «Detalhe BIM», pedido do Eng. Rodrigo de 30/11 e 01/12/2026: o detalhe 3D
vai para a prancha ao lado do 2D, em alta resolução no PDF, com título e escala gráfica). Sem Qt.

- A imagem é a vista dos ferros em 3D em projeção paralela, então as medidas paralelas ao plano da vista têm escala
  única: a largura da imagem no documento é a largura da vista no plano da câmera (m), e a escala da vista na folha é
  a menor da lista `ESCALAS` em que a imagem cabe em `LARGURA_MAX_MM` de papel. A escala gráfica (barra de 0 a L, com
  divisões) vale para o plano da vista, e a nota diz isso (em perspectiva, as arestas inclinadas encurtam).
- O documento é uma figura de perspectiva (`perspectivas_folha`): a moldura vira a imagem no DXF e no PDF, com os bytes
  da captura (sem recompressão); abaixo, o título (4 mm, regra de 27/11/2026 para os títulos dos detalhes) sublinhado e
  a escala gráfica.
- Vai para a folha em que está o detalhe 2D do elemento, no primeiro lugar livre (com os critérios de distribuição em
  linhas, logo à direita do último detalhe), numa diferença só (um passo do desfazer). Sem lugar, tenta a escala
  seguinte, até a imagem ficar com `LARGURA_MIN_MM`; recusa se o detalhe 2D não estiver em nenhuma folha.
"""
from __future__ import annotations

import base64
from dataclasses import asdict

from estructo import perspectiva as pv
from estructo.desenho import documento as dd
from estructo.desenho import perspectivas_detalhes as pd
from estructo.desenho import perspectivas_folha as pf

ESCALAS = (10, 15, 20, 25, 50, 75, 100, 125, 150, 200, 250, 500)
LARGURA_MAX_MM = 180.0
LARGURA_MIN_MM = 60.0
ALTURA_TITULO_MM = 4.0
ALTURA_TEXTO_MM = 2.0
ALTURA_BARRA_MM = 1.5
NIVEL_TITULO = 2
NIVEL_ESCALA = 3
NOTA_ESCALA = "ESCALA GRÁFICA (NO PLANO DA VISTA)"
PASSOS_BARRA = (0.1, 0.2, 0.25, 0.5, 1.0, 2.0, 2.5, 5.0, 10.0, 20.0)


def escala_que_cabe(largura_m: float, largura_max_mm: float = LARGURA_MAX_MM) -> int:
    """A menor escala da lista em que `largura_m` cabe em `largura_max_mm` de papel."""
    for e in ESCALAS:
        if largura_m * 1000.0 / e <= largura_max_mm + 1e-9:
            return e
    return ESCALAS[-1]


def comprimento_da_barra(largura_m: float) -> float:
    """m: o maior passo «redondo» que não passa de 40 % da largura da vista."""
    cabem = [p for p in PASSOS_BARRA if p <= 0.4 * largura_m + 1e-9]
    return cabem[-1] if cabem else PASSOS_BARRA[0]


def _txt(texto, x, y, altura_mm, nivel):
    from estructo.modelo.elementos import DesenhoPlanta
    return dd.ObjetoDesenho(nivel, anotacao=DesenhoPlanta(tipo="Texto", pontos=[(x, y)], texto=texto,
                                                          altura_texto=altura_mm))


def _linha(pts, nivel, fechada=False):
    from estructo.desenho import detalhes_tipicos as dt
    return dd.ObjetoDesenho(nivel, primitiva=dt.Primitiva("Polilinha", [tuple(p) for p in pts], fechada=fechada))


def _num(v: float) -> str:
    return f"{v:g}".replace(".", ",")


def documento_do_detalhe(jpeg: bytes, largura_px: int, altura_px: int, largura_m: float, nome: str,
                         escala: int | None = None) -> dd.DocumentoDesenho:
    """O documento: imagem em escala verdadeira (largura_m × proporção), título e escala gráfica abaixo dela."""
    if largura_px <= 0 or altura_px <= 0 or not jpeg or largura_m <= 0:
        raise ValueError("imagem vazia")
    e = int(escala or escala_que_cabe(largura_m))
    m = e / 1000.0                                   # m de documento por mm de papel
    w, h = largura_m, largura_m * altura_px / largura_px
    doc = dd.DocumentoDesenho(tipo="perspectiva", nome=f"Detalhe 3D {nome}".strip(), escala=e,
                              niveis=[dd.NivelDesenho(pf.NIVEL_MOLDURA, pf.NOME_NIVEL_MOLDURA),
                                      dd.NivelDesenho(NIVEL_TITULO, "Título"),
                                      dd.NivelDesenho(NIVEL_ESCALA, "Escala gráfica")])
    moldura = dd.ObjetoDesenho(pf.NIVEL_MOLDURA, primitiva=pd.retangulo((0.0, 0.0, w, h)))
    doc.objetos.append(moldura)
    # título 4 mm, sublinhado, 4 mm abaixo da imagem
    titulo = f"DETALHE 3D - {nome}".strip(" -").upper()
    from estructo.desenho import fonte_romans as fr
    y_t = -(4.0 + ALTURA_TITULO_MM) * m
    doc.objetos.append(_txt(titulo, 0.0, y_t, ALTURA_TITULO_MM, NIVEL_TITULO))
    larg_t = fr.largura_do_texto(titulo, ALTURA_TITULO_MM) * m
    doc.objetos.append(_linha([(0.0, y_t - 1.2 * m), (larg_t, y_t - 1.2 * m)], NIVEL_TITULO))
    # escala gráfica: barra de 0 a L em 4 divisões (as alternadas cheias pela diagonal dupla), números por cima
    L = comprimento_da_barra(largura_m)
    y_b = y_t - 1.2 * m - 7.0 * m
    hb = ALTURA_BARRA_MM * m
    n = 4
    for i in range(n):
        x0, x1 = L * i / n, L * (i + 1) / n
        doc.objetos.append(_linha([(x0, y_b), (x1, y_b), (x1, y_b + hb), (x0, y_b + hb)], NIVEL_ESCALA, True))
        if i % 2 == 0:                              # divisão «cheia»: hachura em 3 linhas
            for k in range(1, 4):
                yk = y_b + hb * k / 4
                doc.objetos.append(_linha([(x0, yk), (x1, yk)], NIVEL_ESCALA))
    for v in (0.0, L / 2, L):
        rot = _num(v) + (" m" if v == L else "")
        doc.objetos.append(_txt(rot, v - fr.largura_do_texto(_num(v), ALTURA_TEXTO_MM) * m / 2,
                                y_b + hb + 1.0 * m, ALTURA_TEXTO_MM, NIVEL_ESCALA))
    doc.objetos.append(_txt(NOTA_ESCALA, 0.0, y_b - (1.5 + ALTURA_TEXTO_MM) * m, ALTURA_TEXTO_MM, NIVEL_ESCALA))
    fig = pv.Perspectiva(caixa=(0.0, 0.0, w, h), imagem=base64.b64encode(jpeg).decode("ascii"))
    doc.aplicacao = {"tipo": pf.TIPO_APLICACAO, "objetos": [moldura.id], "detalhe_3d": True,
                     "dados": {"estilo": pv.EstiloPerspectiva().para_dict(), "figuras": [asdict(fig)],
                               "pavimentos": []}}
    return doc


def folha_do_documento(edificio, documento_id: str):
    """A folha em que está a vista do documento (o detalhe 2D); None se em nenhuma."""
    v = next((v for v in edificio.vistas_folha if v.documento_id == documento_id), None)
    return next((f for f in edificio.folhas if f.id == v.folha_id), None) if v is not None else None


def enviar_detalhe_3d(edificio, documento_id: str, jpeg: bytes, largura_px: int, altura_px: int, largura_m: float,
                      nome: str, criterios=None):
    """A diferença que põe o detalhe 3D na folha do detalhe 2D `documento_id` (documento novo + vista, um passo do
    desfazer). Recusa sem a folha ou sem lugar."""
    from estructo.modelo import comandos as cm
    folha = folha_do_documento(edificio, documento_id)
    if folha is None:
        raise cm.ComandoRecusado("o detalhe 2D ainda não está em nenhuma prancha: ponha-o numa folha primeiro")
    return na_folha(edificio, folha, jpeg, largura_px, altura_px, largura_m, nome, criterios)


def enviar_vista_3d(edificio, jpeg: bytes, largura_px: int, altura_px: int, largura_m: float, nome: str,
                    criterios=None):
    """A vista 3D do modelo (ou da compatibilização) na folha de perspectivas, com título e escala gráfica."""
    from estructo.modelo import comandos as cm
    folha = pf.folha_de_perspectivas(edificio)
    if folha is None:
        raise cm.ComandoRecusado("não há folha de perspectivas: gere-a em Documentação › Folhas › Gerar "
                                 "detalhamento › Perspectivas")
    return na_folha(edificio, folha, jpeg, largura_px, altura_px, largura_m, nome, criterios)


def na_folha(edificio, folha, jpeg, largura_px, altura_px, largura_m, nome, criterios=None):
    """Documento novo + vista na `folha`, no primeiro lugar livre, numa diferença só."""
    from estructo.desenho import folha as fl
    from estructo.modelo import comandos as cm
    e0 = escala_que_cabe(largura_m)
    pos = None
    for e in [x for x in ESCALAS if x >= e0]:
        if largura_m * 1000.0 / e < LARGURA_MIN_MM - 1e-9:
            break
        doc = documento_do_detalhe(jpeg, largura_px, altura_px, largura_m, nome, e)
        c = fl.caixa_ocupada(doc)
        pos = fl.lugar_livre(edificio, folha, (c[2] - c[0]) * 1000.0 / e, (c[3] - c[1]) * 1000.0 / e, criterios)
        if pos is not None:
            break
    if pos is None:
        raise cm.ComandoRecusado(f"a folha {folha.titulo} não tem lugar livre para o detalhe 3D")
    d1 = fl.documento_no_projeto(edificio, doc)
    cm.aplicar(edificio, d1)
    try:
        d2 = fl.inserir_vista(edificio, folha.id, doc.id, posicao=pos, criterios=criterios)
    finally:
        cm.reverter(edificio, d1)
    return cm.Diferenca(f"Detalhe 3D na folha {folha.titulo}", edificio.id, criados=d1.criados + d2.criados,
                        alterados=d1.alterados + d2.alterados, apagados=d1.apagados + d2.apagados)
