"""Fatia 1 de lajes (21/11/2026): plantas de armação positiva e negativa das lajes maciças do pavimento. Sem Qt.

Arranjo do exemplo do TQS (`REF-TQS/DXF EXEMPLOS/L_3_14_Armacao_positiva_de_lajes.DXF` e `L_3_15`, fora do repositório;
resumo em `docs/desenho/LAJES-REFERENCIA.md` 2 e 3), com as regras já firmadas no projeto:

- uma planta por face (positiva e negativa), com a forma do pavimento ao fundo (vigas, pilares e o nome da laje com a
  espessura «L1 h=10»);
- uma barra representativa POR FAIXA (D-140), na posição real em planta, com as dobras rebatidas na planta;
- a faixa de distribuição atravessando a barra, de face a face das vigas, com a SETA ABERTA nas pontas (escolha do
  Eng. Rodrigo, 21/11/2026) e a largura entre parênteses «(680)»;
- a chamada completa ao lado do trecho reto: «35 N1 ø 8 C/19 C=324» (ponto decimal, como o TQS e o formato do
  escritório), girada 90° nas barras em y;
- título «<pavimento> - Armadura positiva» em cima e «(ESCALA 1:50)» em linha própria logo abaixo;
- sem tabela, resumo ou notas no detalhe: só na prancha (regra de 16/11/2026);
- textos dos ferros em Romans no nível «Textos de armação»; ferros no nível «Armaduras» (camada FERRO, cor 160).

Coordenadas do documento: as do modelo (m), em 1:E.
"""
from __future__ import annotations

import math

from estructo.desenho import documento as dd
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.desenho.ferro_desenho import FONTE_FERRO, FORMATO_LAJE, Ferro
from estructo.lajes import dimensionamento as dm
from estructo.modelo.elementos import DesenhoPlanta

N_FORMA, N_PILAR, N_FERRO, N_NOME, N_TITULO, N_ESCALA = 253, 254, 220, 221, 222, 223
NIVEIS = ((N_FORMA, "Forma"), (N_PILAR, "Pilares"), (N_FERRO, "Armaduras"), (N_NOME, "Nome das lajes"),
          (N_TITULO, "Título"), (N_ESCALA, "Escala do título"))
E = 50
TITULO_MM, ESCALA_MM, NOME_MM, DIM_MM = 4.0, 2.0, 3.0, 2.0
TITULO_ACIMA_MM = 12.0           # base do título acima do topo da planta (fora das faixas e chamadas)
ROTULOS = {dm.INFERIOR: "Armadura positiva", dm.SUPERIOR: "Armadura negativa"}
TIPO = "laje"
CHAMADA_AFASTA, CHAMADA_ACIMA, CHAMADA_LADO = 0.45, 0.10, 0.35     # m (1:50): chamada do negativo junto da ponta


def _texto(nivel, texto, ponto, altura_mm, angulo=0.0, fonte=FONTE_FERRO):
    """Texto em Romans (todos os textos dos detalhes, regra de 16/11/2026)."""
    return dd.ObjetoDesenho(nivel=nivel, anotacao=DesenhoPlanta(tipo="Texto", pontos=[tuple(ponto)], texto=texto,
                                                                altura_texto=altura_mm, angulo=angulo, fonte=fonte))


def _forma(objetos, edificio, pavimento_id, mm) -> None:
    """Vigas e pilares do pavimento (contornos da planta de fôrmas, sem os vizinhos), e o nome das lajes."""
    from estructo import planta as pl
    for fig in pl.figuras_da_planta(edificio, pavimento_id, vizinhos="Nenhum"):
        if fig.tipo == "Viga":
            for a, b in (fig.arestas or ()):
                objetos.append(dd.ObjetoDesenho(nivel=N_FORMA, primitiva=Primitiva("Linha", [tuple(a), tuple(b)])))
        elif fig.tipo == "Pilar":
            for c in fig.contornos:
                objetos.append(dd.ObjetoDesenho(nivel=N_PILAR, primitiva=Primitiva(
                    "Polilinha", [tuple(p) for p in c], fechada=True)))


def _ferro(faixa, pos, painel, h_dobra, marca) -> Ferro:
    """A barra representativa da faixa: trecho reto na planta e as dobras rebatidas para o lado de dentro da laje
    (perpendiculares à barra), e a faixa de distribuição de face a face cruzando a barra."""
    (xa, ya), (xb, yb) = faixa.eixo
    d = faixa.direcao or pos.direcao
    # lado das dobras na planta: para o centro da laje (fica dentro da forma)
    cx, cy = (painel.x0 + painel.x1) / 2, (painel.y0 + painel.y1) / 2
    if d == "x":
        sg = 1.0 if cy >= ya else -1.0
        perna = [(0.0, sg * h_dobra[0]), (0.0, sg * h_dobra[1])]
    else:
        sg = 1.0 if cx >= xa else -1.0
        perna = [(sg * h_dobra[0], 0.0), (sg * h_dobra[1], 0.0)]
    pts = [(xa, ya), (xb, yb)]
    if h_dobra[0] > 0:
        pts.insert(0, (xa + perna[0][0], ya + perna[0][1]))
    if h_dobra[1] > 0:
        pts.append((xb + perna[1][0], yb + perna[1][1]))
    # faixa: na outra direção, de face a face, cruzando a barra a 1/4 (principal) ou 3/4 (secundário) do trecho reto, ou
    # no meio (negativo)
    outra = "y" if d == "x" else "x"
    f0, f1 = painel.faces(outra)
    frac = 0.5 if pos.face == dm.SUPERIOR else (0.75 if pos.papel == dm.SECUNDARIA else 0.25)
    u = (xa + frac * (xb - xa), ya + frac * (yb - ya))
    if d == "x":
        ini, fim = (u[0], f0), (u[0], f1)
    else:
        ini, fim = (f0, u[1]), (f1, u[1])
    chamada = None
    if pos.face == dm.SUPERIOR:
        # negativo curto: a chamada em duas linhas «15 N3 ø 5» / «C/19 C=72» ao lado da ponta dentro da laje (a
        # chamada corrida ficava maior que a barra e passava por cima da viga)
        dentro = (xb, yb) if math.dist((xb, yb), (cx, cy)) < math.dist((xa, ya), (cx, cy)) else (xa, ya)
        if d == "x":
            sx = 1.0 if cx >= dentro[0] else -1.0
            chamada = [dentro[0] + sx * CHAMADA_AFASTA, dentro[1] + CHAMADA_ACIMA]
        else:
            sy = 1.0 if cy >= dentro[1] else -1.0
            chamada = [dentro[0] + CHAMADA_LADO, dentro[1] + sy * CHAMADA_AFASTA + CHAMADA_ACIMA]
    return Ferro(pontos=pts, bitola=pos.bitola, chamada=chamada, aco="50A" if pos.bitola > 5.0 else "60A", marca=marca,
                 faixa=[ini, fim, pos.espacamento, faixa.quantidade], tipo="generico",
                 comprimento_cm=pos.comprimento_cm)


def documento(edificio, pavimento, processadas: list, face: str, escala: int = E) -> dd.DocumentoDesenho:
    """Documento «armadura_laje» da planta `face` (inferior = positiva, superior = negativa) do `pavimento`, com as
    lajes processadas (`lajes.processamento.LajeProcessada` com armação)."""
    mm = escala / 1000.0
    objetos: list = []
    _forma(objetos, edificio, pavimento.id, mm)
    xs, ys = [], []
    proxima = 0
    for lp in processadas:
        p = lp.painel
        xs += [p.x0, p.x1]
        ys += [p.y0, p.y1]
        # nome e espessura no centro da laje (TQS: NOMELAJE e DIMLAJE), onde as barras representativas não passam
        base = ((p.x0 + p.x1) / 2 - 0.3 * NOME_MM * mm * len(lp.nome), (p.y0 + p.y1) / 2)
        objetos.append(_texto(N_NOME, lp.nome, base, NOME_MM))
        objetos.append(_texto(N_NOME, f"h={round(p.h * 100):d}", (base[0], base[1] - 1.6 * NOME_MM * mm), DIM_MM))
        for pos in lp.armacao.da_face(face):
            # numeração por planta (como o TQS: N1, N2... na positiva e de novo na negativa), na ordem das lajes
            proxima += 1
            h_dobra = (pos.trechos[0] / 100, pos.trechos[2] / 100)
            for faixa in pos.faixas:
                objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=_ferro(faixa, pos, p, h_dobra, proxima)))
    nome = f"{pavimento.nome} - {ROTULOS[face]}"
    if xs:
        x0, y1 = min(xs), max(ys)
        objetos.append(_texto(N_TITULO, nome, (x0, y1 + TITULO_ACIMA_MM * mm), TITULO_MM))
        objetos.append(_texto(N_ESCALA, f"(ESCALA 1:{escala})", (x0, y1 + (TITULO_ACIMA_MM - 2.2 * ESCALA_MM) * mm),
                              ESCALA_MM))
    doc = dd.DocumentoDesenho(tipo="armadura_laje", nome=nome, escala=escala,
                              niveis=[dd.NivelDesenho(n, t) for n, t in NIVEIS], objetos=objetos)
    doc.aplicacao = {"tipo": TIPO, "formato": FORMATO_LAJE, "escala": escala, "face": face,
                     "lajes": [lp.laje_id for lp in processadas], "objetos": [o.id for o in doc.objetos]}
    return doc


def documentos(projeto, edificio) -> tuple[list, list[str]]:
    """As plantas positiva e negativa de cada pavimento com lajes maciças processadas."""
    from estructo import criterios as cr
    from estructo.lajes import processamento as lpr
    from estructo.desenho.montagem import chave_natural
    docs, avisos = [], []
    crit = getattr(projeto, "criterios", ()) or ()
    for pav in sorted(edificio.pavimentos, key=lambda p: p.cota):
        if not pav.lajes:
            continue
        try:
            res = lpr.processar_pavimento(projeto, edificio, pav.id)
        except Exception as erro:          # grelha que não monta: o pavimento fica de fora, com aviso
            avisos.append(f"{pav.nome}: grelha não resolvida ({str(erro)[:160]})")
            continue
        boas = []
        for lp in sorted(res.lajes.values(), key=lambda x: chave_natural(x.nome)):
            if not lp.ok:
                avisos.append(f"{pav.nome} {lp.nome}: não detalhada ({lp.erro})")
                continue
            boas.append(lp)
            avisos += [f"{pav.nome} {lp.nome}: {a}" for a in lp.avisos]
        if not boas:
            continue
        escala = int(str(cr.valor_efetivo("lajes_escala_planta", crit, edificio.norma, edificio=edificio.id,
                                          pavimento=pav.id).valor).split(":")[1])
        for face in (dm.INFERIOR, dm.SUPERIOR):        # positiva primeiro, como no TQS
            if any(p.face == face for lp in boas for p in lp.armacao.posicoes):
                doc = documento(edificio, pav, boas, face, escala)
                doc.pavimento_id = pav.id
                docs.append(doc)
    return docs, avisos

