"""P.12c-laje: laje maciça isolada da calculadora (Ferramentas › Calculadora › Laje), fora do modelo. Sem Qt.

Como a sapata (P.12b1) e o muro (P.12b3), a calculadora não tem cálculo próprio: monta um edifício provisório com
quatro pilares nos cantos, quatro vigas no contorno e a laje maciça retangular, e processa o pavimento pela grelha
(`lajes.processamento.processar_pavimento`: grelha do pavimento, momentos por faixa, dimensionamento e armação da
fatia 1 de lajes). Assim a calculadora e o modelo saem do mesmo motor. O edifício provisório nunca entra no projeto.

Hipótese da calculadora (declarada na tela): a laje apoia em vigas de bordo com a seção dada (padrão 20 × 60 cm), sem
continuidade; as vigas entram sem peso próprio (só a rigidez), porque o que se quer é a laje. Cargas em kN/m²
(permanente adicional e variável), além do peso próprio da laje que a grelha já soma. Unidades internas: m, kN/m², MPa.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

CONTINUIDADES = ("vizinha", "engaste")
FACE_POSITIVA, FACE_NEGATIVA = "inferior", "superior"     # = lajes.dimensionamento.INFERIOR / SUPERIOR


@dataclass
class DadosLajeIsolada:
    nome: str = "L1"
    vao_x: float = 4.0            # m, entre eixos das vigas
    vao_y: float = 5.0            # m
    h: float = 0.10               # m
    permanente: float = 1.0       # kN/m², revestimento e outras permanentes além do peso próprio
    variavel: float = 1.5         # kN/m², sobrecarga de uso (NBR 6120)
    b_viga: float = 0.20          # m
    h_viga: float = 0.60          # m
    # P.12c-laje2: lados com continuidade ("x0" esquerda, "x1" direita, "y0" embaixo, "y1" em cima). Hipótese da
    # calculadora: do outro lado da viga, uma laje IGUAL (mesmos vãos, h e cargas), espelhada, calculada na mesma
    # grelha do modelo. NÃO é o engaste perfeito das tabelas: a grelha do modelo plastifica as barras da laje entre a
    # face e o eixo da viga (G12 do TQS, EI/40), o que reduz o negativo na viga comum, como no pavimento real.
    # Dúvida registrada (hipótese de entrada) no D-890.
    continuos: tuple = ()
    # P.12c-laje3 (decisão do Eng. Rodrigo de 28/11/2026 no D-890: oferecer as duas): como os lados contínuos entram.
    # "vizinha" (padrão) é a leitura acima; "engaste" é o engaste perfeito das tabelas: a mesma vizinha igual, mas sem a
    # plastificação da grelha sobre a viga COMUM (Timoshenko: viga contínua de dois vãos iguais = viga engastada-apoiada,
    # X = q·L²/8; por simetria a rotação na viga comum é nula).
    # P.12c-laje5 (D-892): a escolha é POR LADO. `continuidade` aceita um texto (vale para todos os lados contínuos) ou um
    # dicionário lado → "vizinha" | "engaste" (lado contínuo fora do dicionário = "vizinha"). O engaste tira a
    # plastificação só da viga comum (`grelha_plastifica_lajes_vigas` = 0 com escopo de elemento nessa viga); as bordas
    # simples e os lados de vizinha igual seguem com a plastificação do projeto.
    continuidade: object = "vizinha"

    def tipo_do_lado(self, lado: str) -> str:
        """"simples" (sem continuidade), "vizinha" ou "engaste"."""
        if lado not in self.continuos:
            return "simples"
        if isinstance(self.continuidade, str):
            return self.continuidade
        return dict(self.continuidade).get(lado, "vizinha")

    def validar(self) -> None:
        for nome in ("vao_x", "vao_y", "h", "b_viga", "h_viga"):
            if not getattr(self, nome) > 0:
                raise ValueError(f"{nome} deve ser positivo")
        if self.permanente < 0 or self.variavel < 0:
            raise ValueError("as cargas não podem ser negativas")
        if min(self.vao_x, self.vao_y) <= self.b_viga:
            raise ValueError("o vão precisa passar da largura da viga")
        for lado in self.continuos:
            if lado not in ("x0", "x1", "y0", "y1"):
                raise ValueError(f"lado {lado!r} desconhecido (x0, x1, y0, y1)")
        tipos = ([self.continuidade] if isinstance(self.continuidade, str)
                 else list(dict(self.continuidade).values()))
        for tipo in tipos:
            if tipo not in CONTINUIDADES:
                raise ValueError(f"continuidade {tipo!r} desconhecida ({', '.join(CONTINUIDADES)})")
        if not isinstance(self.continuidade, str):
            for lado in dict(self.continuidade):
                if lado not in ("x0", "x1", "y0", "y1"):
                    raise ValueError(f"lado {lado!r} desconhecido (x0, x1, y0, y1)")


def modelo(d: DadosLajeIsolada):
    """(projeto provisório, edifício, pavimento, laje). ValueError com o motivo."""
    from estructo.modelo import Edificio, Pavimento, Projeto
    from estructo.modelo import elementos as el
    d.validar()
    ed = Edificio("Calculadora", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                            Pavimento("Térreo", 3.0, 3.0, "Tipo")])
    fund, ter = ed.pavimentos
    lx, ly = float(d.vao_x), float(d.vao_y)
    desloc = {"x0": (-lx, 0.0), "x1": (lx, 0.0), "y0": (0.0, -ly), "y1": (0.0, ly)}
    retangulos = [("", 0.0, 0.0)] + [(lado, *desloc[lado]) for lado in dict.fromkeys(d.continuos)]
    r6 = lambda v: round(v, 6)                                         # noqa: E731
    cantos, arestas = {}, {}
    for _lado, ox, oy in retangulos:
        c = [(r6(ox), r6(oy)), (r6(ox + lx), r6(oy)), (r6(ox + lx), r6(oy + ly)), (r6(ox), r6(oy + ly))]
        for p in c:
            cantos.setdefault(p, None)
        for a, b in zip(c, c[1:] + c[:1]):
            arestas.setdefault(tuple(sorted((a, b))), None)
    for i, (x, y) in enumerate(cantos, start=1):
        p = el.Pilar(f"P{i}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = float(d.b_viga), float(d.b_viga)
        ed.pilares.append(p)
    comuns = {}                                                         # lado → aresta da viga comum
    for lado, ox, oy in retangulos[1:]:
        x, y = (lx if lado == "x1" else 0.0), (ly if lado == "y1" else 0.0)
        a, b = ((r6(x), 0.0), (r6(x), r6(ly))) if lado[0] == "x" else ((0.0, r6(y)), (r6(lx), r6(y)))
        comuns[lado] = tuple(sorted((a, b)))
    engastadas = {comuns[lado] for lado in comuns if d.tipo_do_lado(lado) == "engaste"}
    vigas_engaste = []
    for i, (a, b) in enumerate(arestas, start=1):
        v = el.Viga(f"V{i}", b=float(d.b_viga), h=float(d.h_viga), pontos=[a, b], sem_peso_proprio=True)
        ter.vigas.append(v)
        if (a, b) in engastadas:
            vigas_engaste.append(v)
    laje = None
    for k, (lado, ox, oy) in enumerate(retangulos):
        c = [(ox, oy), (ox + lx, oy), (ox + lx, oy + ly), (ox, oy + ly)]
        lj = el.Laje(d.nome or "L1" if not lado else f"Vizinha {lado}", contorno=c, espessura=float(d.h))
        if d.permanente > 0:
            lj.cargas.append(el.CargaAplicada("Permanente", float(d.permanente), "permanente adicional"))
        if d.variavel > 0:
            lj.cargas.append(el.CargaAplicada("Variável", float(d.variavel), "sobrecarga de uso"))
        ter.lajes.append(lj)
        laje = laje or lj
    proj = Projeto(edificios=[ed])
    if vigas_engaste:
        from estructo.modelo import Criterio
        for v in vigas_engaste:      # engaste: sem a plastificação G12 só na viga comum (escopo de elemento, D-892)
            proj.criterios.append(Criterio("grelha_plastifica_lajes_vigas", 0.0, "elemento", v.id))
    return proj, ed, ter, laje


@dataclass
class LajeIsoladaResolvida:
    """O pavimento provisório processado: a laje da calculadora (`laje`, `lajes.processamento.LajeProcessada`) e o
    edifício de onde ela saiu, para desenhar as plantas com o mesmo módulo do modelo."""
    projeto: object
    edificio: object
    pavimento: object
    laje: object


def resolver(d: DadosLajeIsolada) -> LajeIsoladaResolvida:
    from estructo.lajes import processamento as lp
    proj, ed, ter, laje = modelo(d)
    return LajeIsoladaResolvida(proj, ed, ter, lp.processar_pavimento(proj, ed, ter.id).lajes[laje.id])


def calcular(d: DadosLajeIsolada):
    """`lajes.processamento.LajeProcessada` da laje (painel, momentos, dimensionamento, armação ou erro)."""
    return resolver(d).laje


def _so_a_laje(ed, pav, lp):
    """Cópias rasas do edifício e do pavimento só com a laje da calculadora, as vigas do contorno dela e os pilares dos
    cantos (para a forma de fundo das plantas); o pavimento leva o nome da laje, que vai para o título."""
    import copy
    pa = lp.painel
    cantos = [(x, y) for x in (pa.x0, pa.x1) for y in (pa.y0, pa.y1)]        # eixos das vigas do contorno
    pilares = sorted(ed.pilares, key=lambda p: min(math.dist((p.x, p.y), c) for c in cantos))[:4]
    nos = {(round(p.x, 6), round(p.y, 6)) for p in pilares}
    pav2 = copy.copy(pav)
    pav2.nome = lp.nome
    pav2.titulo_planta_livre = True      # o título é «<laje> - Armadura positiva», sem o «PAV.» do pavimento
    pav2.vigas = [v for v in pav.vigas if all((round(q[0], 6), round(q[1], 6)) in nos for q in v.pontos)]
    pav2.lajes = [la for la in pav.lajes if la.id == lp.laje_id]
    ed2 = copy.copy(ed)
    ed2.pilares = pilares
    ed2.pavimentos = [pav2 if p.id == pav.id else p for p in ed.pavimentos]
    return ed2, pav2


def plantas(r: LajeIsoladaResolvida) -> list:
    """Plantas de armação positiva e negativa da laje da calculadora (`documento` «armadura_laje»), pelo MESMO
    `aplicacoes.laje_desenho.documento` das plantas do pavimento: forma de fundo, uma barra representativa por faixa,
    chamadas, padrão de armação e escala dos critérios das lajes. Só a laje da calculadora entra no desenho, com as
    quatro vigas e os quatro pilares do contorno dela: as vizinhas dos lados contínuos são hipótese de cálculo, então
    nem a armadura nem a forma delas aparecem (o negativo de continuidade passa da viga comum, como na planta do
    pavimento). Título «<nome da laje> - Armadura positiva». Laje com erro: lista vazia."""
    from estructo import criterios as cr
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.lajes import dimensionamento as dm
    lp = r.laje
    if lp is None or not lp.ok:
        return []
    ed, pav = r.edificio, r.pavimento
    crit = getattr(r.projeto, "criterios", ()) or ()
    escala = int(str(cr.valor_efetivo("lajes_escala_planta", crit, ed.norma, edificio=ed.id,
                                      pavimento=pav.id).valor).split(":")[1])
    titulos = bool(cr.valor_efetivo("lajes_titulos_forma", crit, ed.norma, edificio=ed.id, pavimento=pav.id).valor)
    ed, pav = _so_a_laje(ed, pav, lp)
    lados = [lado for lado, a in lp.painel.apoios.items() if getattr(a, "vizinha", None)]
    docs = []
    for face in (dm.INFERIOR, dm.SUPERIOR):  # positiva primeiro, como no TQS
        if any(p.face == face for p in lp.armacao.posicoes):
            doc = ld.documento(ed, pav, [lp], face, escala, titulos)
            _continuidade_na_forma(doc, lp.painel, lados, escala)
            docs.append(doc)
    return docs


# P.12c-laje6 (pedido do Eng. Rodrigo de 29/11/2026 09h30 Cuiabá): o lado contínuo mostra que a laje continua além da
# viga comum: as faces das vigas do contorno seguem para fora e terminam numa linha de interrupção (ruptura em
# zigue-zague, NBR 8403, linha fina), além da ponta dos ferros e dos textos que passam da viga.
FOLGA_INTERRUPCAO_MM = 5.0        # da ponta do que já está desenhado até a linha de interrupção
TRECHO_MINIMO_MM = 12.0           # trecho mínimo da vizinha, da face da viga até a interrupção
PASSA_DA_FORMA_MM = 2.0           # a interrupção passa das linhas que corta
ZIGUE_MM = 3.0                    # altura do zigue-zague


def linha_de_interrupcao(a, b, mm: float) -> list:
    """Pontos da linha de interrupção de `a` a `b` (m): reta com um zigue-zague no meio (NBR 8403, ruptura longa)."""
    (ax, ay), (bx, by) = a, b
    L = math.hypot(bx - ax, by - ay)
    ux, uy = (bx - ax) / L, (by - ay) / L
    nx, ny = -uy, ux
    m, z = L / 2, ZIGUE_MM * mm
    pt = lambda t, k=0.0: (ax + ux * t + nx * k * z, ay + uy * t + ny * k * z)       # noqa: E731
    return [pt(0.0), pt(m - z / 2), pt(m - z / 4, 1.0), pt(m + z / 4, -1.0), pt(m + z / 2), pt(L)]


def _continuidade_na_forma(doc, pa, lados, escala: int) -> None:
    """Nos `lados` contínuos, as linhas das faces das vigas perpendiculares seguem além da viga comum e terminam numa
    linha de interrupção (nível da forma), depois de tudo o que já passa da viga (ferros, chamadas). Título e escala,
    se ficarem por baixo da faixa de cima, sobem o mesmo tanto. Entre dois lados contínuos, as interrupções se encontram
    no canto."""
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.desenho import documento as dd
    from estructo.desenho.detalhes_tipicos import Primitiva
    if not lados:
        return
    mm = escala / 1000.0
    b = max(a.b for a in pa.apoios.values())
    topo = {ld.N_TITULO, ld.N_ESCALA}
    caixas = [c for o in doc.objetos if o.nivel not in topo and (c := dd.caixa_objeto(o)) is not None]
    xmin, ymin = min(c[0] for c in caixas), min(c[1] for c in caixas)
    xmax, ymax = max(c[2] for c in caixas), max(c[3] for c in caixas)
    folga, minimo, passa = FOLGA_INTERRUPCAO_MM * mm, TRECHO_MINIMO_MM * mm + b / 2, PASSA_DA_FORMA_MM * mm
    fim = {"x0": pa.x0 - max(pa.x0 - xmin + folga, minimo), "x1": pa.x1 + max(xmax - pa.x1 + folga, minimo),
           "y0": pa.y0 - max(pa.y0 - ymin + folga, minimo), "y1": pa.y1 + max(ymax - pa.y1 + folga, minimo)}
    novos = []

    def linha(pts, fechada=False):
        novos.append(dd.ObjetoDesenho(nivel=ld.N_FORMA, primitiva=Primitiva(
            "Polilinha" if len(pts) > 2 else "Linha", [tuple(p) for p in pts], fechada=fechada)))
    for lado in lados:
        f = fim[lado]
        if lado[0] == "x":
            face = pa.x1 + b / 2 if lado == "x1" else pa.x0 - b / 2
            for y in (pa.y0 - b / 2, pa.y0 + b / 2, pa.y1 - b / 2, pa.y1 + b / 2):     # faces das vigas y0 e y1
                linha([(face, y), (f, y)])
            # canto entre dois lados contínuos: as duas interrupções se encontram (pedido de 29/11/2026 09h46)
            ya = fim["y0"] if "y0" in lados else pa.y0 - b / 2 - passa
            yb = fim["y1"] if "y1" in lados else pa.y1 + b / 2 + passa
            linha(linha_de_interrupcao((f, ya), (f, yb), mm))
        else:
            face = pa.y1 + b / 2 if lado == "y1" else pa.y0 - b / 2
            for x in (pa.x0 - b / 2, pa.x0 + b / 2, pa.x1 - b / 2, pa.x1 + b / 2):     # faces das vigas x0 e x1
                linha([(x, face), (x, f)])
            xa = fim["x0"] if "x0" in lados else pa.x0 - b / 2 - passa
            xb = fim["x1"] if "x1" in lados else pa.x1 + b / 2 + passa
            linha(linha_de_interrupcao((xa, f), (xb, f), mm))
    doc.objetos[:0] = novos                                   # por baixo do resto, como a forma
    sobe = (fim["y1"] + passa + ld.ESPACO_TITULO_MM * mm - min(
        (o.anotacao.pontos[0][1] for o in doc.objetos if o.nivel == ld.N_ESCALA and o.anotacao), default=math.inf)
            if "y1" in lados else 0.0)
    if sobe > 0:
        for o in doc.objetos:
            if o.nivel in topo and o.anotacao is not None:
                o.anotacao.pontos = [(x, y + sobe) for x, y in o.anotacao.pontos]
    if isinstance(getattr(doc, "aplicacao", None), dict) and "objetos" in doc.aplicacao:
        doc.aplicacao["objetos"] = [o.id for o in doc.objetos]
