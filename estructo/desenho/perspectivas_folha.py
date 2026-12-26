"""Folha «PERSPECTIVAS DA ESTRUTURA» (G.10, DOC-12; pedido do Eng. Rodrigo de 26/11/2026 23h20 Cuiabá). Sem Qt.

O documento das perspectivas (tipo «perspectiva») guarda, em `aplicacao["dados"]`, o estilo e as figuras
(`estructo.perspectiva.Perspectiva`: vista, pavimentos e a caixa em m do documento). Cada figura tem no documento um
retângulo no nível «Moldura da perspectiva», que dá o tamanho da vista na folha (montagem, conflitos, recorte); na
saída (`imagens_no_dxf`) o retângulo sai e entra a imagem renderizada, com o mesmo tamanho. Sem renderizador (sem VTK
ou sem OpenGL) a moldura fica, com o nome da vista no meio, para a folha continuar montável.

Arranjo como a prancha 001 do escritório: as quatro quinas do edifício numa grade, título «PERSPECTIVAS DA
ESTRUTURA» no canto superior esquerdo, e a NOTA (perspectiva só ilustrativa) acima do carimbo.
"""
from __future__ import annotations

import hashlib
import os
import tempfile
from dataclasses import asdict

from estructo import perspectiva as pv
from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import documento as dd
from estructo.desenho import perspectivas_chamadas as pc
from estructo.desenho import perspectivas_detalhes as pd

TIPO_APLICACAO = "perspectiva"
NIVEL_MOLDURA, NIVEL_TITULO, NIVEL_TEXTOS, NIVEL_CHAMADAS, NIVEL_DETALHES = 9, 124, 7, 8, 10
NOME_NIVEL_MOLDURA, NOME_NIVEL_CHAMADAS = "Moldura da perspectiva", "Chamadas"
NIVEL_QR = 11
NOME_NIVEL_DETALHES = "Detalhes ampliados (tracejada)"      # o nome dá a linha tracejada (saida_folha, P.7q)
TITULO = "PERSPECTIVAS DA ESTRUTURA"
ALTURA_TITULO_MM, ALTURA_NOTA_MM = 7.0, 2.5
# G.10b2: a perspectiva isolada de um pavimento, como a «PERSPECTIVA ESQUEMÁTICA - PAVIMENTO LAZER (PERIFERIA)» da
# prancha 001: título de 4 mm, «ESCALA 1:50» de 2 mm embaixo, numa escala usual, a quina frontal esquerda
ALTURA_TITULO_PAVIMENTO_MM, ALTURA_SUBTITULO_MM = 4.0, 2.0
AUTOMATICO, NENHUM = "Automático", "Nenhum"
ESPACO_FIGURAS_MM = 15.0         # entre as figuras, no papel (mínimo; as colunas se espalham na largura)
PASSO_ESCALA = 5                 # as perspectivas gerais não têm escala impressa: escala livre de 5 em 5
NOTA = ("NOTA",
        "ESSA PERSPECTIVA 3D DEVE SERVIR APENAS A TÍTULO DE ILUSTRAÇÃO DA",
        "ESTRUTURA. A ESTRUTURA DEVERÁ SER EXECUTADA CONFORME PLANTAS DE FÔRMAS,",
        "DETALHAMENTOS DE FUNDAÇÕES, PILARES, VIGAS E LAJES E CORTES INTEGRANTES",
        "DESTE PROJETO. QUALQUER INCOMPATIBILIDADE DEVERÁ SER COMUNICADA AO",
        "PROJETISTA RESPONSÁVEL.")


# EO.1/OBRA-3 R02 (08/12/2026): o título de cada figura como a entrega 001 do escritório, «PERSPECTIVA DA ESTRUTURA n»
# no canto de cima à esquerda da célula da figura; letra e tamanho do título da planta de fôrmas (pedido do Eng.
# Rodrigo, 08/12/2026 14h39 Cuiabá): a 1ª linha do título de fôrmas, 5,0 mm no nível de título
TITULO_FIGURA = "PERSPECTIVA DA ESTRUTURA {n}"
ALTURA_TITULO_FIGURA_MM = 5.0
AFASTAMENTO_TITULO_FIGURA_MM = 4.0

TIPO_TITULO = "perspectiva_titulo"


def e_perspectiva(doc) -> bool:
    return (getattr(doc, "aplicacao", None) or {}).get("tipo") == TIPO_APLICACAO


def figuras(doc) -> list[pv.Perspectiva]:
    dados = (doc.aplicacao or {}).get("dados", {})
    return [pv.Perspectiva(**{**f, "pavimentos": tuple(f.get("pavimentos", ())), "caixa": tuple(f["caixa"]),
                               "recorte": tuple(f.get("recorte", ()))})
            for f in dados.get("figuras", [])]


def estilo_do_documento(doc, criterios=None) -> pv.EstiloPerspectiva:
    """O estilo dos critérios de pranchas (vale para as folhas já montadas: trocar o estilo refaz as imagens); sem
    estilo nos critérios, o gravado no documento quando ele nasceu."""
    proprio = getattr(criterios, "estilo_perspectiva", None)
    if proprio:
        return pv.EstiloPerspectiva.de_dict(proprio)
    return pv.EstiloPerspectiva.de_dict((doc.aplicacao or {}).get("dados", {}).get("estilo"))


# --- arranjo ------------------------------------------------------------------------------------------------------
def arranjo(tamanhos: list[tuple[float, float]], largura_mm: float, altura_mm: float, reserva_topo_mm: float = 0.0,
            espaco_mm: float = ESPACO_FIGURAS_MM, passo: int | None = PASSO_ESCALA,
            reserva_linha_mm: float = 0.0) -> tuple[int, int]:
    """(colunas, escala 1:N) da grade que deixa as figuras maiores: para cada número de colunas, a escala que faz a
    soma das larguras de cada linha (mais os espaços) caber na largura e a soma das alturas das linhas (mais os
    espaços, o título e `reserva_linha_mm` por linha, o título de cada figura) caber na altura; fica a de menor N
    (empate: menos colunas)."""
    n = len(tamanhos)
    melhor = None
    for colunas in range(1, n + 1):
        linhas = [tamanhos[k:k + colunas] for k in range(0, n, colunas)]
        livre_l = largura_mm - (colunas - 1) * espaco_mm
        livre_a = (altura_mm - reserva_topo_mm - (len(linhas) - 1) * espaco_mm
                   - len(linhas) * reserva_linha_mm)
        if livre_l <= 0 or livre_a <= 0:
            continue
        soma_l = max(sum(w for w, _ in lin) for lin in linhas)
        soma_a = sum(max(h for _, h in lin) for lin in linhas)
        escala = pv.escala_que_cabe(soma_l, soma_a, livre_l, livre_a, passo=passo)
        if melhor is None or escala < melhor[1]:
            melhor = (colunas, escala)
    if melhor is None:
        raise ValueError("a área da folha não comporta as figuras")
    return melhor


def documento(edificio, largura_mm: float, altura_mm: float, estilo: pv.EstiloPerspectiva | None = None,
              vistas=pv.VISTAS_PADRAO, pavimentos=(), nome: str = "Perspectivas da estrutura",
              titulo: str = TITULO, subtitulo: str | None = None, altura_titulo_mm: float = ALTURA_TITULO_MM,
              passo: int | None = PASSO_ESCALA, fachadas: bool = True,
              area_extra_mm: tuple | None = None) -> dd.DocumentoDesenho:
    """O documento das perspectivas para uma área de largura × altura mm de papel: as `vistas` em grade (`arranjo`),
    o título no alto à esquerda. Em m do documento, com a escala escolhida (livre de `passo` em `passo`; sem passo,
    uma das escalas usuais `perspectiva.ESCALAS`). `subtitulo` sai embaixo do título, com «{escala}» trocado pelo N
    da escala (o pavimento isolado: «ESCALA 1:50»). `area_extra_mm` (x0, y0, x1, y1), mm de papel a partir do canto
    de cima à esquerda da área, y para baixo: um lugar a mais, fora da área, onde os detalhes ampliados podem ficar
    (o vazio da coluna do carimbo, 28/11/2026); a área continua sendo a das figuras gerais."""
    estilo = estilo or pv.EstiloPerspectiva()
    if vistas == pv.VISTAS_PADRAO:                  # a ordem das quinas do estilo (a da entrega do escritório)
        vistas = tuple(estilo.ordem_vistas or pv.VISTAS_PADRAO)
    # 08/12/2026: com os títulos numerados (a entrega 001), cada figura tem o seu e a folha fica sem o título geral
    numerar = bool(getattr(estilo, "titulos_numerados", False)) and titulo == TITULO
    reserva_linha = (ALTURA_TITULO_FIGURA_MM + AFASTAMENTO_TITULO_FIGURA_MM) if numerar else 0.0
    prismas = pv.prismas_da_perspectiva(edificio, pavimentos)
    if not prismas:
        raise ValueError("o edifício não tem elementos para a perspectiva")
    pontos = pv.vertices_dos_prismas(prismas)
    extensoes = [pv.extensao_projetada(pontos, v) for v in vistas]
    tamanhos = [(e[2] - e[0], e[3] - e[1]) for e in extensoes]
    # o título cabe na largura: com letra menor, até 2,5 mm (o do pavimento isolado é longo para a coluna)
    largura_titulo = largura_texto_mm(titulo, altura_titulo_mm)
    if largura_titulo > largura_mm:
        altura_titulo_mm = max(2.5, altura_titulo_mm * largura_mm / largura_titulo)
    reserva = 0.0 if numerar else altura_titulo_mm * 2.5 + (ALTURA_SUBTITULO_MM * 1.6 if subtitulo else 0.0)
    colunas, escala = arranjo(tamanhos, largura_mm, altura_mm, reserva, passo=passo, reserva_linha_mm=reserva_linha)
    # G.10b1: as chamadas passam da caixa da imagem (textos fora do edifício); a figura cresce com elas e a escala
    # sobe até tudo caber (os textos têm tamanho fixo no papel, então crescem em m quando a escala sobe)
    chamadas = [[] for _ in vistas]
    margens = [(0.0, 0.0, 0.0, 0.0) for _ in vistas]
    if estilo.chamadas:
        alvos = pc.alvos(edificio, prismas, estilo.fachadas)
        if not fachadas:                        # pavimento isolado: sem as fachadas (como a prancha 001)
            alvos = [a for a in alvos if not a.lado]
        preparadas = [pc.preparar(edificio, prismas, v, lista_alvos=alvos) for v in vistas]
        for _volta in range(20):
            chamadas = [pc.chamadas_da_figura(f, escala, estilo.altura_chamada) for f in preparadas]
            margens = [pc.extensao(c, w, h) for c, (w, h) in zip(chamadas, tamanhos)]
            totais = [(w + m[0] + m[2], h + m[1] + m[3]) for (w, h), m in zip(tamanhos, margens)]
            colunas_t, escala_t = arranjo(totais, largura_mm, altura_mm, reserva, passo=passo,
                                          reserva_linha_mm=reserva_linha)
            if escala_t <= escala:
                colunas = colunas_t
                break
            escala = escala_t
    figuras_ = [(w + m[0] + m[2], h + m[1] + m[3]) for (w, h), m in zip(tamanhos, margens)]
    m = escala / 1000.0                                       # m do documento por mm de papel
    espaco = ESPACO_FIGURAS_MM * m
    # cada figura centrada na sua coluna, as colunas dividindo a largura da área por igual (como a prancha 001);
    # se a soma das larguras passar da coluna igual, fica o espaço mínimo entre elas
    celula = largura_mm * m / colunas
    iguais = all(figuras_[i][0] <= celula - espaco for i in range(len(vistas)))
    doc = dd.DocumentoDesenho(tipo="perspectiva", nome=nome, escala=escala, niveis=[
        dd.NivelDesenho(NIVEL_TEXTOS, "Textos"), dd.NivelDesenho(NIVEL_MOLDURA, NOME_NIVEL_MOLDURA),
        dd.NivelDesenho(NIVEL_TITULO, "Título"), dd.NivelDesenho(NIVEL_CHAMADAS, NOME_NIVEL_CHAMADAS),
        dd.NivelDesenho(NIVEL_DETALHES, NOME_NIVEL_DETALHES)])
    linhas = [list(range(k, min(k + colunas, len(vistas)))) for k in range(0, len(vistas), colunas)]
    titulo_linha = reserva_linha * m                # o título de cada figura, em cima da linha dela
    altura_linhas = [max(figuras_[i][1] for i in lin) + titulo_linha for lin in linhas]
    y = sum(altura_linhas) + espaco * (len(linhas) - 1)
    figs, ids, postos = [], [], []
    titulos, objs_titulo = [], []               # (coluna, x) e o texto de cada título numerado
    grupos: dict[str, int] = {}                  # objeto → figura geral dele (−1: o título); `separar` usa
    grupo_figs: list[int] = []
    for lin, h_com in zip(linhas, altura_linhas):
        y -= h_com
        h = h_com - titulo_linha
        x = 0.0
        for j, i in enumerate(lin):
            w, hf = figuras_[i]
            if iguais:
                x = celula * j + (celula - w) / 2
            # a imagem dentro da figura, afastada das margens das chamadas; a figura centrada na altura da linha
            ix = x + margens[i][0]
            iy = y + (h - hf) / 2 + margens[i][1]
            caixa = (ix, iy, ix + tamanhos[i][0], iy + tamanhos[i][1])
            postos.append((i, ix, iy))
            ret = dt.Primitiva("Polilinha", [(caixa[0], caixa[1]), (caixa[2], caixa[1]), (caixa[2], caixa[3]),
                                             (caixa[0], caixa[3])], fechada=True)
            o = dd.ObjetoDesenho(NIVEL_MOLDURA, primitiva=ret)
            doc.objetos.append(o)
            ids.append(o.id)
            grupos[o.id] = i
            figs.append(asdict(pv.Perspectiva(vista=vistas[i], pavimentos=tuple(pavimentos), caixa=caixa)))
            grupo_figs.append(i)
            for c in chamadas[i]:
                oc = dd.ObjetoDesenho(NIVEL_CHAMADAS, anotacao=pc.anotacao(c, ix, iy, estilo.altura_chamada))
                doc.objetos.append(oc)
                grupos[oc.id] = i
            if numerar:                             # «PERSPECTIVA DA ESTRUTURA n» no alto da célula, à esquerda
                x_cel = celula * j if iguais else x
                titulos.append((j, x_cel))
                ot = _texto(TITULO_FIGURA.format(n=i + 1), x_cel,
                            y + h + AFASTAMENTO_TITULO_FIGURA_MM * m, ALTURA_TITULO_FIGURA_MM, NIVEL_TITULO)
                doc.objetos.append(ot)
                grupos[ot.id] = i
                objs_titulo.append(ot)
            x += w + espaco
        y -= espaco
    # os títulos de uma coluna alinhados à esquerda (a entrega alinha 1 com 3 e 2 com 4), no x da figura mais à
    # direita dela: mais à esquerda, o título da linha de baixo invadia a coluna da figura vizinha e a montagem da
    # folha o empurrava de volta (os dois saíam desalinhados)
    for (j, _x), ot in zip(titulos, objs_titulo):
        ot.anotacao.pontos = [(max(x for jj, x in titulos if jj == j), ot.anotacao.pontos[0][1])]
    topo = sum(altura_linhas) + espaco * (len(linhas) - 1)
    base_titulo = topo + (ALTURA_SUBTITULO_MM * 1.6 * m if subtitulo else 0.0)
    obj_titulo = _texto(titulo, 0.0, base_titulo + altura_titulo_mm * 1.5 * m, altura_titulo_mm, NIVEL_TITULO,
                        negrito=titulo == TITULO)
    extra = None
    if area_extra_mm is not None:
        # o alto da área no documento: meia altura de título acima do texto (a montagem da folha faz o mesmo)
        ct = dd.caixa_objeto(obj_titulo)
        alto = ct[3] + ALTURA_TITULO_MM / 2 * m
        ex0, ey0, ex1, ey1 = area_extra_mm
        extra = (ex0 * m, alto - ey1 * m, ex1 * m, alto - ey0 * m)
    if fachadas and (estilo.detalhes_ampliados > 0 or pd.regioes_das_caixas(edificio, prismas)):
        cascos = [preparadas[i].cascos if estilo.chamadas else pc.silhueta(prismas, vistas[i], origem=extensoes[i][:2])
                  for i in range(len(vistas))]
        for d in detalhes_ampliados(edificio, prismas, vistas, extensoes, tamanhos, postos, cascos, chamadas,
                                    escala, largura_mm * m, topo, estilo.detalhes_ampliados, extra):
            novos = [dd.ObjetoDesenho(NIVEL_DETALHES, primitiva=prim)
                     for prim in [pd.retangulo(d.regiao)] + pd.moldura(d.quadro, pd.RAIO_MM * m)]
            novos.append(dd.ObjetoDesenho(NIVEL_CHAMADAS, primitiva=pd.ligacao(d.regiao, d.quadro)))
            o = dd.ObjetoDesenho(NIVEL_MOLDURA, primitiva=pd.retangulo(d.imagem))
            novos.append(o)
            doc.objetos.extend(novos)
            grupos.update({x.id: d.figura for x in novos})      # o detalhe anda com a figura em que está a região
            ids.append(o.id)
            figs.append(asdict(pv.Perspectiva(vista=vistas[d.figura], pavimentos=tuple(pavimentos), caixa=d.imagem,
                                              recorte=d.recorte)))
            grupo_figs.append(d.figura)
    if not numerar:
        doc.objetos.append(obj_titulo)
    if subtitulo:
        doc.objetos.append(_texto(subtitulo.replace("{escala}", str(escala)), 0.0,
                                  topo + ALTURA_SUBTITULO_MM * 1.2 * m, ALTURA_SUBTITULO_MM, NIVEL_TEXTOS))
        # (a escala no nível dos textos: o de título sai em negrito na folha; escala sem negrito, lição 45)
    doc.aplicacao = {"tipo": TIPO_APLICACAO, "objetos": ids,
                     "dados": {"estilo": estilo.para_dict(), "figuras": figs, "pavimentos": list(pavimentos)},
                     "grupos": {**{o.id: -1 for o in doc.objetos if o.id not in grupos}, **grupos},
                     "grupo_figuras": grupo_figs}
    return doc


def separar(doc) -> list:
    """Pedido do Eng. Rodrigo (28/11/2026 15h30 Cuiabá): «permita mover as vistas 3D na prancha, inclusive alterar
    a escala». O documento das perspectivas vira um documento por figura geral (a imagem, as chamadas e os detalhes
    ampliados cuja região está nela) e um com o título; cada um entra na folha como vista própria, que se arrasta e
    troca de escala sozinha. As coordenadas (m) são as mesmas do documento inteiro: na mesma origem, a montagem fica
    igual. Documento sem os grupos (de antes desta mudança) volta como está."""
    import copy
    grupos = (doc.aplicacao or {}).get("grupos")
    if not grupos:
        return [doc]
    dados = doc.aplicacao["dados"]
    figs, gf = dados["figuras"], doc.aplicacao["grupo_figuras"]
    saida = []
    titulo = [o for o in doc.objetos if grupos.get(o.id, -1) == -1]
    if titulo:
        t = dd.DocumentoDesenho(tipo="perspectiva", nome=f"Título - {doc.nome}", escala=doc.escala,
                                niveis=copy.deepcopy(doc.niveis), objetos=copy.deepcopy(titulo))
        t.aplicacao = {"tipo": TIPO_TITULO, "objetos": []}
        saida.append(t)
    for g in sorted({v for v in grupos.values() if v >= 0}):
        objs = [o for o in doc.objetos if grupos.get(o.id) == g]
        meus = [f for f, k in zip(figs, gf) if k == g]
        vista = meus[0]["vista"] if meus else ""
        d = dd.DocumentoDesenho(tipo="perspectiva", nome=f"Perspectiva {vista.lower()}", escala=doc.escala,
                                niveis=copy.deepcopy(doc.niveis), objetos=copy.deepcopy(objs))
        molduras = [o.id for o in objs if o.id in set(doc.aplicacao["objetos"])]
        d.aplicacao = {"tipo": TIPO_APLICACAO, "objetos": molduras,
                       "dados": {**dados, "figuras": copy.deepcopy(meus)}}
        saida.append(d)
    return saida


def trocar_escala(edificio, vista_id: str, escala: int):
    """A escala da perspectiva na folha (pedido de 28/11/2026): a vista e o documento juntos, numa diferença só; as
    imagens e as linhas mudam de tamanho no papel, os textos ficam com a mesma altura impressa (estão em mm do papel
    na escala do documento)."""
    from estructo.desenho import folha as fl
    from estructo.modelo import comandos as cm
    v = cm.localizar(edificio, vista_id)[3]
    doc = next((d for d in edificio.documentos if d.id == v.documento_id), None)
    dif = fl.alterar_vista(edificio, vista_id, escala=int(escala))
    if doc is None or not (e_perspectiva(doc) or e_titulo(doc)):
        return dif
    troca = cm.alterar(edificio, doc.id, escala=int(escala))
    return cm.Diferenca(f"Escala 1:{int(escala)}", edificio.id, alterados=dif.alterados + troca.alterados)


def campos_da_chamada(doc, criterios=None) -> dict:
    """Pedido de 28/11/2026 15h31 Cuiabá («adicionar linhas de chamada»): a chamada desenhada à mão no documento da
    perspectiva (editor do documento, «Texto com chamada») sai como as automáticas: linha fina sem seta, com ponto na
    ponta, e a altura de texto do estilo (o texto em caixa alta fica por conta da tela)."""
    estilo = estilo_do_documento(doc, criterios)
    return {"terminacao": "Ponto", "altura_texto": estilo.altura_chamada}


def e_titulo(doc) -> bool:
    return (getattr(doc, "aplicacao", None) or {}).get("tipo") == TIPO_TITULO


LIMITE_PONTOS_VISIBILIDADE = 60


def detalhes_ampliados(edificio, prismas, vistas, extensoes, tamanhos, postos, cascos, chamadas, escala: int,
                       largura: float, topo: float, maximo: int, extra: tuple | None = None) -> list[pd.Detalhe]:
    """G.10b3: os detalhes ampliados da folha geral (m do documento). Cada região (`pd.regioes`, na ordem) vai para a
    figura em que mais aparece (empate: a que ainda não tem detalhe, depois a primeira), se não ocupa mais que
    `pd.AREA_MAXIMA` dela; a moldura no lugar livre da área (0..largura × 0..topo) mais perto da região, sem tocar
    as silhuetas, as chamadas e as outras molduras. Até `maximo` detalhes automáticos, mais as caixas de corte
    salvas marcadas «na prancha» (`pd.regioes_das_caixas`, primeiro e sem o limite de área). `extra` (m do
    documento): outro lugar livre para as molduras, fora da área (o vazio da coluna do carimbo)."""
    if extra is None:
        ocup = pd.Ocupacao(0.0, 0.0, largura, topo, escala)
    else:
        # o mapa cobre a área e o lugar extra; o resto do retângulo que os envolve fica ocupado
        x0, y0 = min(0.0, extra[0]), min(0.0, extra[1])
        x1, y1 = max(largura, extra[2]), max(topo, extra[3])
        ocup = pd.Ocupacao(x0, y0, x1, y1, escala)
        livres = [(0.0, 0.0, largura, topo), tuple(extra)]
        ocup.bloquear_fora(livres)
    for i, ix, iy in postos:
        for c in cascos[i]:
            ocup.poligono([(x + ix, y + iy) for x, y in c])
        for c in chamadas[i]:
            ocup.retangulo((c.caixa[0] + ix, c.caixa[1] + iy, c.caixa[2] + ix, c.caixa[3] + iy))
            ocup.linha((c.ponta[0] + ix, c.ponta[1] + iy), (c.quebra[0] + ix, c.quebra[1] + iy))
    lugar = {i: (ix, iy) for i, ix, iy in postos}

    def obstaculos(i):
        """O que a ligação de um detalhe da figura i não cruza: as silhuetas das outras figuras e as molduras."""
        o = pd.Ocupacao(ocup.x0, ocup.y0, ocup.x0 + ocup.nx * ocup.m, ocup.y0 + ocup.ny * ocup.m, escala)
        for j, jx, jy in postos:
            if j != i:
                for c in cascos[j]:
                    o.poligono([(x + jx, y + jy) for x, y in c])
        for d in saida:
            o.retangulo(d.quadro)
        return o
    saida: list[pd.Detalhe] = []
    usadas: set[int] = set()
    # as caixas de corte salvas da vista 3D vêm primeiro e não contam no máximo (o engenheiro escolheu cada uma)
    automaticas = 0
    for r in pd.regioes_das_caixas(edificio, prismas) + sorted(pd.regioes(edificio, prismas),
                                                                 key=lambda q: q.prioridade):
        if not r.salva and automaticas >= maximo:
            break
        alvo = [p for p in prismas if p.id in r.alvo_ids]
        pontos = pd.pontos_de_visibilidade(alvo)
        if len(pontos) > LIMITE_PONTOS_VISIBILIDADE:
            passo = len(pontos) / LIMITE_PONTOS_VISIBILIDADE
            pontos = [pontos[int(k * passo)] for k in range(LIMITE_PONTOS_VISIBILIDADE)]
        pecas = pd.recortar_regiao(prismas, r.caixa)
        opcoes = []
        for i, vista in enumerate(vistas):
            if i not in lugar or not pecas:
                continue
            x0, y0, x1, y1 = pd.caixa_projetada(pecas, vista)
            if not r.salva and (x1 - x0) * (y1 - y0) > pd.AREA_MAXIMA * tamanhos[i][0] * tamanhos[i][1]:
                continue                            # a região já aparece grande: não precisa de detalhe
            vis = pd.pontos_visiveis(pontos, vista, prismas, r.alvo_ids)
            opcoes.append((-vis, i in usadas, i))
        for _vis, _usada, i in sorted(opcoes):
            ix, iy = lugar[i]
            origem = (ix - extensoes[i][0], iy - extensoes[i][1])
            d = pd.ampliar(r, prismas, vistas[i], origem, escala, ocup, obstaculos=obstaculos(i))
            if d is not None:
                d.figura = i
                usadas.add(i)
                saida.append(d)
                automaticas += not r.salva
                break
    return saida


def pavimento_isolado(edificio, estilo: pv.EstiloPerspectiva):
    """O pavimento da perspectiva isolada: o escolhido pelo nome nos critérios; «Automático» = o de maior área de
    laje entre os que não se repetem (não é o tipo) e não são a fundação, o mais baixo no empate (hipótese D-801);
    «Nenhum» ou nada a mostrar = None."""
    from estructo.geometria import poligonos as pg
    escolha = getattr(estilo, "pavimento_isolado", AUTOMATICO) or AUTOMATICO
    if escolha == NENHUM:
        return None
    pavs = list(getattr(edificio, "pavimentos", []))
    if escolha != AUTOMATICO:
        return next((p for p in pavs if p.nome == escolha), None)
    prismas = pv.prismas_da_perspectiva(edificio)
    melhor = None
    for p in sorted(pavs, key=lambda q: q.cota):
        if p.repeticoes > 1 or p.tipo == "Fundação":
            continue
        area = sum(pg.area(x.contorno) for x in prismas if x.pavimento_id == p.id and x.tipo == "Laje")
        if area > 0 and (melhor is None or area > melhor[0] + 1e-6):
            melhor = (area, p)
    return melhor[1] if melhor else None


def documento_do_pavimento(edificio, pavimento, largura_mm: float, altura_mm: float,
                           estilo: pv.EstiloPerspectiva | None = None) -> dd.DocumentoDesenho:
    """A perspectiva isolada do `pavimento` (quina frontal esquerda), com o título e a escala usual que cabe."""
    estilo = estilo or pv.EstiloPerspectiva()
    tipo = "REALISTA" if estilo.estilo == "Realista" else "ESQUEMÁTICA"
    doc = documento(edificio, largura_mm, altura_mm, estilo, vistas=("Frontal esquerda",),
                    pavimentos=(pavimento.id,), nome=f"Perspectiva do pavimento {pavimento.nome}",
                    titulo=f"PERSPECTIVA {tipo} - PAVIMENTO {pavimento.nome.upper()}", subtitulo="ESCALA 1:{escala}",
                    altura_titulo_mm=ALTURA_TITULO_PAVIMENTO_MM, passo=None, fachadas=False)
    doc.aplicacao["coluna_das_notas"] = True        # o lugar dela na folha: a coluna das notas, acima da NOTA
    return doc


def _texto(texto: str, x: float, y: float, altura_mm: float, nivel: int, negrito: bool = False):
    """Texto alinhado à esquerda em (x, y) (o Texto do documento sai no DXF alinhado à esquerda)."""
    from estructo.modelo.elementos import DesenhoPlanta
    a = DesenhoPlanta(tipo="Texto", pontos=[(x, y)], texto=texto, altura_texto=altura_mm, negrito=negrito)
    return dd.ObjetoDesenho(nivel, anotacao=a)


def documento_da_nota(escala: int = 50, nome: str = "Nota das perspectivas") -> dd.DocumentoDesenho:
    """A NOTA da referência (perspectiva só ilustrativa), em linhas alinhadas à esquerda."""
    m = escala / 1000.0
    doc = dd.DocumentoDesenho(tipo="perspectiva", nome=nome, escala=escala,
                              niveis=[dd.NivelDesenho(NIVEL_TEXTOS, "Textos")])
    passo = ALTURA_NOTA_MM * 1.7 * m
    for k, linha in enumerate(NOTA):
        doc.objetos.append(_texto(linha, 0.0, -k * passo, ALTURA_NOTA_MM * (1.2 if k == 0 else 1.0),
                                  NIVEL_TEXTOS, negrito=k == 0))
    doc.aplicacao = {"tipo": "perspectiva_nota", "objetos": []}
    return doc


# --- imagem -------------------------------------------------------------------------------------------------------
_PASTA: list[str] = []
_IMAGENS: dict[str, str] = {}
# EM.4 (11/12/2026): a imagem de cada vaga (figura, estilo e tamanho em pixels) com a chave do modelo dela, para gravar
# no arquivo do projeto e não renderizar de novo depois de reabrir: {vaga: (chave, figura, png)}
_GUARDADAS: dict[str, tuple[str, str, bytes]] = {}
_LIDAS: dict[str, tuple[str, str, bytes]] = {}      # só as lidas do arquivo: as desta sessão já estão em _IMAGENS


def _assinatura_dos_prismas(prismas, memo: dict | None = None) -> tuple:
    """Os campos de cada prisma, com os conjuntos (`emendas`) em ordem: o `repr` de um frozenset muda com a semente
    do hash a cada execução, e a chave da imagem gravada tem de valer depois de reabrir. `memo`: o da operação, com
    os prismas do edifício (vivos enquanto ele existe; a assinatura de cada um sai uma vez, pela identidade)."""
    from dataclasses import fields

    def assinatura(p):
        return tuple(tuple(sorted(v, key=repr)) if isinstance(v, (set, frozenset)) else v
                     for v in (getattr(p, c.name) for c in fields(p)))
    if memo is None or "prismas" not in memo:
        return tuple(map(assinatura, prismas))
    if "assinaturas" not in memo:
        memo["assinaturas"] = {id(p): assinatura(p) for p in memo["prismas"]}
    feitas = memo["assinaturas"]
    return tuple(feitas[id(p)] if id(p) in feitas else assinatura(p) for p in prismas)


def _sha1(valor) -> str:
    return hashlib.sha1(repr(valor).encode()).hexdigest()


def imagens_para_gravar(projeto) -> list[tuple[str, str, bytes]]:
    """EM.4: (vaga, «chave figura», png) das perspectivas do projeto já renderizadas nesta sessão ou lidas do arquivo, só das
    figuras que ainda existem (uma figura editada ou apagada deixa a imagem antiga para trás)."""
    if not _GUARDADAS:
        return []
    from estructo.modelo.documentos_sob_demanda import documentos_onde
    # M10 (D-1950): só as perspectivas se montam; os outros documentos continuam como foram lidos
    existentes = {_sha1(asdict(f)) for e in getattr(projeto, "edificios", ())
                  for d in documentos_onde(e.documentos, "aplicacao", lambda a: (a or {}).get("tipo") == TIPO_APLICACAO)
                  for f in figuras(d)}
    return [(vaga, f"{chave} {fig}", png) for vaga, (chave, fig, png) in sorted(_GUARDADAS.items())
            if fig in existentes]


def carregar_imagens_gravadas(linhas) -> None:
    """EM.4: as imagens lidas do arquivo do projeto ((vaga, chave+figura, png)); a figura as usa se a chave do modelo
    ainda for a mesma."""
    for vaga, chave, png in linhas:
        chave_modelo, _, fig = str(chave).partition(" ")
        _GUARDADAS[vaga] = _LIDAS[vaga] = (chave_modelo, fig, bytes(png))


def _pasta() -> str:
    if not _PASTA:
        _PASTA.append(tempfile.mkdtemp(prefix="estructo-perspectivas-"))
    return _PASTA[0]


def arquivo_da_figura(edificio, figura: pv.Perspectiva, estilo: pv.EstiloPerspectiva, largura_mm: float,
                      altura_mm: float, memo: dict | None = None, reduzir_de: int | None = None) -> str | None:
    """O PNG da figura para largura × altura mm de papel na resolução do estilo (guardado enquanto o modelo, a
    figura e o estilo não mudam; EM.4: gravado no arquivo do projeto). None sem renderizador. `memo`: um dicionário
    da operação (o modelo não muda dentro dela), para os prismas do edifício saírem uma vez para todas as figuras.
    `reduzir_de` (EM.11, a tela): a resolução da emissão; sem a imagem nesta resolução, a da emissão já pronta (do
    «Gerar detalhamento», da emissão ou do arquivo) é reduzida em vez de renderizar de novo."""
    if figura.imagem:                               # render pronto (ray tracing): a imagem guardada no projeto
        return arquivo_da_imagem(figura.imagem)
    funcao = pv.renderizador()
    if funcao is None or edificio is None:
        return None
    if memo is not None and "prismas" not in memo:
        memo["prismas"] = pv.prismas_do_edificio(edificio)
    prismas = pv.prismas_da_perspectiva(edificio, figura.pavimentos, None if memo is None else memo["prismas"])
    if figura.recorte:                              # G.10b3: o detalhe ampliado, só a região cortada
        prismas = pd.recortar_regiao(prismas, figura.recorte)
    if not prismas:
        return None
    lw, la = pv.pixels(largura_mm, estilo.dpi), pv.pixels(altura_mm, estilo.dpi)
    fig = _sha1(asdict(figura))
    vaga = _sha1((fig, estilo.para_render(), lw, la))
    chave = _sha1((_assinatura_dos_prismas(prismas, memo), fig, estilo.para_render(), lw, la))
    caminho = _IMAGENS.get(chave)
    if caminho and os.path.exists(caminho):
        return caminho
    gravada = _LIDAS.get(vaga)
    if gravada is not None and gravada[0] == chave:     # EM.4: a imagem gravada no arquivo, do mesmo modelo
        caminho = os.path.join(_pasta(), f"{chave[:16]}.png")
        with open(caminho, "wb") as f:
            f.write(gravada[2])
        _IMAGENS[chave] = caminho
        return caminho
    if reduzir_de and reduzir_de > estilo.dpi:
        reduzida = _reduzida(prismas, fig, estilo, reduzir_de, largura_mm, altura_mm, lw, la, chave, memo)
        if reduzida is not None:
            return reduzida
    pontos = pv.vertices_dos_prismas(prismas)
    ext = pv.extensao_projetada(pontos, figura.vista, figura.elevacao)
    # a caixa da figura foi feita com a extensão de todos os pavimentos dela: a mesma extensão aqui
    dados = funcao(prismas, figura.vista, estilo, lw, la, figura.elevacao, ext)
    caminho = os.path.join(_pasta(), f"{chave[:16]}.png")
    with open(caminho, "wb") as f:
        f.write(dados)
    _IMAGENS[chave] = caminho
    _GUARDADAS[vaga] = (chave, fig, bytes(dados))
    return caminho


def _memo_da_operacao(edificio) -> dict:
    """O memo dos prismas do edifício (`arquivo_da_figura`): o da leitura da folha em curso (`folha.memoria`), para as
    figuras de todos os documentos de perspectiva da folha; fora dela, um novo. EM.11 (13/12/2026): a folha das
    perspectivas da OBRA-7 tem 5 documentos e montava os sólidos do edifício (com o recorte dos encontros) 5 vezes."""
    from estructo.desenho import folha as fl
    guardado = fl._guardado()
    if guardado is None or edificio is None:
        return {}
    chave = ("prismas_das_perspectivas", id(edificio))
    g = guardado.get(chave)
    if g is None or g[0] is not edificio:
        g = guardado[chave] = (edificio, {})
    return g[1]


def _reduzida(prismas, fig: str, estilo, dpi: int, largura_mm: float, altura_mm: float, lw: int, la: int,
              chave: str, memo) -> str | None:
    """EM.11 (13/12/2026): a imagem da figura na resolução `dpi` (a da emissão), se já existe nesta sessão ou no
    arquivo do projeto, reduzida para lw × la pixels (filtro Lanczos); None sem ela. A reduzida fica só nesta sessão
    (o arquivo do projeto guarda a da emissão). Na OBRA-3 a tela renderizava as 4 de novo: 139 s ao abrir a folha."""
    from dataclasses import replace
    emissao = replace(estilo, dpi=int(dpi))
    lw2, la2 = pv.pixels(largura_mm, emissao.dpi), pv.pixels(altura_mm, emissao.dpi)
    vaga2 = _sha1((fig, emissao.para_render(), lw2, la2))
    chave2 = _sha1((_assinatura_dos_prismas(prismas, memo), fig, emissao.para_render(), lw2, la2))
    origem = _IMAGENS.get(chave2)
    dados = None
    if not (origem and os.path.exists(origem)):
        gravada = _LIDAS.get(vaga2)
        if gravada is None or gravada[0] != chave2:
            return None
        dados = gravada[2]
    import io

    from PIL import Image
    try:
        with (Image.open(io.BytesIO(dados)) if dados is not None else Image.open(origem)) as im:
            pequena = im.resize((lw, la), Image.Resampling.LANCZOS)
    except Exception:  # noqa: BLE001 (imagem ilegível: renderiza como antes)
        return None
    caminho = os.path.join(_pasta(), f"{chave[:16]}.png")
    pequena.save(caminho, format="PNG", compress_level=1)    # arquivo só da sessão: gravar rápido
    _IMAGENS[chave] = caminho
    return caminho


def arquivo_da_imagem(imagem_b64: str) -> str:
    """O arquivo (JPEG) da imagem guardada em base64, na pasta temporária, um por conteúdo."""
    import base64
    chave = hashlib.sha1(imagem_b64.encode()).hexdigest()
    caminho = os.path.join(_pasta(), f"render-{chave[:16]}.jpg")
    if not os.path.exists(caminho):
        with open(caminho, "wb") as f:
            f.write(base64.b64decode(imagem_b64))
    return caminho


# --- render enviado à folha (01/12/2026) ----------------------------------------------------------------------------
LARGURA_RENDER_MM = 180.0       # largura da imagem na folha; não cabendo, diminui de 10 em 10 % até LARGURA_MINIMA
LARGURA_MINIMA_RENDER_MM = 60.0
ESCALA_RENDER = 50              # escala só de montagem (a imagem não tem escala impressa)
NOME_RENDER = "Perspectiva renderizada"


def documento_do_render(jpeg: bytes, largura_px: int, altura_px: int, largura_mm: float = LARGURA_RENDER_MM,
                        nome: str = NOME_RENDER, escala: int = ESCALA_RENDER) -> dd.DocumentoDesenho:
    """Documento de uma figura com a imagem pronta do ray tracing: a moldura no tamanho da imagem (largura_mm de
    papel, a altura pela proporção dos pixels) e a imagem guardada na figura."""
    import base64
    if largura_px <= 0 or altura_px <= 0 or not jpeg:
        raise ValueError("imagem vazia")
    m = escala / 1000.0
    w = largura_mm * m
    h = w * altura_px / largura_px
    doc = dd.DocumentoDesenho(tipo="perspectiva", nome=nome, escala=escala,
                              niveis=[dd.NivelDesenho(NIVEL_MOLDURA, NOME_NIVEL_MOLDURA)])
    o = dd.ObjetoDesenho(NIVEL_MOLDURA, primitiva=pd.retangulo((0.0, 0.0, w, h)))
    doc.objetos.append(o)
    fig = pv.Perspectiva(caixa=(0.0, 0.0, w, h), imagem=base64.b64encode(jpeg).decode("ascii"))
    doc.aplicacao = {"tipo": TIPO_APLICACAO, "objetos": [o.id],
                     "dados": {"estilo": pv.EstiloPerspectiva().para_dict(), "figuras": [asdict(fig)],
                               "pavimentos": []}}
    return doc


def folha_de_perspectivas(edificio):
    """A folha «Perspectivas» ainda não emitida mais recente (ou, sem ela, a mais recente); None sem nenhuma."""
    folhas = [f for f in edificio.folhas if f.conteudo == "Perspectivas"]
    abertas = [f for f in folhas if getattr(f, "revisao", -1) < 0]
    return (abertas or folhas or [None])[-1]


SEM_FOLHA = "Não há folha de perspectivas."


def folha_de_perspectivas_nova(edificio, criterios=None):
    """Uma folha «Perspectivas» vazia para receber o render (Eng. Rodrigo, 05/12/2026: sem a folha, «sugira que uma
    seja criada nesse processo»): título e formato como os da folha gerada, sem as quatro quinas."""
    from estructo.modelo import emissao as em
    escritorio = getattr(criterios, "modelo_carimbo", "") == "Escritório"
    conteudo = "Perspectivas"
    return em.Folha(em.titulo_sugerido(conteudo, "", edificio.folhas, escritorio, "", criterios), conteudo,
                    em.formatos_preferidos(conteudo, criterios)[0], "")


def enviar_render(edificio, jpeg: bytes, largura_px: int, altura_px: int, criterios=None, nome: str = NOME_RENDER):
    """O render vai para a folha de perspectivas (a 001 do escritório) no primeiro lugar livre: o documento novo e a
    vista na folha, numa diferença só (um passo do desfazer). Recusa sem a folha ou sem lugar."""
    from estructo.desenho import folha as fl
    from estructo.modelo import comandos as cm
    folha = folha_de_perspectivas(edificio)
    if folha is None:
        raise cm.ComandoRecusado(SEM_FOLHA + " Gere-a em Documentação › Folhas › Gerar detalhamento › "
                                 "Perspectivas, ou crie uma vazia agora.")
    largura = LARGURA_RENDER_MM
    while largura >= LARGURA_MINIMA_RENDER_MM - 1e-9:
        pos = fl.lugar_livre(edificio, folha, largura, largura * altura_px / largura_px, criterios)
        if pos is not None:
            break
        largura *= 0.9
    else:
        raise cm.ComandoRecusado(f"A folha {folha.titulo} não tem lugar livre para a imagem.")
    doc = documento_do_render(jpeg, largura_px, altura_px, largura, nome)
    d1 = fl.documento_no_projeto(edificio, doc)
    cm.aplicar(edificio, d1)
    try:
        d2 = fl.inserir_vista(edificio, folha.id, doc.id, posicao=pos, criterios=criterios)
    finally:
        cm.reverter(edificio, d1)
    return cm.Diferenca(f"Render na folha {folha.titulo}", edificio.id, criados=d1.criados + d2.criados,
                        alterados=d1.alterados + d2.alterados, apagados=d1.apagados + d2.apagados)


def imagens_no_dxf(dxf, doc, edificio, escala_papel: float, k_mm: float = 1000.0, dx: float = 0.0,
                   dy: float = 0.0, msp=None, tirar_molduras: bool = True, por_imagens: bool = True,
                   camada: str | None = None, dpi: int | None = None, criterios=None) -> int:
    """Troca as molduras das figuras do `doc` pela imagem renderizada (IMAGE do DXF), em `msp` (padrão: o espaço do
    modelo do `dxf`). Coordenadas: ponto do documento (m) · k_mm + (dx, dy). `escala_papel`: N da vista (o tamanho
    em mm de papel = caixa · 1000 / N). Sem imagem, a moldura fica com o nome da vista no meio. A folha tira as
    molduras do bloco da vista (`por_imagens` False) e põe as imagens no papel (`tirar_molduras` False), porque o
    bloco não leva IMAGE. Devolve quantas imagens entraram."""
    from ezdxf.enums import TextEntityAlignment

    from estructo.desenho import dxf_documento as dxd
    msp = msp if msp is not None else dxf.modelspace()
    if dxf.filename is None:            # o desenho do ezdxf só acha a imagem com a pasta do documento
        dxf.filename = os.path.join(_pasta(), "vista.dxf")
    dxf.set_raster_variables(frame=0, quality=1, units="mm")     # sem a borda da imagem no CAD (IMAGEFRAME 0)
    ids = list((doc.aplicacao or {}).get("objetos", []))
    figs = figuras(doc)
    estilo = estilo_do_documento(doc, criterios)
    dpi_emissao = estilo.dpi
    if dpi:                                         # a tela usa uma resolução menor que a da emissão
        estilo.dpi = int(dpi)
    molduras = {}
    for e in list(msp):
        x = dxd._ler_xdata(e)
        if x and x[-1] in ids:
            molduras[x[-1]] = e
    entram = 0
    memo = _memo_da_operacao(edificio)
    for ident, f in zip(ids, figs):
        moldura = molduras.get(ident)
        lay = camada or (moldura.dxf.layer if moldura is not None else "0")
        caminho = None
        x0, y0, x1, y1 = f.caixa
        if por_imagens:
            lmm, amm = (x1 - x0) * 1000.0 / escala_papel, (y1 - y0) * 1000.0 / escala_papel
            caminho = arquivo_da_figura(edificio, f, estilo, lmm, amm, memo,
                                        reduzir_de=dpi_emissao if dpi and dpi_emissao > estilo.dpi else None)
        ins = (x0 * k_mm + dx, y0 * k_mm + dy)
        tam = ((x1 - x0) * k_mm, (y1 - y0) * k_mm)
        if caminho is None and por_imagens:
            if tirar_molduras:                          # sem renderizador: a moldura fica e o nome da vista no meio
                t = msp.add_text(f"PERSPECTIVA {f.vista.upper()}", height=min(tam) * 0.04, dxfattribs={"layer": lay})
                t.set_placement((ins[0] + tam[0] / 2, ins[1] + tam[1] / 2), align=TextEntityAlignment.MIDDLE_CENTER)
            continue
        if caminho is not None:
            from PIL import Image
            with Image.open(caminho) as im:
                px = im.size
            nome = os.path.basename(caminho)
            definicao = next((d for d in dxf.objects.query("IMAGEDEF") if d.dxf.filename == caminho), None) or \
                dxf.add_image_def(filename=caminho, size_in_pixel=px, name=nome)
            imagem = msp.add_image(definicao, insert=ins, size_in_units=tam, dxfattribs={"layer": lay})
            # G.10b1: a imagem vai para baixo de tudo (ordem de desenho do CAD, SORTENTSTABLE), para as chamadas e os
            # textos que entram na figura ficarem por cima (o fundo branco da imagem os cobria)
            ordem = dict(msp.get_redraw_order())
            ordem[imagem.dxf.handle] = format(1 + sum(1 for v in ordem.values() if int(v, 16) < 0x100), "X")
            msp.set_redraw_order(ordem)
            entram += 1
        if tirar_molduras and moldura is not None:
            msp.delete_entity(moldura)
    return entram


def copiar_imagens(dxf, pasta_destino, prefixo: str) -> list[str]:
    """Na emissão: os PNGs das IMAGE vão para `pasta_destino` com nome do arquivo da folha e o DXF passa a apontar
    para eles pelo nome (caminho relativo, a pasta da emissão viaja inteira)."""
    import shutil
    saida = []
    for k, d in enumerate(dxf.objects.query("IMAGEDEF"), 1):
        origem = d.dxf.filename
        if not os.path.exists(origem):
            continue
        nome = f"{prefixo}-perspectiva-{k}.png"
        shutil.copyfile(origem, os.path.join(str(pasta_destino), nome))
        d.dxf.filename = nome
        saida.append(nome)
    return saida


def largura_texto_mm(texto: str, altura_mm: float) -> float:
    """Largura do texto na Romans do Estructo (a mesma que o DXF e o PDF desenham)."""
    from estructo.desenho.fonte_romans import largura_do_texto
    return largura_do_texto(texto, altura_mm)


# --- QR code do modelo 3D (G.10b4) ---------------------------------------------------------------------------------
LADO_QR_MM = 30.0                # o QR da prancha 001 tem ~30 mm na A0; legível no celular a um palmo
ALTURA_INSTRUCOES_MM = 2.5
INSTRUCOES = ("INSTRUÇÕES:",
              "1. FAÇA A LEITURA DO QR CODE ACIMA;",
              "2. ESPERE O MODELO 3D DA ESTRUTURA SER CARREGADO.")


def modulos_do_qr(link: str) -> list[list[bool]]:
    """A matriz do QR code do `link` (True = módulo escuro), com a zona de silêncio de 4 módulos (ISO/IEC 18004)."""
    import segno
    q = segno.make(link, error="m", micro=False)
    return [[bool(v) for v in linha] for linha in q.matrix_iter(scale=1, border=4)]


def documento_do_qr(link: str, escala: int = 50, lado_mm: float = LADO_QR_MM,
                    nome: str = "QR code do modelo 3D") -> dd.DocumentoDesenho:
    """O QR code do modelo 3D (hachuras sólidas pretas, uma por trecho de módulos escuros de cada linha, sem borda)
    com as INSTRUÇÕES embaixo, alinhadas à esquerda; o canto inferior esquerdo do QR (sem a zona de silêncio, que é
    o papel em branco em volta) em (0, 0)."""
    from estructo.modelo.elementos import DesenhoPlanta
    m = escala / 1000.0
    mat = modulos_do_qr(link)
    n = len(mat)
    lado = lado_mm * m / (n - 8)                 # `lado_mm` = o QR sem a zona de silêncio (4 módulos de cada lado)
    x0 = -4 * lado                               # o QR (sem a zona) começa em x = 0, alinhado com a NOTA
    doc = dd.DocumentoDesenho(tipo="perspectiva", nome=nome, escala=escala,
                              niveis=[dd.NivelDesenho(NIVEL_TEXTOS, "Textos"), dd.NivelDesenho(NIVEL_QR, "QR code")])
    for i, linha in enumerate(mat):
        y1 = (n - 4 - i) * lado                  # o pé do QR (sem a zona) em y = 0
        j = 0
        while j < n:
            if not linha[j]:
                j += 1
                continue
            k = j
            while k < n and linha[k]:
                k += 1
            pts = [(x0 + j * lado, y1 - lado), (x0 + k * lado, y1 - lado), (x0 + k * lado, y1), (x0 + j * lado, y1)]
            doc.objetos.append(dd.ObjetoDesenho(NIVEL_QR, anotacao=DesenhoPlanta(
                tipo="Hachura", pontos=pts, padrao_hachura="Sólida", cor="#000000", borda_hachura="Sem borda")))
            j = k
    passo = ALTURA_INSTRUCOES_MM * 1.9 * m
    for k, t in enumerate(INSTRUCOES):
        doc.objetos.append(_texto(t, 0.0, -(k + 1.6) * passo, ALTURA_INSTRUCOES_MM, NIVEL_TEXTOS, negrito=k == 0))
    doc.aplicacao = {"tipo": "perspectiva_nota", "objetos": [], "qr": link}
    return doc


def tamanho_do_qr_mm() -> tuple[float, float]:
    """(largura, altura) no papel do bloco do QR com as instruções."""
    larg = max(LADO_QR_MM, max(largura_texto_mm(t, ALTURA_INSTRUCOES_MM) for t in INSTRUCOES))
    return larg, LADO_QR_MM + ALTURA_INSTRUCOES_MM * 1.9 * (len(INSTRUCOES) + 0.6) + ALTURA_INSTRUCOES_MM


def tamanho_da_nota_mm() -> tuple[float, float]:
    larg = max(largura_texto_mm(l, ALTURA_NOTA_MM * (1.2 if k == 0 else 1.0)) for k, l in enumerate(NOTA))
    return larg, ALTURA_NOTA_MM * 1.7 * (len(NOTA) - 1) + ALTURA_NOTA_MM * 1.2


# --- bloco do Viewer 3D (EO.1/OBRA-3 R02, 08/12/2026) ----------------------------------------------------------------
# Pedido do Eng. Rodrigo (08/12/2026 14h43 Cuiabá, com o «perspectivas.dxf» do escritório): «adicione essas notas e
# deixe um espaço para inserir o QR code que leva ao Viewer3D que ficará hospedado no site» (o cliente lê o QR e vê o
# modelo 3D no navegador, no viewer HTML já aprovado). O bloco fica no alto da coluna do carimbo, como no espaço de
# papel «PERSPECTIVAS» do DXF: a imagem do celular (112,35 × 84,77 mm, objeto OLE do DXF), o QR à direita dela, as
# INSTRUÇÕES 5 mm abaixo da imagem e a NOTA 46,6 mm abaixo das instruções (medidas do DXF, mm de papel). A imagem do
# celular é material do escritório: fica na biblioteca particular (fora do repositório); sem ela, o bloco sai sem a
# imagem. Sem o link do modelo, o lugar do QR fica marcado por um quadrado fino com «QR CODE» no meio.
ARQUIVO_CELULAR = "celular-qr.png"
VARIAVEL_CELULAR = "ESTRUCTO_CELULAR_QR"
CELULAR_MM = (112.35, 84.77)
TELA_DO_CELULAR = (138, 67, 290, 262, 450, 342)       # a tela branca (px: x0, y0, x1, y1) na imagem de 450 × 342 px
LADO_QR_VIEWER_MM, FOLGA_QR_VIEWER_MM = 45.0, 4.0
LADO_QR_NA_TELA_MM = 26.0
ALTURA_TEXTO_VIEWER_MM = 3.0
ENTRELINHA_VIEWER = 1.9                                 # vezes a altura do texto, da linha de base à seguinte
INSTRUCOES_VIEWER_TOPO_MM, NOTA_VIEWER_TOPO_MM = 89.9, 136.5   # do alto da imagem ao alto dos textos
LARGURA_TEXTOS_VIEWER_MM = 157.8
INSTRUCOES_VIEWER = ("INSTRUÇÕES:", "", "1. Faça leitura do QR code acima;", "",
                     "2. Espere o modelo 3D da estrutura ser carregado;")
NOTA_VIEWER = ("Essa perspectiva 3D deve servir apenas a título de ilustração da estrutura. A estrutura deverá ser "
               "executada conforme planta de fôrmas, detalhamentos de fundações, pilares, vigas e lajes bem como "
               "cortes integrantes deste projeto. Qualquer incompatibilidade deverá ser comunicada ao projetista "
               "responsável.")


def imagem_do_celular() -> str | None:
    """O PNG do celular da biblioteca particular do escritório, ou None."""
    from estructo.desenho import template_escritorio as te
    c = te.arquivo_particular(ARQUIVO_CELULAR, VARIAVEL_CELULAR)
    return str(c) if c is not None else None


def quebrar_linhas(texto: str, largura_mm: float, altura_mm: float) -> list[str]:
    """O parágrafo em linhas que cabem em `largura_mm` (Romans do Estructo), quebrando nos espaços."""
    linhas, atual = [], ""
    for palavra in texto.split():
        tentativa = f"{atual} {palavra}".strip()
        if atual and largura_texto_mm(tentativa, altura_mm) > largura_mm:
            linhas.append(atual)
            atual = palavra
        else:
            atual = tentativa
    if atual:
        linhas.append(atual)
    return linhas


def _qr_em(doc, link: str, x0: float, y0: float, lado: float) -> None:
    """O QR do `link` com o canto inferior esquerdo (sem a zona de silêncio) em (x0, y0) e `lado` (m do documento)."""
    from estructo.modelo.elementos import DesenhoPlanta
    mat = modulos_do_qr(link)
    n = len(mat)
    passo = lado / (n - 8)
    for i, linha in enumerate(mat):
        y1 = y0 + (n - 4 - i) * passo
        j = 0
        while j < n:
            if not linha[j]:
                j += 1
                continue
            k = j
            while k < n and linha[k]:
                k += 1
            xa, xb = x0 + (j - 4) * passo, x0 + (k - 4) * passo
            doc.objetos.append(dd.ObjetoDesenho(NIVEL_QR, anotacao=DesenhoPlanta(
                tipo="Hachura", pontos=[(xa, y1 - passo), (xb, y1 - passo), (xb, y1), (xa, y1)],
                padrao_hachura="Sólida", cor="#000000", borda_hachura="Sem borda")))
            j = k


def documento_do_viewer(link: str = "", escala: int = 50, imagem: str | None = None,
                        nome: str = "Viewer 3D: QR code e notas") -> dd.DocumentoDesenho:
    """O bloco do Viewer 3D (m do documento, o alto à esquerda da imagem do celular em (0, 0), y para cima): a imagem
    do celular (`imagem`, o PNG; None = a da biblioteca particular), o QR do `link` à direita dela e outro na tela do
    celular, as INSTRUÇÕES e a NOTA. Sem link, o lugar do QR à direita fica marcado (quadrado e «QR CODE»)."""
    import base64
    import io
    m = escala / 1000.0
    doc = dd.DocumentoDesenho(tipo="perspectiva", nome=nome, escala=escala, niveis=[
        dd.NivelDesenho(NIVEL_TEXTOS, "Textos"), dd.NivelDesenho(NIVEL_MOLDURA, NOME_NIVEL_MOLDURA),
        dd.NivelDesenho(NIVEL_TITULO, "Título"), dd.NivelDesenho(NIVEL_QR, "QR code")])
    wc, hc = CELULAR_MM[0] * m, CELULAR_MM[1] * m
    figs, ids = [], []
    caminho = imagem if imagem is not None else imagem_do_celular()
    if caminho:
        from PIL import Image
        with Image.open(caminho) as im:
            buf = io.BytesIO()
            im.convert("RGB").save(buf, "JPEG", quality=92)
        o = dd.ObjetoDesenho(NIVEL_MOLDURA, primitiva=pd.retangulo((0.0, -hc, wc, 0.0)))
        doc.objetos.append(o)
        ids.append(o.id)
        figs.append(asdict(pv.Perspectiva(caixa=(0.0, -hc, wc, 0.0),
                                          imagem=base64.b64encode(buf.getvalue()).decode("ascii"))))
    lado = LADO_QR_VIEWER_MM * m
    xq = wc + FOLGA_QR_VIEWER_MM * m
    yq = -hc / 2 - lado / 2
    if link:
        _qr_em(doc, link, xq, yq, lado)
        if caminho:                                  # o mesmo QR na tela do celular, como na ilustração
            x0, y0, x1, y1, wpx, hpx = TELA_DO_CELULAR
            cx, cy = (x0 + x1) / 2 / wpx * wc, -(y0 + y1) / 2 / hpx * hc
            ls = LADO_QR_NA_TELA_MM * m
            _qr_em(doc, link, cx - ls / 2, cy - ls / 2, ls)
    else:
        doc.objetos.append(dd.ObjetoDesenho(NIVEL_QR, primitiva=pd.retangulo((xq, yq, xq + lado, yq + lado))))
        t = _texto("QR CODE", 0.0, 0.0, ALTURA_TEXTO_VIEWER_MM, NIVEL_TEXTOS)
        largura = largura_texto_mm("QR CODE", ALTURA_TEXTO_VIEWER_MM) * m
        t.anotacao.pontos = [(xq + lado / 2 - largura / 2, yq + lado / 2 - ALTURA_TEXTO_VIEWER_MM / 2 * m)]
        doc.objetos.append(t)
    h = ALTURA_TEXTO_VIEWER_MM
    passo = h * ENTRELINHA_VIEWER * m
    y = -INSTRUCOES_VIEWER_TOPO_MM * m - h * m
    for k, linha in enumerate(INSTRUCOES_VIEWER):
        if linha:
            doc.objetos.append(_texto(linha, 0.0, y - k * passo, h, NIVEL_TITULO if k == 0 else NIVEL_TEXTOS))
    y = -NOTA_VIEWER_TOPO_MM * m - h * m
    doc.objetos.append(_texto("NOTA", 0.0, y, h, NIVEL_TITULO))
    for k, linha in enumerate(quebrar_linhas(NOTA_VIEWER, LARGURA_TEXTOS_VIEWER_MM, h), 2):
        doc.objetos.append(_texto(linha, 0.0, y - k * passo, h, NIVEL_TEXTOS))
    doc.aplicacao = {"tipo": TIPO_APLICACAO, "objetos": ids, "coluna_das_notas": True, "qr": link,
                     "dados": {"estilo": pv.EstiloPerspectiva().para_dict(), "figuras": figs, "pavimentos": []}}
    return doc


# --- G14V.10 (08/12/2026): o link do viewer publicado chega às folhas já geradas ------------------------------------
def documentos_com_qr(edificio) -> list:
    """Os documentos do edifício que levam o QR do modelo 3D: o bloco do Viewer 3D e o QR antigo (G.10b4)."""
    return [d for d in edificio.documentos if isinstance(getattr(d, "aplicacao", None), dict) and "qr" in d.aplicacao
            and (d.aplicacao.get("coluna_das_notas") or d.aplicacao.get("tipo") == "perspectiva_nota")]


def ligar_qr_dos_documentos(edificio, link: str):
    """A diferença (comando de domínio, uma ação no desfazer) que refaz com o `link` os documentos de QR já gerados
    (o bloco do Viewer guarda o QR do momento em que a folha foi gerada; trocar o link nos critérios não o refazia).
    O tamanho do bloco é o mesmo com ou sem link, então a vista na folha não sai do lugar. None se nada muda."""
    from estructo.modelo import comandos as cm
    entradas = []
    for d in documentos_com_qr(edificio):
        if d.aplicacao.get("qr", "") == link:
            continue
        if d.aplicacao.get("coluna_das_notas"):
            novo = documento_do_viewer(link, escala=d.escala, nome=d.nome)
        elif link:
            novo = documento_do_qr(link, escala=d.escala, nome=d.nome)
        else:
            continue
        entradas += cm.alterar(edificio, d.id, niveis=novo.niveis, objetos=novo.objetos,
                               aplicacao=novo.aplicacao).alterados
    if not entradas:
        return None
    return cm.Diferenca("Ligar o QR das perspectivas ao viewer", edificio.id, alterados=tuple(entradas))
