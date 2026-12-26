"""P.6d2: detalhe da armadura de punção pelo CalcPunc (fatia 1 de punção, 22/11/2026; pedido do Eng. Rodrigo:
«utilize o punçãoCalc e detalhamentos que ele já gera»). Sem Qt.

Como a estaca do FundaCalc (D-254, `fundacoes.estacas.detalhe`): o desenho é exatamente o do CalcPunc
(`calcpunc.detalhamento.desenho`, planta com o pilar, estribos ou pentes, porta-estribos, cadeias de cotas, chamadas e
croquis), gravado pelo exportador DXF do próprio app (`calcpunc.exportar_dxf`) sem a tabela de aço e importado camada
a camada para os níveis do documento. O nome de cada nível decide a camada do escritório na folha
(`saida_folha.categoria_do_nivel`): armadura e porta-estribos → FERRO; título → TITULOS; pilar → pilar; o resto →
textos. As posições do CalcPunc entram como ferros «só na relação» num nível desligado: a tabela de ferros e o resumo
saem da tabela geral da folha, pelo módulo único (`desenho.tabela_aco`). As notas do app ficam num nível desligado
(na tela nenhum detalhe mostra notas; regra de 16/11/2026).
"""
from __future__ import annotations

import io
import math
from contextlib import contextmanager
from dataclasses import replace

from estructo.puncao.calcpunc import detalhamento as cdt
from estructo.puncao.calcpunc import exportar_dxf as cdx

TIPO = "puncao"
CAMADA_TITULO = "PUNC-TITULO"
CAMADA_NOTAS = "PUNC-NOTAS"
CAMADA_ESCALA = "PUNC-ESCALA"
CAMADA_MARCAS = "PUNC-MARCAS"
# camada do CalcPunc → (número do nível, nome do nível, visível)
NIVEL_DA_CAMADA = {
    cdt.PILAR: (1, "Pilar", True),
    cdt.ARMADURA: (2, "Armadura de punção", True),
    cdt.PORTA: (3, "Armadura porta-estribos", True),
    cdt.COTAS: (4, "Cotas", True),
    cdt.TEXTOS: (5, "Textos de armação", True),
    CAMADA_TITULO: (6, "Título", True),
    cdt.BORDA: (7, "Borda livre (indicação)", True),
    cdt.FUROS: (8, "Aberturas (indicação)", True),
    cdt.CONTORNOS: (9, "Contornos de verificação (indicação)", True),
    CAMADA_NOTAS: (10, "Notas do PunçãoCalc", False),
    # a escala fora do nível Título: na camada de textos, sem o negrito do título (Eng. Rodrigo, 22/11/2026)
    CAMADA_ESCALA: (12, "Escala", True),
    # a marca do estribo sobre cada faixa (Eng. Rodrigo, 22/11/2026), com os textos de armação
    CAMADA_MARCAS: (5, "Textos de armação", True),
}
N_RELACAO = 11
NOME_RELACAO = "Posições do PunçãoCalc (só na relação)"


# caracteres do CalcPunc (Arial) sem traço na Romans do Estructo
TROCAS_ROMANS = {"–": "-", "—": "-", "′": "'", "″": "''", "·": "-"}


def _romans(texto: str) -> str:
    for a, b in TROCAS_ROMANS.items():
        texto = texto.replace(a, b)
    return texto


def _na_base_esquerda(i: cdt.Texto) -> cdt.Texto:
    """O CalcPunc posiciona os textos pelo alinhamento (centro, direita; meio, topo); o documento do Estructo guarda o
    ponto da base à esquerda. A largura é a da Romans, a fonte em que o texto sai na tela, no DXF e no PDF."""
    from estructo.desenho.fonte_romans import largura_do_texto
    texto = _romans(i.texto)
    w, h = largura_do_texto(texto, i.altura), i.altura
    ao_longo = {"esquerda": 0.0, "centro": -w / 2.0, "direita": -w}.get(i.alinhar, 0.0)
    acima = {"base": 0.0, "meio": -h / 2.0, "topo": -h}.get(i.vertical, 0.0)
    a = math.radians(i.angulo)
    c, s = math.cos(a), math.sin(a)
    return replace(i, texto=texto, x=i.x + ao_longo * c - acima * s, y=i.y + ao_longo * s + acima * c,
                   alinhar="esquerda", vertical="base")


def _tracos(i: cdt.Linha, t: float) -> list[cdt.Linha]:
    """A linha tracejada do CalcPunc (os estribos em planta) em traços soltos, com o traço e o intervalo que o app
    ajusta ao comprimento (`detalhamento.tracejado`: começa e termina com traço). O documento não guarda tipo de linha
    por objeto, e os padrões das camadas do escritório não dão esse ritmo em linhas de 6 a 12 mm de papel."""
    comp = math.hypot(i.x2 - i.x1, i.y2 - i.y1)
    traco, vao = cdt.tracejado(comp, t)
    if comp <= 0.0 or traco <= 0.0:
        return [replace(i, tracejada=False)]
    ux, uy = (i.x2 - i.x1) / comp, (i.y2 - i.y1) / comp
    saida, a = [], 0.0
    while a < comp - 1e-9:
        b = min(comp, a + traco)
        saida.append(cdt.Linha(i.camada, i.x1 + ux * a, i.y1 + uy * a, i.x1 + ux * b, i.y1 + uy * b))
        a = b + vao
    return saida


def _separar_titulo_e_notas(des: cdt.Desenho, res, det) -> cdt.Desenho:
    """O título («ARMADURA DE PUNÇÃO – P1» e a escala) e as notas vão para camadas próprias (níveis Título e Notas);
    todos os textos na base à esquerda e sem os caracteres que a Romans não tem. O nome e as dimensões do pilar que o
    app escreve na planta saem: o pilar fica identificado só no título (pedido do Eng. Rodrigo, 22/11/2026)."""
    titulo = (f"ARMADURA DE PUNÇÃO – {des.pilar}", f"ESCALA 1:{des.escala}")
    notas = {"NOTAS"}
    if det is not None:
        for nota in cdt.notas(res, det):
            notas.update(cdt._quebrar(nota, 56))
    itens = []
    for i in des.itens:
        if isinstance(i, cdt.Texto) and i.camada == cdt.PILAR:
            continue                  # nome e b/h do pilar só no título (Eng. Rodrigo, 22/11/2026)
        if isinstance(i, cdt.Texto) and i.camada == cdt.TEXTOS:
            if i.texto == titulo[0]:
                i = replace(i, camada=CAMADA_TITULO)
            elif i.texto == titulo[1]:
                i = replace(i, camada=CAMADA_ESCALA)
            elif i.texto in notas:
                i = replace(i, camada=CAMADA_NOTAS)
        if isinstance(i, cdt.Texto):
            i = _na_base_esquerda(i)
        if isinstance(i, cdt.Linha) and i.tracejada:
            itens += _tracos(i, des.altura_texto)
            continue
        itens.append(i)
    return replace(des, itens=itens)


@contextmanager
def _larguras_romans():
    """A diagramação do CalcPunc (rótulos livres, cotas que cabem) mede os textos na Arial; no Estructo eles saem na
    Romans, mais larga (uma chamada «8x2 N6 Ø8 C=75» passa de 52 para 66 cm em 1:25): sem trocar a medida, o fim do
    texto avança sobre as faixas e as linhas de chamada. Troca só durante o desenho."""
    from estructo.desenho.fonte_romans import largura_do_texto
    antiga = cdt.largura_texto
    cdt.largura_texto = lambda texto, altura: largura_do_texto(_romans(texto), altura)
    try:
        yield
    finally:
        cdt.largura_texto = antiga


def desenho_do_app(res, det, escala: int) -> cdt.Desenho:
    """O desenho do CalcPunc com as regras do escritório (Eng. Rodrigo, 22/11/2026): sem a tabela de aço, «C=» das
    chamadas dos estribos na 2ª linha, sem a cota da largura do estribo em planta (fica no croqui) e diagramado com a
    largura da Romans."""
    with _larguras_romans():
        des = cdt.desenho(res, det, escala, tabela=False, quebrar_espacamento=True, cotar_larguras=False,
                          evitar_textos=True, croqui_alinhado=True)
    if det is not None:
        des = replace(des, itens=des.itens + marcas_nas_faixas(des, det))
    return des


def marcas_nas_faixas(des: cdt.Desenho, det) -> list:
    """A marca do estribo («N3») sobre cada faixa de estribos fechados (pedido do Eng. Rodrigo, 22/11/2026), ao longo
    do eixo da faixa e lida da esquerda para a direita ou de baixo para cima, no vão entre dois estribos vizinhos mais
    perto do meio da faixa em que o texto cabe sem cobrir outro texto ou cota."""
    from estructo.aplicacoes import puncao_colisoes as pc
    from estructo.desenho.fonte_romans import largura_do_texto
    t = des.altura_texto
    faixas: dict[tuple, list] = {}
    for q in det.pecas:
        if q.forma != cdt.F_FECHADO:
            continue
        (xa, ya), (xb, yb) = q.pontos
        if q.canto is not None:
            chave = ("canto", q.canto)
        elif abs(xb - xa) >= abs(yb - ya):              # estribo horizontal: faixa vertical, chave pelo x
            chave = (q.face, round(min(xa, xb), 3), round(max(xa, xb), 3))
        else:
            chave = (q.face, round(min(ya, yb), 3), round(max(ya, yb), 3))
        faixas.setdefault(chave, []).append(q)
    outros = [r for r in pc.retangulos(des)]
    linhas_cota = [s for i in des.itens if isinstance(i, cdt.Cota) for s in pc._segmentos(i, t)]
    saida = []
    for pecas in faixas.values():
        if len(pecas) < 2:
            continue
        nome = pecas[0].posicao
        (xa, ya), (xb, yb) = pecas[0].pontos
        cx, cy = xb - xa, yb - ya
        comp = math.hypot(cx, cy) or 1.0
        ux, uy = -cy / comp, cx / comp                     # eixo da faixa, perpendicular ao estribo
        meios = sorted((((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0) for a, b in (q.pontos for q in pecas)),
                       key=lambda m: m[0] * ux + m[1] * uy)
        ang = math.degrees(math.atan2(uy, ux))
        while ang > 90.0 + 1e-9:
            ang -= 180.0
        while ang <= -90.0 + 1e-9:
            ang += 180.0
        w = largura_do_texto(nome, t)
        vaos = [((m0[0] + m1[0]) / 2.0, (m0[1] + m1[1]) / 2.0, math.hypot(m1[0] - m0[0], m1[1] - m0[1]))
                for m0, m1 in zip(meios, meios[1:])]
        centro = (len(vaos) - 1) / 2.0
        for x, y, vao in sorted(vaos, key=lambda v: abs(vaos.index(v) - centro)):
            if vao < w + 0.6 * t:
                continue
            txt = cdt.Texto(CAMADA_MARCAS, x, y, nome, t, "centro", "meio", ang)
            r = pc._retangulo(nome, t, x, y, "centro", "meio", ang, -1)
            if any(pc._sobrepoe(r, o) for o in outros) or any(pc._corta(r, s) for s in linhas_cota):
                continue
            saida.append(txt)
            outros.append(r)
            break
    return saida


def colisoes(pp, escala: int = 15) -> list[str]:
    """As sobreposições do detalhe como ele sai no documento (sem as notas, que ficam num nível desligado)."""
    from estructo.aplicacoes import puncao_colisoes as pc
    res, det = pp.resultado, pp.detalhamento
    des = _separar_titulo_e_notas(desenho_do_app(res, det, escala), res, det)
    des = replace(des, itens=[i for i in des.itens if getattr(i, "camada", "") != CAMADA_NOTAS])
    return pc.colisoes(des)


def posicoes(det) -> list[tuple[int, float, int, int]]:
    """(marca, bitola mm, quantidade, comprimento cm) das posições do CalcPunc, como a tabela de aço dele
    (`detalhamento.tabela_aco`): nos studs, os conectores e a altura de um conector."""
    saida = []
    for p in det.posicoes:
        marca = int(cdt.numero_posicao(p.nome))
        if p.forma == cdt.F_TRILHO:
            saida.append((marca, p.phi, p.conectores, int(round(p.segmentos[0]))))
        else:
            saida.append((marca, p.phi, p.quantidade, int(round(p.comprimento))))
    return saida


def documento(pp, escala: int = 25, nome: str | None = None):
    """`DocumentoDesenho` do detalhe de punção de um `puncao.do_modelo.PuncaoPilar`, exatamente o desenho do CalcPunc
    (sem a tabela de aço dele). Pilar sem armadura de punção: o desenho «sem detalhamento» do app (pilar, cotas e o
    motivo), sem ferros."""
    import ezdxf

    from estructo.desenho import documento as dd
    from estructo.desenho import importar_dxf_detalhe as imp
    from estructo.desenho.ferro_desenho import Ferro
    res, det = pp.resultado, pp.detalhamento
    des = _separar_titulo_e_notas(desenho_do_app(res, det, escala), res, det)
    fonte = ezdxf.read(io.StringIO(cdx.dxf_bytes([des]).decode("utf-8")))
    nome = nome or pp.nome
    por_camada: dict[str, list] = {}
    for ent in fonte.modelspace():
        por_camada.setdefault(ent.dxf.get("layer", "0"), []).append(ent)
    objetos, niveis = [], {}
    for camada, ents in por_camada.items():
        numero, nome_nivel, visivel = NIVEL_DA_CAMADA.get(camada, (13, camada.title(), True))
        detalhe, _rel = imp.importar(fonte, nome, "Lajes", escala, unidade="cm", entidades=ents, no_canto=False)
        niveis[numero] = (nome_nivel, visivel)
        objetos += [dd.ObjetoDesenho(numero, primitiva=p) for p in detalhe.primitivas]
        objetos += [dd.ObjetoDesenho(numero, anotacao=a) for a in detalhe.anotacoes]
    if det is not None:
        for marca, phi, q, c in posicoes(det):
            objetos.append(dd.ObjetoDesenho(N_RELACAO, ferro=Ferro(
                pontos=[(0.0, 0.0), (c / 100.0, 0.0)], bitola=phi, aco=det.aco, marca=marca, quantidade=q,
                comprimento_cm=c, esquematico=True, so_relacao=True)))
    lista = [dd.NivelDesenho(n, niveis[n][0], visivel=niveis[n][1]) for n in sorted(niveis)]
    lista.append(dd.NivelDesenho(N_RELACAO, NOME_RELACAO, visivel=False))
    doc = dd.DocumentoDesenho(tipo=TIPO, nome=nome, escala=escala, niveis=lista, objetos=objetos)
    doc.pavimento_id = pp.pavimento_id
    doc.aplicacao = {"tipo": TIPO, "formato": "PunçãoCalc", "escala": escala, "pilar_id": pp.pilar_id,
                     "dados": dados(pp), "pecas_3d": geometria_3d(pp)}
    return doc


def documento_recusado(pp, escala: int = 25, nome: str | None = None):
    """O pilar cuja punção não atende (biela no contorno C, armadura sem solução, capitel curto): a regra dos elementos
    recusados (Eng. Rodrigo, 07/12/2026), só a geometria do pilar com o título e a escala no lugar de sempre, SEM armadura, e a tarja
    «IMPOSSÍVEL DIMENSIONAR» a 45° por cima. O motivo vai na aplicação e nos avisos, não no desenho."""
    from estructo.aplicacoes import impossivel_dimensionar as imp
    from estructo.desenho import documento as dd
    from estructo.desenho.tarja_igualado import tarjar_impossivel
    doc = documento(replace(pp, detalhamento=None), escala, nome)
    n_textos = NIVEL_DA_CAMADA[cdt.TEXTOS][0]
    doc.objetos = [o for o in doc.objetos if o.nivel != n_textos]          # o porquê escrito pelo app
    doc.aplicacao = {"tipo": imp.TIPO, "elemento": TIPO, "elemento_id": pp.pilar_id, "motivo": motivo_da_recusa(pp)}
    pilar = [o for o in doc.objetos if o.nivel == NIVEL_DA_CAMADA[cdt.PILAR][0]]
    caixa = dd.caixa(dd.DocumentoDesenho(tipo=TIPO, nome=doc.nome, escala=escala, objetos=pilar), so_visiveis=False)
    tarjar_impossivel(doc, caixa, dd.caixa(doc, so_visiveis=False))
    return doc


def motivo_da_recusa(pp) -> str:
    return "; ".join(pp.erros) or "τSd > τRd"


def geometria_3d(pp) -> dict | None:
    """LP.8b (D-1270): as peças da armadura de punção em planta, no mundo, para a colisão com os cabos da laje
    protendida (`lajes.colisao_passiva`). Cada perna vertical (pente, estribo fechado ou conector do trilho) é um ponto
    (m) com a bitola dela; cada porta-estribo (barra reta) é um segmento (m) com a bitola e o nº de camadas (2: em cima
    e embaixo). As pernas do CalcPunc estão em cm no sistema do pilar (origem no centroide, girado de `pp.angulo`);
    aqui vão para o mundo: centro + R(ângulo)·(x, y). A laje (h, cobrimento) vai junto para a altura das peças.
    Sem detalhamento (pilar sem armadura de punção): None."""
    det = pp.detalhamento
    if det is None:
        return None
    phis = {p.nome: float(p.phi) for p in det.posicoes}
    c, s = math.cos(pp.angulo or 0.0), math.sin(pp.angulo or 0.0)
    cx, cy = (float(v) for v in pp.centro)

    def mundo(x: float, y: float) -> list[float]:
        x, y = x / 100.0, y / 100.0
        return [round(cx + c * x - s * y, 6), round(cy + s * x + c * y, 6)]
    pernas, retas, vistas = [], [], set()
    for peca in det.pecas:
        if peca.forma == cdt.F_RETA:
            phi = phis.get(peca.posicao, float(det.phi_porta or det.phi))
            if len(peca.pontos) >= 2:
                retas.append([mundo(*peca.pontos[0]), mundo(*peca.pontos[-1]), phi, int(peca.camadas or 1),
                              peca.posicao])
            continue
        phi = phis.get(peca.posicao, float(det.phi))
        for p in peca.pernas:
            chave = (round(p.x, 3), round(p.y, 3))
            if chave in vistas:                  # a perna comum de duas peças conta uma vez
                continue
            vistas.add(chave)
            pernas.append([*mundo(p.x, p.y), phi, peca.posicao])
    return {"laje_id": pp.laje_id, "h": float(det.h), "cobrimento": float(det.cobrimento), "estilo": det.estilo,
            "phi": float(det.phi), "phi_porta": float(det.phi_porta or 0.0), "pernas": pernas, "retas": retas}


def dados(pp) -> dict:
    """O que decide o desenho (para «Detalhar elementos» saber se o cálculo mudou): seção, posição, laje e o arranjo."""
    e, det = pp.entrada, pp.detalhamento
    arranjo = None if det is None else [det.estilo, det.phi, det.so, det.sr, det.n_linhas,
                                        [[p.nome, p.quantidade, round(p.comprimento, 1)] for p in det.posicoes]]
    return {"pilar": [e.pilar.b, e.pilar.h, e.pilar.diametro, pp.posicao],
            "laje": [e.laje.h, round(e.laje.dx, 3), round(e.laje.d_y, 3), e.laje.fck, e.laje.cobrimento],
            "arranjo": arranjo}


def documentos(projeto, edificio, grelhas=None, pavimentos=None) -> tuple[list, list[str]]:
    """Os detalhes de punção dos pilares sob laje lisa de cada pavimento (os que pedem armadura, ou com a punção
    obrigatória marcada no pilar). Pilar que não passa vai para os avisos e sai sem armadura, com a tarja
    «IMPOSSÍVEL DIMENSIONAR» (`documento_recusado`)."""
    from estructo import criterios as cr
    from estructo.puncao import do_modelo as dm
    docs, avisos = [], []
    crit = getattr(projeto, "criterios", ()) or ()
    obrigatorios = {p.id for p in edificio.pilares if p.puncao_obrigatoria}
    # uma escala para todos os detalhes do edifício: a prancha não mistura escalas (Eng. Rodrigo, 22/11/2026)
    escala = int(str(cr.valor_efetivo("puncao_escala", crit, edificio.norma,
                                      edificio=edificio.id).valor).split(":")[1])
    for pav in sorted(edificio.pavimentos, key=lambda p: p.cota):
        if not pav.lajes or (pavimentos is not None and pav.id not in pavimentos):   # `pavimentos`: só essas (refazer)
            continue
        try:
            proc = grelhas.get(pav.id) if grelhas is not None else None
            if proc is None and grelhas is not None and dm.pilares_candidatos(edificio, pav):
                from estructo.vigas import processamento as vpr
                proc = grelhas[pav.id] = vpr.resolver_grelha(projeto, edificio, pav.id)
            res, av = dm.processar_pavimento(projeto, edificio, pav.id, proc=proc)
        except Exception as erro:          # grelha que não monta: o pavimento fica de fora, com aviso
            avisos.append(f"{pav.nome}: punção não verificada, grelha não resolvida ({str(erro)[:160]})")
            continue
        avisos += av
        for pp in res:
            avisos += [f"{pav.nome} {pp.nome}: {a}" for a in pp.avisos]
            if not pp.ok:
                avisos.append(f"{pav.nome} {pp.nome}: punção NÃO atende "
                              f"({motivo_da_recusa(pp)})")
                docs.append(documento_recusado(pp, escala))
                continue
            if pp.detalhamento is None and pp.pilar_id not in obrigatorios:
                continue
            docs.append(documento(pp, escala))
    return docs, avisos
