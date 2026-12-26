"""PS.6b: as reações da piscina elevada como cargas no edifício (decisão do Eng. Rodrigo, 28/11/2026 17h19: «Cascas
sobre as vigas e pilares»; D-834). Sem Qt.

A piscina elevada é calculada no modelo de cascas dela (`analise`, apoiada nos eixos das vigas e nos pilares). Para o
edifício:

- as lajes de fundo da piscina elevada saem da grelha e do somatório do pavimento (o peso delas, o das paredes e o da
  água chegam pelas reações, sem contar duas vezes);
- cada nó de apoio vira uma carga concentrada vertical no ponto dele, com a reação característica (γ = 1) do peso
  próprio mais a da água; quem recebe se acha pela posição, como a carga pontual (D-461): no eixo da viga, a viga; no
  centro do pilar, o pilar. O peso próprio na parcela Permanente e a água na Variável, cada uma no caso padrão da
  natureza (decisão do Eng. Rodrigo, 29/11/2026 09h25 Cuiabá, D-834). No reservatório suspenso, as sobrecargas da tampa
  e do fundo vão com a água, com todas as células cheias (RS.4).
"""
from __future__ import annotations

from estructo.geometria import poligonos as pg
from estructo.modelo.elementos import CargaPontual


def piscinas_elevadas(pavimento) -> list:
    return [p for p in getattr(pavimento, "piscinas", ()) or () if getattr(p, "elevada", False)]


def lajes_das_piscinas(pavimento) -> set[str]:
    """IDs das lajes de fundo das piscinas e dos reservatórios do pavimento, fora da grelha e do somatório: a elevada chega
    ao edifício pelas reações; a que está no solo descarrega direto no terreno (RS.4: na grelha, sem apoio, era um
    mecanismo)."""
    return {i for p in getattr(pavimento, "piscinas", ()) or () for i in p.lajes}


def no_solo_sobre_andar(edificio, pavimento) -> list[str]:
    """Avisos do reservatório ou da piscina no solo que tem laje de um pavimento mais baixo na projeção dele: o peso
    vai ao terreno e não entra no edifício, o que só vale se ali não houver andar embaixo."""
    lajes = {lj.id: lj for lj in pavimento.lajes}
    saida = []
    for p in getattr(pavimento, "piscinas", ()) or ():
        if p.elevada:
            continue
        fundos = [lajes[i] for i in p.lajes if i in lajes]
        if not fundos:
            continue
        cota = min(pavimento.cota - lj.rebaixo - lj.espessura for lj in fundos)
        baixo = next((q for q in edificio.pavimentos if q is not pavimento and any(
            q.cota - lj.rebaixo < cota - 0.05 and pg.se_sobrepoem(lj.contorno, f.contorno)
            for lj in q.lajes for f in fundos)), None)
        if baixo is not None:
            saida.append(f"{p.nome}: apoiado no terreno, mas há laje da planta {baixo.nome} embaixo; o peso dele não "
                         "entrou nas cargas do edifício. Se ele se apoia na estrutura, mude a situação para suspenso")
    return saida


def reacoes(projeto, edificio, pavimento, piscina) -> list[tuple[tuple[float, float], float, float]]:
    """(ponto em planta, reação do PP, reação da água e das sobrecargas), kN, > 0 para baixo no apoio, de cada nó de apoio."""
    from estructo.piscinas import processamento as pp
    calc = pp.calcular(projeto, edificio, pavimento, piscina)
    m = calc.resultado.malha
    casos = calc.resultado.casos
    rpp, ragua = casos["PP"].reacoes, casos["AGUA"].reacoes
    if "SC" in casos:                                 # RS.4: sobrecargas da tampa e do fundo do reservatório
        ragua = ragua + casos["SC"].reacoes
    return [((m.nos[i][0], m.nos[i][1]), float(rpp[k][2]), float(ragua[k][2]))
            for k, (i, _nomes) in enumerate(m.nos_apoio)]


def parcelas(projeto, edificio, pavimento, avisos: list | None = None) -> list[CargaPontual]:
    """As cargas concentradas das reações das piscinas elevadas do pavimento (ver o cabeçalho)."""
    from estructo.piscinas import analise as an
    saida = []
    for pis in piscinas_elevadas(pavimento):
        try:
            nos = reacoes(projeto, edificio, pavimento, pis)
        except (an.PiscinaInvalida, ValueError) as erro:
            if avisos is not None:
                avisos.append(f"{pis.nome}: piscina elevada sem reações no edifício ({erro})")
            continue
        for ponto, g_pp, g_agua in nos:
            if abs(g_pp) < 1e-12 and abs(g_agua) < 1e-12:
                continue
            saida.append(CargaPontual(pis.nome, pis.id, [ponto], [0.0, 0.0, g_pp, 0.0, 0.0],
                                      [0.0, 0.0, g_agua, 0.0, 0.0], descricao=f"reação da piscina elevada {pis.nome}",
                                      revisao=getattr(pis, "revisao", 0)))
    return saida
