"""P.6d4 [validação]: caso comparativo da punção do Estructo com o CalcPunc (o app). Sem Qt.

O oráculo é o próprio CalcPunc, rodado à parte (`tools/puncao/comparativo_calcpunc.py` chama o app original com
`tools/puncao/rodar_calcpunc.py`); o resultado fica gravado em `tests/dados/puncao_calcpunc/` e nunca se ajusta para o
Estructo passar. A comparação tem três camadas, para cada diferença ter um culpado só:

A. Motor portado × app: a mesma `Entrada` dá o mesmo `Resultado`, o mesmo memorial em texto, o mesmo `Detalhamento`
   e, com as opções do Estructo desligadas, o mesmo DXF entidade a entidade (`entidades`, `diferencas_dxf`).
B. Documento do Estructo × desenho do motor com as opções do Estructo: o que o editor guarda e exporta
   (`dxf_documento.exportar`) é o desenho do app sem perda (`desenho.comparar_dxf.comparar`, ±0,1 cm), com os estribos
   tracejados juntados de volta numa linha (`juntar_tracos`).
C. Documento do Estructo × DXF do app: o que as regras do escritório de 22/11/2026 (opções de `puncao_desenho`)
   mudam de propósito e nada mais (`comparar_detalhe`):
   - ferros da planta, pilar e croquis (pela forma: lados e ângulos) iguais, ±0,1 cm;
   - quantidade total de cada posição nas chamadas igual (o Estructo junta as chamadas da mesma posição num croqui
     só: «um croqui por posição»);
   - cotas pelo valor e pelas pontas: só sai a largura do estribo em planta (fica no croqui); a cadeia da faixa de
     canto pode ir para o canto simétrico e ganhar cotas de s0/sr encostadas nela (opção que desvia as chamadas);
   - aberturas iguais; a borda livre na mesma reta (o comprimento acompanha o desenho);
   - posição dos textos, quebra da chamada, fonte, camadas, tabela de aço e notas: não comparados (formato do
     Estructo; a tabela sai da folha e as notas ficam num nível desligado).

Tolerâncias (as da família, seção 10 de `docs/desenho/REFERENCIA-SAPATACALC.md`, D-149, aceitas em 13/11/2026):
números do cálculo iguais (relativo 1e-9: o mesmo código em ponto flutuante), posições, bitolas, quantidades e
comprimentos exatos, geometria ±0,1 cm.
"""
from __future__ import annotations

import dataclasses
import math
import re
from collections import Counter, defaultdict

from estructo.puncao.calcpunc import calculo as calc
from estructo.puncao.calcpunc import geometria as geo
from estructo.puncao.calcpunc import parametros as pm

TOL_REL = 1e-9          # números do cálculo (o mesmo código)
TOL_ABS = 1e-9
TOL_CM = 0.1            # geometria (seção 10 de REFERENCIA-SAPATACALC, D-149)
CASAS = 3               # arredondamento das coordenadas na comparação entidade a entidade (camada A), cm


# ---------------------------------------------------------------- entrada e resultado em JSON


def para_json(v):
    """Dataclasses, conjuntos e tuplas em tipos do JSON (o mesmo que o `rodar_calcpunc.para_json` faz no app)."""
    if dataclasses.is_dataclass(v) and not isinstance(v, type):
        return {f.name: para_json(getattr(v, f.name)) for f in dataclasses.fields(v)}
    if isinstance(v, (frozenset, set)):
        return sorted(para_json(x) for x in v)
    if isinstance(v, (list, tuple)):
        return [para_json(x) for x in v]
    if isinstance(v, dict):
        return {str(k): para_json(x) for k, x in v.items()}
    return v


def _tupla(v):
    return tuple(_tupla(x) for x in v) if isinstance(v, list) else v


def entrada_de_json(d: dict) -> calc.Entrada:
    """A `Entrada` do motor portado a partir do JSON (gravado do app ou do modelo)."""
    barras = lambda b: None if b is None else calc.Barras(**b)            # noqa: E731
    laje = dict(d["laje"])
    laje["neg_x"] = [calc.Barras(**b) for b in laje.get("neg_x", [])]
    laje["neg_y"] = [calc.Barras(**b) for b in laje.get("neg_y", [])]
    laje["pos_x"], laje["pos_y"] = barras(laje.get("pos_x")), barras(laje.get("pos_y"))
    pilar = dict(d["pilar"])
    if pilar.get("secao") is not None:
        pilar["secao"] = _tupla(pilar["secao"])
    crit = {k: (tuple(v) if isinstance(v, list) else v) for k, v in d["criterios"].items()}
    k = dict(d)
    k.update(pilar=calc.Pilar(**pilar), laje=calc.Laje(**laje),
             carregamentos=[calc.Carregamento(**c) for c in d["carregamentos"]],
             armadura=calc.ArmaduraPuncao(**d["armadura"]), furos=[geo.Furo(**f) for f in d["furos"]],
             criterios=pm.Criterios(**crit), faces_viga=frozenset(d.get("faces_viga", ())))
    return calc.Entrada(**k)


def resultado_json(res) -> dict:
    r = para_json(res)
    r.pop("entrada")
    return r


def diferencas_numericas(app, nosso, caminho: str = "", rel: float = TOL_REL, abs_: float = TOL_ABS,
                         so_do_app: bool = True) -> list[str]:
    """Onde dois JSON diferem: número fora de rel/abs, texto, booleano ou tamanho de lista diferente. `so_do_app`:
    campo que só o Estructo tem (U e T, P.6d8) não conta se o app não o conhece."""
    if isinstance(app, dict) and isinstance(nosso, dict):
        saida = []
        for k in app:
            if k not in nosso:
                saida.append(f"{caminho}.{k}: só no app")
                continue
            saida += diferencas_numericas(app[k], nosso[k], f"{caminho}.{k}", rel, abs_, so_do_app)
        if not so_do_app:
            saida += [f"{caminho}.{k}: só no Estructo" for k in nosso if k not in app]
        return saida
    if isinstance(app, list) and isinstance(nosso, list):
        if len(app) != len(nosso):
            return [f"{caminho}: {len(app)} itens no app, {len(nosso)} no Estructo"]
        saida = []
        for i, (a, b) in enumerate(zip(app, nosso)):
            saida += diferencas_numericas(a, b, f"{caminho}[{i}]", rel, abs_, so_do_app)
        return saida
    if isinstance(app, bool) or isinstance(nosso, bool) or not all(isinstance(x, (int, float)) for x in (app, nosso)):
        return [] if app == nosso else [f"{caminho}: app {app!r}, Estructo {nosso!r}"]
    if app is None or nosso is None:
        return [] if app is nosso else [f"{caminho}: app {app!r}, Estructo {nosso!r}"]
    if math.isclose(app, nosso, rel_tol=rel, abs_tol=abs_):
        return []
    return [f"{caminho}: app {app!r}, Estructo {nosso!r}"]


# ---------------------------------------------------------------- camada A: DXF entidade a entidade


def _r(v, casas=CASAS):
    return round(float(v) + 0.0, casas) + 0.0


def entidades(dxf) -> Counter:
    """Multiconjunto das entidades do modelspace, com a geometria arredondada (cm): o retrato exato de um DXF."""
    saida = Counter()
    for e in dxf.modelspace():
        t, c = e.dxftype(), e.dxf.layer
        if t == "LINE":
            a, b = sorted([(_r(e.dxf.start[0]), _r(e.dxf.start[1])), (_r(e.dxf.end[0]), _r(e.dxf.end[1]))])
            chave = (t, c, a, b, e.dxf.get("linetype", ""))
        elif t == "LWPOLYLINE":
            chave = (t, c, tuple((_r(p[0]), _r(p[1]), _r(p[4], 4)) for p in e.get_points("xyseb")), bool(e.closed))
        elif t == "CIRCLE":
            chave = (t, c, _r(e.dxf.center[0]), _r(e.dxf.center[1]), _r(e.dxf.radius))
        elif t == "TEXT":
            chave = (t, c, e.dxf.text, _r(e.dxf.insert[0]), _r(e.dxf.insert[1]), _r(e.dxf.height),
                     _r(e.dxf.get("rotation", 0.0), 2), e.dxf.get("halign", 0), e.dxf.get("valign", 0))
        elif t == "DIMENSION":
            chave = (t, c, e.dxf.get("text", ""), _r(e.get_measurement()),
                     (_r(e.dxf.defpoint2[0]), _r(e.dxf.defpoint2[1])), (_r(e.dxf.defpoint3[0]), _r(e.dxf.defpoint3[1])))
        elif t == "HATCH":
            chave = (t, c, len(e.paths))
        else:
            chave = (t, c)
        saida[chave] += 1
    return saida


def diferencas_dxf(app, nosso) -> tuple[list, list]:
    """(só no app, só no Estructo) entidade a entidade."""
    a, b = entidades(app), entidades(nosso)
    return sorted((a - b).elements(), key=str), sorted((b - a).elements(), key=str)


# ---------------------------------------------------------------- estribos tracejados


def _suporte(p, q):
    """A reta que passa por p e q: (ângulo em 0..180°, distância à origem) e o parâmetro ao longo dela."""
    ang = math.atan2(q[1] - p[1], q[0] - p[0])
    if ang < 0.0:
        ang += math.pi
    if ang >= math.pi - 1e-9:
        ang -= math.pi
    ux, uy = math.cos(ang), math.sin(ang)
    off = -uy * p[0] + ux * p[1]
    return ang, off, (ux, uy)


def juntar_tracos(msp, camadas, vao_max: float) -> int:
    """Junta as LINEs colineares das `camadas` separadas por até `vao_max` (os traços em que o Estructo grava o
    estribo tracejado do app, `puncao_desenho._tracos`) numa LINE só. Feito dos dois lados, a comparação fica entre
    os eixos das peças. Devolve quantas linhas sobraram."""
    grupos = defaultdict(list)
    for e in list(msp):
        if e.dxftype() != "LINE" or e.dxf.layer not in camadas:
            continue
        p, q = (e.dxf.start[0], e.dxf.start[1]), (e.dxf.end[0], e.dxf.end[1])
        if math.dist(p, q) < 1e-9:
            msp.delete_entity(e)
            continue
        ang, off, (ux, uy) = _suporte(p, q)
        t0, t1 = sorted((p[0] * ux + p[1] * uy, q[0] * ux + q[1] * uy))
        grupos[(e.dxf.layer, round(ang, 6), round(off, 3))].append((t0, t1, e, ang, off))
    n = 0
    for (camada, _a, _o), itens in grupos.items():
        ang, off = itens[0][3], itens[0][4]
        itens.sort(key=lambda x: x[0])
        juntos = []
        for t0, t1, e, _a, _o in itens:
            if juntos and t0 <= juntos[-1][1] + vao_max:
                juntos[-1][1] = max(juntos[-1][1], t1)
            else:
                juntos.append([t0, t1, e.dxf.get("linetype", "BYLAYER")])
            msp.delete_entity(e)
        ux, uy = math.cos(ang), math.sin(ang)
        for t0, t1, tipo in juntos:
            msp.add_line((t0 * ux - off * uy, t0 * uy + off * ux), (t1 * ux - off * uy, t1 * uy + off * ux),
                         dxfattribs={"layer": camada, "linetype": tipo})
            n += 1
    return n


# ---------------------------------------------------------------- camada C: regras do escritório


def forma(pontos, fechada: bool = False) -> tuple:
    """A forma de uma polilinha sem a posição e o giro: lados (cm) e ângulos de giro (graus), lida no sentido e no
    espelho que dão a menor tupla arredondada (a mesma peça desenhada ao contrário ou espelhada é a mesma barra)."""
    pts = [(p[0], p[1]) for p in pontos]
    if fechada:
        pts.append(pts[0])
    pts = [p for i, p in enumerate(pts) if i == 0 or math.dist(p, pts[i - 1]) > 1e-9]

    def ler(ps):
        lados = [math.dist(a, b) for a, b in zip(ps, ps[1:])]
        giros = []
        for a, b, c in zip(ps, ps[1:], ps[2:]):
            g = math.degrees(math.atan2(c[1] - b[1], c[0] - b[0]) - math.atan2(b[1] - a[1], b[0] - a[0]))
            giros.append((g + 180.0) % 360.0 - 180.0)
        return tuple(lados), tuple(giros)

    leituras = [ler(pts), ler(pts[::-1])]
    leituras += [(lados, tuple(-g for g in giros)) for lados, giros in leituras]
    return min(leituras, key=lambda f: (tuple(round(x) for x in f[0]), tuple(round(g) for g in f[1])))


def mesma_forma(a: tuple, b: tuple, tol: float = TOL_CM, tol_graus: float = 1.0) -> bool:
    """Duas formas (`forma`) iguais: os lados a até `tol` e os giros a até `tol_graus`."""
    return (len(a[0]) == len(b[0]) and len(a[1]) == len(b[1])
            and all(abs(x - y) <= tol for x, y in zip(a[0], b[0]))
            and all(abs(x - y) <= tol_graus for x, y in zip(a[1], b[1])))


def _fmt_forma(f: tuple) -> str:
    return "lados " + " ".join(f"{x:.2f}" for x in f[0]) + " / giros " + " ".join(f"{g:.0f}" for g in f[1])


RE_CHAMADA = re.compile(r"^(?:(\d+)x)?(\d+) (N\d+|T\d+)\b(.*)$")


def normalizar(t: str) -> str:
    for a, b in (("%%c", "Ø"), ("%%C", "Ø"), ("–", "-"), ("—", "-"), ("·", "-")):
        t = t.replace(a, b)
    return " ".join(t.split())


def chamadas(textos: list[str]) -> Counter:
    """Quantidade total por chamada sem a quantidade («N1 Ø8 C/11 C=60» → 96), juntando a 2ª linha que a quebra do
    Estructo põe embaixo («C=...» nos estribos, «Ø... h=...» nos studs; Eng. Rodrigo, 22/11/2026). Textos que não são
    chamada ficam de fora; «·» vira «-», como na Romans."""
    total = Counter()
    linhas = [normalizar(t) for t in textos]
    for i, t in enumerate(linhas):
        m = RE_CHAMADA.match(t)
        if not m:
            continue
        resto = m.group(4)
        seguinte = linhas[i + 1] if i + 1 < len(linhas) else ""
        if (seguinte.startswith("C=") and " C=" not in resto) or (seguinte.startswith("Ø") and " h=" not in resto):
            resto = f"{resto} {seguinte}"
        n = int(m.group(2)) * (int(m.group(1)) if m.group(1) else 1)
        total[f"{m.group(3)}{resto}"] += n
    return total


@dataclasses.dataclass
class Comparacao:
    """O resultado da camada C: cada lista é uma diferença fora das regras (vazia = igual)."""
    ferros_so_app: list
    ferros_so_estructo: list
    croquis_so_app: list
    croquis_so_estructo: list
    chamadas: list
    cotas_so_app: list
    cotas_so_estructo: list
    informacao: list                      # o que muda de propósito (para o relatório)

    @property
    def ok(self) -> bool:
        return not (self.ferros_so_app or self.ferros_so_estructo or self.croquis_so_app or self.croquis_so_estructo
                    or self.chamadas or self.cotas_so_app or self.cotas_so_estructo)

    def texto(self) -> str:
        linhas = []
        for nome in ("ferros_so_app", "ferros_so_estructo", "croquis_so_app", "croquis_so_estructo", "chamadas",
                     "cotas_so_app", "cotas_so_estructo"):
            v = getattr(self, nome)
            linhas.append(f"{nome}: {'igual' if not v else v}")
        return "\n".join(linhas + [f"(informação) {i}" for i in self.informacao])


def _segmentos(msp, camadas, tipos=("LINE", "CIRCLE")):
    """Linhas e círculos (pernas e conectores em planta) das camadas, como elementos de `comparar_dxf`."""
    from estructo.desenho import comparar_dxf as cmp
    saida = []
    for e in msp:
        if e.dxf.layer in camadas and e.dxftype() in tipos:
            saida += cmp.elementos(e)
    return saida


def _croquis(msp, camadas) -> list:
    return [forma(list(e.get_points("xy")), bool(e.closed)) for e in msp
            if e.dxf.layer in camadas and e.dxftype() == "LWPOLYLINE"]


def _cotas(msp, camadas) -> list:
    """(valor, ponto 1, ponto 2) de cada cota (cm), pelas pontas medidas."""
    saida = []
    for e in msp.query("DIMENSION"):
        if e.dxf.layer in camadas:
            p, q = (e.dxf.defpoint2[0], e.dxf.defpoint2[1]), (e.dxf.defpoint3[0], e.dxf.defpoint3[1])
            saida.append((e.get_measurement(), p, q))
    return saida


def _mesma_cota(a, b, tol: float = TOL_CM) -> bool:
    (va, pa, qa), (vb, pb, qb) = a, b
    perto = lambda x, y: math.dist(x, y) <= tol                                     # noqa: E731
    return abs(va - vb) <= tol and ((perto(pa, pb) and perto(qa, qb)) or (perto(pa, qb) and perto(qa, pb)))


def _fmt_cota(c) -> str:
    v, p, q = c
    return f"{v:.1f} em ({p[0]:.1f}, {p[1]:.1f})-({q[0]:.1f}, {q[1]:.1f})"


def comparar_detalhe(app, nosso, camadas_app: dict, det, vao_max: float) -> Comparacao:
    """Camada C. `app`: DXF do CalcPunc; `nosso`: DXF do documento do Estructo (`dxf_documento.exportar`, cm);
    `camadas_app`: camada do app → camada do Estructo, para «ferro», «pilar» (pilar e aberturas: toda a geometria),
    «borda» (indicação da borda livre: a mesma reta, o comprimento acompanha o desenho), «textos» e «cotas» (listas);
    `det`: o detalhamento (larguras dos estribos e s0/sr das cotas)."""
    from estructo.desenho import comparar_dxf as cmp
    ma, mn = app.modelspace(), nosso.modelspace()
    ferro_app, ferro_nos = camadas_app["ferro"]
    juntar_tracos(ma, set(ferro_app), vao_max)
    juntar_tracos(mn, set(ferro_nos), vao_max)
    pil_app, pil_nos = camadas_app["pilar"]
    geo_ = lambda m, cs: [x for e in m if e.dxf.layer in cs and e.dxftype() != "HATCH"           # noqa: E731
                          for x in (cmp.elementos(e) or [])]
    seg_app = _segmentos(ma, set(ferro_app)) + geo_(ma, set(pil_app))
    seg_nos = _segmentos(mn, set(ferro_nos)) + geo_(mn, set(pil_nos))
    sa, sn = cmp.casar(seg_app, seg_nos, TOL_CM)
    bor_app, bor_nos = camadas_app.get("borda", ((), ()))
    retas = lambda m, cs: sorted((round(a, 4), round(o, 1)) for e in m.query("LINE") if e.dxf.layer in cs  # noqa: E731
                                 for a, o, _u in [_suporte(e.dxf.start, e.dxf.end)])
    r_app, r_nos = retas(ma, set(bor_app)), retas(mn, set(bor_nos))
    if r_app != r_nos:
        sa_borda = [f"borda livre na reta {r}" for r in r_app if r not in r_nos]
        sn_borda = [f"borda livre na reta {r}" for r in r_nos if r not in r_app]
    else:
        sa_borda = sn_borda = []
    cro_app, cro_nos = _croquis(ma, set(ferro_app)), _croquis(mn, set(ferro_nos))
    info = []
    # um croqui por posição no Estructo (Eng. Rodrigo, 22/11/2026): a mesma forma pode aparecer mais vezes no app;
    # o número de repetidos tem de ser o de chamadas que o Estructo juntou (conferido abaixo)
    livres, so_app, repetidos = list(range(len(cro_nos))), [], 0
    for f in cro_app:
        j = next((j for j in livres if mesma_forma(f, cro_nos[j])), None)
        if j is not None:
            livres.remove(j)
        elif any(mesma_forma(f, g) for g in cro_nos):
            repetidos += 1
        else:
            so_app.append(_fmt_forma(f))
    # o croqui do pente e do stud, que o app desenha na camada de textos, sai na camada de ferro no Estructo (o ferro
    # do croqui em azul, Eng. Rodrigo, 22/11/2026); o croqui do app que não aparecer no Estructo é acusado
    tx_app, tx_nos = camadas_app["textos"]
    cro_tx = _croquis(ma, set(tx_app))
    so_nos, no_texto = [], 0
    for j in livres:
        k = next((k for k, f in enumerate(cro_tx) if mesma_forma(f, cro_nos[j])), None)
        if k is None:
            so_nos.append(_fmt_forma(cro_nos[j]))
        else:
            cro_tx.pop(k)
            no_texto += 1
    so_app += [f"croqui na camada de textos do app: {_fmt_forma(f)}" for f in cro_tx]
    linhas_tx = _segmentos(ma, set(tx_app), ("LINE",))
    sobra_tx, _ = cmp.casar([seg_nos[j] for j in sn], linhas_tx, TOL_CM)
    if len(sobra_tx) < len(sn):
        no_texto += len(sn) - len(sobra_tx)
        sn = [sn[i] for i in sobra_tx]
    if no_texto:
        info.append(f"{no_texto} peça(s) do croqui do pente/stud passam da camada de textos do app para a de ferro")
    textos = lambda m, cs: [e.dxf.text for e in m.query("TEXT") if e.dxf.layer in cs]            # noqa: E731
    t_app, t_nos = textos(ma, set(tx_app)), textos(mn, set(tx_nos))
    ch_app, ch_nos = chamadas(t_app), chamadas(t_nos)
    dif_ch = [f"{k}: app {ch_app.get(k, 0)}, Estructo {ch_nos.get(k, 0)}" for k in sorted(set(ch_app) | set(ch_nos))
              if ch_app.get(k, 0) != ch_nos.get(k, 0)]
    n_ch = lambda ts: sum(1 for t in ts if RE_CHAMADA.match(normalizar(t)))                      # noqa: E731
    juntadas = n_ch(t_app) - n_ch(t_nos)
    if repetidos != juntadas:
        dif_ch.append(f"{repetidos} croqui(s) repetido(s) no app, mas {juntadas} chamada(s) juntada(s) no Estructo")
    elif repetidos:
        info.append(f"{repetidos} croqui(s) repetido(s) no app saem uma vez só no Estructo (um croqui por posição, "
                    "chamadas da mesma posição somadas)")
    # cotas pelo valor e pelas pontas (±0,1 cm); só sai a largura de um estribo fechado (fica no croqui) e só entra
    # cota de s0 ou sr encostada (pela ponta) numa cota que o app também tem: a cadeia da faixa continua
    cot_app, cot_nos = camadas_app["cotas"]
    ca, cn = _cotas(ma, set(cot_app)), _cotas(mn, set(cot_nos))
    livres_n = list(range(len(cn)))
    so_a = []
    for c in ca:
        j = next((j for j in livres_n if _mesma_cota(c, cn[j])), None)
        if j is None:
            so_a.append(c)
        else:
            livres_n.remove(j)
    # a cadeia da faixa de canto pode trocar de canto (a opção que desvia as chamadas dos textos escolhe outro canto):
    # aceita a cota do app espelhada em x, em y ou nas duas pelo centro do pilar, com o mesmo valor
    trocadas = 0
    for c in list(so_a):
        for sx, sy in ((-1, 1), (1, -1), (-1, -1)):
            esp = (c[0], (sx * c[1][0], sy * c[1][1]), (sx * c[2][0], sy * c[2][1]))
            j = next((j for j in livres_n if _mesma_cota(esp, cn[j])), None)
            if j is not None:
                livres_n.remove(j)
                so_a.remove(c)
                trocadas += 1
                break
    if trocadas:
        info.append(f"{trocadas} cota(s) da faixa de canto em outro canto, simétrico (desvio dos textos)")
    larguras = [] if det is None else [p.segmentos[0] for p in det.posicoes if p.forma == "fechado"]
    so_cota_app = [_fmt_cota(c) for c in so_a if not any(abs(c[0] - w) <= TOL_CM for w in larguras)]
    tiradas = [c for c in so_a if any(abs(c[0] - w) <= TOL_CM for w in larguras)]
    if tiradas:
        info.append(f"{len(tiradas)} cota(s) da largura do estribo em planta fora (ficam no croqui)")
    passos = [] if det is None else [det.so, det.sr]
    extras = [cn[j] for j in livres_n]
    cadeia = [cn[j] for j in range(len(cn)) if j not in livres_n]
    aceitas, mudou = [], True
    while mudou:                          # a cadeia cresce a partir das cotas que o app tem
        mudou = False
        for c in list(extras):
            encosta = any(math.dist(x, y) <= TOL_CM for x in c[1:] for d in cadeia for y in d[1:])
            if encosta and any(abs(c[0] - s) <= TOL_CM for s in passos):
                extras.remove(c)
                cadeia.append(c)
                aceitas.append(c)
                mudou = True
    so_cota_nos = [_fmt_cota(c) for c in extras]
    if aceitas:
        info.append(f"{len(aceitas)} cota(s) de espaçamento a mais, continuando as cadeias das faixas")
    return Comparacao([cmp._fmt(seg_app[i]) for i in sa] + sa_borda, [cmp._fmt(seg_nos[j]) for j in sn] + sn_borda,
                      so_app, so_nos, dif_ch,
                      so_cota_app, so_cota_nos, info)
