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
                                 float(e.get("folga", pdet.PADRAO.folga)))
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


def documento_dxf(prot, entrada, nome: str, viga_modelo=None):
    """(documento ezdxf da elevação dos cabos e cortes, DetalheCabos, ajustes) da viga."""
    a = ajustes(viga_modelo)
    cabo, viga = cabo_e_viga(prot, entrada, nome)
    det = detalhe(cabo, viga, a)
    aj = ped.para_ajustes(a)
    doc = pdxf.documento(det, viga.gabarito, viga.apoios, titulo=TITULO_ELEVACAO, ajustes=aj, passiva=None, secao=None)
    escalas_h_v(doc, aj.escala)
    ticks_na_face(doc, det, aj)
    return doc, det, a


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
