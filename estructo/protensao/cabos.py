"""W.5 (fatia 1, 23/11/2026): detalhe dos cabos da viga protendida pelo VigaCalc. Sem Qt.

O cabo médio dimensionado (`processamento.ProtensaoDaViga`) vira o «cabo calculado» do VigaCalc
(`protensao_tqs.cabo_calculado`, o mesmo caminho da origem «Calculada no VigaCalc» do app), aberto nas pontas em
camadas, com as placas na face, os feixes, os eixos numerados a cada 100 cm e as cotas (`protensao_detalhe.detalhar`,
regras D50 a D76 do app), e desenhado em DXF (`protensao_dxf.documento`: elevação dos cabos, corte das ancoragens e
seções pedidas). Os ajustes do engenheiro (aba «Protensão» do editor de armaduras) são o dicionário do editor do app
(`protensao_editor.ajustes_padrao`), gravado na viga (`Viga.protensao_ajustes`).

A montagem dos argumentos do detalhe repete a da página do app (`interface/pagina_protendida._detalhe`, Streamlit),
trazida para cá sem mudança de regra porque a página não pode entrar no Estructo.
"""
from __future__ import annotations

import copy

from estructo.protensao.grade import com_grade
from estructo.protensao.vigacalc import protensao_detalhe as pdet
from estructo.protensao.vigacalc import protensao_dxf as pdxf
from estructo.protensao.vigacalc import protensao_editor as ped
from estructo.protensao.vigacalc import protensao_tqs as ptqs
from estructo.protensao.vigacalc import esforcos as ef

# título da elevação dos cabos na prancha (Eng. Rodrigo, 23/11/2026: «ELEVAÇÃO DOS CABOS», não o nome da viga, que já
# está no título da passiva acima); o título editado no editor (`ajustes["titulo"]`) continua valendo
TITULO_ELEVACAO = "ELEVAÇÃO DOS CABOS"
ORIENT = {"Automática": None, "Em pé": False, "Deitada": True}      # o mesmo de `pagina_protendida.ORIENT`


def ajustes(viga=None) -> dict:
    """Os ajustes da viga (os do editor), completos com os padrões do app."""
    a = copy.deepcopy(getattr(viga, "protensao_ajustes", None) or {})
    for k, v in ped.ajustes_padrao().items():
        a.setdefault(k, copy.deepcopy(v))
    a["passiva"] = False          # a passiva sai no detalhe das vigas de concreto armado, acima (não o DXF do TQS)
    return a


def espacamentos(a: dict) -> pdet.Espacamentos:
    """Espaçamentos admissíveis das placas (D75 do app); padrão de D51/D52."""
    e = a.get("espacos") or {}
    try:
        return pdet.Espacamentos(float(e.get("horizontal", pdet.PADRAO.horizontal)),
                                 float(e.get("vertical", pdet.PADRAO.vertical)),
                                 float(e.get("folga", pdet.PADRAO.folga)),
                                 int(a.get("colunas") or e.get("colunas") or 0))
    except (TypeError, ValueError):
        return pdet.PADRAO


def cabo_calculado(prot, entrada, nome: str) -> dict:
    """O dicionário do cabo calculado do app (`pagina_protensao._enviar`): x em cm a partir da face externa do
    primeiro apoio, ordenadas do fundo; nós e apoios do modelo."""
    r = prot.dimensionamento
    m = r.cg.modelo
    apoios = sorted(entrada.apoios, key=lambda ap: ap.s0)
    apo = [(ap.nome, round(ap.largura * 100.0, 2)) for ap in apoios]
    t0 = apo[0][1] if m.ext[0] != ef.LIVRE else 0.0
    t1 = apo[-1][1] if m.ext[1] != ef.LIVRE else 0.0
    perfil = r.perfil_cm(20.0, t0 / 2.0)
    total = perfil[-1][0] + t1 / 2.0
    if t0 > 0:
        perfil.insert(0, (0.0, perfil[0][1]))
    if t1 > 0:
        perfil.append((round(total, 2), perfil[-1][1]))
    return {"nome": nome, "bw": entrada.b * 100.0, "h": entrada.h * 100.0, "n": int(r.n),
            "comprimento": round(total, 2), "perfil": perfil,
            "nos": [float(x) * 100.0 + t0 / 2.0 for x in m.nos], "apoios": apo, "ativa": r.par.ativa,
            "livres": [m.ext[0] == ef.LIVRE, m.ext[1] == ef.LIVRE], "passiva_dxf": ""}


@com_grade
def detalhe(cabo, viga, a: dict) -> pdet.DetalheCabos:
    """Abertura do cabo nas pontas, placas, feixes e seções com os ajustes `a` (`pagina_protendida._detalhe`)."""
    n = int(a["ativas"]) if a.get("ativas") is not None else int(getattr(cabo, "cordoalhas", 0) or 2)
    n = pdet.cordoalhas_por_ancoragens(n, n)
    args = dict(ativas=n, desvio_inicio=float(a["desvio_ini"]), desvio_fim=float(a["desvio_fim"]),
                deitada_inicio=ORIENT[a["orient_ini"]], deitada_fim=ORIENT[a["orient_fim"]],
                escritas=cabo.estacoes, controles={k: tuple(v) for k, v in (a.get("curvas") or {}).items()},
                esp=espacamentos(a))
    perfil = ptqs.perfil_na_viga(cabo, viga)
    nos = a.get("nos") or {}
    if nos:
        try:
            det0 = pdet.detalhar(perfil, viga.bw, viga.h, n, cabo.ancoragem_inicio, cabo.ancoragem_fim, **args)
            refs = [x for x, _ in pdet.eixos_finais(det0, ped.para_ajustes(a))]
        except ValueError:
            refs = []
        antes = perfil
        perfil = pdet.editar_nos(perfil, {float(k): float(v) for k, v in nos.items()}, refs, viga.h)
        args["escritas"] = [
            (xe, o if abs(pdet._ordenada(perfil, xe) - pdet._ordenada(antes, xe)) < 0.05
             else round(pdet._ordenada(perfil, xe), 1)) for xe, o in (args["escritas"] or [])]
    try:
        return pdet.detalhar(perfil, viga.bw, viga.h, n, cabo.ancoragem_inicio, cabo.ancoragem_fim,
                             camadas_inicio=a.get("cam_ini") or None, camadas_fim=a.get("cam_fim") or None,
                             colunas_inicio=a.get("col_ini") or None, colunas_fim=a.get("col_fim") or None, **args)
    except ValueError:
        if not (a.get("cam_ini") or a.get("cam_fim") or a.get("col_ini") or a.get("col_fim")):
            raise
        # posição manual das camadas que deixou de caber (como no app: volta à automática)
        return pdet.detalhar(perfil, viga.bw, viga.h, n, cabo.ancoragem_inicio, cabo.ancoragem_fim, **args)


def cabo_e_viga(prot, entrada, nome: str):
    return ptqs.cabo_calculado(cabo_calculado(prot, entrada, nome))


@com_grade
def documento_dxf(prot, entrada, nome: str, viga_modelo=None):
    """(documento ezdxf da elevação dos cabos e cortes, DetalheCabos, ajustes) da viga."""
    a = ajustes(viga_modelo)
    cabo, viga = cabo_e_viga(prot, entrada, nome)
    tqs = getattr(viga_modelo, "protensao_tqs", None) or {}
    if tqs.get("cabo"):
        # OBRA-3 R02 (09/12/2026, D-1339): o cabo do TQS (PRO####E) no lugar do calculado, com as cordoalhas da
        # tabela de protensão dele (PRO####T); a viga (gabarito e apoios) continua a do Estructo
        from estructo.tqs.cabos_vigas import cabo_do_tqs
        cabo = cabo_do_tqs(tqs)
        linha = tqs.get("linha") or {}
        if linha.get("cordoalhas") and linha.get("quantidade") and getattr(viga_modelo, "protensao_ajustes", {}).get(
                "ativas") is None:
            a["ativas"] = int(linha["cordoalhas"]) * int(linha["quantidade"])
    det = detalhe(cabo, viga, a)
    aj = ped.para_ajustes(a)
    doc = pdxf.documento(det, gabarito_sem_pilares(viga.gabarito, viga.apoios), (), titulo=TITULO_ELEVACAO,
                         ajustes=aj, passiva=None, secao=None)
    pilares_como_na_passiva(doc, viga.apoios, [ap.nome for ap in sorted(entrada.apoios, key=lambda ap: ap.s0)],
                            aj.escala)
    escalas_h_v(doc, aj.escala)
    ticks_na_face(doc, det, aj)
    doc.cortes_estructo = organizar_cortes(doc, det, aj, a)
    return doc, det, a


# ------------------------------------------------------------------ vistas das pontas e seções abaixo da elevação
# Pedido do Eng. Rodrigo (23/11/2026, 15h53 Cuiabá): ferramenta «Gerar seções nos eixos» (uma seção em cada eixo da
# elevação, além das vistas do início e do fim da viga), com as seções organizadas ABAIXO da elevação dos cabos.
# O VigaCalc (não editado) desenha os cortes numa fila à direita; aqui, quando há seção ou vistas separadas, os
# cortes dele são apagados e redesenhados (`protensao_dxf._corte`, o mesmo desenho) em linhas abaixo da elevação,
# da esquerda para a direita: vista do início, seções na ordem de x, vista do fim.
FOLGA_CORTES = 60.0          # cm reais a 1:50 (k = escala/50) entre a elevação e a primeira linha de cortes


def gerar_secoes_nos_eixos(a: dict, det) -> dict:
    """Os ajustes com uma seção em cada eixo interno da elevação (os das faces ficam com as vistas das pontas) e as
    vistas do início e do fim separadas. As seções manuais fora dos eixos ficam; as que já caem num eixo não se
    repetem. Nomes pela regra do app (`protensao_editor._proxima_secao`: B, C, …; A é do corte do TQS)."""
    novo = copy.deepcopy(a)
    aj = ped.para_ajustes(novo)
    L = det.comprimento
    secoes = [list(s) for s in novo.get("secoes") or []]
    for x, _o in pdet.eixos_finais(det, aj):
        if x <= 0.5 or x >= L - 0.5 or any(abs(float(xs) - x) < 0.5 for _n, xs in secoes):
            continue
        secoes.append([ped._proxima_secao(secoes), round(float(x), 1)])
    novo["secoes"] = sorted(secoes, key=lambda s: float(s[1]))
    novo["vistas_pontas"] = True
    return novo


@com_grade
def _cortes_pedidos(det, aj, separadas: bool) -> list[dict]:
    ti = [t for t in pdet.tipos_ancoragem(det, aj, "ini") if t]
    tf = [t for t in pdet.tipos_ancoragem(det, aj, "fim") if t]
    nome_i = "/".join(pdxf.NOMES_ANC[t] for t in dict.fromkeys(ti)) or pdxf.NOMES_ANC[""]
    nome_f = "/".join(pdxf.NOMES_ANC[t] for t in dict.fromkeys(tf)) or pdxf.NOMES_ANC[""]
    ai, af = det.arranjo_inicio, det.arranjo_fim
    if ai.placas == af.placas and not separadas:
        tit = nome_i if nome_i == nome_f else f"INÍCIO: {nome_i}\nFIM: {nome_f}"
        vistas = [{"pontas": ["ini", "fim"], "titulo": tit, "arr": ai}]
    else:
        vistas = [{"pontas": ["ini"], "titulo": f"VISTA DO INÍCIO\n{nome_i}", "arr": ai},
                  {"pontas": ["fim"], "titulo": f"VISTA DO FIM\n{nome_f}", "arr": af}]
    cortes = [{"tipo": "vista", "pontas": v["pontas"], "titulo": v["titulo"], "placas": list(v["arr"].placas),
               "deitada": v["arr"].deitada, "blocos": True, "feixe": False} for v in vistas]
    secoes = []
    for nome, x in sorted(aj.secoes, key=lambda s: s[1]):
        pos = pdet.secao_em(det, x)
        juntas = max(o for _, o in pos) - min(o for _, o in pos) < 4 * pdet.D_CORDOALHA
        secoes.append({"tipo": "secao", "nome": nome, "titulo": f"SEÇÃO {nome}-{nome}\n(x = {pdxf.num(x)})",
                       "placas": pos, "deitada": False, "blocos": False, "feixe": juntas})
    if len(cortes) == 2:
        return [cortes[0], *secoes, cortes[1]]
    return [*cortes, *secoes]


@com_grade
def organizar_cortes(doc, det, aj, a: dict) -> list[dict] | None:
    """Com seções ou vistas das pontas separadas, os cortes saem abaixo da elevação, em linhas (largura da linha =
    a da elevação). Devolve os cortes com a origem de cada um (cm do detalhe), para o editor achar as placas; None
    quando o desenho fica como o do VigaCalc (um corte à direita)."""
    separadas = bool(a.get("vistas_pontas"))
    if not aj.secoes and not separadas:
        return None
    from estructo.desenho.caixa_ezdxf import bbox
    k = aj.escala / 50.0
    L = det.comprimento
    msp = doc.modelspace()
    limite = L + 150.0 * k                   # os cortes do VigaCalc começam em L + 230·k (título 10·k à esquerda)
    for e in list(msp):
        caixa = bbox.extents([e], fast=True)
        if caixa.has_data and caixa.extmin.x >= limite:
            msp.delete_entity(e)
    y_min = bbox.extents(msp, fast=True).extmin.y
    s = pdxf.CORTE
    largura = det.bw * s + 160.0 * k        # corte, cotas à direita e folga até o próximo título
    alto = det.h * s + 70.0 * k + 12.0 * k  # corte e título acima
    abaixo = 75.0 * k                       # cotas horizontais abaixo
    linha_max = max(L, largura)
    d = pdxf._Des(msp, aj.escala)
    cortes = _cortes_pedidos(det, aj, separadas)
    x, y_topo = 0.0, y_min - FOLGA_CORTES * k
    linhas = max((c["titulo"].count("\n") for c in cortes), default=0)
    alto += linhas * 1.7 * 12.0 * k
    for c in cortes:
        if x > 0.0 and x + det.bw * s > linha_max:
            x, y_topo = 0.0, y_topo - alto - abaixo - 40.0 * k
        x0, y0 = x + 10.0 * k, y_topo - alto      # título começa em x0 − 10·k
        pdxf._corte(d, x0, y0, det.bw, det.h, c["placas"], c["deitada"], c["titulo"], blocos=c["blocos"],
                    feixe=c["feixe"])
        c["origem"] = [x0, y0]
        x += largura
    for e in msp.query("TEXT"):
        novo = aj.textos.get(pdxf.chave_texto(e))
        if novo is not None:
            e.dxf.text = novo
    return cortes


def placas_nas_vistas(cortes, det) -> list[dict]:
    """As placas das vistas das pontas nas posições dos cortes reorganizados (o mesmo formato de
    `protensao_editor.objetos`["placas"])."""
    placas = []
    for c in cortes or ():
        if c["tipo"] != "vista":
            continue
        arr = det.arranjo_inicio if c["pontas"][0] == "ini" else det.arranjo_fim
        xv, yv = c["origem"]
        for z, o in arr.placas:
            i = min(range(len(arr.camadas)), key=lambda n: abs(arr.camadas[n] - o))
            j = arr.colunas.index(round(z, 2))
            placas.append({"id": f"placa:{'+'.join(c['pontas'])}:{i}:{z:g}", "pontas": list(c["pontas"]),
                           "camada": i, "coluna": j, "z": z, "x": round(xv + z * pdxf.CORTE, 2),
                           "y": round(yv + o * pdxf.CORTE, 2), "o": o, "escala": pdxf.CORTE})
    return placas


# ------------------------------------------------------------------ W.8 (23/11/2026): cordoalhas e ancoragens em 3D
PASSO_3D = 20.0                 # cm entre os pontos da cordoalha no 3D (o app usa 5; aqui o documento guarda os pontos)


@com_grade
def modelo_3d(det, a: dict) -> dict:
    """Cordoalhas e ancoragens da viga para o 3D, pelo modelo do app (`protensao_3d.cordoalhas` e `ancoragens`), em cm
    no sistema do detalhe (x da face externa do primeiro apoio, y do fundo, z da face lateral esquerda, 0 a bw). Cada
    cordoalha vai de face a face da viga: a ponta para o macaco (fora do concreto) não entra no 3D de colisão."""
    from estructo.protensao.vigacalc import protensao_3d as p3
    aj = ped.para_ajustes(a)
    ti = pdet.tipos_ancoragem(det, aj, "ini")
    tf = pdet.tipos_ancoragem(det, aj, "fim")
    cabos = p3.cordoalhas(det, ti, tf, passo=PASSO_3D)
    L = det.comprimento
    cordoalhas = []
    for c in cabos:
        pts = []
        for p in c["pontos"]:
            if -1e-6 <= p[0] <= L + 1e-6 and (not pts or p[0] - pts[-1][0] > 0.05):   # sem pontos repetidos
                pts.append(list(p))
        if len(pts) >= 2:
            cordoalhas.append({"pontos": pts, "tipo_ini": c["tipo_ini"], "tipo_fim": c["tipo_fim"]})
    ancs = [{"x": an["x"], "s": an["s"], "z": an["z"], "y": an["y"], "tipo": an["tipo"], "deitada": bool(an["deitada"])}
            for an in p3.ancoragens(det, cabos)]
    return {"L": L, "bw": det.bw, "h": det.h, "d_aco": p3.D_CORDOALHA_ACO, "d_capa": p3.D_CAPA,
            "cordoalhas": cordoalhas, "ancoragens": ancs}


def gabarito_sem_pilares(gabarito, apoios) -> list:
    """O gabarito da viga sem os trechos de pilar abaixo dela e com a face de baixo aberta sob cada pilar, como na
    forma da passiva (os pilares saem em `pilares_como_na_passiva`)."""
    out = []
    for a, b in gabarito:
        if min(a[1], b[1]) < -0.5:
            continue                                   # face do pilar abaixo da viga
        if abs(a[1]) < 1e-6 and abs(b[1]) < 1e-6:      # face de baixo: interrompida sob os pilares
            x1, x2 = sorted((a[0], b[0]))
            trechos = [(x1, x2)]
            for x0, w in apoios:
                novos = []
                for t0, t1 in trechos:
                    if x0 + w <= t0 + 1e-6 or x0 >= t1 - 1e-6:
                        novos.append((t0, t1))
                        continue
                    if x0 > t0 + 1e-6:
                        novos.append((t0, x0))
                    if x0 + w < t1 - 1e-6:
                        novos.append((x0 + w, t1))
                trechos = novos
            out += [((t0, 0.0), (t1, 0.0)) for t0, t1 in trechos]
            continue
        out.append((a, b))
    return out


def pilares_como_na_passiva(doc, apoios, nomes, escala: int) -> None:
    """Os pilares da elevação dos cabos desenhados como na forma da passiva (Eng. Rodrigo, 23/11/2026, 16h04 Cuiabá:
    «não crie linhas de interrupção nos apoios; deixe da mesma forma que as formas da armadura passiva»): as faces
    descem `viga_desenho.PILAR_ABAIXO` abaixo da viga, a quebra do pilar (`viga_desenho` `_quebra`, 028 «_CORPIL»)
    só entre as faces e o nome à direita no pé. O pilar continua hachurado, com a MESMA hachura da viga (Eng.
    Rodrigo, 23/11/2026, 16h31 Cuiabá; a cinza cor 9 foi descartada), até a quebra. Medidas de papel da passiva × escala (cm reais)."""
    from estructo.aplicacoes import viga_desenho as vd
    from ezdxf.enums import TextEntityAlignment
    msp = doc.modelspace()
    k = escala                                          # cm reais por cm de papel
    y = -vd.PILAR_ABAIXO * k
    for i, (x0, w) in enumerate(apoios):
        a, b = x0, x0 + w
        for x in (a, b):
            msp.add_line((x, 0.0), (x, y), dxfattribs={"layer": "PROT-GABARITO"})
        m, z = (a + b) / 2, min(0.19 * k, (b - a) / 4)
        hat = msp.add_hatch(color=254, dxfattribs={"layer": "PROT-HACHURA"})
        hat.rgb = pdxf.HACHURA_RGB
        quebra = [(a, y), (m - z, y), (m - z / 3, y + 0.19 * k), (m + z / 3, y - 0.19 * k), (m + z, y), (b, y)]
        # a hachura contornada pela linha de quebra (Eng. Rodrigo, 23/11/2026, 16h35 Cuiabá)
        hat.paths.add_polyline_path([*quebra, (b, 0.0), (a, 0.0)], is_closed=True)
        msp.add_lwpolyline(quebra, dxfattribs={"layer": "PROT-GABARITO"})
        if i < len(nomes):
            t = msp.add_text(nomes[i], height=vd.T_APOIO * k, dxfattribs={"layer": "PROT-TEXTOS"})
            t.set_placement((b + 0.1 * k, y), align=TextEntityAlignment.BOTTOM_LEFT)


def ticks_na_face(doc, det, aj) -> None:
    """O traço de cota a 45° também na face inferior da viga em cada eixo (Eng. Rodrigo, 23/11/2026): a ordenada do
    cabo é medida do fundo, e o fundo ganha o mesmo tick do encontro com o cabo (`protensao_dxf.TICK`)."""
    t = pdxf.TICK * aj.escala / 50.0
    msp = doc.modelspace()
    for x, _o in pdet.eixos_finais(det, aj):
        msp.add_line((x - t, -t), (x + t, t), dxfattribs={"layer": "PROT-COTAS"})

def escalas_h_v(doc, escala: int) -> None:
    """Embaixo do título, «ESC H=1:50» e, na outra linha, «ESC V=1:50» (Eng. Rodrigo, 23/11/2026), no lugar do
    «ESC. 1:50» do VigaCalc. O título e a escala horizontal sobem uma linha; a vertical fica onde estava a escala,
    acima dos balões dos eixos."""
    msp = doc.modelspace()
    esc = next((t for t in msp.query("TEXT") if t.dxf.text.strip() == f"ESC. 1:{escala}"), None)
    if esc is None:
        return
    passo = 1.6 * float(esc.dxf.height)
    y_esc = esc.dxf.insert.y
    vertical = esc.copy()
    vertical.dxf.text = f"ESC V=1:{escala}"
    msp.add_entity(vertical)
    esc.dxf.text = f"ESC H=1:{escala}"
    for t in msp.query("TEXT"):
        if t is vertical or t.dxf.insert.y < y_esc - 1e-6 or abs(t.dxf.insert.x - esc.dxf.insert.x) > 1e-6:
            continue                       # só o título e a escala, na mesma coluna e acima
        for campo in ("insert", "align_point"):
            if t.dxf.hasattr(campo):
                q = t.dxf.get(campo)
                t.dxf.set(campo, (q.x, q.y + passo, q.z))
