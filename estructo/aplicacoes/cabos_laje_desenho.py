"""LP.6: planta de cabos das lajes protendidas do pavimento (detalhe da prancha, como o L_3_7 do TQS). Sem Qt.

Composição (exemplo `REF-TQS/DXF EXEMPLOS/L_3_7_Armacao_Protendida.DXF` do TQS e tabela `L_3_8`, fora do repositório;
resumo em `docs/desenho/LAJES-REFERENCIA.md`), com as regras já firmadas no Estructo:
- a forma do pavimento ao fundo, a mesma da planta das armaduras de lajes (`laje_desenho._forma`: vigas, pilares, títulos
  e nome e espessura das lajes);
- os cabos como no editor (regras do Eng. Rodrigo de 06/12/2026, `lajes.cabos_planta`): cordoalhas abertas e
  tracejadas perto das ancoragens, placa e cunha por cordoalha na ativa (até 4; acima, uma flecha com «nC»), placa na
  passiva, caixa da intermediária; no nível dos ferros (camada FERRO, cor 160, 0,4 mm na plotagem);
- o número do feixe (o número da RPU) no meio do cabo; com os cabos apertados no papel, só no do meio;
- o contorno de cada RPU e o rótulo dela, «RPU: 5» e «(4x2 cord., Pinf/S=2.41 MPa)», como o TQS;
- as cotas de altura do eixo do cabo acima do fundo da laje (`lajes.cotas_cabos`): no perfil de cada RPU, nos
  cruzamentos (critério «lajes_prot_cotas_cruzamentos» ou o «Cotar cruzamentos do cabo») e nas linhas adicionais de
  cotagem, com um ponto no cabo e o texto paralelo a ele, afastado das linhas (regra geral de 22/11/2026);
- título «<pavimento> - Cabos de protensão» com 4 mm (regra de 27/11/2026) e «(ESCALA 1:50)» logo abaixo;
- a tabela de protensão e o resumo só na prancha (`desenho.relacao_prancha`), pelas linhas gravadas em
  `aplicacao["protensao"]["tabela"]` (`protensao.tabela.linhas_dos_cabos_de_laje`), com os nomes dos cabos pelo número
  da RPU (não renumerados na folha).

Coordenadas do documento: as do modelo (m), em 1:E.
"""
from __future__ import annotations

import math

from estructo.aplicacoes import laje_desenho as ld
from estructo.desenho import documento as dd
from estructo.desenho.cotas import largura_do_texto_mm
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.desenho.titulos import TITULO_DETALHE_MM
from estructo.lajes import cabos_planta as cp
from estructo.lajes import cotas_cabos as cc
from estructo.modelo import protensao_lajes as pl

TIPO = "cabos_laje"
TIPO_DOCUMENTO = "armadura_laje"
# os nomes decidem a camada do escritório (`saida_folha.categoria_do_nivel`): «armadura» = FERRO (cor 160, 0,4 mm), o
# resto em TEXTARM (textos e cotas 0,2 mm, estilo de plotagem de 06/12/2026)
N_CABOS, N_COTAS, N_RPU, N_LINHAS, N_NUMEROS = 226, 227, 228, 229, 230
NIVEIS_CABOS = ((N_CABOS, "Protensão: armadura ativa (cabos das lajes)"),
                (N_COTAS, "Protensão: cotas de altura dos cabos"),
                (N_RPU, "Protensão: RPUs (contorno e rótulo)"),
                (N_LINHAS, "Protensão: linhas adicionais de cotagem"),
                (N_NUMEROS, "Protensão: número dos cabos"))
COTA_MM = 2.0                  # altura dos textos das cotas de altura (como DIM_MM das lajes)
NUMERO_MM = 2.0                # número do feixe
RPU_MM = 2.0                   # rótulo da RPU (L_3_7: 9,62 cm a 1:50 ≈ 1,9 mm)
AFASTA_MM = 1.5                # texto à linha (AFASTAMENTO_TEXTO_LAJE_MM, regra de 22/11/2026)
RAIO_PONTO_MM = 0.4            # ponto da cota sobre o cabo (o DOT2 do TQS)
TITULO = "Cabos de protensão"


# --- caixas de texto e colisões (mm de papel × escala = m) -----------------------------------------------------------
def _legivel(angulo: float) -> float:
    """O ângulo do texto lido da esquerda para a direita ou de baixo para cima: (−90°, 90°]."""
    a = (angulo + 180.0) % 360.0 - 180.0
    if a > 90.0 + 1e-9:
        a -= 180.0
    elif a <= -90.0 + 1e-9:
        a += 180.0
    return a


def _retangulo(base, largura, altura, angulo):
    """Os 4 cantos (m) do texto inserido pelo canto de baixo à esquerda `base`."""
    c, s = math.cos(math.radians(angulo)), math.sin(math.radians(angulo))
    return [(base[0] + u * c - v * s, base[1] + u * s + v * c)
            for u, v in ((0.0, 0.0), (largura, 0.0), (largura, altura), (0.0, altura))]


def _segmento_no_retangulo(a, b, ret, folga: float) -> bool:
    """O segmento ab chega a menos de `folga` do retângulo girado `ret` (Liang–Barsky no sistema do texto)."""
    o, p1, _p2, p3 = ret
    ux, uy = p1[0] - o[0], p1[1] - o[1]
    vx, vy = p3[0] - o[0], p3[1] - o[1]
    lu, lv = math.hypot(ux, uy), math.hypot(vx, vy)
    if lu < 1e-12 or lv < 1e-12:
        return False
    ux, uy, vx, vy = ux / lu, uy / lu, vx / lv, vy / lv

    def loc(p):
        return ((p[0] - o[0]) * ux + (p[1] - o[1]) * uy, (p[0] - o[0]) * vx + (p[1] - o[1]) * vy)
    (x0, y0), (x1, y1) = loc(a), loc(b)
    t0, t1 = 0.0, 1.0
    dx, dy = x1 - x0, y1 - y0
    for p, q in ((-dx, x0 + folga), (dx, lu + folga - x0), (-dy, y0 + folga), (dy, lv + folga - y0)):
        if abs(p) < 1e-15:
            if q < 0:
                return False
        else:
            r = q / p
            if p < 0:
                t0 = max(t0, r)
            else:
                t1 = min(t1, r)
            if t0 > t1:
                return False
    return True


def _retangulos_se_tocam(r1, r2, folga: float) -> bool:
    """Separação por eixos (SAT) dos dois retângulos girados, com folga."""
    for ret in (r1, r2):
        for k in range(2):
            a, b = ret[k], ret[k + 1]
            ex, ey = b[0] - a[0], b[1] - a[1]
            n = math.hypot(ex, ey)
            if n < 1e-12:
                continue
            ax, ay = -ey / n, ex / n
            p1 = [q[0] * ax + q[1] * ay for q in r1]
            p2 = [q[0] * ax + q[1] * ay for q in r2]
            if max(p1) + folga < min(p2) or max(p2) + folga < min(p1):
                return False
    return True


class _Colocador:
    """Escolhe o lugar dos textos: nada sobre as linhas dos cabos nem sobre outro texto (lição 43 do HANDOFF: «sem
    sobreposições» se prova com teste, `colisoes`)."""

    PESO_FUNDO = 1                          # tocar a forma do fundo pesa pouco; cabo ou outro texto da planta, muito
    PESO = 20

    def __init__(self, segmentos, mm: float):
        self.segmentos = segmentos            # [(a, b)] linhas que os textos não podem tocar (cabos, linhas de cota)
        self.textos: list = []                # retângulos já colocados
        self.fundo_segmentos: list = []       # a forma do fundo (vigas, pilares) e os textos dela
        self.fundo_textos: list = []
        self.mm = mm

    FOLGA_ENTRE_TEXTOS_MM = 1.5             # «1» ao lado de «4.3» não pode ler «14.3»

    def livre(self, ret, folga_mm: float = 0.5) -> int:
        f = folga_mm * self.mm
        ft = self.FOLGA_ENTRE_TEXTOS_MM * self.mm
        return (self.PESO * (sum(1 for r in self.textos if _retangulos_se_tocam(ret, r, ft))
                             + sum(1 for a, b in self.segmentos if _segmento_no_retangulo(a, b, ret, f)))
                + self.PESO_FUNDO * (sum(1 for r in self.fundo_textos if _retangulos_se_tocam(ret, r, f))
                                     + sum(1 for a, b in self.fundo_segmentos if _segmento_no_retangulo(a, b, ret, 0.0))))

    def colocar(self, candidatos) -> tuple:
        """O primeiro candidato (base, largura, altura, ângulo) sem choque; sem nenhum livre, o de menos choques."""
        melhor, n_melhor = None, math.inf
        for cand in candidatos:
            ret = _retangulo(*cand)
            n = self.livre(ret)
            if n < n_melhor:
                melhor, n_melhor = cand, n
                if n == 0:
                    break
        self.textos.append(_retangulo(*melhor))
        return melhor


def _candidatos_ao_longo(ponto, angulo, texto, altura_mm, mm, lados=(1, -1), deslocamentos=(0.0, 1.0, -1.0, 2.0, -2.0, 3.0, -3.0, 4.0, -4.0, 5.0, -5.0, 6.0, -6.0),
                        largura: float | None = None, altura: float | None = None):
    """Lugares do texto paralelo à linha que passa em `ponto` com `angulo`: centrado no ponto, de um lado ou do outro
    (afastado AFASTA_MM), e deslocado ao longo dela de meio texto em meio texto. `largura`/`altura` (m): a caixa de um
    bloco de linhas no lugar da do texto."""
    a = _legivel(angulo)
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    w = largura_do_texto_mm(texto, altura_mm, romans=True) * mm if largura is None else largura
    h = altura_mm * mm if altura is None else altura
    saida = []
    for d in deslocamentos:
        for lado in lados:
            v = AFASTA_MM * mm if lado > 0 else -(AFASTA_MM * mm + h)
            u = -w / 2.0 + d * (w / 2.0 + AFASTA_MM * mm)
            saida.append(((ponto[0] + u * c - v * s, ponto[1] + u * s + v * c), w, h, a))
    return saida


# --- documento -------------------------------------------------------------------------------------------------------
def _rotulo_da_rpu(rpu, info: dict | None) -> list[str]:
    """«RPU: 5» e «(4x2 cord., Pinf/S=2.41 MPa)» (L_3_7 do TQS); sem a elevação, só os cabos."""
    n = int(info["n"]) if info else int(rpu.numero_cabos)
    linha2 = f"({n}x{int(rpu.cordoalhas_por_cabo)} cord."
    if info and info.get("area", 0.0) > 0:
        linha2 += f", Pinf/S={n * info['pinf'] / info['area'] / 1000.0:.2f} MPa"
    return [f"RPU: {pl.numero_da_rpu(rpu)}", linha2 + ")"]


def documento(edificio, pavimento, escala: int = ld.E, titulos_forma: bool = True, cruzamentos: bool = False,
              elevacoes: dict | None = None, ponta: float | None = None,
              massa_linear: float | None = None) -> dd.DocumentoDesenho:
    """A planta de cabos do pavimento. `elevacoes`: {id da RPU: {"n": cabos, "pinf": kN por cabo, "area": m² da
    seção}} para o rótulo «Pinf/S»; `cruzamentos`: cota em todos os cruzamentos (critério); `ponta` e `massa_linear`:
    os da tabela de protensão (critérios «protensao_*»)."""
    from estructo.lajes import edicao_cabos as ec
    from estructo.protensao import tabela as ptab
    mm = escala / 1000.0
    objetos: list = []
    rotulos_viga: list = []
    ld._forma(objetos, edificio, pavimento.id, mm, titulos_forma, rotulos_viga)
    for laje in pavimento.lajes:                       # nome e espessura das lajes, como no fundo do editor
        if len(laje.contorno) < 3:
            continue
        xs_, ys_ = [q[0] for q in laje.contorno], [q[1] for q in laje.contorno]
        base = ((min(xs_) + max(xs_)) / 2 - 0.3 * ld.NOME_MM * mm * len(laje.nome), (min(ys_) + max(ys_)) / 2)
        objetos.append(ld._texto(ld.N_NOME, laje.nome, base, ld.NOME_MM))
        objetos.append(ld._texto(ld.N_NOME, f"h={round(laje.espessura * 100):d}",
                                 (base[0], base[1] - 1.6 * ld.NOME_MM * mm), ld.DIM_MM))
    ld._deslocar_titulos_das_vigas(objetos, rotulos_viga, [], escala, mm)
    cabos = [c for c in getattr(pavimento, "cabos_laje", []) or [] if len(c.pontos) >= 2]
    linhas_cot = [x for x in getattr(pavimento, "linhas_cotagem_cabos", []) or [] if len(x.pontos) >= 2]
    rpus = {r.id: r for r in getattr(pavimento, "rpus", []) or []}

    # cabos (nível dos ferros) e contorno das RPUs
    segmentos = []
    for c in cabos:
        for linha in cp.linhas_do_cabo(c) + cp.linhas_das_intermediarias(c):
            objetos.append(dd.ObjetoDesenho(nivel=N_CABOS, primitiva=Primitiva("Polilinha", [tuple(p) for p in linha])))
            segmentos += list(zip(linha, linha[1:]))
    for r in rpus.values():
        if any(c.rpu_id == r.id for c in cabos) and len(r.pontos) >= 2 and r.largura > 0:
            ct = pl.contorno(r)
            objetos.append(dd.ObjetoDesenho(nivel=N_RPU, primitiva=Primitiva("Polilinha", [tuple(p) for p in ct],
                                                                              fechada=True)))
    for x in linhas_cot:
        objetos.append(dd.ObjetoDesenho(nivel=N_LINHAS, primitiva=Primitiva("Polilinha", [tuple(p) for p in x.pontos])))
        segmentos += list(zip(x.pontos, x.pontos[1:]))
    col = _Colocador(segmentos, mm)
    # a forma do fundo também conta: os textos novos não passam sobre faces de vigas e pilares nem sobre os títulos
    for o in objetos:
        if o.nivel in (N_CABOS, N_RPU, N_LINHAS):
            continue
        if o.primitiva is not None and len(o.primitiva.pontos) >= 2:
            pts_ = list(o.primitiva.pontos) + ([o.primitiva.pontos[0]] if o.primitiva.fechada else [])
            col.fundo_segmentos += list(zip(pts_, pts_[1:]))
        elif o.anotacao is not None and o.anotacao.texto:
            t = o.anotacao
            col.fundo_textos.append(_retangulo(t.pontos[0], largura_do_texto_mm(t.texto, t.altura_texto, romans=True) * mm,
                                         t.altura_texto * mm, t.angulo))

    # «nC» das pontas ativas acima de 4 cordoalhas, junto da cunha
    for c in cabos:
        for texto, p in cp.rotulos_do_cabo(c):
            base = (p[0] - largura_do_texto_mm(texto, NUMERO_MM, romans=True) * mm / 2.0, p[1] - NUMERO_MM * mm / 2.0)
            objetos.append(ld._texto(N_NUMEROS, texto, base, NUMERO_MM))

    # número do feixe no meio do cabo; com os cabos apertados no papel, só o do meio da RPU
    por_rpu: dict[str, list] = {}
    for c in cabos:
        por_rpu.setdefault(c.rpu_id or f"avulso:{c.id}", []).append(c)
    meio = {c.id for c in cc.cabo_do_meio(cabos)}
    for lista in por_rpu.values():
        lista.sort(key=lambda c: c.indice)
        esp = min((math.dist(a.pontos[0], b.pontos[0]) for a, b in zip(lista, lista[1:])), default=math.inf)
        todos = esp / mm >= NUMERO_MM + 2.0 * AFASTA_MM
        for c in lista:
            if not (todos or c.id in meio):
                continue
            L = pl.comprimento_do_cabo(c)
            cands = []
            for f in (0.5, 0.45, 0.55, 0.4, 0.6, 0.35, 0.65):
                cands += _candidatos_ao_longo(ec.ponto_em(c.pontos, f * L), cc.angulo_em(c.pontos, f * L),
                                              str(c.numero), NUMERO_MM, mm, deslocamentos=(0.0,))
            base, _w, _h, a = col.colocar(cands)
            objetos.append(ld._texto(N_NUMEROS, str(c.numero), base, NUMERO_MM, a))

    # rótulo de cada RPU (2 linhas), ao lado do cabo do meio, a 1/4 do comprimento
    entre = 1.6 * RPU_MM * mm                         # da base da 2ª linha à base da 1ª
    for c in cabos:
        if c.id not in meio or c.rpu_id not in rpus:
            continue
        linhas_txt = _rotulo_da_rpu(rpus[c.rpu_id], (elevacoes or {}).get(c.rpu_id))
        w = max(largura_do_texto_mm(t, RPU_MM, romans=True) for t in linhas_txt) * mm
        L = pl.comprimento_do_cabo(c)
        cands = []
        for f in (0.25, 0.75, 0.2, 0.3, 0.7, 0.8, 0.35, 0.65, 0.4, 0.6, 0.45, 0.55, 0.5, 0.15, 0.85):
            cands += _candidatos_ao_longo(ec.ponto_em(c.pontos, f * L), cc.angulo_em(c.pontos, f * L), "", RPU_MM, mm,
                                          deslocamentos=(0.0,), largura=w, altura=entre + RPU_MM * mm)
        base, _w, _h, a = col.colocar(cands)
        cs, sn = math.cos(math.radians(a)), math.sin(math.radians(a))
        objetos.append(ld._texto(N_RPU, linhas_txt[0], (base[0] - sn * entre, base[1] + cs * entre), RPU_MM, a))
        objetos.append(ld._texto(N_RPU, linhas_txt[1], base, RPU_MM, a))

    # cotas de altura: ponto no cabo e o texto paralelo a ele
    por_id = {c.id: c for c in cabos}
    for cota in cc.todas(cabos, linhas_cot, cruzamentos=cruzamentos):
        objetos.append(dd.ObjetoDesenho(nivel=N_COTAS, primitiva=Primitiva("Círculo", [tuple(cota.ponto)],
                                                                            raio=RAIO_PONTO_MM * mm)))
        desl = (0.0, 1.0, -1.0, 2.0, -2.0, 3.0, -3.0, 4.0, -4.0, 5.0, -5.0, 6.0, -6.0)
        cabo = por_id.get(cota.cabo_id)
        if cabo is not None and cota.tipo == cc.PERFIL:
            # cota numa ponta: o texto anda só para dentro do cabo (nunca para fora da laje, além da ancoragem)
            s_ = ec.abscissa(cabo.pontos, cota.ponto)[0]
            Lc = pl.comprimento_do_cabo(cabo)
            mesmo = abs(_legivel(cota.angulo) - cota.angulo) < 1e-6 or abs(abs(_legivel(cota.angulo) - cota.angulo)
                                                                           - 360.0) < 1e-6
            dentro = (1.0 if mesmo else -1.0) * (1.0 if s_ < Lc / 2.0 else -1.0)
            if s_ < 0.05 or s_ > Lc - 0.05:
                desl = tuple(dentro * k for k in range(1, 16))       # passa do feixe aberto perto da ancoragem
        base, _w, _h, a = col.colocar(_candidatos_ao_longo(cota.ponto, cota.angulo, cota.texto, COTA_MM, mm,
                                                           deslocamentos=desl))
        objetos.append(ld._texto(N_COTAS, cota.texto, base, COTA_MM, a))

    # título e escala acima de tudo
    nome = f"{pavimento.nome} - {TITULO}"
    pts = [p for o in objetos if o.primitiva is not None for p in o.primitiva.pontos]
    pts += [o.anotacao.pontos[0] for o in objetos if o.anotacao is not None]
    if pts:
        x0 = min(p[0] for p in pts)
        y1 = max(p[1] for p in pts) + 1.6 * ld.NOME_MM * mm
        base_escala = y1 + ld.ESPACO_TITULO_MM * mm
        objetos.append(ld._texto(ld.N_ESCALA, f"(ESCALA 1:{escala})", (x0, base_escala), ld.ESCALA_MM))
        objetos.append(ld._texto(ld.N_TITULO, nome, (x0, base_escala + 2.2 * ld.ESCALA_MM * mm), TITULO_DETALHE_MM))
    doc = dd.DocumentoDesenho(tipo=TIPO_DOCUMENTO, nome=nome, escala=escala,
                              niveis=[dd.NivelDesenho(n, t) for n, t in ld.NIVEIS]
                              + [dd.NivelDesenho(n, t) for n, t in NIVEIS_CABOS], objetos=objetos)
    linhas_tab = ptab.linhas_dos_cabos_de_laje(
        cabos, ptab.PONTA_PROTENSAO if ponta is None else float(ponta),
        ptab.MASSA_LINEAR[12.7] if massa_linear is None else float(massa_linear))
    doc.aplicacao = {"tipo": TIPO, "escala": escala, "objetos": [o.id for o in doc.objetos],
                     "cabos": [c.id for c in cabos],
                     "protensao": {"tabela": [l.como_dict() for l in linhas_tab], "nomes_fixos": True}}
    doc.pavimento_id = pavimento.id
    return doc


def colisoes(doc, folga_mm: float = 0.3, folga_textos_mm: float = 1.0) -> list[tuple[str, str]]:
    """Conferência «sem sobreposições» (lição 43 do HANDOFF): pares (texto, outro texto ou «cabo») das cotas, números
    e rótulos de RPU que se tocam ou tocam o eixo de um cabo."""
    mm = doc.escala / 1000.0
    textos = [o.anotacao for o in doc.objetos if o.anotacao is not None and o.nivel in (N_COTAS, N_NUMEROS, N_RPU)]
    rets = [(t.texto, _retangulo(t.pontos[0], largura_do_texto_mm(t.texto, t.altura_texto, romans=True) * mm,
                                 t.altura_texto * mm, t.angulo)) for t in textos]
    eixos = []
    for o in doc.objetos:
        if o.nivel == N_CABOS and o.primitiva is not None and len(o.primitiva.pontos) >= 2:
            eixos += list(zip(o.primitiva.pontos, o.primitiva.pontos[1:]))
    saida = []
    f = folga_mm * mm
    for i, (t1, r1) in enumerate(rets):
        for t2, r2 in rets[i + 1:]:
            if _retangulos_se_tocam(r1, r2, folga_textos_mm * mm):
                saida.append((t1, t2))
        if any(_segmento_no_retangulo(a, b, r1, f) for a, b in eixos):
            saida.append((t1, "cabo"))
    return saida


def documentos(projeto, edificio, grelhas=None, pavimentos=None) -> tuple[list, list[str]]:
    """A planta de cabos de cada pavimento com cabos em planta (aba Cabos do editor de lajes protendidas). Com a grelha
    do pavimento (a do global, ou resolvida aqui), o rótulo das RPUs leva o Pinf/S da elevação."""
    from estructo import criterios as cr
    crit = getattr(projeto, "criterios", ()) or ()
    docs, avisos = [], []
    for pav in sorted(edificio.pavimentos, key=lambda p: p.cota):
        if not getattr(pav, "cabos_laje", None) or (pavimentos is not None and pav.id not in pavimentos):
            continue

        def v(chave, pav=pav):
            return cr.valor_efetivo(chave, crit, edificio.norma, edificio=edificio.id, pavimento=pav.id).valor
        escala = int(str(v("lajes_escala_planta")).split(":")[1])
        elevacoes: dict = {}
        if getattr(pav, "rpus", None):
            try:
                elevacoes = _elevacoes(projeto, edificio, pav, grelhas, crit)
            except Exception as erro:          # noqa: BLE001 — sem grelha: o rótulo sai sem o Pinf/S, com aviso
                avisos.append(f"{pav.nome}: planta de cabos sem o Pinf/S das RPUs ({str(erro)[:120]})")
        doc = documento(edificio, pav, escala, bool(v("lajes_titulos_forma")),
                        str(v("lajes_prot_cotas_cruzamentos")) == "Sim", elevacoes,
                        float(v("protensao_ponta_protensao")), float(v("protensao_massa_cordoalha")))
        docs.append(doc)
        sem_altura = [c.nome for c in pav.cabos_laje if not c.alturas]
        if sem_altura:
            avisos.append(f"{pav.nome}: {len(sem_altura)} cabo(s) sem altura (avulsos ou gerados sem a elevação), "
                          "sem cotas: " + ", ".join(sem_altura[:6]) + ("…" if len(sem_altura) > 6 else ""))
    return docs, avisos


def _elevacoes(projeto, edificio, pav, grelhas, crit) -> dict:
    """{id da RPU: {"n", "pinf", "area"}} pela elevação completa de cada RPU (a mesma do modo Elevação)."""
    from estructo import criterios as cr
    from estructo.lajes import detalhar_rpus as dt
    proc = grelhas.get(pav.id) if grelhas is not None else None
    if proc is None:
        from estructo.vigas import processamento as vpr
        proc = vpr.resolver_grelha(projeto, edificio, pav.id)
        if grelhas is not None:
            grelhas[pav.id] = proc
    central = {k: cr.valor_efetivo(f"lajes_prot_{k}", crit, edificio.norma, edificio=edificio.id,
                                   pavimento=pav.id).valor for k in CHAVES_CENTRAL}
    saida = {}
    for rpu in pav.rpus:
        try:
            _env, ev, _c = dt.elevacao_completa(proc, edificio, pav, rpu, central, especiais=False)
        except Exception:                     # noqa: BLE001 — RPU fora das lajes: sem rótulo de Pinf/S
            continue
        areas = sorted(s.area for s in ev.secoes) if ev.secoes else [0.0]
        saida[rpu.id] = {"n": int(ev.n_adotado), "pinf": float(ev.pinf), "area": float(areas[len(areas) // 2])}
    return saida


# os critérios «lajes_prot_*» que a elevação usa (os mesmos de `JanelaLajesProtendidas.criterios_protensao`)
CHAVES_CENTRAL = ("compressao_qp", "tracao_qp", "compressao_freq", "tracao_freq", "mu", "k", "acomodacao", "ep",
                  "inflexao", "momento_positivo", "momento_negativo", "espacamento_max_h", "espacamento_min",
                  "reto_vao", "semi_extremo", "reto_ativa", "reto_passiva", "curvatura_minima", "m_positivo",
                  "cordoalhas_por_cabo", "apoios", "inflexao_momento_nulo", "wk_lim", "eta_b", "c_passiva_sup",
                  "c_passiva_inf", "bitola_passiva", "fyk_passiva", "gama_hiper_favoravel", "gama_hiper_desfavoravel",
                  "compressao_ato", "tracao_ato", "fckj", "gama_p_ato", "gama_hiper_ato_favoravel",
                  "gama_hiper_ato_desfavoravel", "fator_hiperestatico", "folga_furo", "folga_pilar",
                  "inclinacao_desvio", "cabos_no_pilar", "desviar_ao_gerar")
