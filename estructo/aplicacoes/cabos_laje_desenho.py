"""LP.6: planta de cabos das lajes protendidas do pavimento (detalhe da prancha, como o L_3_7 do TQS). Sem Qt.

Composição (exemplo `REF-TQS/DXF EXEMPLOS/L_3_7_Armacao_Protendida.DXF` do TQS e tabela `L_3_8`, fora do repositório;
resumo em `docs/desenho/LAJES-REFERENCIA.md`), com as regras já firmadas no Estructo:
- a forma do pavimento ao fundo, a mesma da planta das armaduras de lajes (`laje_desenho._forma`: vigas, pilares, títulos
  e nome e espessura das lajes);
- os cabos como no editor (regras do Eng. Rodrigo de 06/12/2026, `lajes.cabos_planta`): cordoalhas abertas e
  tracejadas perto das ancoragens, placa e cunha por cordoalha na ativa (até 4; acima, uma flecha com «nC»), placa na
  passiva, caixa da intermediária; no nível dos ferros (camada FERRO, cor 160, 0,4 mm na plotagem);
- o número do feixe (o número da RPU) no meio do cabo; com os cabos apertados no papel, só no do meio;
- só os cabos: RPU e RTE ficam fora da planta plotada (regra do Eng. Rodrigo, 06/12/2026; RPU e RTE existem só no
  editor de lajes protendidas);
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
from estructo.geometria import nucleo
from estructo.lajes import cabos_planta as cp
from estructo.lajes import cotas_cabos as cc
from estructo.modelo import protensao_lajes as pl

TIPO = "cabos_laje"
TIPO_DOCUMENTO = "armadura_laje"
# os nomes decidem a camada do escritório (`saida_folha.categoria_do_nivel`): «armadura» = FERRO (cor 160, 0,4 mm), o
# resto em TEXTARM (textos e cotas 0,2 mm, estilo de plotagem de 06/12/2026)
N_CABOS, N_COTAS, N_LINHAS, N_NUMEROS = 226, 227, 229, 230
NIVEIS_CABOS = ((N_CABOS, "Protensão: armadura ativa (cabos das lajes)"),
                (N_COTAS, "Protensão: cotas de altura dos cabos"),
                (N_LINHAS, "Protensão: linhas adicionais de cotagem"),
                (N_NUMEROS, "Protensão: número dos cabos"))
COTA_MM = 2.0                  # altura dos textos das cotas de altura (como DIM_MM das lajes)
NUMERO_MM = 2.0                # número do feixe
AFASTA_MM = 1.5                # texto à linha (AFASTAMENTO_TEXTO_LAJE_MM, regra de 22/11/2026)
RAIO_PONTO_MM = 0.4            # ponto da cota sobre o cabo (o DOT2 do TQS)
MARGEM_RETA_MM = 6.0           # a reta pontilhada passa isto dos cabos da borda do feixe (06/12: 3 mm encostava
                               # nas cordoalhas abertas e na placa do feixe de 4 cordoalhas)
TRACO_PONTILHADO_MM, VAZIO_PONTILHADO_MM = 0.5, 1.0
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
    """Os 4 cantos (m) do texto inserido pelo canto de baixo à esquerda `base`; `angulo` em GRAUS (o `angulo` do
    texto no documento, `DesenhoPlanta.angulo`, é em radianos: converter na entrada e na saída)."""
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


_LINHAS_RS = getattr(nucleo.modulo(), "linhas_do_texto", None)            # PG.84: as linhas que o texto não pode tocar
_TEXTOS_RS = getattr(nucleo.modulo(), "retangulos_do_texto", None)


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
        self._no_nucleo: dict = {}

    FOLGA_ENTRE_TEXTOS_MM = 1.5             # «1» ao lado de «4.3» não pode ler «14.3»

    def livre(self, ret, folga_mm: float = 0.5) -> int:
        f = folga_mm * self.mm
        ft = self.FOLGA_ENTRE_TEXTOS_MM * self.mm
        return (self.PESO * (self._textos_tocados("textos", ret, ft) + self._linhas_tocadas("segmentos", ret, f))
                + self.PESO_FUNDO * (self._textos_tocados("fundo_textos", ret, f)
                                     + self._linhas_tocadas("fundo_segmentos", ret, 0.0)))

    def _contar(self, qual: str, preparar, ret, folga: float) -> int | None:
        """PG.84: a contagem no núcleo em Rust (a lista lida de novo quando cresce: ela só recebe itens no fim), ou None."""
        lista = getattr(self, qual)
        if preparar is None or not lista:
            return None
        chave = (id(lista), len(lista))
        if self._no_nucleo.get(qual, (None,))[0] != chave:
            self._no_nucleo[qual] = (chave, preparar(lista))
        rs = self._no_nucleo[qual][1]
        return rs.tocados(ret, folga) if rs is not None else None

    def _linhas_tocadas(self, qual: str, ret, folga: float) -> int:
        n = self._contar(qual, _LINHAS_RS, ret, folga)
        return n if n is not None else sum(1 for a, b in getattr(self, qual) if _segmento_no_retangulo(a, b, ret, folga))

    def _textos_tocados(self, qual: str, ret, folga: float) -> int:
        n = self._contar(qual, _TEXTOS_RS, ret, folga)
        return n if n is not None else sum(1 for r in getattr(self, qual) if _retangulos_se_tocam(ret, r, folga))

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


def _candidatos_perpendiculares(ponto, angulo, texto, altura_mm, mm,
                                passos=(0, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5, 6, -6)):
    """Lugares do texto PERPENDICULAR ao cabo que passa em `ponto` com `angulo` (regra do Eng. Rodrigo, 06/12/2026):
    o texto começa logo depois do ponto (afastado AFASTA_MM) ou termina logo antes, de um lado ou do outro do cabo,
    com a altura do texto centrada no ponto; se não couber, desliza ao longo do cabo de texto em texto."""
    a = _legivel(angulo + 90.0)
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    w = largura_do_texto_mm(texto, altura_mm, romans=True) * mm
    h = altura_mm * mm
    g = AFASTA_MM * mm
    saida = []
    for k in passos:
        # ao lado da reta pontilhada que passa no ponto (06/12/2026): de um lado (v ≥ g) ou do outro
        for v in ((g + abs(k) * (h + g)) if k >= 0 else None, (-g - h - abs(k) * (h + g)) if k <= 0 else None):
            if v is None:
                continue
            for u in (g, -g - w):
                saida.append(((ponto[0] + u * c - v * s, ponto[1] + u * s + v * c), w, h, a))
    return saida


# --- documento -------------------------------------------------------------------------------------------------------
def documento(edificio, pavimento, escala: int = ld.E, titulos_forma: bool = True, cruzamentos: bool = False,
              ponta: float | None = None, massa_linear: float | None = None,
              passo_cotas: float = cc.PASSO_COTAS, ponta_cotas: float = cc.PONTA_COTAS) -> dd.DocumentoDesenho:
    """A planta de cabos do pavimento (só os cabos, sem RPU nem RTE). `cruzamentos`: cota em todos os cruzamentos
    (critério); `ponta` e `massa_linear`: os da tabela de protensão (critérios «protensao_*»); `passo_cotas` e
    `ponta_cotas` (m): onde cotar a elevação ao longo do cabo."""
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

    # cabos (nível dos ferros)
    segmentos = []
    for c in cabos:
        for linha in cp.linhas_do_cabo(c) + cp.linhas_das_intermediarias(c):
            objetos.append(dd.ObjetoDesenho(nivel=N_CABOS, primitiva=Primitiva("Polilinha", [tuple(p) for p in linha])))
            segmentos += list(zip(linha, linha[1:]))
    for x in linhas_cot:
        objetos.append(dd.ObjetoDesenho(nivel=N_LINHAS, primitiva=Primitiva("Polilinha", [tuple(p) for p in x.pontos])))
        segmentos += list(zip(x.pontos, x.pontos[1:]))
    col = _Colocador(segmentos, mm)
    # a forma do fundo também conta: os textos novos não passam sobre faces de vigas e pilares nem sobre os títulos
    for o in objetos:
        if o.nivel in (N_CABOS, N_LINHAS):
            continue
        if o.primitiva is not None and len(o.primitiva.pontos) >= 2:
            pts_ = list(o.primitiva.pontos) + ([o.primitiva.pontos[0]] if o.primitiva.fechada else [])
            col.fundo_segmentos += list(zip(pts_, pts_[1:]))
        elif o.anotacao is not None and o.anotacao.texto:
            t = o.anotacao
            col.fundo_textos.append(_retangulo(t.pontos[0], largura_do_texto_mm(t.texto, t.altura_texto, romans=True) * mm,
                                         t.altura_texto * mm, math.degrees(t.angulo)))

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
                                              cp.nome_do_feixe(c.numero), NUMERO_MM, mm,
                                              deslocamentos=(0.0,))
            base, _w, _h, a = col.colocar(cands)
            objetos.append(ld._texto(N_NUMEROS, cp.nome_do_feixe(c.numero), base, NUMERO_MM, math.radians(a)))

    # retas pontilhadas perpendiculares ao feixe nas pontas e em cada ponto da elevação (06/12/2026) e, na ponta delas,
    # fora do feixe, a cota em cadeia das distâncias entre os pontos (estilo DETALHE, G.19: tiques nas retas)
    from estructo.desenho import estilos_cota as est
    margem = MARGEM_RETA_MM * mm
    for ra, rb in cc.retas_pontilhadas(cabos, margem, passo_cotas, ponta_cotas):
        for t1, t2 in cc.pontilhado(ra, rb, TRACO_PONTILHADO_MM * mm, VAZIO_PONTILHADO_MM * mm):
            objetos.append(dd.ObjetoDesenho(nivel=N_COTAS, primitiva=Primitiva("Polilinha", [t1, t2])))
        col.segmentos.append((ra, rb))
    for d in cc.cotas_das_distancias(cabos, passo_cotas, ponta_cotas, margem):
        t = est.em_tracos(d.a, d.b, d.lado, d.texto, mm, afastamento=0.0, origem=0.0)
        for ln in t.linhas:
            objetos.append(dd.ObjetoDesenho(nivel=N_COTAS, primitiva=Primitiva("Polilinha", [tuple(p) for p in ln])))
            col.segmentos.append(tuple(ln[:2]))
        # o texto desliza ao longo da linha de cota (sem sair do trecho) se no meio passar um cabo da outra direção
        g = math.radians(t.angulo)
        passo_txt = t.largura / 2.0 + AFASTA_MM * mm
        folga = max(0.0, (d.distancia - t.largura) / 2.0)
        ks = (0.0, *[x for k in (0.5, 1.0, 1.5, 2.0, 2.5, 3.0) if k * passo_txt <= folga for x in (k, -k)])
        cands = [((t.insercao[0] + math.cos(g) * k * passo_txt, t.insercao[1] + math.sin(g) * k * passo_txt),
                  t.largura, t.altura, t.angulo) for k in ks]
        base, _w, _h, a = col.colocar(cands)
        objetos.append(ld._texto(N_COTAS, t.texto, base, COTA_MM, math.radians(a)))
    for cota in cc.todas(cabos, linhas_cot, cruzamentos=cruzamentos, passo=passo_cotas, ponta=ponta_cotas):
        objetos.append(dd.ObjetoDesenho(nivel=N_COTAS, primitiva=Primitiva("Círculo", [tuple(cota.ponto)],
                                                                            raio=RAIO_PONTO_MM * mm)))
        base, _w, _h, a = col.colocar(_candidatos_perpendiculares(cota.ponto, cota.angulo, cota.texto, COTA_MM, mm))
        objetos.append(ld._texto(N_COTAS, cota.texto, base, COTA_MM, math.radians(a)))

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
    textos = [o.anotacao for o in doc.objetos if o.anotacao is not None and o.nivel in (N_COTAS, N_NUMEROS)]
    rets = [(t.texto, _retangulo(t.pontos[0], largura_do_texto_mm(t.texto, t.altura_texto, romans=True) * mm,
                                 t.altura_texto * mm, math.degrees(t.angulo))) for t in textos]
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
    """A planta de cabos de cada pavimento com cabos em planta (aba Cabos do editor de lajes protendidas). `grelhas`
    fica na assinatura dos detalhadores; a planta não precisa dela."""
    from estructo import criterios as cr
    crit = getattr(projeto, "criterios", ()) or ()
    docs, avisos = [], []
    for pav in sorted(edificio.pavimentos, key=lambda p: p.cota):
        if not getattr(pav, "cabos_laje", None) or (pavimentos is not None and pav.id not in pavimentos):
            continue

        def v(chave, pav=pav):
            return cr.valor_efetivo(chave, crit, edificio.norma, edificio=edificio.id, pavimento=pav.id).valor
        escala = int(str(v("lajes_escala_planta")).split(":")[1])
        doc = documento(edificio, pav, escala, bool(v("lajes_titulos_forma")),
                        str(v("lajes_prot_cotas_cruzamentos")) == "Sim",
                        float(v("protensao_ponta_protensao")), float(v("protensao_massa_cordoalha")),
                        float(v("lajes_prot_passo_cotas_cabo")) / 100.0, float(v("lajes_prot_ponta_cotas_cabo")) / 100.0)
        docs.append(doc)
        sem_altura = [c.nome for c in pav.cabos_laje if not c.alturas]
        if sem_altura:
            avisos.append(f"{pav.nome}: {len(sem_altura)} cabo(s) sem altura (avulsos ou gerados sem a elevação), "
                          "sem cotas: " + ", ".join(sem_altura[:6]) + ("…" if len(sem_altura) > 6 else ""))
    return docs, avisos
