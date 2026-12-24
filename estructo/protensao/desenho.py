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
from estructo.desenho import estilos_cota as ec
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


TITULO_CABOS = "ELEVAÇÃO DOS CABOS"     # `protensao.cabos.TITULO_ELEVACAO`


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
            n = numero
            if str(a.texto or "").startswith(TITULO_CABOS):
                # o título da elevação dos cabos como o da viga (Eng. Rodrigo, 06/12/2026: «mesma altura do texto do
                # título da viga»): nível «Título» (pena e cor do «V1») e a altura dele, 4 mm (TITULO_DETALHE_MM)
                n = vd.N_TITULO
                niveis.setdefault(n, "Título")
                a.altura_texto = vd.T_TITULO * 10.0
            objetos.append(dd.ObjetoDesenho(n, anotacao=a))
    return [dd.NivelDesenho(n, t) for n, t in sorted(niveis.items())], objetos


NOTA_SEM_CABOS = "CABOS NÃO DETALHADOS:"
ALTURA_NOTA_SEM_CABOS = 0.2           # cm de papel (2 mm, o texto das cotas)


def _nota_sem_cabos(doc, x0: float, erro: str) -> None:
    """Sem detalhe dos cabos, o motivo escrito na folha abaixo da passiva (decisão do Eng. Rodrigo, 09/12/2026, VP102
    da OBRA-3: 4 placas numa face 26 × 30 que comporta 3 → «Manter sem cabo, com aviso» até o projeto ser revisto):
    duas linhas, «CABOS NÃO DETALHADOS:» e a primeira frase do motivo."""
    from estructo.modelo.elementos import DesenhoPlanta
    y_min, _ = _limites_y(doc.objetos)
    k = 0.5                                       # m reais por cm de papel a 1:50
    h = ALTURA_NOTA_SEM_CABOS * k
    motivo = erro.split(". ")[0].rstrip(".") + "."
    for i, linha in enumerate((NOTA_SEM_CABOS, motivo)):
        doc.objetos.append(dd.ObjetoDesenho(nivel=vd.N_TEXTOS, anotacao=DesenhoPlanta(
            tipo="Texto", pontos=[(x0, y_min - FOLGA_ABAIXO / 2 - i * 1.6 * h)], texto=linha,
            altura_texto=ALTURA_NOTA_SEM_CABOS * 10.0, fonte="Romans")))


def documento(vp, viga_modelo=None, nome: str | None = None, estribos_no_gabarito: bool = False,
              ponta_protensao: float | None = None, massa_cordoalha: float | None = None,
              fretagem: dict | None = None, com_cabos: bool | None = None):
    """Documento «armadura_viga» da viga protendida `vp` (`VigaProcessada` com `protensao`): a passiva das vigas de
    concreto armado e, abaixo, os cabos. Sem detalhe dos cabos (placas que não cabem…), sai só a passiva e o motivo
    vai em `aplicacao["protensao"]["erro"]`. `com_cabos` False (padrão: `viga_modelo.cabos_gerados`): os cabos ainda não
    foram gerados; sai só a passiva com a tarja «CABOS NÃO GERADOS» (Eng. Rodrigo, 11/12/2026)."""
    nome = nome or vp.nome
    doc = vd.documento(vp.dimensionamento, vp.armacao, nome, estribos_no_gabarito=estribos_no_gabarito)
    prot = vp.protensao
    r = prot.dimensionamento
    info = {"cordoalhas": int(r.n), "fck": prot.fck, "nivel": r.par.nivel, "ativa": r.par.ativa,
            "ok_servico": bool(r.ok_servico), "ok_ato": bool(r.ok_ato), "ok_elu": bool(r.ok_elu),
            "avisos": list(prot.avisos), "cabos_gerados": True}
    if com_cabos is None:
        com_cabos = bool(getattr(viga_modelo, "cabos_gerados", True))
    if not com_cabos:
        from estructo.desenho.tarja_igualado import tarjar_sem_cabos
        info["cabos_gerados"] = False
        tarjar_sem_cabos(doc)
        doc.aplicacao[CHAVE_APLICACAO] = info
        return doc
    try:
        dxf, det, a = cabos.documento_dxf(prot, vp.entrada, nome, viga_modelo)
    except ValueError as erro:
        info["erro"] = str(erro)
        info["avisos"].append(f"Cabos não detalhados: {erro}")
        _nota_sem_cabos(doc, vp.entrada.s_inicio, str(erro))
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
                     cabos=int(a.get("cabos") or 1),
                 ).como_dict()]})
    linha_tqs = (getattr(viga_modelo, "protensao_tqs", None) or {}).get("linha")
    if linha_tqs:              # D-1339: a linha da tabela de protensão do TQS (PRO####T), como ele a escreveu
        info["tabela"] = [ptab.linha_do_tqs(linha_tqs, info["tabela"][0])]
    # W.8b: o que o IFC leva em cada cordoalha: P0 médio (kN), μ e o encunhamento (mm) do cálculo
    info["cordoalha"] = {"p0": float(r.perdas.p0_medio), "mu": float(r.par.mu), "encunhamento": float(r.par.encunhamento)}
    try:                       # W.8: cordoalhas e ancoragens em 3D («Ferros em 3D» do editor)
        info["modelo_3d"] = cabos.modelo_3d(det, a)
    except (ValueError, IndexError, KeyError) as erro:
        info["avisos"].append(f"3D dos cabos: {erro}")
    if "modelo_3d" in info:    # fretagem atrás das placas (27/11/2026, D-536)
        fretagem_no_documento(doc, info, vp, dx, dy, **(fretagem or {}))
    doc.aplicacao[CHAVE_APLICACAO] = info
    return doc


# ------------------------------------------------------------------ fretagem (Eng. Rodrigo, 27/11/2026; D-536)
N_FRETAGEM_PONTOS = vd.N_PONTOS
# as cotas do «Det. Fretagem» no estilo de cota dos detalhes (`estilos_cota.DETALHE`, Eng. Rodrigo, 06/12/2026): o
# nível padrão das cotas dos detalhes (252), verde na tela; na folha, a camada dos textos (G.19f: era o 251 próprio)
N_COTAS_DETALHE, NOME_COTAS_DETALHE = ec.NIVEL_COTAS, ec.NOME_NIVEL_COTAS


def fretagem_no_documento(doc, info: dict, vp, dx: float, dy: float, phi: float | None = None,
                          gama_p: float | None = None, minimo: int | None = None) -> None:
    """Fretagem atrás das placas (`protensao.fretagem`, detalhe genérico do escritório): o «DETALHE DA FRETAGEM»
    (vista lateral em corte da ponta da viga, como o do escritório: placa, pocket, cordoalhas, U, transversais, cotas
    5, 25 e 15 e as chamadas) em 1:10, abaixo da elevação dos cabos, com os ferros que entram na tabela
    (marcas seguintes às da passiva); na elevação dos cabos, o U e as transversais só desenhados. O 3D realista vai
    no `modelo_3d` e o cálculo do fendilhamento por placa em `info["fretagem"]`."""
    from estructo.protensao import fretagem as fr
    from estructo.vigas import armacao as am
    m = info["modelo_3d"]
    par = vp.dimensionamento.parametros
    phi = fr.PHI_U if phi is None else float(phi)
    bitolas = {f: max((b.phi for b in vp.armacao.barras if b.face == f), default=0.0)
               for f in (am.INFERIOR, am.SUPERIOR)}
    geo = fr.geometria(m, par.cobrimento * 100.0, par.phi_estribo, phi, phi_inf=bitolas[am.INFERIOR],
                       phi_sup=bitolas[am.SUPERIOR])
    pp = vp.protensao.dimensionamento.par
    dim = fr.dimensionar(m, frac_fptk=float(getattr(pp, "frac_fptk", 0.70)), phi=phi,
                         gama_p=fr.GAMA_P if gama_p is None else float(gama_p),
                         min_grampos=fr.MIN_GRAMPOS if minimo is None else int(minimo))
    info["avisos"] += fr.verificar(dim, geo)
    m["fretagem"] = geo
    if not geo["grampos"]:
        return
    marcas = [o.ferro.marca for o in doc.objetos if o.ferro is not None]
    mu = (max(marcas) if marcas else 0) + 1
    mt = mu + 1
    n0 = len(doc.objetos)

    def pt(x, y):
        return (x / 100.0 + dx, y / 100.0 + dy)
    r_el = 0.025                                         # 0,5 mm de papel a 1:50
    for g in geo["grampos"][:1] + [g for g in geo["grampos"] if g["ponta"] == "fim"][:1]:
        doc.objetos.append(dd.ObjetoDesenho(nivel=vd.N_FERRO, primitiva=_poli([pt(x, y) for x, y, _z in g["pontos"]]),
                                            conjunto=f"N{mu}"))
    for t in geo["transversais"]:
        x, y, _z = t["pontos"][0]
        c = pt(x, y)
        doc.objetos += [dd.ObjetoDesenho(nivel=N_FRETAGEM_PONTOS, primitiva=_circulo(c, r_el), conjunto=f"N{mt}"),
                        dd.ObjetoDesenho(nivel=N_FRETAGEM_PONTOS, anotacao=_cheio(c, r_el), conjunto=f"N{mt}")]
    # o detalhe ao lado da seção da passiva («Corte A» e a forma do estribo), na escala do corte (Eng. Rodrigo,
    # 06/12/2026: «coloque o detalhe da fretagem ao lado do desenho da seção da viga da armadura passiva», «na mesma
    # escala do corte da seção»); antes, 1:10 abaixo da elevação dos cabos
    L = m["L"]
    cabos = set(info.get("objetos_cabos") or ())
    x_fim = dx + L / 100.0
    secao = [c for c in (dd.caixa_objeto(o) for o in doc.objetos[:n0] if o.id not in cabos)
             if c is not None and c[0] > x_fim + 1e-6]
    escala = int((doc.aplicacao or {}).get("escala_corte") or vd.S)
    if secao:
        x_det = max(c[2] for c in secao) + AFASTAMENTO_FRETAGEM * vd.E / 100.0
        # na linha do «Corte A»: o título do detalhe na altura do título do corte
        corte = [o.anotacao.pontos[0][1] for o in doc.objetos[:n0] if o.id not in cabos and o.anotacao is not None
                 and str(o.anotacao.texto or "").startswith("Corte ") and dd.caixa_objeto(o)[0] > x_fim]
        y_det = max(corte) if corte else max(c[3] for c in secao)
    else:                                                # sem a seção da passiva: à direita da elevação dos cabos
        caixas = [c for c in (dd.caixa_objeto(o) for o in doc.objetos[:n0]) if c is not None]
        x_det = max(c[2] for c in caixas) + AFASTAMENTO_FRETAGEM * vd.E / 100.0
        y_det = dy + m["h"] / 100.0
    det = detalhe_da_fretagem(m, geo, mu, mt, (x_det, y_det), escala)
    if secao:
        # D-1768: o croqui da transversal e as chamadas saem à esquerda do título (viga de 125: 119 cm) e encostavam nas
        # chamadas do último estribo da seção; o detalhe anda o que falta para a folga
        falta = (_direita_da_secao(doc.objetos[:n0], cabos, x_fim, secao) + FOLGA_FRETAGEM * vd.E / 100.0
                 - min(x for o in det for x in _xs_do_objeto(o)))
        if falta > 1e-6:
            det = detalhe_da_fretagem(m, geo, mu, mt, (x_det + falta, y_det), escala)
    doc.objetos += det
    if not any(n.numero == N_COTAS_DETALHE for n in doc.niveis):
        doc.niveis.append(dd.NivelDesenho(N_COTAS_DETALHE, NOME_COTAS_DETALHE))
    info["fretagem"] = {"marcas": [mu, mt], "phi": phi, "objetos": [o.id for o in doc.objetos[n0:]],
                        "placas": [{"pd": round(d.pd, 2), "direcoes": [
                            {"nome": x.nome, "a": x.a, "a1": round(x.a1, 2), "tbd": round(x.tbd, 2),
                             "as_nec": round(x.as_nec, 3), "n": x.n_grampos} for x in d.direcoes]} for d in dim]}


def _xs_do_objeto(o) -> list[float]:
    """Os x (m do documento) ocupados pelo objeto: a caixa dele, a largura do texto na horizontal (a caixa do texto é só
    o ponto de inserção) e, no ferro com a forma desenhada, os pontos da forma."""
    caixa = dd.caixa_objeto(o)
    xs = [caixa[0], caixa[2]] if caixa is not None else []
    if o.ferro is not None and o.ferro.forma_desenhada:
        xs += [float(p[0]) for p in o.ferro.pontos]
    a = o.anotacao
    if a is not None and a.tipo == "Texto" and a.pontos and abs(a.angulo) < 1e-6:
        from estructo.desenho.fonte_romans import largura_do_texto
        xs.append(float(a.pontos[0][0]) + largura_do_texto(a.texto, a.altura_texto) * vd.E / 1000.0)
    return xs


def _direita_da_secao(objetos, cabos: set, x_fim: float, secao: list) -> float:
    """O x da direita da seção da passiva, com as formas dos estribos (à direita do fim da viga)."""
    formas = [max(xs) for xs in (_xs_do_objeto(o) for o in objetos if o.id not in cabos)
              if xs and min(xs) > x_fim + 1e-6]
    return max([c[2] for c in secao] + formas)


ESCALA_FRETAGEM = 10             # escala própria (sem a seção da passiva no documento, chamada solta)
NOTA_FRETAGEM = ("(U e transversais", "nas duas pontas da viga)")
SEGUNDA_LINHA = 0.5             # cm de papel entre a 1ª e a 2ª linha de cotas do detalhe da fretagem
FOLGA_CROQUI = 0.25             # cm de papel entre as cotas e a medida da perna do croqui do U
AFASTAMENTO_FRETAGEM = 1.6       # cm de papel entre a seção da passiva e o detalhe da fretagem
FOLGA_FRETAGEM = 0.4             # cm de papel, no mínimo, entre a seção da passiva e o que sai à esquerda do título
TITULO_FRETAGEM = "Det. Fretagem"          # como o «Corte A» da seção da passiva (Eng. Rodrigo, 06/12/2026)
TRECHO_FRETAGEM = 50.0           # cm da viga mostrados da face para dentro


def detalhe_da_fretagem(m: dict, geo: dict, mu: int, mt: int, canto: tuple, escala: int = ESCALA_FRETAGEM,
                        titulo: str = TITULO_FRETAGEM, nota: tuple = NOTA_FRETAGEM, multiplicador: int = 1,
                        altura_titulo: float | None = None) -> list:
    """Vista lateral em corte da ponta inicial da viga em 1:10 (o fim é simétrico), no modelo do «DETALHE GENÉRICO DAS
    ANCORAGENS» do escritório (Eng. Rodrigo, 27/11/2026): a face da viga à direita, a viga para a esquerda. `canto` =
    canto de cima à esquerda do título (m do documento). LP.6b (lajes protendidas, o mesmo detalhe): `titulo`, `nota`,
    `altura_titulo` (cm de papel) e `multiplicador` (placas iguais: as quantidades dos U e das transversais)."""
    import math
    from estructo.aplicacoes import pilar_detalhe as pdl
    from estructo.desenho.ferro_desenho import Ferro
    from estructo.protensao.vigacalc import protensao_3d as p3
    from estructo.protensao import fretagem as fr
    E, S = vd.E, int(escala)
    d = pdl._Det(E, S, pdl.ESTILOS[pdl.MODELO_LANCE])
    k = 1.0 / S                                          # cm reais → cm de papel
    h, W = m["h"], TRECHO_FRETAGEM
    # representação idêntica à da seção da passiva (Eng. Rodrigo, 06/12/2026): título como o «Corte A» (0,34, contorno
    # e textos), 0,5 acima do topo da viga; contorno com a hachura do concreto; chamadas nos textos de armação (0,18)
    x0 = canto[0] * 100.0 / E
    y_tit = canto[1] * 100.0 / E
    alt_tit = vd.T_CORTE if altura_titulo is None else altura_titulo
    linhas_tit = titulo.split("\n")                     # LP.6b: título em mais de uma linha
    y0 = y_tit - (len(linhas_tit) - 1) * 1.5 * alt_tit - 0.5 - h * k   # papel: canto de baixo à esquerda da viga

    def P(u, y):                                         # u da face (para a esquerda), y do fundo → cm de papel
        return (x0 + (W - u) * k, y0 + y * k)
    phi = geo["phi"]
    gs = [g for g in geo["grampos"] if g["ponta"] == "ini"]
    ts = [t for t in geo["transversais"] if t["ponta"] == "ini"]
    n_u, n_t = len(geo["grampos"]) * int(multiplicador), len(geo["transversais"]) * int(multiplicador)
    for i, linha in enumerate(linhas_tit):
        d.texto(vd.N_TEXTOS, linha, (x0, y_tit - i * 1.5 * alt_tit), alt_tit)
    # contorno: topo, fundo e face; quebra à esquerda (zigue-zague); hachura do concreto como a do corte
    zz = [P(W, h), P(W, h * 0.55), P(W - 1.5, h * 0.5), P(W + 1.5, h * 0.45), P(W, h * 0.4), P(W, 0)]
    # o contorno antes da hachura, na ordem do «Corte A» (`viga_desenho.corte`): a tela pinta a hachura por cima
    from estructo.modelo.elementos import DesenhoPlanta
    d.poli(vd.N_TEXTOS, [P(W, h), P(0, h), P(0, 0), P(W, 0)])
    d.poli(vd.N_TEXTOS, zz)
    d._add(vd.N_HACHURA_SECAO, anotacao=DesenhoPlanta(
        tipo="Hachura", pontos=[d.pt(q) for q in [P(0, 0), P(0, h), *zz]], padrao_hachura="Sólida"))
    # as ancoragens como na elevação dos cabos (Eng. Rodrigo, 06/12/2026: «ajuste o bloco da placa de ancoragem no det.
    # fretagem para ficar identico ao da elevação dos cabos»): os blocos PROT-ANC-ATIVA/PASSIVA do escritório, um por
    # camada, no nível das ancoragens; sem a ponta de 90 cm para o macaco (fora do trecho do detalhe)
    for an in sorted({round(a["y"], 2): a for a in m["ancoragens"] if a["x"] == 0.0}.values(), key=lambda a: a["y"]):
        for tipo, pts in _bloco_ancoragem(an.get("tipo", "A")):
            pp = [P(u, an["y"] + y) for u, y in pts]
            d.poli(245, pp) if tipo == "poli" else d.linha(245, *pp)
    for c in m["cordoalhas"]:
        if c["tipo_ini"] not in ("A", "P"):
            continue
        pts = [(x, y) for x, y, _z in c["pontos"] if fr_u_tubo() <= x <= W + 1e-6]
        if pts:
            d.poli(243, [P(x, y) for x, y in pts])
    amp = E / S
    pts_u = [P(x, y) for x, y, _z in gs[0]["pontos"]]
    from estructo.desenho import ferro_desenho as fdz
    from estructo.desenho.ferros import texto_bitola
    # o U dentro da seção em magenta, como o estribo do «Corte A» (Eng. Rodrigo, 06/12/2026: «os ferros internos no
    # det. fretagem devem ser magenta igual ao corte A»): contorno no nível «Estribo na seção»; o ferro da tabela é o
    # croqui embaixo (como o do estribo)
    c_u = fdz.comprimento_cm(Ferro(pontos=[d.pt(q) for q in pts_u], bitola=phi, aco="50A", marca=mu, tipo="grampo",
                                   ampliacao=amp))
    with d.no_conjunto(f"N{mu}"):
        d.poli(vd.N_NA_SECAO, pts_u)
    # as transversais cortadas (círculos cheios) com a chamada pontilhada à direita, como no «Corte A» («2 ø 10»)
    r = max(phi / 20.0 * k, 0.06)
    x_face = P(0, 0)[0]
    with d.no_conjunto(f"N{mt}"):
        grupos: dict = {}
        for t in ts:
            x, y, _z = t["pontos"][0]
            c = P(x, y)
            d.circulo(vd.N_PONTOS, c, r)
            d._add(vd.N_PONTOS, anotacao=_cheio(d.pt(c), r * d.m))
            # a do canto e a de 15 cm da mesma perna ficam a ~0,3 mm de papel: uma chamada só para as duas
            chave = next((g for g in grupos if abs(g - c[1]) < 0.15), c[1])
            grupos.setdefault(chave, []).append(c)
        xr = x_face + vd.ROT_CORTE_DX
        for _py, cs in sorted(grupos.items()):
            px, py = max(cs)
            d.linha(vd.N_COTA_PONTA, (px, py), (xr - 0.09, py))
            d.palavras(vd.N_TEXTOS_ARMACAO, [str(len(cs)), f"ø {texto_bitola(phi)}"], (xr, py - vd.ROT_CORTE_BASE),
                       vd.T_ROT_CORTE)
    # cotas do modelo no estilo da cota da seção dos pilares (Eng. Rodrigo, 06/12/2026: «linha contínua, texto verde,
    # tick inclinado a 45°», `pilar_detalhe._Det.cota`): 15 na 1ª linha, 5 e 25 na 2ª; altura do U e o afastamento do
    # fundo à esquerda da quebra
    ub = p3.PLACA[1] + fr.ATRAS_DA_PLACA
    y_top = gs[0]["pontos"][2][1]
    y_bot = gs[0]["pontos"][1][1]
    baixo = (0.0, -1.0)
    d.cota(P(ub, 0), P(ub + fr.TRANSVERSAL_A, 0), baixo, f"{fr.TRANSVERSAL_A:g}", nivel=N_COTAS_DETALHE)
    d2 = (0.0, -SEGUNDA_LINHA)
    d.cota(_som(P(p3.PLACA[1], 0), d2), _som(P(ub, 0), d2), baixo, f"{fr.ATRAS_DA_PLACA:g}", fora="a", nivel=N_COTAS_DETALHE)
    d.cota(_som(P(ub, 0), d2), _som(P(ub + fr.PERNA_U, 0), d2), baixo, f"{fr.PERNA_U:g}", nivel=N_COTAS_DETALHE)
    hu = y_top - y_bot + phi / 10.0
    yb_ext = y_bot - phi / 20.0
    esq = (-1.0, 0.0)
    d.cota(P(W, yb_ext), P(W, y_top + phi / 20.0), esq, f"{hu:.0f}", nivel=N_COTAS_DETALHE)
    d.cota(P(W, 0), P(W, yb_ext), esq, f"{yb_ext:.1f}".rstrip("0").rstrip("."), fora="a", nivel=N_COTAS_DETALHE)
    y_baixo = y0 - SEGUNDA_LINHA - pdl.COTA_AFAST - pdl.COTA_TEXTO - pdl.T     # base dos textos da 2ª linha
    # o croqui do U embaixo (Eng. Rodrigo, 06/12/2026: «desenhe o C abaixo do detalhe»), como o do estribo do corte:
    # na escala do corte, a curva alinhada com a da seção, a perna em cima e a altura do lado da curva; a chamada embaixo
    perna = abs(gs[0]["pontos"][0][0] - gs[0]["pontos"][1][0])     # a perna do detalhe genérico (25), como a cota
    # croquis e chamadas centrados sob o detalhe (Eng. Rodrigo, 06/12/2026: «deixe centralizado»)
    xm = (P(W, 0)[0] + P(0, 0)[0]) / 2
    xc_esq = xm - perna * k / 2
    xc_dir = xc_esq + perna * k
    yc_top = y_baixo - FOLGA_CROQUI - pdl.COTA_TEXTO - pdl.T
    yc_bot = yc_top - hu * k
    with d.no_conjunto(f"N{mu}"):
        d.ferro(Ferro(pontos=[(xc_esq, yc_bot), (xc_dir, yc_bot), (xc_dir, yc_top), (xc_esq, yc_top)], bitola=phi,
                      aco="50A", marca=mu, quantidade=n_u, tipo="grampo", esquematico=True, comprimento_cm=c_u,
                      ampliacao=amp))
        tp, th = f"{perna:g}", f"{hu:.0f}"
        d.texto(vd.N_TEXTOS_ARMACAO, tp, ((xc_esq + xc_dir) / 2 - pdl.largura(tp) / 2, yc_top + pdl.COTA_TEXTO))
        d.texto(vd.N_TEXTOS_ARMACAO, th, (xc_dir + 0.1 + pdl.T, (yc_top + yc_bot) / 2 - pdl.largura(th) / 2), pdl.T,
                90.0)
        y_ch = yc_bot - 0.15 - pdl.T
        _chamada(d, pdl, [str(n_u), f"N{mu}", f"ø {texto_bitola(phi)}", f"C={c_u}"], ((xc_esq + xc_dir) / 2, y_ch))
    # o croqui reto das transversais, abaixo
    with d.no_conjunto(f"N{mt}"):
        comp = abs(ts[0]["pontos"][1][2] - ts[0]["pontos"][0][2])
        yc = y_ch - 0.8
        xa = xm - comp * k / 2
        d.ferro(Ferro(pontos=[(xa, yc), (xa + comp * k, yc)], bitola=phi, aco="50A", marca=mt, quantidade=n_t,
                      tipo="reto", esquematico=True, comprimento_cm=int(round(comp)), ampliacao=amp))
        c_t = str(int(round(comp)))
        d.texto(229, c_t, (xa + comp * k / 2 - pdl.largura(c_t) / 2, yc + 0.12))
        _chamada(d, pdl, [str(n_t), f"N{mt}", f"ø {texto_bitola(phi)}", f"C={c_t}"],
                 (xa + comp * k / 2, yc - 0.12 - pdl.T))
        # a nota em duas linhas centradas (Eng. Rodrigo, 06/12/2026)
        for i, linha in enumerate(nota):
            d.texto(vd.N_TEXTOS_ARMACAO, linha, (xm - pdl.largura(linha, 0.15) / 2, yc - 0.45 - 2 * pdl.T - i * 0.25),
                    0.15)
    del math
    return d.objetos


def _som(a: tuple, b: tuple) -> tuple:
    return (a[0] + b[0], a[1] + b[1])


def fr_u_tubo() -> float:
    """u (cm da face) onde o cabo sai do tubo do bloco da ancoragem: dali para dentro, a cordoalha."""
    return 18.375


def _bloco_ancoragem(tipo: str) -> list:
    """As linhas do bloco PROT-ANC-ATIVA (ou PASSIVA) do escritório (`protensao_dxf.BLOCOS`) em (u, y) cm: u da face
    para dentro da viga, y do centro da placa; sem a ponta de 90 cm (camada 220). Guardado por tipo."""
    return _BLOCOS_ANC.setdefault(tipo, _ler_bloco(tipo))


_BLOCOS_ANC: dict = {}


def _ler_bloco(tipo: str) -> list:
    import os
    from estructo.protensao.vigacalc import protensao_dxf as px
    doc = px._fonte(str(px.BLOCOS), os.path.getmtime(px.BLOCOS))[0]
    nome = px.ATIVA if tipo == "A" else px.PASSIVA
    s = 1.0 if tipo == "A" else -1.0          # o bloco da passiva é desenhado para a ponta do fim (para a esquerda)
    out = []
    for e in doc.blocks[nome]:
        if e.dxf.get("layer", "0") == "220":
            continue
        if e.dxftype() == "LINE":
            out.append(("linha", [(s * e.dxf.start.x, e.dxf.start.y), (s * e.dxf.end.x, e.dxf.end.y)]))
        elif e.dxftype() == "LWPOLYLINE":
            pts = [(s * x, y) for x, y in e.get_points("xy")]
            if e.closed:
                pts.append(pts[0])
            out.append(("poli", pts))
    return out


def _chamada(d, pdl, palavras: list, centro: tuple) -> None:
    """Chamada centrada em `centro` (cm de papel), palavra a palavra como as da passiva (`pilar_detalhe._Det.palavras`)."""
    w = sum(pdl.avanco(p, vd.T_ROT_CORTE) for p in palavras) - vd.T_ROT_CORTE
    d.palavras(vd.N_TEXTOS_ARMACAO, palavras, (centro[0] - w / 2, centro[1]), vd.T_ROT_CORTE)


def _poli(pontos):
    from estructo.desenho.detalhes_tipicos import Primitiva
    return Primitiva("Polilinha", list(pontos))


def _cheio(c, r):
    """Círculo cheio da barra cortada, como `viga_desenho` (hachura sólida num octógono inscrito)."""
    import math
    from estructo.modelo.elementos import DesenhoPlanta
    return DesenhoPlanta(tipo="Hachura", pontos=[(c[0] + r * math.cos(math.radians(a)), c[1] + r * math.sin(
        math.radians(a))) for a in range(0, 360, 45)], padrao_hachura="Sólida")


def _circulo(c, r):
    from estructo.desenho.detalhes_tipicos import Primitiva
    return Primitiva("Círculo", [c], raio=r)
