"""Gera a imagem da tela de carregamento (splash) do Estructo.

Arte original, feita por código: um edifício de concreto armado em perspectiva; à esquerda do
plano de corte, o concreto; à direita, o mesmo edifício como modelo de análise, deformado
(deformada exagerada) e colorido por um mapa de deslocamentos. Os deslocamentos são
ilustrativos (campo analítico suave), não resultado de cálculo.

Uso (ferramenta de desenvolvimento, fora do aplicativo):
    python tools/splash/gerar_splash.py            # grava estructo_ui/tema/splash.png e a prévia

Precisa de vtk (já é dependência) e Pillow (requirements-dev.txt).
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import vtk
from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray, vtk_to_numpy
from PIL import Image, ImageDraw, ImageFilter, ImageFont

RAIZ = Path(__file__).resolve().parents[2]
SAIDA_APP = RAIZ / "estructo_ui" / "tema" / "splash.png"
SAIDA_PREVIA = RAIZ / "docs" / "capturas" / "splash-previa.png"

L, A = 1920, 1080          # tamanho final
SS = 2                     # superamostragem do 3D

# ---------------------------------------------------------------- geometria do edifício
XS = [0.0, 5.0, 10.0, 15.0]          # eixos A, B, C, D
YS = [0.0, 4.5, 9.0]                 # eixos 1, 2, 3
PE = 3.0
NPAV = 5
H = PE * NPAV
XC = 6.2                             # plano de corte
PIL_ = 0.42                          # lado do pilar
VB, VH = 0.24, 0.58                  # viga
LJ = 0.14                            # laje

CONCRETO = (0.80, 0.81, 0.82)
FUNDO_CLARO = (0xEE, 0xF2, 0xF7)


def malha_caixa(x0, x1, y0, y1, z0, z1, passo=0.25):
    """Caixa subdividida (quads), para a deformada ficar suave."""
    pts, quads = [], []

    def face(origem, u, v, nu, nv):
        base = len(pts)
        for j in range(nv + 1):
            for i in range(nu + 1):
                pts.append(origem + u * (i / nu) + v * (j / nv))
        for j in range(nv):
            for i in range(nu):
                a = base + j * (nu + 1) + i
                quads.append((a, a + 1, a + nu + 2, a + nu + 1))

    dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
    n = lambda d: max(1, int(math.ceil(d / passo)))
    o = np.array
    X, Y, Z = o([dx, 0, 0]), o([0, dy, 0]), o([0, 0, dz])
    face(o([x0, y0, z0]), Y, X, n(dy), n(dx))          # base (normal -z)
    face(o([x0, y0, z1]), X, Y, n(dx), n(dy))          # topo
    face(o([x0, y0, z0]), X, Z, n(dx), n(dz))          # y0
    face(o([x0, y1, z0]), Z, X, n(dz), n(dx))          # y1
    face(o([x0, y0, z0]), Z, Y, n(dz), n(dy))          # x0
    face(o([x1, y0, z0]), Y, Z, n(dy), n(dz))          # x1
    return np.array(pts, float), np.array(quads, np.int64)


def suave(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def deslocamento(p, tipo, info):
    """Campo ilustrativo: balanço lateral crescente com a altura (+ torção leve) e flechas."""
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    rampa = suave((x - XC) / 3.0)
    zr = np.clip(z / H, 0, 1)
    uy = -0.95 * zr ** 1.25 * rampa * (0.75 + 0.25 * x / XS[-1])
    ux = 0.18 * zr ** 1.25 * rampa
    w = np.zeros_like(x)
    ax_, ay_ = 0.22, 0.17
    if tipo == "viga_x":
        xa, xb = info
        w = -ax_ * np.sin(np.pi * np.clip((x - xa) / (xb - xa), 0, 1))
    elif tipo == "viga_y":
        ya, yb = info
        w = -ay_ * np.sin(np.pi * np.clip((y - ya) / (yb - ya), 0, 1))
    elif tipo == "laje":
        xa, xb, ya, yb = info
        s = np.clip((x - xa) / (xb - xa), 0, 1)
        t = np.clip((y - ya) / (yb - ya), 0, 1)
        w = -(ax_ * np.sin(np.pi * s) + ay_ * np.sin(np.pi * t)
              + 0.22 * np.sin(np.pi * s) * np.sin(np.pi * t))
    w = w * rampa
    return np.column_stack([ux, uy, w])


def elementos():
    """(tipo, info, caixa) de pilares, vigas, lajes e sapatas."""
    el = []
    m = PIL_ / 2
    for x in XS:
        for y in YS:
            el.append(("sapata", None, (x - 0.55, x + 0.55, y - 0.55, y + 0.55, -0.45, 0.0)))
            el.append(("pilar", None, (x - m, x + m, y - m, y + m, 0.0, H)))
    for k in range(1, NPAV + 1):
        z = k * PE
        for y in YS:
            for xa, xb in zip(XS, XS[1:]):
                el.append(("viga_x", (xa, xb), (xa + m, xb - m, y - VB / 2, y + VB / 2, z - VH, z)))
        for x in XS:
            for ya, yb in zip(YS, YS[1:]):
                el.append(("viga_y", (ya, yb), (x - VB / 2, x + VB / 2, ya + m, yb - m, z - VH, z)))
        for xa, xb in zip(XS, XS[1:]):
            for ya, yb in zip(YS, YS[1:]):
                el.append(("laje", (xa, xb, ya, yb), (xa, xb, ya, yb, z - LJ, z - 0.002)))
    return el


def dividir_no_corte(caixa):
    x0, x1, *resto = caixa
    if x1 <= XC:
        return [caixa], []
    if x0 >= XC:
        return [], [caixa]
    return [(x0, XC, *resto)], [(XC, x1, *resto)]


def poly(pts, quads, escalar=None):
    pd = vtk.vtkPolyData()
    vp = vtk.vtkPoints()
    vp.SetData(numpy_to_vtk(np.ascontiguousarray(pts), deep=True))
    pd.SetPoints(vp)
    cel = np.hstack([np.full((len(quads), 1), 4, np.int64), quads]).ravel()
    ca = vtk.vtkCellArray()
    ca.SetCells(len(quads), numpy_to_vtkIdTypeArray(cel, deep=True))
    pd.SetPolys(ca)
    if escalar is not None:
        arr = numpy_to_vtk(np.ascontiguousarray(escalar), deep=True)
        arr.SetName("u")
        pd.GetPointData().SetScalars(arr)
    return pd


def unir(lista):
    ap = vtk.vtkAppendPolyData()
    for pd in lista:
        ap.AddInputData(pd)
    lim = vtk.vtkCleanPolyData()
    lim.SetInputConnection(ap.GetOutputPort())
    nor = vtk.vtkPolyDataNormals()
    nor.SetInputConnection(lim.GetOutputPort())
    nor.SetFeatureAngle(35)
    nor.SplittingOn()
    nor.ConsistencyOn()
    nor.Update()
    return nor.GetOutput()


def tabela_cores():
    """Mapa arco-íris de pós-processamento (azul → ciano → verde → amarelo → vermelho)."""
    paradas = [(0.00, (0.10, 0.20, 0.62)), (0.18, (0.10, 0.45, 0.90)), (0.36, (0.05, 0.75, 0.85)),
               (0.52, (0.20, 0.82, 0.45)), (0.68, (0.75, 0.88, 0.20)), (0.84, (0.98, 0.66, 0.12)),
               (1.00, (0.86, 0.20, 0.14))]
    lut = vtk.vtkLookupTable()
    lut.SetNumberOfTableValues(256)
    for i in range(256):
        t = i / 255
        for (t0, c0), (t1, c1) in zip(paradas, paradas[1:]):
            if t0 <= t <= t1:
                f = (t - t0) / (t1 - t0)
                c = [a + (b - a) * f for a, b in zip(c0, c1)]
                break
        lut.SetTableValue(i, *c, 1.0)
    lut.Build()
    return lut, paradas


def montar_cena():
    cinza, analise = [], []
    for tipo, info, caixa in elementos():
        esq, dir_ = dividir_no_corte(caixa)
        for c in esq:
            pts, q = malha_caixa(*c, passo=0.5)
            cinza.append(poly(pts, q))
        for c in dir_:
            pts, q = malha_caixa(*c, passo=0.18)
            d = deslocamento(pts, tipo, info)
            analise.append((pts + d, q, np.linalg.norm(d, axis=1)))
    umax = max(u.max() for *_, u in analise)
    pd_an = unir([poly(p, q, u / umax) for p, q, u in analise])
    return unir(cinza), pd_an, umax, malha_elementos_finitos()


def malha_elementos_finitos(passo=0.75):
    """Linhas da malha de elementos finitos sobre as lajes deformadas (lado da análise)."""
    pts, lin = [], []
    for tipo, info, caixa in elementos():
        if tipo != "laje":
            continue
        _, dir_ = dividir_no_corte(caixa)
        for x0, x1, y0, y1, _z0, z1 in dir_:
            z = z1 + 0.012
            xs = np.arange(x0, x1 + 1e-6, passo)
            ys = np.arange(y0, y1 + 1e-6, passo)
            fx = np.linspace(x0, x1, 60)
            fy = np.linspace(y0, y1, 60)
            curvas = [np.column_stack([np.full(60, x), fy, np.full(60, z)]) for x in xs]
            curvas += [np.column_stack([fx, np.full(60, y), np.full(60, z)]) for y in ys]
            for c in curvas:
                c = c + deslocamento(c, tipo, info)
                base = len(pts)
                pts.extend(c)
                lin.extend((base + i, base + i + 1) for i in range(len(c) - 1))
    pd = vtk.vtkPolyData()
    vp = vtk.vtkPoints()
    vp.SetData(numpy_to_vtk(np.ascontiguousarray(np.array(pts)), deep=True))
    pd.SetPoints(vp)
    cel = np.hstack([np.full((len(lin), 1), 2, np.int64), np.array(lin, np.int64)]).ravel()
    ca = vtk.vtkCellArray()
    ca.SetCells(len(lin), numpy_to_vtkIdTypeArray(cel, deep=True))
    pd.SetLines(ca)
    return pd


def eixos_analiticos():
    """Barras do modelo analítico indeformado (linhas finas), lado direito do corte."""
    pts, lin = [], []

    def seg(a, b):
        pts.extend([a, b])
        lin.append((len(pts) - 2, len(pts) - 1))

    for x in XS:
        if x < XC:
            continue
        for y in YS:
            seg((x, y, 0), (x, y, H))
    for k in range(1, NPAV + 1):
        z = k * PE - VH / 2
        for y in YS:
            seg((XC, y, z), (XS[-1], y, z))
        for x in XS:
            if x >= XC:
                seg((x, YS[0], z), (x, YS[-1], z))
    pd = vtk.vtkPolyData()
    vp = vtk.vtkPoints()
    for p in pts:
        vp.InsertNextPoint(*p)
    ca = vtk.vtkCellArray()
    for a, b in lin:
        ca.InsertNextCell(2)
        ca.InsertCellPoint(a)
        ca.InsertCellPoint(b)
    pd.SetPoints(vp)
    pd.SetLines(ca)
    return pd


def ator(pd, cor=None, lut=None, opacidade=1.0):
    m = vtk.vtkPolyDataMapper()
    m.SetInputData(pd)
    a = vtk.vtkActor()
    a.SetMapper(m)
    pr = a.GetProperty()
    if lut is not None:
        m.SetLookupTable(lut)
        m.SetScalarRange(0, 1)
        m.ScalarVisibilityOn()
        m.SetInterpolateScalarsBeforeMapping(True)
        pr.SetAmbient(0.28)
        pr.SetDiffuse(0.78)
        pr.SetSpecular(0.35)
        pr.SetSpecularPower(40)
    else:
        m.ScalarVisibilityOff()
        pr.SetColor(*cor)
        pr.SetAmbient(0.30)
        pr.SetDiffuse(0.75)
        pr.SetSpecular(0.08)
    pr.SetOpacity(opacidade)
    pr.SetInterpolationToPhong()
    return a


def plano_corte():
    p = vtk.vtkPlaneSource()
    p.SetOrigin(XC, -1.6, -0.45)
    p.SetPoint1(XC, YS[-1] + 1.6, -0.45)
    p.SetPoint2(XC, -1.6, H + 1.3)
    p.Update()
    return p.GetOutput()


def renderizar():
    cinza, an, umax, malha = montar_cena()
    lut, paradas = tabela_cores()
    ren = vtk.vtkRenderer()
    ren.SetBackground(1, 1, 1)
    ren.SetBackgroundAlpha(0.0)
    ren.AddActor(ator(cinza, CONCRETO))
    ren.AddActor(ator(an, lut=lut))
    am = ator(malha, (0.06, 0.12, 0.22), opacidade=0.22)
    am.GetProperty().SetLineWidth(1.0 * SS)
    am.GetProperty().SetLighting(False)
    ren.AddActor(am)
    lin = ator(eixos_analiticos(), (0.30, 0.36, 0.45), opacidade=0.55)
    lin.GetProperty().SetLineWidth(1.6 * SS)
    lin.GetProperty().SetLighting(False)
    ren.AddActor(lin)
    pc = ator(plano_corte(), (0.04, 0.78, 0.69), opacidade=0.10)
    pc.GetProperty().SetLighting(False)
    ren.AddActor(pc)
    borda = vtk.vtkFeatureEdges()
    borda.SetInputData(plano_corte())
    borda.BoundaryEdgesOn()
    borda.Update()
    be = ator(borda.GetOutput(), (0.03, 0.58, 0.52), opacidade=0.9)
    be.GetProperty().SetLineWidth(2.2 * SS)
    be.GetProperty().SetLighting(False)
    ren.AddActor(be)

    luz = vtk.vtkLightKit()
    luz.SetKeyLightIntensity(0.85)
    luz.SetKeyLightElevation(55)
    luz.SetKeyLightAzimuth(-20)
    luz.SetKeyToFillRatio(3.5)
    luz.SetKeyToHeadRatio(4.0)
    luz.AddLightsToRenderer(ren)

    cam = ren.GetActiveCamera()
    alvo = np.array([7.0, 4.5, 6.4])
    cam.SetFocalPoint(*alvo)
    cam.SetPosition(*(alvo + np.array([-27.0, -33.0, 17.0])))
    cam.SetViewUp(0, 0, 1)
    cam.SetViewAngle(33)

    rw = vtk.vtkRenderWindow()
    rw.SetOffScreenRendering(1)
    rw.SetAlphaBitPlanes(1)
    rw.SetMultiSamples(0)
    rw.AddRenderer(ren)
    LW, AW = int(L * 0.66) * SS, A * SS
    rw.SetSize(LW, AW)
    # Sombreamento de oclusão ambiente: contato mais realista nos encontros
    try:
        basic = vtk.vtkRenderStepsPass()
        ssao = vtk.vtkSSAOPass()
        ssao.SetRadius(0.6)
        ssao.SetKernelSize(128)
        ssao.SetBias(0.01)
        ssao.BlurOn()
        ssao.SetDelegatePass(basic)
        ren.SetPass(ssao)
    except AttributeError:
        pass
    rw.Render()

    w2i = vtk.vtkWindowToImageFilter()
    w2i.SetInput(rw)
    w2i.SetInputBufferTypeToRGBA()
    w2i.ReadFrontBufferOff()
    w2i.Update()
    img = w2i.GetOutput()
    nx, ny, _ = img.GetDimensions()
    assert (nx, ny) == (LW, AW), f"janela de renderização {nx}x{ny} menor que {LW}x{AW}"
    arr = vtk_to_numpy(img.GetPointData().GetScalars()).reshape(ny, nx, 4)[::-1]

    mat = cam.GetCompositeProjectionTransformMatrix(LW / AW, -1, 1)
    M = np.array([[mat.GetElement(i, j) for j in range(4)] for i in range(4)])

    def projetar(p):
        x, y, _, w = M @ np.array([*p, 1.0])
        return (x / w + 1) / 2 * LW / SS, (1 - (y / w + 1) / 2) * AW / SS

    return Image.fromarray(arr.copy(), "RGBA"), projetar, umax, paradas, (LW // SS, AW // SS)


# ---------------------------------------------------------------- composição 2D
def fonte(peso, tam):
    nomes = {"bold": "Inter-Bold.otf", "semi": "Inter-SemiBold.otf", "reg": "Inter-Regular.otf",
             "med": "Inter-Medium.otf", "light": "Inter-Light.otf"}
    for base in ("/usr/share/fonts/opentype/inter/", "C:/Windows/Fonts/"):
        p = Path(base) / nomes[peso]
        if p.exists():
            return ImageFont.truetype(str(p), tam)
    return ImageFont.load_default(tam)


def hexa(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


def tracejado(d, a, b, cor, larg, traco=10, vazio=7):
    (x0, y0), (x1, y1) = a, b
    comp = math.hypot(x1 - x0, y1 - y0)
    if comp == 0:
        return
    ux, uy = (x1 - x0) / comp, (y1 - y0) / comp
    s = 0.0
    while s < comp:
        e = min(comp, s + traco)
        d.line([(x0 + ux * s, y0 + uy * s), (x0 + ux * e, y0 + uy * e)], fill=cor, width=larg)
        s += traco + vazio


def compor(arte, projetar, umax, paradas, tam_arte, com_status=True):
    K = 2                                    # desenha 2D em 2x e reduz (antisserrilhado)
    W, Hh = L * K, A * K
    tela = Image.new("RGBA", (W, Hh), FUNDO_CLARO + (255,))
    d = ImageDraw.Draw(tela)

    # fundo claro com leve degradê e quadriculado técnico
    for yy in range(Hh):
        f = yy / Hh
        c = tuple(int(a + (b - a) * f) for a, b in zip((0xF4, 0xF7, 0xFA), (0xE3, 0xE9, 0xF0)))
        d.line([(0, yy), (W, yy)], fill=c + (255,))
    for gx in range(0, W, 48 * K):
        d.line([(gx, 0), (gx, Hh)], fill=(0x12, 0x2E, 0x4E, 9), width=1)
    for gy in range(0, Hh, 48 * K):
        d.line([(0, gy), (W, gy)], fill=(0x12, 0x2E, 0x4E, 9), width=1)

    ox = W - tam_arte[0] * K + 10 * K        # deslocamento da arte 3D na tela
    oy = -20 * K

    def P(p):
        x, y = projetar(p)
        return ox + x * K, oy + y * K

    # eixos de projeto no chão (tracejados) com bolhas
    zc = -0.45
    cinza_eixo = (0x6B, 0x78, 0x8A, 200)
    ext = 3.2
    for x, nome in zip(XS, "ABCD"):
        a, b = P((x, YS[0] - ext, zc)), P((x, YS[-1] + 1.6, zc))
        tracejado(d, a, b, cinza_eixo, 2 * K // 2 + 1, 14 * K, 8 * K)
        bolha(d, P((x, YS[0] - ext - 0.9, zc)), nome, K)
    for y, nome in zip(YS, "123"):
        a, b = P((XS[0] - ext, y, zc)), P((XS[-1] + 1.8, y, zc))
        tracejado(d, a, b, cinza_eixo, 2 * K // 2 + 1, 14 * K, 8 * K)
        bolha(d, P((XS[0] - ext - 0.9, y, zc)), nome, K)

    # sombra de contato suave sob o edifício
    sombra = Image.new("L", (W, Hh), 0)
    ds = ImageDraw.Draw(sombra)
    cantos = [P((XS[0] - 0.8, YS[0] - 0.8, zc)), P((XS[-1] + 0.8, YS[0] - 0.8, zc)),
              P((XS[-1] + 2.2, YS[-1] + 1.5, zc)), P((XS[0] - 0.8, YS[-1] + 0.8, zc))]
    ds.polygon(cantos, fill=70)
    sombra = sombra.filter(ImageFilter.GaussianBlur(26 * K))
    tela.paste((0x12, 0x2E, 0x4E, 255), (0, 0), sombra)

    arte2 = arte.resize((tam_arte[0] * K, tam_arte[1] * K), Image.LANCZOS)
    tela.alpha_composite(arte2, (ox, oy))
    d = ImageDraw.Draw(tela)

    # legenda do mapa de cores (canto inferior direito)
    lx, ly, lw, lh = W - 300 * K, Hh - 118 * K, 240 * K, 12 * K
    d.text((lx, ly - 30 * K), "Deslocamentos (deformada exagerada)", font=fonte("med", 13 * K),
           fill=(0x33, 0x40, 0x52, 255))
    for i in range(lw):
        t = i / (lw - 1)
        for (t0, c0), (t1, c1) in zip(paradas, paradas[1:]):
            if t0 <= t <= t1:
                f = (t - t0) / (t1 - t0)
                c = tuple(int(255 * (a + (b - a) * f)) for a, b in zip(c0, c1))
                break
        d.line([(lx + i, ly), (lx + i, ly + lh)], fill=c + (255,))
    d.rectangle([lx, ly, lx + lw, ly + lh], outline=(0x33, 0x40, 0x52, 120), width=1 * K)
    fpeq = fonte("reg", 12 * K)
    for t, rot in ((0, "mín"), (0.5, ""), (1, "máx")):
        xx = lx + t * lw
        d.line([(xx, ly + lh), (xx, ly + lh + 5 * K)], fill=(0x33, 0x40, 0x52, 200), width=K)
        if rot:
            tw = d.textlength(rot, font=fpeq)
            d.text((xx - tw / 2, ly + lh + 8 * K), rot, font=fpeq, fill=(0x5B, 0x65, 0x74, 255))

    # painel marinho em diagonal
    painel = Image.new("RGBA", (W, Hh), (0, 0, 0, 0))
    dp = ImageDraw.Draw(painel)
    topo, base = int(W * 0.455), int(W * 0.345)
    for yy in range(Hh):
        f = yy / Hh
        c = tuple(int(a + (b - a) * f) for a, b in zip(hexa("#16365B"), hexa("#0C2240")))
        xr = topo + (base - topo) * f
        dp.line([(0, yy), (xr, yy)], fill=c + (255,))
    # filete petróleo na diagonal
    dp.line([(topo, 0), (base, Hh)], fill=hexa("#0BC8AF") + (255,), width=3 * K)
    tela.alpha_composite(painel)
    d = ImageDraw.Draw(tela)


    # logotipo: três lâminas isométricas (pavimentos), a de cima em petróleo
    lx0, ly0 = 132 * K, 300 * K
    logo(d, lx0, ly0, K)
    d.text((132 * K, 452 * K), "ESTRUCTO", font=fonte("bold", 104 * K), fill=(255, 255, 255, 255))
    d.text((136 * K, 580 * K), "Engenharia estrutural", font=fonte("reg", 44 * K),
           fill=(0xC9, 0xD3, 0xE0, 255))
    d.text((136 * K, 646 * K), "Análise · Dimensionamento · Detalhamento", font=fonte("reg", 22 * K),
           fill=(0x8F, 0xA3, 0xBC, 255))

    if com_status:
        d.text((136 * K, 880 * K), "Iniciando o Estructo…", font=fonte("med", 26 * K),
               fill=(255, 255, 255, 255))
        bx, by, bw, bh = 136 * K, 928 * K, 470 * K, 8 * K
        d.rounded_rectangle([bx, by, bx + bw, by + bh], radius=bh // 2, fill=(0x5E, 0x72, 0x8C, 255))
        d.rounded_rectangle([bx, by, bx + int(bw * 0.62), by + bh], radius=bh // 2,
                            fill=hexa("#0BC8AF") + (255,))

    return tela.resize((L, A), Image.LANCZOS).convert("RGB")


def bolha(d, c, nome, K):
    r = 17 * K
    x, y = c
    d.ellipse([x - r, y - r, x + r, y + r], fill=(0xF7, 0xF9, 0xFB, 255),
              outline=(0x5B, 0x65, 0x74, 255), width=2 * K)
    f = fonte("med", 17 * K)
    tw = d.textlength(nome, font=f)
    d.text((x - tw / 2, y - 11 * K), nome, font=f, fill=(0x33, 0x40, 0x52, 255))


def logo(d, x0, y0, K):
    """Três lâminas em perspectiva isométrica (pavimentos empilhados)."""
    w, h, esp, gap = 62 * K, 36 * K, 14 * K, 24 * K

    def lamina(yt, topo_cor, lado_e, lado_d):
        cx = x0 + w
        top = [(cx, yt), (cx + w, yt + h / 2), (cx, yt + h), (cx - w, yt + h / 2)]
        esq = [(cx - w, yt + h / 2), (cx, yt + h), (cx, yt + h + esp), (cx - w, yt + h / 2 + esp)]
        dir_ = [(cx, yt + h), (cx + w, yt + h / 2), (cx + w, yt + h / 2 + esp), (cx, yt + h + esp)]
        d.polygon(esq, fill=lado_e)
        d.polygon(dir_, fill=lado_d)
        d.polygon(top, fill=topo_cor)

    branco = ((0xFF, 0xFF, 0xFF, 255), (0xC9, 0xD3, 0xE0, 255), (0xA9, 0xB7, 0xC9, 255))
    lamina(y0 + 2 * gap, *branco)
    lamina(y0 + gap, *branco)
    lamina(y0, hexa("#1FB5A3") + (255,), hexa("#12857A") + (255,), hexa("#0D6B62") + (255,))


def main():
    arte, projetar, umax, paradas, tam = renderizar()
    SAIDA_APP.parent.mkdir(parents=True, exist_ok=True)
    SAIDA_PREVIA.parent.mkdir(parents=True, exist_ok=True)
    compor(arte, projetar, umax, paradas, tam, com_status=False).save(SAIDA_APP, optimize=True)
    compor(arte, projetar, umax, paradas, tam, com_status=True).save(SAIDA_PREVIA, optimize=True)
    print(SAIDA_APP, SAIDA_PREVIA)


if __name__ == "__main__":
    main()
