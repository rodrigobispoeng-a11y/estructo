"""SE.3f2b: a prancha das vigas de rigidez da sapata: elevação com os pilares, croquis das barras, seção com a base e estribo. Sem Qt.

Um documento por sapata, com um bloco por viga diferente; as iguais saem num bloco só, «VR2=VR3», com as quantidades somadas. A armadura é a de
`interacao.detalhe_viga_rigidez` com os esforços da interação solo-estrutura, quando a fundação está agregada ao pórtico e a sapata é flexível; senão, a
mínima, com aviso, porque a sapata é dimensionada sem as vigas (D-2883).
"""
from __future__ import annotations

from estructo.aplicacoes import alavanca as av
from estructo.aplicacoes import alavanca_desenho as ad
from estructo.aplicacoes import cortina_desenho as cd
from estructo.aplicacoes import sapata as sp
from estructo.aplicacoes import sapata_desenho as sd
from estructo.desenho import documento as dd
from estructo.desenho import relacao_ferros as rf
from estructo.desenho.ferros import texto_bitola
from estructo.fundacoes.interacao import detalhe_viga_rigidez as dv
from estructo.modelo.elementos import DesenhoPlanta
from estructo.vigas import armacao as am

MARCA = "viga_rigidez"                    # `aplicacao["tipo"]`
ESCALA, ESCALA_LONGA, LONGA = 25, 50, 9.0  # m: viga mais comprida que isso sai em 1:50
MAGRO = sd.MAGRO_PADRAO
SEM_ESFORCOS = "armadura mínima, sem os esforços da interação solo-estrutura (sapata rígida no critério ou pórtico não resolvido)"
TOPOS_JUNTOS = 0.12                       # m: com mais que isso entre os topos, duas camadas de cada viga não se encontram
ABA, CHAMADA_MM = 0.30, 19.0              # da base mostrada na seção para cada lado da viga (m), até passar dos textos (mm de papel)
ACO = {500.0: "50A", 600.0: "60A"}


class _Bloco:
    """Uma viga e as iguais a ela."""

    def __init__(self, detalhe, pilares, base):
        self.detalhe, self.base, self.nomes = detalhe, base, [detalhe.nome]
        self.pilares = [(a, b, [nome]) for a, b, nome in pilares]

    def juntar(self, detalhe, pilares) -> None:
        self.nomes.append(detalhe.nome)
        for (_a, _b, nomes), (_c, _d, nome) in zip(self.pilares, pilares):
            nomes += [nome] if nome not in nomes else []

    @property
    def nome(self) -> str:
        return "=".join(self.nomes)


def _assinatura(d, pilares, base) -> tuple:
    def face(f):
        return f.arranjo.n, f.arranjo.phi, round(f.recuo, 3)
    return (round(d.b, 4), round(d.h, 4), round(d.comprimento, 3), base, face(d.inferior), face(d.superior), d.pele and (d.pele.n_face, d.pele.phi), d.phi_estribo,
            d.ramos, tuple((z.n, z.s, round(z.x0, 2), round(z.x1, 2)) for z in d.zonas), tuple((round(a, 3), round(b, 3)) for a, b, _n in pilares))


def _na_viga(sapata, viga, pilares, secoes) -> list[tuple[float, float, str]]:
    """[(de, até, nome)] dos pilares sobre a faixa da viga, em m do começo dela."""
    from estructo.modelo import sapatas as sm
    u0, u1, v0, v1 = sm.faixa_da_viga_de_rigidez(sapata, viga)
    saida = []
    for p, secao in zip(pilares, secoes):
        us, vs = zip(*secao)
        if min(us) < u1 - 1e-6 and max(us) > u0 + 1e-6 and min(vs) < v1 - 1e-6 and max(vs) > v0 + 1e-6:
            a, b, zero = (min(us), max(us), u0) if viga.direcao == "x" else (min(vs), max(vs), v0)
            saida.append((max(a, zero) - zero, min(b, u1 if viga.direcao == "x" else v1) - zero, p.nome))
    return sorted(saida)


def detalhes(edificio, pavimento, sapata, malha: float, resultado=None, bitolas=None) -> tuple[list[_Bloco], list[str]]:
    """(blocos, avisos). `malha`: espessura (cm) da armadura inferior da sapata; `resultado`: o `ElementoSapata` do modelo conjunto. ValueError com o nome da
    viga que não dá para armar."""
    from estructo.modelo import sapatas as sm
    from estructo.modelo.blocos import cobrimento_do_bloco
    fck, fyk = float(sapata.fck if sapata.fck is not None else edificio.fck_fundacoes), float(sapata.fyk or 500.0)
    c = float(cobrimento_do_bloco(edificio, sapata))
    pilares, secoes = sm.secoes_no_sistema_da_sapata(edificio, pavimento.id, sapata)
    calculadas = {v.nome: v for v in resultado.vigas} if resultado is not None else {}
    pares = []
    for v in sapata.vigas_rigidez:
        u0, u1, v0, v1 = sm.faixa_da_viga_de_rigidez(sapata, v)
        calculada = calculadas.get(v.nome)
        pares.append((v, calculada if calculada is not None and calculada.tem_esforco
                      else dv.sem_esforcos(v.nome, float(v.b), float(v.h), float(u1 - u0 if v.direcao == "x" else v1 - v0))))

    def armar(viga, acima=0.0, abaixo=0.0):
        try:
            return dv.detalhar(viga, fck, fyk, c, malha, acima=acima, abaixo=abaixo, bitolas=bitolas)
        except ValueError as erro:
            raise ValueError(f"{viga.nome}: {erro}") from erro

    def ocupa(face):
        """cm, do lado de dentro do estribo mais fino até a última camada da face: o estribo da outra viga pode ser mais fino que o desta."""
        return max(x.prof for x in face.arranjo.barras) + face.arranjo.phi / 20.0 - 100.0 * c - dv.BITOLAS_ESTRIBO[0] / 10.0
    # no cruzamento, as barras da direção com o maior momento ficam por fora
    por_direcao = {q: [x for v, x in pares if v.direcao == q] for q in ("x", "y")}

    def maior(q):
        return max((max(x.inferior.valor, -x.superior.valor) for x in por_direcao[q]), default=-1.0)
    fora = "x" if maior("x") >= maior("y") else "y"
    armadas = {x.nome: armar(x) for x in por_direcao[fora]}
    externas = list(armadas.values())
    for v, x in pares:
        if v.direcao != fora:                      # em cima, só com os topos juntos: em alturas diferentes, as barras passam uma acima da outra
            armadas[v.nome] = armar(x, max((ocupa(d.inferior) for d in externas), default=0.0),
                                    max((ocupa(d.superior) for d in externas if abs(d.h - x.h) < TOPOS_JUNTOS), default=0.0))
    grupos: dict[tuple, _Bloco] = {}
    for v, _x in pares:
        d, no_eixo = armadas[v.nome], _na_viga(sapata, v, pilares, secoes)
        chave = _assinatura(d, no_eixo, round(float(sapata.altura), 4))
        if chave in grupos:
            grupos[chave].juntar(d, no_eixo)
        else:
            grupos[chave] = _Bloco(d, no_eixo, float(sapata.altura))
    avisos = [f"{sapata.nome}, {d.nome}: as barras da face {face} não ancoram na ponta com o momento deslocado; aumente a altura da viga ou o balanço"
              for d in armadas.values() for face, f in (("inferior", d.inferior), ("superior", d.superior)) if not f.ancorada]
    minimas = [d.nome for d in armadas.values() if not d.com_esforcos]
    if minimas:
        avisos.append(f"{sapata.nome}, {', '.join(minimas)}: {SEM_ESFORCOS}")
    return list(grupos.values()), avisos


# ---------------------------------------------------------------- posições


def _posicoes(bloco: _Bloco, primeira: int) -> dict[str, av.PosicaoAlavanca]:
    """{tipo: posição}, a numeração a partir de N`primeira`; medidas externas em cm."""
    d, n = bloco.detalhe, len(bloco.nomes)
    c, saida = 100.0 * d.cobrimento, {}
    reta = sp.para_baixo(100.0 * d.comprimento - 2.0 * c)

    def nova(tipo, phi, quantidade, segmentos, descricao, **kw):
        saida[tipo] = av.PosicaoAlavanca(nome=f"N{primeira + len(saida)}", elemento="Viga de rigidez", tipo=tipo, phi=phi, quantidade=n * quantidade,
                                         segmentos=segmentos, descricao=descricao, **kw)
    altura = sp.para_baixo(100.0 * d.h - 2.0 * c - d.inferior.recuo - d.superior.recuo)
    for tipo, face in (("topo", d.superior), ("fundo", d.inferior)):
        phi = face.arranjo.phi
        perna = min(sp.arred(max(sp.perna_minima_gancho(phi, "50A") or 0.0, phi)), altura)    # `detalhar` só usa bitola cuja perna cabe
        nova(tipo, phi, face.arranjo.n, [perna, reta, perna], f"Barras de {'cima' if tipo == 'topo' else 'baixo'}, com gancho nas pontas")
    if d.pele is not None:
        nova("pele", d.pele.phi, 2 * d.pele.n_face, [reta], f"Armadura de pele, {d.pele.n_face} por face (17.3.5.2.3)")
    largura = am.largura_estribo(100.0 * d.b - 2.0 * c, d.ramos, d.phi_estribo)
    nova("estribo", d.phi_estribo, d.estribos * d.ramos // 2, [sp.arred(largura), altura], "Estribos", gancho=sp.arred(sp.gancho_estribo_cm(d.phi_estribo, "50A")),
         zonas=[(z.n, z.s, 100.0 * z.x0, 100.0 * z.x1) for z in d.zonas])
    return saida


# ---------------------------------------------------------------- desenho


def _elevacao(f: sd._Folha, b: _Bloco, pos: dict) -> None:
    d, t = b.detalhe, f.t
    c, L, h = d.cobrimento, d.comprimento, d.h
    ad._contorno_sob_pilares(f, [(0.0, h), (0.0, 0.0), (L, 0.0), (L, h)], [(x0, x1) for x0, x1, _n in b.pilares])
    ad._magro(f, 0.0, L, MAGRO)
    toco = max(0.35 * h, 6.0 * t)
    for x0, x1, nomes in b.pilares:
        ad._toco(f, x0, x1, h, toco, "/".join(nomes))
    zi, zs = c + d.inferior.recuo / 100.0 + d.phi_estribo / 1000.0, h - c - d.superior.recuo / 100.0 - d.phi_estribo / 1000.0
    for tipo, z0, sinal, face in (("topo", zs, -1.0, d.superior), ("fundo", zi, 1.0, d.inferior)):
        p = pos[tipo]
        r, por_camada = p.phi / 2000.0, sorted({x.prof for x in face.arranjo.barras})
        with f.no_conjunto(p.nome):
            for k, prof in enumerate(por_camada):
                z = z0 + sinal * (r + (prof - por_camada[0]) / 100.0)
                x = c + r + k * (0.02 + 2.0 * r)                              # a perna da 2ª camada por dentro da perna da 1ª
                ponta = z + sinal * (p.segmentos[0] / 100.0 - r)
                f.prim(sd.N_BARRA, "Polilinha", [(x, ponta), (x, z), (L - x, z), (L - x, ponta)])
    if d.pele is not None:
        with f.no_conjunto(pos["pele"].nome):
            for z in _alturas_da_pele(d):
                f.prim(sd.N_BARRA, "Linha", [(c, z), (L - c, z)])
    e = pos["estribo"]
    xs = [z.x0 + i * (z.x1 - z.x0) / max(z.n - 1, 1) for z in d.zonas for i in range(z.n)]
    with f.no_conjunto(e.nome):
        for x in xs:
            f.prim(sd.N_BARRA, "Linha", [(x, c + d.inferior.recuo / 100.0), (x, h - c - d.superior.recuo / 100.0)])
    meio = min(((p + q) / 2.0 for p, q in zip(xs, xs[1:])), key=lambda x: abs(x - L / 2.0))
    for tipo, z in (("topo", zs - 1.6 * t), ("fundo", zi + 1.6 * t)):
        desvio = (pos[tipo].phi / 1000.0 + (max(x.prof for x in _face(d, tipo).arranjo.barras) - min(x.prof for x in _face(d, tipo).arranjo.barras)) / 100.0)
        with f.no_conjunto(pos[tipo].nome):
            f.texto(sd.N_COTA, pos[tipo].nome, (meio, z - desvio if tipo == "topo" else z + desvio))
    corte = min(((p + q) / 2.0 for p, q in zip(xs, xs[1:])), key=lambda x: abs(x - 0.38 * L) + (10.0 if any(a - 0.1 < x < b_ + 0.1 for a, b_, _n in b.pilares) else 0.0))
    ad._marca_corte(f, corte, -MAGRO, h, "A", False)
    af = MAGRO + 6.5 * t
    with f.no_conjunto(e.nome):
        anterior = d.zonas[0].x0
        for z in d.zonas:
            vezes = f"{d.ramos // 2}x" if d.ramos > 2 else ""
            ad._cota(f, (anterior, 0.0), (z.x1, 0.0), (0.0, -1.0), af, f"{vezes}{z.n} {e.nome} C/{sp.br_num(z.s, 0 if float(z.s).is_integer() else 1)}")
            anterior = z.x1
    pe, af = -af - 1.6 * t, 1.0 * t                      # as linhas de extensão começam abaixo dos textos dos estribos
    pontos = sorted({0.0, L, *(x for x0, x1, _n in b.pilares for x in (x0, x1))})
    for a, q in zip(pontos, pontos[1:]):
        if q - a > 1e-6:
            f.cota((a, pe), (q, pe), (0.0, -1.0), af, q - a)
    if len(pontos) > 2:
        f.cota((0.0, pe), (L, pe), (0.0, -1.0), af + 2.6 * t, L)
    f.cota((L, 0.0), (L, h), (1.0, 0.0), 3.0 * t, h)


def _face(d, tipo: str):
    return d.superior if tipo == "topo" else d.inferior


def _alturas_da_pele(d) -> list[float]:
    """m, do fundo da viga."""
    return sorted({round(d.h - x.prof / 100.0, 6) for x in d.pele.barras})


def _secao(f: sd._Folha, b: _Bloco, pos: dict) -> None:
    """A viga com a base dos dois lados, cortada com a linha de interrupção."""
    from estructo.aplicacoes.viga_desenho import _retangulo_arredondado
    d, t, mm = b.detalhe, f.t, f.mm
    b2, h, base, c, phi_t = d.b / 2.0, d.h, b.base, d.cobrimento, d.phi_estribo
    x = b2 + max(ABA, CHAMADA_MM * mm)
    contorno = [(-x, 0.0), (x, 0.0), (x, base), (b2, base), (b2, h), (-b2, h), (-b2, base), (-x, base)]
    f.objetos.append(dd.ObjetoDesenho(nivel=ad.N_HACHURA_SECAO, anotacao=DesenhoPlanta(tipo="Hachura", pontos=contorno, padrao_hachura="Sólida")))
    f.prim(sd.N_SECAO, "Linha", [(-x, 0.0), (x, 0.0)])
    for s in (-1.0, 1.0):
        f.prim(sd.N_SECAO, "Polilinha", [(s * x, base), (s * b2, base), (s * b2, h)])
        meio = base / 2.0
        f.prim(sd.N_COTA, "Polilinha", [(s * x, -0.8 * t), (s * x, meio - 0.8 * t), (s * x - 0.7 * t, meio - 0.3 * t), (s * x + 0.7 * t, meio + 0.3 * t),
                                        (s * x, meio + 0.8 * t), (s * x, base + 0.8 * t)])
    f.prim(sd.N_SECAO, "Linha", [(-b2, h), (b2, h)])
    ad._magro(f, -x, x, MAGRO)
    o = c + phi_t / 2000.0
    e0, e1, ze0, ze1 = -b2 + o, b2 - o, o + d.inferior.recuo / 100.0, h - o - d.superior.recuo / 100.0
    rc, k = ((3.0 if phi_t <= 10.0 + 1e-9 else 5.0) * phi_t / 2.0 + phi_t / 2.0) / 1000.0, d.ramos // 2
    passo, rr = (e1 - e0) / (2 * k - 1), (ad.PENA_MM / 2.0 + ad.R_PONTO_MM) * mm
    with f.no_conjunto(pos["estribo"].nome):
        for i in range(k):
            f.prim(sd.N_BARRA, "Polilinha", _retangulo_arredondado(e0 + i * passo, ze0, e1 if k == 1 else e0 + (i + k) * passo, ze1, rc), fechada=True)

    def chamada(texto, z, de):
        xr = b2 + ad.ROT_DX_MM * mm
        for p in de:
            f.prim(ad.N_CHAMADA_SECAO, "Linha", [p, (xr - (1.1 if len(de) > 1 else ad.ROT_BASE_MM) * mm, z)])
        for w in texto.split("|"):
            f.objetos.append(dd.ObjetoDesenho(nivel=ad.N_TEXTOS_ARMACAO, anotacao=DesenhoPlanta(
                tipo="Texto", pontos=[(xr, z - ad.ROT_BASE_MM * mm)], texto=w, altura_texto=ad.T_ROT_MM, angulo=0.0, fonte="Romans")))
            xr += ad.T_ROT_MM * mm * (len(w) + 1)
    for tipo, z0, sinal in (("topo", ze1 - rr, -1.0), ("fundo", ze0 + rr, 1.0)):
        barras, dentro = _face(d, tipo).arranjo.barras, []
        prof0 = min(x.prof for x in barras)
        with f.no_conjunto(pos[tipo].nome):
            for q in barras:
                u = min(max(-b2 + q.x / 100.0, e0 + rr), e1 - rr)
                extremo = [y.x for y in barras if y.prof == q.prof]
                u = e0 + rr if q.x == min(extremo) and len(extremo) > 1 else e1 - rr if q.x == max(extremo) and len(extremo) > 1 else u
                z = z0 + sinal * (max((q.prof - prof0) / 100.0, 2.4 * ad.R_PONTO_MM * mm) if q.prof > prof0 else 0.0)
                ad._ponto_cheio(f, (u, z))
                dentro.append((u, z))
            primeira = max(p for p in dentro if abs(p[1] - z0) < 1e-9)
            chamada(f"{len(barras)}|ø {texto_bitola(pos[tipo].phi)}", z0, [primeira])
    if d.pele is not None:
        with f.no_conjunto(pos["pele"].nome):
            alturas = _alturas_da_pele(d)
            for z in alturas:
                for u in (e0 + rr, e1 - rr):
                    ad._ponto_cheio(f, (u, z))
            z = (alturas[0] + alturas[-1]) / 2.0
            if abs(z - base) < 0.9 * t:                                          # fora da linha do topo da base
                z = base + 0.9 * t
            chamada(f"{len(alturas)}x2|ø {texto_bitola(d.pele.phi)}", z, [(e1 - rr, q) for q in alturas])
    f.cota((-b2, h), (b2, h), (0.0, 1.0), 2.0 * t, d.b)
    f.cota((-x, 0.0), (-x, base), (-1.0, 0.0), 2.0 * t, base)
    f.cota((-x, 0.0), (-x, h), (-1.0, 0.0), 4.6 * t, h)


def documento(sapata, blocos: list[_Bloco], fck: float, fyk: float) -> dd.DocumentoDesenho:
    """`fck` e `fyk` em MPa."""
    aco, escala = ACO[float(fyk)], ESCALA if max(b.detalhe.comprimento for b in blocos) <= LONGA else ESCALA_LONGA
    f = sd._Folha(escala)
    t, vao, primeira, topo = f.t, sd.VAO * f.t, 1, 0.0
    longas = []
    for b in blocos:
        pos = _posicoes(b, primeira)
        primeira += len(pos)
        longas += [p.nome for p in pos.values() if p.tipo != "estribo" and p.comprimento > sp.BARRA_COMERCIAL]
        inicio = len(f.objetos)
        _elevacao(f, b, pos)
        for tipo in ("topo", "fundo", "pele"):
            if tipo in pos:
                fundo, n1 = f.caixa(f.objetos[inicio:])[1], len(f.objetos)
                ad._croqui_barra(f, pos[tipo], aco)
                novos = f.objetos[n1:]
                esquerda = min(x for o in novos if o.ferro for x, _y in o.ferro.pontos)
                sd._mover_croqui(novos, b.detalhe.cobrimento - esquerda, fundo - 1.2 * vao - f.caixa(novos)[3])
        elevacao, n1 = f.caixa(f.objetos[inicio:]), len(f.objetos)
        _secao(f, b, pos)
        ad._por_em(f, n1, elevacao[2] + vao, elevacao[3])
        ad._titulo_bloco(f, f.objetos[n1:], "CORTE A-A")
        lado, n1 = f.caixa(f.objetos[n1:]), len(f.objetos)
        ad._croqui_estribo(f, pos["estribo"], aco, False)
        ad._por_em(f, n1, lado[2] + vao, lado[3] - 2.0 * t)
        d, caixa, m = b.detalhe, f.caixa(f.objetos[inicio:]), len(b.nomes)
        cd._titulo(f, 0.0, caixa[3] + 5.0 * t, b.nome, f"{m}X" if m > 1 else "", f"{sd.texto_cm(d.b)}/{sd.texto_cm(d.h)}" + ("" if d.com_esforcos else " (ARMADURA MÍNIMA)"))
        caixa = f.caixa(f.objetos[inicio:])
        sd._mover_croqui(f.objetos[inicio:], 0.0, topo - caixa[3])
        topo -= caixa[3] - caixa[1] + 2.0 * vao
    caixa = f.caixa()
    nome = f"{sapata.nome} VIGAS DE RIGIDEZ"                     # sempre no plural: o nome identifica o detalhe a substituir quando se gera de novo
    # a folha troca as NOTAS do detalhe pelas observações do escritório: o que a obra precisa ler fica debaixo do título
    recuos = {b.detalhe.inferior.recuo for b in blocos}
    por_fora = [n for b in blocos if b.detalhe.inferior.recuo == min(recuos) for n in b.nomes]
    cruzam = f"BARRAS E ESTRIBOS DA {', '.join(por_fora)} CORRIDOS NO CRUZAMENTO" if len(recuos) > 1 else ""
    emendas = f"{', '.join(longas)}: EMENDAR POR TRASPASSE" if longas else ""
    cd._titulo(f, caixa[0], caixa[3] + 5.0 * t, nome, "", " - ".join(x for x in (f"(ESCALA 1:{escala})", cruzam, emendas) if x))
    xt = caixa[2] + vao
    tabela = rf.TabelaFerros(tipo="ferros", origem=(xt, caixa[3]), elemento=sapata.nome, perdas=0.0, formato=sd.FORMATO)
    f.objetos.append(dd.ObjetoDesenho(nivel=sd.N_TABELA, tabela=tabela))
    doc = dd.DocumentoDesenho(tipo="armadura_fundacao", nome=nome, escala=escala, objetos=f.objetos,
                              niveis=[dd.NivelDesenho(n, titulo) for n, titulo in sd.NIVEIS + ad.NIVEIS_VIGA])
    resumo = rf.TabelaFerros(tipo="resumo", origem=(xt, rf.caixa_do_objeto(tabela, doc, escala)[1] - 2.5 * t), elemento=sapata.nome, perdas=0.0, formato=sd.FORMATO)
    f.objetos.append(dd.ObjetoDesenho(nivel=sd.N_TABELA, tabela=resumo))
    yn = rf.caixa_do_objeto(resumo, doc, escala)[1] - 2.0 * t
    notas = [f"Cobrimento c = {sp.br_num(100.0 * blocos[0].detalhe.cobrimento, 1)} cm. Medidas em cm.",
             f"Aço CA-{aco[:2]}; concreto fck = {sp.br_num(fck, 0)} MPa.",
             "Barras de baixo sobre a malha da sapata" + (f"; no cruzamento, barras e estribos da {', '.join(por_fora)} corridos e as outras por dentro, com os "
                                                         "estribos interrompidos." if len(recuos) > 1 else "."),
             "Arranques dos pilares no detalhe da sapata."]
    if any(len(b.nomes) > 1 for b in blocos):
        notas.append("Quantidades das vigas iguais somadas nas chamadas e na tabela.")
    minimas = [n for b in blocos if not b.detalhe.com_esforcos for n in b.nomes]
    if minimas:
        notas.append(f"{', '.join(minimas)}: {SEM_ESFORCOS}.")
    if longas:
        notas.append(f"{', '.join(longas)}: comprimento acima de 12 m, emendar por traspasse.")
    for i, linha in enumerate(["NOTAS:"] + [x for n in notas for x in sd.quebrar(n)]):
        f.texto(sd.N_NOTAS, linha, (xt, yn - i * 1.6 * t), alinhar="esquerda")
    doc.aplicacao = {"tipo": MARCA, "elemento_id": sapata.id, "vigas": [n for b in blocos for n in b.nomes], "objetos": [o.id for o in doc.objetos]}
    return doc


def documentos(projeto, edificio, malhas: dict[str, float], conjunto=None) -> tuple[list, list[str]]:
    """(documentos, avisos), um por sapata com vigas de rigidez. `malhas`: {id da sapata: espessura em cm da armadura inferior}."""
    from estructo.desenho.ferros import bitolas_disponiveis
    from estructo.modelo import sapatas as sm
    calculadas = {e.id: e for e in getattr(conjunto, "sapatas_no_solo", ())}
    bitolas, docs, avisos = bitolas_disponiveis(projeto, edificio.norma), [], []
    for pav in edificio.pavimentos:
        for s in pav.sapatas:
            if not s.vigas_rigidez:
                continue
            try:
                erro = sm.erro_das_vigas_de_rigidez(s)
                if erro:
                    raise ValueError(erro)
                fyk = float(s.fyk or 500.0)
                if fyk not in ACO:
                    raise ValueError("a prancha usa aço CA-50 ou CA-60")
                blocos, novos = detalhes(edificio, pav, s, malhas.get(s.id, 2.5), calculadas.get(s.id), bitolas)
                doc = documento(s, blocos, float(s.fck if s.fck is not None else edificio.fck_fundacoes), fyk)
            except (ValueError, ZeroDivisionError) as erro:
                avisos.append(f"{s.nome}: vigas de rigidez sem detalhe ({erro})")
                continue
            doc.pavimento_id = pav.id
            docs.append(doc)
            avisos += novos
    return docs, avisos
