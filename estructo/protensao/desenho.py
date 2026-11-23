"""W.6 (fatia 1, 23/11/2026): documento da viga protendida. Sem Qt.

O documento é o MESMO «armadura_viga» das vigas de concreto armado (`aplicacoes.viga_desenho.documento`): a passiva
sai com as regras validadas em 18/11/2026 (pedido do Eng. Rodrigo, 23/11/2026). Abaixo dela, alinhada em x, a elevação
dos cabos do VigaCalc (`protensao.cabos`: abertura nas pontas, placas, feixes, eixos a cada 100 cm com as ordenadas,
cotas) e, à direita, o corte das ancoragens, como no app e na prancha 006 do escritório.

Coordenadas: o documento da viga está em m reais da elevação (cm de papel × E/100, E = 50); o DXF dos cabos está em cm
reais com x da face externa do primeiro apoio e y do fundo da viga. Basta passar a m (o importador da J.20b, sem levar
o canto à origem) e transladar: x + s_início da viga, y para baixo do detalhe da passiva.
"""
from __future__ import annotations

from estructo.aplicacoes import viga_desenho as vd
from estructo.desenho import documento as dd
from estructo.desenho import importar_dxf_detalhe as imp
from estructo.desenho.fonte_romans import largura_do_texto
from estructo.protensao import cabos

# níveis da elevação dos cabos (camadas PROT-* do VigaCalc), depois dos da viga
# os nomes decidem a camada do escritório (`saida_folha.categoria_do_nivel`): cabos e ancoragens em FERRO, eixos e cabo
# médio em INDICACAO, contorno, cotas e textos em TEXTARM; a hachura clara da viga é a «Hachura do concreto» da seção
NIVEIS_CABOS = {"PROT-GABARITO": (242, "Protensão: contorno da viga e dos apoios"),
                "PROT-HACHURA": (vd.N_HACHURA_SECAO, "Hachura do concreto"),
                "PROT-CABOS": (243, "Protensão: armadura ativa (cordoalhas)"),
                "PROT-CABO-MEDIO": (244, "Protensão: indicação do cabo médio"),
                "PROT-ANCORAGENS": (245, "Protensão: armadura ativa (ancoragens)"),
                "PROT-EIXOS": (246, "Protensão: eixos e ordenadas"),
                "PROT-COTAS": (247, "Protensão: cotas dos cabos"),
                "PROT-TEXTOS": (248, "Protensão: textos dos cabos")}
NIVEL_OUTROS = (249, "Protensão: outros")
# as linhas dos eixos em traço longo-traço curto, o mesmo das faces dos apoios das vigas (Eng. Rodrigo, 23/11/2026,
# 14h54 Cuiabá; antes traço-ponto); os balões e as ordenadas ficam contínuos
NIVEL_LINHAS_EIXOS = (250, "Protensão: linhas dos eixos (traço longo-traço curto TQS)")
FOLGA_ABAIXO = 1.5                    # m reais (3 cm de papel a 1:50) entre o detalhe da passiva e o dos cabos
CHAVE_APLICACAO = "protensao"


def _limites_y(objetos) -> tuple[float, float]:
    ys = []
    for o in objetos:
        g = o.primitiva if o.primitiva is not None else o.anotacao
        for p in (getattr(g, "pontos", None) or []):
            ys.append(float(p[1]))
        if o.ferro is not None:
            ys += [float(p[1]) for p in o.ferro.pontos]
    return (min(ys), max(ys)) if ys else (0.0, 0.0)


def textos_pelo_canto(dxf) -> None:
    """Os TEXT alinhados do VigaCalc (centro, direita, meio) passam a ser inseridos pelo canto de baixo à esquerda, com a
    largura medida na Romans, a fonte de todos os textos do detalhe no Estructo (lição 42 do HANDOFF: medir na fonte
    em que o texto sai). O importador da J.20b lê só o ponto de inserção."""
    import math
    for e in dxf.modelspace().query("TEXT"):
        ha, va = int(e.dxf.get("halign", 0)), int(e.dxf.get("valign", 0))
        if ha in (0, 3, 5) and va == 0 or not e.dxf.hasattr("align_point"):
            continue
        h = float(e.dxf.height)
        w = largura_do_texto(e.plain_text(), h)
        fx = {1: 0.5, 2: 1.0, 4: 0.5}.get(ha, 0.0)
        fy = {0: 0.0, 1: 0.0, 2: 0.5, 3: 1.0}.get(va, 0.0)
        if ha == 4:                                       # «middle»: centro da caixa nas duas direções
            fy = 0.5
        rot = math.radians(float(e.dxf.get("rotation", 0.0) or 0.0))
        c, s = math.cos(rot), math.sin(rot)
        ax, ay = e.dxf.align_point.x, e.dxf.align_point.y
        dx, dy = -fx * w, -fy * h
        e.dxf.insert = (ax + c * dx - s * dy, ay + s * dx + c * dy)
        e.dxf.halign, e.dxf.valign = 0, 0


FOLGA_TEXTO_MM = 1.0                  # mm de papel entre o texto e a linha de cota ou do eixo ao lado (23/11/2026)


def afastar_textos(dxf, escala: int = vd.E) -> None:
    """Textos das cotas e das ordenadas afastados das linhas (Eng. Rodrigo, 23/11/2026: «o texto da cota e da elevação
    está muito próximo da linha da cota e do eixo»; regra geral de 22/11). O VigaCalc deixa 0,3 a 0,5 mm de papel;
    aqui a folga passa a `FOLGA_TEXTO_MM`. Texto horizontal: a linha horizontal logo abaixo (ou acima) dele; texto em
    pé (90°): a linha vertical logo ao lado. Depois de `textos_pelo_canto` (inserção no canto de baixo à esquerda)."""
    folga = FOLGA_TEXTO_MM * escala / 10.0          # cm reais
    perto = 1.2 * folga
    msp = dxf.modelspace()
    hs, vs = [], []
    for e in msp.query("LINE"):
        (x1, y1), (x2, y2) = (e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)
        if abs(y1 - y2) < 1e-6 and abs(x1 - x2) > 1e-6:
            hs.append((min(x1, x2), max(x1, x2), y1))
        elif abs(x1 - x2) < 1e-6 and abs(y1 - y2) > 1e-6:
            vs.append((min(y1, y2), max(y1, y2), x1))
    for t in msp.query("TEXT"):
        if t.dxf.layer not in ("PROT-COTAS", "PROT-TEXTOS", "PROT-EIXOS"):
            continue
        h = float(t.dxf.height)
        w = largura_do_texto(t.plain_text(), h)
        ix, iy = t.dxf.insert.x, t.dxf.insert.y
        rot = round(float(t.dxf.get("rotation", 0.0) or 0.0)) % 360
        dx = dy = 0.0
        if rot == 0:
            for a, b, y in hs:
                if b <= ix or a >= ix + w:
                    continue
                if iy - perto < y <= iy + 1e-6 and iy - y < folga:            # linha logo abaixo
                    dy = max(dy, folga - (iy - y))
                elif iy + h - 1e-6 <= y < iy + h + perto and y - (iy + h) < folga:   # logo acima
                    dy = min(dy, -(folga - (y - iy - h)))
        elif rot == 90:
            for a, b, x in vs:
                if b <= iy or a >= iy + w:
                    continue
                if ix - 1e-6 <= x < ix + perto and x - ix < folga:            # linha logo à direita
                    dx = min(dx, -(folga - (x - ix)))
                elif ix - h - perto < x <= ix - h + 1e-6 and (ix - h) - x < folga:   # logo à esquerda
                    dx = max(dx, folga - (ix - h - x))
        if dx or dy:
            t.dxf.insert = (ix + dx, iy + dy)


def objetos_dos_cabos(dxf, dx: float, dy: float, escala: int = vd.E) -> tuple[list, list]:
    """(níveis, objetos) do DXF dos cabos em m do documento, transladados de (dx, dy)."""
    textos_pelo_canto(dxf)
    afastar_textos(dxf, escala)
    por_camada: dict[str, list] = {}
    for e in dxf.modelspace():
        camada = e.dxf.get("layer", "0")
        if camada == "PROT-EIXOS" and e.dxftype() in ("LINE", "LWPOLYLINE", "POLYLINE"):
            camada = "PROT-EIXOS-LINHAS"
        por_camada.setdefault(camada, []).append(e)
    niveis, objetos = {}, []
    # a hachura do concreto vai primeiro: desenhada por cima, cobriria os cabos (tela e PDF)
    for camada, ents in sorted(por_camada.items(), key=lambda kv: (kv[0] != "PROT-HACHURA", kv[0])):
        numero, nome = (NIVEL_LINHAS_EIXOS if camada == "PROT-EIXOS-LINHAS"
                        else NIVEIS_CABOS.get(camada, NIVEL_OUTROS))
        det, _rel = imp.importar(dxf, nome="Cabos", categoria="Gerais", escala=escala, unidade="cm", entidades=ents,
                                 no_canto=False)
        niveis[numero] = nome
        for p in det.primitivas:
            p.pontos = [(x + dx, y + dy) for x, y in p.pontos]
            objetos.append(dd.ObjetoDesenho(numero, primitiva=p))
        for a in det.anotacoes:
            a.pontos = [(x + dx, y + dy) for x, y in a.pontos]
            objetos.append(dd.ObjetoDesenho(numero, anotacao=a))
    return [dd.NivelDesenho(n, t) for n, t in sorted(niveis.items())], objetos


def documento(vp, viga_modelo=None, nome: str | None = None, estribos_no_gabarito: bool = False,
              ponta_protensao: float | None = None, massa_cordoalha: float | None = None):
    """Documento «armadura_viga» da viga protendida `vp` (`VigaProcessada` com `protensao`): a passiva das vigas de
    concreto armado e, abaixo, os cabos. Sem detalhe dos cabos (placas que não cabem…), sai só a passiva e o motivo
    vai em `aplicacao["protensao"]["erro"]`."""
    nome = nome or vp.nome
    doc = vd.documento(vp.dimensionamento, vp.armacao, nome, estribos_no_gabarito=estribos_no_gabarito)
    prot = vp.protensao
    r = prot.dimensionamento
    info = {"cordoalhas": int(r.n), "fck": prot.fck, "nivel": r.par.nivel, "ativa": r.par.ativa,
            "ok_servico": bool(r.ok_servico), "ok_ato": bool(r.ok_ato), "ok_elu": bool(r.ok_elu),
            "avisos": list(prot.avisos)}
    try:
        dxf, det, a = cabos.documento_dxf(prot, vp.entrada, nome, viga_modelo)
    except ValueError as erro:
        info["erro"] = str(erro)
        doc.aplicacao[CHAVE_APLICACAO] = info
        return doc
    y_min, _ = _limites_y(doc.objetos)
    _niv0, prov = objetos_dos_cabos(dxf, 0.0, 0.0)
    _, y_top = _limites_y(prov)
    dx = vp.entrada.s_inicio
    dy = y_min - FOLGA_ABAIXO - y_top
    niveis, objetos = objetos_dos_cabos(dxf, dx, dy)
    existentes = {n.numero for n in doc.niveis}
    doc.niveis += [n for n in niveis if n.numero not in existentes]
    doc.objetos += objetos
    from estructo.protensao import editor as ped_estructo
    from estructo.protensao import tabela as ptab
    info.update({"objetos_cabos": [o.id for o in objetos], "origem_cabos": [dx, dy], "ajustes": a,
                 "eixos": [x for x, _ in cabos.pdet.eixos_finais(det, cabos.ped.para_ajustes(a))],
                 # para as ferramentas da aba «Protensão» (W.7): pegáveis em cm do detalhe e a distância da face ao
                 # eixo do primeiro apoio (x do cálculo)
                 "objetos": ped_estructo.objetos_do_detalhe(det, a, getattr(dxf, "cortes_estructo", None)),
                 "ponta": cabos.cabo_calculado(prot, vp.entrada, nome)["nos"][0],
                 "cabo_edicoes": [list(e) for e in (getattr(viga_modelo, "cabo_edicoes", None) or [])],
                 # W.6: a linha da tabela de protensão da prancha (só na prancha emitida, nunca na tela)
                 # (o nome do cabo, C1, C2…, sai na prancha, pela ordem dos cabos nela; Eng. Rodrigo, 23/11/2026)
                 "tabela": [ptab.linha_do_cabo(
                     prot, det, cabos.ped.para_ajustes(a), "C1",
                     ponta=ptab.PONTA_PROTENSAO if ponta_protensao is None else float(ponta_protensao),
                     massa_linear=ptab.MASSA_LINEAR[12.7] if massa_cordoalha is None else float(massa_cordoalha),
                 ).como_dict()]})
    try:                       # W.8: cordoalhas e ancoragens em 3D («Ferros em 3D» do editor)
        info["modelo_3d"] = cabos.modelo_3d(det, a)
    except (ValueError, IndexError, KeyError) as erro:
        info["avisos"].append(f"3D dos cabos: {erro}")
    doc.aplicacao[CHAVE_APLICACAO] = info
    return doc
