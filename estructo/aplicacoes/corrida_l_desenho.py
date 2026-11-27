"""Detalhe da sapata corrida contínua em L (Eng. Rodrigo, 27/11/2026: «em L», resposta à D-622). Sem Qt.

Arranjo das barras (hipótese D-622, o usual da corrida com quina):
- trecho 1 (do início do eixo até a quina): transversais N1 na faixa inteira, inclusive o quadrado da quina, que fica
  armado por elas; distribuição N3 do início até a borda de fora da quina;
- trecho 2: transversais N2 só depois da quina (da borda de dentro do trecho 1 até o fim); distribuição N4 do fim até
  a borda de fora da quina, atravessando o quadrado (paralela às N1 dali, em outra camada);
- reta, pernas, quantidades e espaçamentos de cada trecho pelo detalhe da corrida reta de mesmo comprimento
  (`aplicacoes.sapata.dados_da_corrida` + `detalhar`, o nosso padrão).

Desenho no padrão do detalhe da sapata (`sapata_desenho`): planta com o contorno único (sem junta na quina, peça
monolítica), a parede hachurada, a barra representativa de cada posição com a linha até a faixa; corte A-A típico do
trecho 1; croquis, tabela, resumo e notas.
"""
from __future__ import annotations

import math
from dataclasses import replace

from estructo.aplicacoes import sapata as sp
from estructo.aplicacoes import sapata_desenho as sd
from estructo.desenho import documento as dd
from estructo.desenho import relacao_ferros as rf


def _unit(a, b):
    n = math.hypot(b[0] - a[0], b[1] - a[1])
    return ((b[0] - a[0]) / n, (b[1] - a[1]) / n), n


def _soma(c, *termos):
    return (c[0] + sum(k * v[0] for k, v in termos), c[1] + sum(k * v[1] for k, v in termos))


def armacao(nome: str, resultado, eixo, bw: float, h: float, cobrimento: float, fck, phi: float,
            aco: str = "50A") -> dict:
    """As posições da corrida em L (N1..N4) e a geometria de cada trecho. `eixo`: os 3 pontos (m) da parede."""
    p0, p1, p2 = eixo
    d1, l1 = _unit(p0, p1)
    d2, l2 = _unit(p1, p2)
    b = resultado.B / 2

    def det(comp):
        return sp.detalhar(sp.dados_da_corrida(nome, resultado, comp, bw, h, cobrimento, fck, phi, aco))
    a1, a2t, a2d = det(l1 + b), det(l2 - b), det(l2 + b)
    trans = [p for p in a1.posicoes if p.direcao == "x"][0]
    dist1 = [p for p in a1.posicoes if p.direcao == "y"][0]
    trans2 = [p for p in a2t.posicoes if p.direcao == "x"][0]
    dist2 = [p for p in a2d.posicoes if p.direcao == "y"][0]
    return {
        "arm": a1,
        "trechos": [
            # (posição, centro do retângulo da posição, direção da barra, direção da distribuição)
            (replace(trans, nome="N1"), _soma(p0, ((l1 + b) / 2, d1)), "transversal", 1),
            (replace(trans2, nome="N2"), _soma(p1, (b + (l2 - b) / 2, d2)), "transversal", 2),
            (replace(dist1, nome="N3"), _soma(p0, ((l1 + b) / 2, d1)), "distribuicao", 1),
            (replace(dist2, nome="N4"), _soma(p1, (-b + (l2 + b) / 2, d2)), "distribuicao", 2)],
        "d1": d1, "d2": d2, "l1": l1, "l2": l2, "b": b}


def documento(nome: str, resultado, eixo, bw: float, h: float, cobrimento: float, fck, phi: float,
              aco: str = "50A", escala: int | None = None, magro: float = sd.MAGRO_PADRAO) -> dd.DocumentoDesenho:
    """Documento «armadura_fundacao» da corrida em L (ver o cabeçalho)."""
    g = armacao(nome, resultado, eixo, bw, h, cobrimento, fck, phi, aco)
    arm = g["arm"]
    escala = escala or sd.escala_padrao(arm.dados)
    f = sd._Folha(escala)
    t = f.t
    p0, p1, p2 = eixo
    d1, d2, l1, l2, b = g["d1"], g["d2"], g["l1"], g["l2"], g["b"]
    n1, n2 = (-d1[1], d1[0]), (-d2[1], d2[0])
    from estructo.modelo.sapatas import contorno_em_l
    contorno = contorno_em_l(p0, p1, p2, 2 * b)
    f.prim(sd.N_FORMA, "Polilinha", contorno, fechada=True)
    parede = contorno_em_l(p0, p1, p2, bw)
    sd.hachura_pilar(f, parede)
    f.prim(sd.N_PILAR, "Polilinha", parede, fechada=True)

    # lados livres: o de fora da quina (o trecho 1 olha para −d2, o trecho 2 para +d1) e as pontas do eixo
    fora = {1: (-d2[0], -d2[1]), 2: d1}
    pontas = {1: (-d1[0], -d1[1]), 2: d2}
    largura = {1: n1, 2: n2}
    ao_longo = {1: d1, 2: d2}
    faixas, pilha = {}, {1: 0, 2: 0}
    for pos, centro, papel, k in g["trechos"]:
        f.conjunto = pos.nome
        u_barra = largura[k] if papel == "transversal" else ao_longo[k]      # direção da barra
        u_dist = ao_longo[k] if papel == "transversal" else largura[k]       # direção da distribuição
        meia_reta = pos.reta / 200
        if papel == "transversal":
            # a barra no meio do trecho, fora do quadrado da quina
            alvo = -b * 100 if k == 1 else 0.0          # o trecho 1 inclui o quadrado da quina no fim
            sinal = 1.0 if (u_barra[0] * fora[k][0] + u_barra[1] * fora[k][1]) > 0 else -1.0
            meia_lado = b
        else:
            # do lado de fora, longe da face da parede (o texto da chamada não encosta nela)
            alvo = -0.7 * b * 100 * (1.0 if (u_dist[0] * fora[k][0] + u_dist[1] * fora[k][1]) < 0 else -1.0)
            sinal = 1.0 if (u_barra[0] * pontas[k][0] + u_barra[1] * pontas[k][1]) > 0 else -1.0
            meia_lado = (l1 + b) / 2 if k == 1 else (l2 + b) / 2
        i = min(range(len(pos.coordenadas)), key=lambda j: abs(pos.coordenadas[j] - alvo))
        dist = pos.coordenadas[i] / 100
        cb = pos.centro / 100
        a = _soma(centro, (cb - meia_reta, u_barra), (dist, u_dist))
        z = _soma(centro, (cb + meia_reta, u_barra), (dist, u_dist))
        f.prim(sd.N_BARRA, "Linha", [a, z])
        e = sinal * (meia_lado + (2.0 + 2.8 * pilha[k]) * t)
        pilha[k] += 1
        f.prim(sd.N_COTA, "Linha", [_soma(centro, (cb + sinal * meia_reta, u_barra), (dist, u_dist)),
                                    _soma(centro, (e + sinal * 0.4 * t, u_barra), (dist, u_dist))])
        sd._ponto_cheio(f, _soma(centro, (e, u_barra), (dist, u_dist)), 0.15 * t)
        c0, c1 = min(pos.coordenadas) / 100, max(pos.coordenadas) / 100
        faixas[pos.nome] = [_soma(centro, (e, u_barra), (c0, u_dist)), _soma(centro, (e, u_barra), (c1, u_dist)),
                            sd._espacamento_escrito(pos), pos.quantidade]
    f.conjunto = ""

    # cotas: as bordas de fora dos dois trechos, a largura nas pontas e a parede
    quina = _soma(p1, (b, d1), (-b, d2))
    afasta = (2.0 + 2.8 * 2 + 1.0) * t
    f.cota(_soma(p0, (-b, d2)), quina, fora[1], afasta, l1 + b)
    f.cota(quina, _soma(p2, (b, d1)), fora[2], afasta, l2 + b)
    for ponta, nn, k in ((p0, n1, 1), (p2, n2, 2)):
        f.cota(_soma(ponta, (-b, nn)), _soma(ponta, (b, nn)), pontas[k], afasta, 2 * b)
    f.cota(_soma(p2, (-bw / 2, n2)), _soma(p2, (bw / 2, n2)), pontas[2], 1.0 * t, bw)    # a parede, numa ponta só

    # marcas do corte A-A no meio do trecho 1 (fora do quadrado da quina), olhando para a quina
    meio = _soma(p0, ((l1 - b) / 2, d1))
    for s in (-1.0, 1.0):
        # do lado de fora as cotas e a chamada das N1; do lado de dentro (o vazio do L) só a borda
        de_fora = (s * n1[0] * fora[1][0] + s * n1[1] * fora[1][1]) > 0
        m = b + (afasta if de_fora else 0.0) + 1.5 * t
        sd.simbolo_corte(f, _soma(meio, (s * m, n1)), (s * n1[0], s * n1[1]), d1, "A")
    planta = f.caixa()

    # CORTE A-A típico (o do trecho 1) abaixo da planta e os croquis abaixo dele
    vao = sd.VAO * t
    n_baixo = len(f.objetos)
    aa = sd._corte(f, arm, "x", magro)
    cx = f.caixa(aa)
    sd._transladar(aa, (planta[0] + planta[2]) / 2 - (cx[0] + cx[2]) / 2, planta[1] - vao - cx[3])
    sd._titulo_corte(f, aa, "CORTE A-A")
    baixo = f.caixa(f.objetos[n_baixo:])[1]
    xc = (planta[0] + planta[2]) / 2
    for pos, _c, _papel, _k in g["trechos"]:
        n0 = len(f.objetos)
        with f.no_conjunto(pos.nome):
            sd._croqui(f, pos, arm.dados.aco, faixas[pos.nome], (0.0, 0.0), girado=False)
        novos = f.objetos[n0:]
        cx = f.caixa(novos)
        sd._mover_croqui(novos, xc - (cx[0] + cx[2]) / 2, baixo - vao - cx[3])
        baixo = f.caixa(f.objetos[n_baixo:])[1]

    # tabela, resumo e notas à direita; título em cima
    xt = f.caixa()[2] + vao
    yt = planta[3]
    tabela = rf.TabelaFerros(tipo="ferros", origem=(xt, yt), elemento=nome, perdas=0.0, formato=sd.FORMATO)
    f.objetos.append(dd.ObjetoDesenho(nivel=sd.N_TABELA, tabela=tabela))
    doc = dd.DocumentoDesenho(tipo="armadura_fundacao", nome=nome, escala=escala,
                              niveis=[dd.NivelDesenho(n, nn) for n, nn in sd.NIVEIS], objetos=f.objetos)
    cx = rf.caixa_do_objeto(tabela, doc, escala)
    resumo = rf.TabelaFerros(tipo="resumo", origem=(xt, cx[1] - 2.5 * t), elemento=nome, perdas=0.0,
                             formato=sd.FORMATO)
    f.objetos.append(dd.ObjetoDesenho(nivel=sd.N_TABELA, tabela=resumo))
    yn = rf.caixa_do_objeto(resumo, doc, escala)[1] - 2.0 * t
    linhas = ["NOTAS:"] + [l for n in notas(arm, magro) for l in sd.quebrar(n)]
    for i, linha in enumerate(linhas):
        f.texto(sd.N_NOTAS, linha, (xt, yn - i * 1.6 * t), alinhar="esquerda")
    y1 = f.caixa()[3]
    f.texto(sd.N_CORTE, f"(ESCALA 1:{escala})", (planta[0], y1 + 1.5 * t), alinhar="esquerda")
    f.texto(sd.N_TITULO, nome, (planta[0], y1 + 3.3 * t + (sd.NOME_MM - sd.TEXTO_MM) * f.mm / 2),
            altura_mm=sd.NOME_MM, alinhar="esquerda")
    doc.aplicacao = {"tipo": "corrida_l", "nome": nome, "formato": sd.FORMATO,
                     "objetos": [o.id for o in doc.objetos]}
    return doc


def notas(arm, magro: float) -> list[str]:
    """As da sapata (cobrimento, aço e concreto, lastro), sem a dos arranques (a parede não tem), e a da quina."""
    return [n for n in sd.notas(arm, magro) if not n.startswith("Arranques")] + [
        "Quadrado da quina armado pelas N1; as N4 atravessam a quina por cima delas."]


__all__ = ["armacao", "documento"]
