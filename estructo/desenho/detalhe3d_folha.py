"""Detalhe 3D na prancha da emissão (estilo «Detalhe BIM», pedido do Eng. Rodrigo de 30/11 e 01/12/2026: o detalhe 3D
vai para a prancha ao lado do 2D, em alta resolução no PDF, com título e escala gráfica). Sem Qt.

- A imagem é a vista dos ferros em 3D em projeção paralela, então as medidas paralelas ao plano da vista têm escala
  única: a largura da imagem no documento é a largura da vista no plano da câmera (m), e a escala da vista na folha é
  a menor da lista `ESCALAS` em que a imagem cabe em `LARGURA_MAX_MM` de papel. A escala gráfica (barra de 0 a L, com
  divisões) vale para o plano da vista, e a nota diz isso (em perspectiva, as arestas inclinadas encurtam).
- O documento é uma figura de perspectiva (`perspectivas_folha`): a moldura vira a imagem no DXF e no PDF, com os bytes
  da captura (sem recompressão); abaixo, o título (4 mm, regra de 27/11/2026 para os títulos dos detalhes) sublinhado e
  a escala gráfica.
- Anotações (Eng. Rodrigo, 01/12/2026: «as cotas e textos permanecem em tamanho fixo do tamanho configurado impresso»;
  «o detalhe deve ficar em alta resolução quando plotado em PDF e não como uma imagem»): tags, cotas, título, subtítulo
  e descrição saem como linhas e textos VETORIAIS do documento, com a altura em mm de papel; só o 3D sombreado é imagem
  (a janela a captura com 300 dpi ou mais no tamanho impresso).
- Detalhe BIM salvo no modelo: documento com `aplicacao["detalhe_bim"]` (o estado para reabrir e editar) e fora da
  montagem automática; na prancha entra como detalhe típico da categoria `CATEGORIA_BIM`, numa cópia.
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
NIVEL_ANOTACOES = 4
ALTURA_SUBTITULO_MM = 2.5
DPI_MINIMO = 300.0
from estructo.desenho.detalhes_tipicos import CATEGORIA_BIM  # noqa: E402
CHAVE_ESTADO = "estado_bim"      # o estado da janela 3D guardado no detalhe enviado à prancha (para reabrir)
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
                         escala: int | None = None, anotacoes=(), subtitulo: str = "", descricao: str = "",
                         altura_texto_mm: float = ALTURA_TEXTO_MM, titulo: str | None = None,
                         estado: dict | None = None, estado_janela: dict | None = None) -> dd.DocumentoDesenho:
    """O documento: imagem em escala verdadeira (largura_m × proporção), as anotações vetoriais por cima e, abaixo,
    título, subtítulo, descrição e escala gráfica.

    `anotacoes`: [{"linhas": [[(x, y), ...]], "texto": str, "origem": (x, y), "angulo": rad}] em m do documento, a
    partir do canto de baixo à esquerda da imagem; o texto sai com `altura_texto_mm` de papel."""
    if largura_px <= 0 or altura_px <= 0 or not jpeg or largura_m <= 0:
        raise ValueError("imagem vazia")
    from estructo.desenho import fonte_romans as fr
    e = int(escala or escala_que_cabe(largura_m))
    m = e / 1000.0                                   # m de documento por mm de papel
    w, h = largura_m, largura_m * altura_px / largura_px
    doc = dd.DocumentoDesenho(tipo="perspectiva", nome=(titulo or f"Detalhe 3D {nome}").strip(), escala=e,
                              niveis=[dd.NivelDesenho(pf.NIVEL_MOLDURA, pf.NOME_NIVEL_MOLDURA),
                                      dd.NivelDesenho(NIVEL_TITULO, "Título"),
                                      dd.NivelDesenho(NIVEL_ESCALA, "Escala gráfica"),
                                      dd.NivelDesenho(NIVEL_ANOTACOES, "Cotas e chamadas")])
    moldura = dd.ObjetoDesenho(pf.NIVEL_MOLDURA, primitiva=pd.retangulo((0.0, 0.0, w, h)))
    doc.objetos.append(moldura)
    for a in anotacoes:                              # vetoriais, por cima da imagem
        for poli in a.get("linhas", ()):
            if len(poli) >= 2:
                doc.objetos.append(_linha(poli, NIVEL_ANOTACOES))
        if a.get("texto"):
            t = _txt(a["texto"], *a["origem"], altura_texto_mm, NIVEL_ANOTACOES)
            t.anotacao.angulo = float(a.get("angulo", 0.0))
            t.anotacao.vinculo = str(a.get("vinculo", "") or "")     # tag viva (fila CD, 05/12/2026)
            doc.objetos.append(t)
    # título 4 mm, sublinhado, 4 mm abaixo da imagem
    titulo = (titulo or f"DETALHE 3D - {nome}".strip(" -")).upper()
    y_t = -(4.0 + ALTURA_TITULO_MM) * m
    doc.objetos.append(_txt(titulo, 0.0, y_t, ALTURA_TITULO_MM, NIVEL_TITULO))
    larg_t = fr.largura_do_texto(titulo, ALTURA_TITULO_MM) * m
    doc.objetos.append(_linha([(0.0, y_t - 1.2 * m), (larg_t, y_t - 1.2 * m)], NIVEL_TITULO))
    y = y_t - 1.2 * m
    if subtitulo.strip():
        y -= (2.0 + ALTURA_SUBTITULO_MM) * m
        doc.objetos.append(_txt(subtitulo.strip(), 0.0, y, ALTURA_SUBTITULO_MM, NIVEL_ESCALA))   # traço fino
    for linha in [x.strip() for x in descricao.splitlines() if x.strip()]:
        y -= (1.6 * ALTURA_TEXTO_MM) * m
        doc.objetos.append(_txt(linha, 0.0, y, ALTURA_TEXTO_MM, NIVEL_ESCALA))
    # escala gráfica: barra de 0 a L em 4 divisões (as alternadas cheias pela diagonal dupla), números por cima
    L = comprimento_da_barra(largura_m)
    y_b = y - 7.0 * m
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
    if estado is not None:
        doc.aplicacao["detalhe_bim"] = dict(estado)
    elif estado_janela is not None:                  # enviado à prancha: o estado para reabrir (05/12/2026)
        doc.aplicacao[CHAVE_ESTADO] = dict(estado_janela)
    return doc


def fator_de_captura(largura_tela_px: int, largura_m: float, escala: int, dpi: float = DPI_MINIMO,
                     minimo: int = 3, maximo: int = 8) -> int:
    """Quantas vezes a tela a captura precisa para ter `dpi` no tamanho impresso (largura_m a 1:escala)."""
    import math
    mm = largura_m * 1000.0 / escala
    return max(minimo, min(maximo, math.ceil(dpi * mm / 25.4 / max(largura_tela_px, 1))))


def px_por_mm(largura_tela_px: int, largura_m: float, escala: int) -> float:
    """Pixels da tela por mm de papel: o texto de h mm aparece na tela com h × px_por_mm (o que se vê é o que sai)."""
    return largura_tela_px / (largura_m * 1000.0 / escala)


# --- Detalhe BIM salvo no modelo ------------------------------------------------------------------------------------
def e_detalhe_bim_salvo(doc) -> bool:
    return bool((getattr(doc, "aplicacao", None) or {}).get("detalhe_bim"))


def detalhes_bim(edificio) -> list:
    return [d for d in edificio.documentos if e_detalhe_bim_salvo(d)]


def salvar_no_modelo(edificio, doc, substituir: str | None = None):
    """A diferença que guarda o detalhe BIM no modelo (sem folha); `substituir`: o id do salvo que ele refaz (a
    edição troca o conteúdo e mantém o id; as cópias dele que estão nas folhas acompanham, no mesmo passo do desfazer,
    pedido de 05/12/2026)."""
    from estructo.desenho import folha as fl
    from estructo.modelo import comandos as cm
    if not e_detalhe_bim_salvo(doc):
        raise cm.ComandoRecusado("o documento não é um detalhe BIM")
    if substituir and any(d.id == substituir for d in edificio.documentos):
        difs = [cm.alterar(edificio, substituir, **_campos(doc))]
        for copia in [d for d in edificio.documentos if (d.aplicacao or {}).get("origem_bim") == substituir]:
            difs += _trocar_conteudo(edificio, copia, doc)
        return _juntar(f"Detalhe BIM «{doc.nome}» refeito", edificio.id, difs)
    return fl.documento_no_projeto(edificio, doc)


# --- reabrir e atualizar (pedido de 05/12/2026: reabrir o detalhe 3D salvo, editar e reenviar no mesmo lugar) --------
def _campos(doc) -> dict:
    from dataclasses import fields
    return {f.name: getattr(doc, f.name) for f in fields(doc) if f.name not in ("id", "revisao")}


def _juntar(descricao: str, edificio_id: str, difs):
    from estructo.modelo import comandos as cm
    return cm.Diferenca(descricao, edificio_id, criados=tuple(e for d in difs for e in d.criados),
                        alterados=tuple(e for d in difs for e in d.alterados),
                        apagados=tuple(e for d in difs for e in d.apagados))


def _trocar_conteudo(edificio, alvo, novo) -> list:
    """As diferenças que põem o conteúdo de `novo` no documento `alvo` da folha: o id, a origem (cópia de um salvo) e
    o lugar ficam; a vista acompanha a escala nova (o canto de inserção fica parado)."""
    import copy

    from estructo.desenho import folha as fl
    from estructo.modelo import comandos as cm
    campos = _campos(novo)
    aplicacao = copy.deepcopy(novo.aplicacao or {})
    aplicacao.pop("detalhe_bim", None)
    if (alvo.aplicacao or {}).get("origem_bim"):
        aplicacao["origem_bim"] = alvo.aplicacao["origem_bim"]
        aplicacao.pop(CHAVE_ESTADO, None)            # a cópia reabre pelo salvo
    campos["aplicacao"] = aplicacao
    difs = [cm.alterar(edificio, alvo.id, **campos)]
    for v in [v for v in edificio.vistas_folha if v.documento_id == alvo.id]:
        nome = v.nome
        if nome == f"{alvo.nome} 1:{v.escala}":                     # o nome padrão acompanha o título e a escala
            nome = f"{novo.nome} 1:{novo.escala}"
        elif nome.endswith(f"1:{v.escala}"):
            nome = nome[: -len(f"1:{v.escala}")] + f"1:{novo.escala}"
        if v.escala != novo.escala or nome != v.nome:
            difs.append(fl.alterar_vista(edificio, v.id, escala=int(novo.escala), posicao=v.posicao, nome=nome))
    return difs


def estado_para_reabrir(edificio, documento_id: str):
    """(estado da janela 3D, id do detalhe salvo ou None, id do documento da folha ou None) para reabrir e editar o
    detalhe 3D `documento_id`: o salvo no modelo (Detalhes BIM), a cópia dele na folha (reabre o salvo) ou o enviado à
    prancha (o estado guardado nele). None se o documento não é um detalhe 3D que se reabre (os enviados antes de
    05/12/2026 não guardavam o estado)."""
    docs = {d.id: d for d in edificio.documentos}
    doc = docs.get(documento_id)
    if doc is None:
        return None
    ap = doc.aplicacao or {}
    if ap.get("detalhe_bim"):
        return dict(ap["detalhe_bim"]), doc.id, None
    salvo = docs.get(ap.get("origem_bim") or "")
    if salvo is not None and e_detalhe_bim_salvo(salvo):
        return dict(salvo.aplicacao["detalhe_bim"]), salvo.id, doc.id
    if ap.get(CHAVE_ESTADO):
        return dict(ap[CHAVE_ESTADO]), None, doc.id
    return None


def e_reabrivel(edificio, documento_id: str) -> bool:
    return estado_para_reabrir(edificio, documento_id) is not None


def atualizar_na_prancha(edificio, documento_id: str, novo):
    """A diferença que troca o detalhe 3D da folha `documento_id` pelo `novo` (reenviado da janela 3D), no mesmo lugar
    e com o mesmo id, num passo do desfazer."""
    from estructo.modelo import comandos as cm
    alvo = next((d for d in edificio.documentos if d.id == documento_id), None)
    if alvo is None:
        raise cm.ComandoRecusado("o detalhe 3D não está mais na prancha")
    if not pf.e_perspectiva(novo):
        raise cm.ComandoRecusado("o documento não é um detalhe 3D")
    return _juntar(f"Detalhe 3D «{novo.nome}» atualizado na prancha", edificio.id,
                   _trocar_conteudo(edificio, alvo, novo))


def como_detalhes_tipicos(edificio) -> list:
    """Os detalhes BIM salvos como itens da biblioteca de detalhes típicos, na categoria `CATEGORIA_BIM`."""
    from estructo.desenho import detalhes_tipicos as dt
    return [dt.DetalheTipico(nome=d.nome, categoria=CATEGORIA_BIM, escala=d.escala,
                             descricao=(d.aplicacao["detalhe_bim"].get("descricao") or ""),
                             parametros={"detalhe_bim": d.id}, id=d.id) for d in detalhes_bim(edificio)]


def copia_para_folha(edificio, documento_id: str):
    """Uma cópia do detalhe BIM salvo, com id próprio, para entrar numa folha (o salvo continua na lista)."""
    import copy

    from estructo.modelo import comandos as cm
    from estructo.modelo.emissao import _novo_id
    doc = next((d for d in edificio.documentos if d.id == documento_id), None)
    if doc is None:
        raise cm.ComandoRecusado("o detalhe BIM não está mais no modelo")
    novo = copy.deepcopy(doc)
    novo.id = _novo_id()
    novo.aplicacao.pop("detalhe_bim", None)
    novo.aplicacao["origem_bim"] = doc.id
    return novo


def folha_do_documento(edificio, documento_id: str):
    """A folha em que está a vista do documento (o detalhe 2D); None se em nenhuma."""
    v = next((v for v in edificio.vistas_folha if v.documento_id == documento_id), None)
    return next((f for f in edificio.folhas if f.id == v.folha_id), None) if v is not None else None


def enviar_detalhe_3d(edificio, documento_id: str, jpeg: bytes, largura_px: int, altura_px: int, largura_m: float,
                      nome: str, criterios=None, **opcoes):
    """A diferença que põe o detalhe 3D na folha do detalhe 2D `documento_id` (documento novo + vista, um passo do
    desfazer). Recusa sem a folha ou sem lugar."""
    from estructo.modelo import comandos as cm
    folha = folha_do_documento(edificio, documento_id)
    if folha is None:
        raise cm.ComandoRecusado("o detalhe 2D ainda não está em nenhuma prancha: ponha-o numa folha primeiro")
    return na_folha(edificio, folha, jpeg, largura_px, altura_px, largura_m, nome, criterios, **opcoes)


def enviar_vista_3d(edificio, jpeg: bytes, largura_px: int, altura_px: int, largura_m: float, nome: str,
                    criterios=None, **opcoes):
    """A vista 3D do modelo (ou da compatibilização) na folha de perspectivas, com título e escala gráfica."""
    from estructo.modelo import comandos as cm
    folha = pf.folha_de_perspectivas(edificio)
    if folha is None:
        raise cm.ComandoRecusado("não há folha de perspectivas: gere-a em Documentação › Folhas › Gerar "
                                 "detalhamento › Perspectivas")
    return na_folha(edificio, folha, jpeg, largura_px, altura_px, largura_m, nome, criterios, **opcoes)


def na_folha(edificio, folha, jpeg, largura_px, altura_px, largura_m, nome, criterios=None, **opcoes):
    """Documento novo + vista na `folha`, no primeiro lugar livre, numa diferença só. `opcoes` vão para
    `documento_do_detalhe`; com `escala` dada (a do painel Detalhe BIM, em que as anotações foram traçadas), só ela
    vale; sem, tenta a que cabe e as seguintes."""
    from estructo.desenho import folha as fl
    from estructo.modelo import comandos as cm
    escala = opcoes.pop("escala", None)
    e0 = escala_que_cabe(largura_m)
    escalas = [int(escala)] if escala else [x for x in ESCALAS if x >= e0]
    pos = None
    for e in escalas:
        if not escala and largura_m * 1000.0 / e < LARGURA_MIN_MM - 1e-9:
            break
        doc = documento_do_detalhe(jpeg, largura_px, altura_px, largura_m, nome, e, **opcoes)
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
